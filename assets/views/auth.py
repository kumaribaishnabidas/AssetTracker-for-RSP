# ruff: noqa: F405
"""Auth views for AssetTrack."""
from ._shared import *  # noqa: F403

def _login_throttled(request, key):
    """Simple cache-backed brute-force throttle: max 10 failed attempts per 15 minutes."""
    from django.core.cache import cache
    cache_key = f"login_attempts_{key}"
    attempts = cache.get(cache_key, 0)
    if attempts >= 10:
        return True, cache_key
    return False, cache_key

def _record_login_failure(cache_key):
    from django.core.cache import cache
    attempts = cache.get(cache_key, 0)
    cache.set(cache_key, attempts + 1, 900)

def _clear_login_failures(cache_key):
    from django.core.cache import cache
    cache.delete(cache_key)

def login_view(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    form = EmployeeLoginForm()
    error = None
    if request.method == "POST":
        form = EmployeeLoginForm(request.POST)
        if form.is_valid():
            cd = form.cleaned_data
            throttle_key = f"{request.META.get('REMOTE_ADDR', 'unknown')}:{cd['employee_id'].lower()}"
            locked, cache_key = _login_throttled(request, throttle_key)
            if locked:
                error = "Too many failed sign-in attempts. Please wait 15 minutes before trying again."
            else:
                user = authenticate(request,
                                    employee_id=cd["employee_id"],
                                    email=cd["email"],
                                    password=cd["password"])
                if user:
                    _clear_login_failures(cache_key)
                    if getattr(settings, "ENABLE_2FA_OTP", False) and user.email:
                        request.session["otp_pending_user_id"] = user.id
                        request.session["otp_remember_me"] = bool(cd.get("remember_me"))
                        try:
                            demo_code = send_login_otp(user)
                        except Exception:
                            error = "We couldn't send your sign-in code right now. Please try again in a little while."
                        else:
                            if getattr(settings, "DEMO_OTP_DISPLAY", False):
                                messages.info(request, f"We sent a 6-digit sign-in code to your email. Since email is in console mode, your code is {demo_code}.")
                            else:
                                messages.info(request, "We sent a 6-digit sign-in code to your email. Enter it below to finish signing in.")
                            return redirect("otp_verify")
                    else:
                        login(request, user, backend="assets.backends.EmployeeAuthBackend")
                        if cd.get("remember_me"):
                            request.session.set_expiry(getattr(settings, "REMEMBER_ME_SESSION_SECONDS", 100*24*60*60))
                        else:
                            request.session.set_expiry(0)  # expires when the browser closes
                        return redirect("dashboard")
                else:
                    _record_login_failure(cache_key)
                    error = "We couldn't match those details. Please check your Employee ID, email and password, then try again."
    return render(request, "registration/login.html", {"form": form, "error": error})

def otp_verify_view(request):
    """Second factor: the user has passed their Employee ID/email/password check and now
    must enter the code emailed to them (see send_login_otp in utils.py)."""
    user_id = request.session.get("otp_pending_user_id")
    if not user_id:
        return redirect("login")
    user = User.objects.filter(id=user_id).first()
    if not user:
        return redirect("login")

    error = None
    if request.method == "POST":
        form = OTPVerifyForm(request.POST)
        if form.is_valid():
            ok, err = verify_login_otp(user, form.cleaned_data["code"])
            if ok:
                remember = request.session.pop("otp_remember_me", False)
                request.session.pop("otp_pending_user_id", None)
                login(request, user, backend="assets.backends.EmployeeAuthBackend")
                if remember:
                    request.session.set_expiry(getattr(settings, "REMEMBER_ME_SESSION_SECONDS", 100*24*60*60))
                else:
                    request.session.set_expiry(0)
                return redirect("dashboard")
            error = err
    else:
        form = OTPVerifyForm()
    return render(request, "registration/otp_verify.html", {"form": form, "error": error, "email": user.email})

def otp_resend_view(request):
    user_id = request.session.get("otp_pending_user_id")
    if user_id:
        user = User.objects.filter(id=user_id).first()
        if user:
            try:
                demo_code = send_login_otp(user)
            except Exception:
                messages.error(request, "Too many code requests. Please wait a while before trying again.")
            else:
                if getattr(settings, "DEMO_OTP_DISPLAY", False):
                    messages.info(request, f"A fresh code is on its way. Since email is in console mode, your new code is {demo_code}.")
                else:
                    messages.info(request, "A fresh code is on its way. Check your inbox and enter it below.")
    return redirect("otp_verify")

def logout_view(request):
    logout(request)
    return redirect("login")

def register_view(request):
    """Create a new employee account and send the person to sign in themselves."""
    if request.user.is_authenticated:
        return redirect("dashboard")
    if request.method == "POST":
        form = EmployeeRegistrationForm(request.POST, request.FILES)
        if form.is_valid():
            cd = form.cleaned_data
            username = cd["employee_id"]
            user = User.objects.create(
                username=username,
                first_name=cd["first_name"],
                last_name=cd.get("last_name", ""),
                email=cd["email"],
                password=make_password(cd["password1"]),
            )
            EmployeeProfile.objects.create(
                user=user,
                employee_id=cd["employee_id"],
                department=cd.get("department"),
                phone=cd.get("phone", ""),
                profile_photo=cd.get("profile_photo"),
                role="VIEWER",
            )
            messages.success(request, "Welcome to AssetTrack, " + (cd["first_name"] or "friend") + "! Your account is ready — sign in with your Employee ID and password.")
            return redirect("login")
    else:
        form = EmployeeRegistrationForm()
    return render(request, "registration/register.html", {"form": form})



# ──────────────────── Passkey sign-in (WebAuthn) ────────────────────
import base64

from webauthn import (
    base64url_to_bytes,
    generate_authentication_options,
    generate_registration_options,
    options_to_json,
    verify_authentication_response,
    verify_registration_response,
)
from webauthn.helpers.structs import PublicKeyCredentialDescriptor

def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")

def _webauthn_configuration():
    return settings.WEBAUTHN_RP_ID, settings.WEBAUTHN_ORIGIN

@login_required
def passkey_register_options(request):
    rp_id, _origin = _webauthn_configuration()
    challenge = secrets.token_bytes(32)
    options = generate_registration_options(
        rp_id=rp_id,
        rp_name="AssetTrack",
        user_id=request.user.pk.to_bytes(8, "big"),
        user_name=request.user.username,
        user_display_name=request.user.get_full_name() or request.user.username,
        challenge=challenge,
    )
    request.session["passkey_reg_challenge"] = _b64url_encode(challenge)
    return HttpResponse(options_to_json(options), content_type="application/json")

@login_required
def passkey_register_verify(request):
    if request.method != "POST":
        return JsonResponse({"ok": False}, status=405)
    expected_challenge = request.session.get("passkey_reg_challenge")
    if not expected_challenge:
        return JsonResponse({"ok": False, "error": "No registration in progress. Please try again."}, status=400)
    try:
        data = json.loads(request.body or "{}")
        rp_id, origin = _webauthn_configuration()
        verification = verify_registration_response(
            credential=data,
            expected_challenge=base64url_to_bytes(expected_challenge),
            expected_rp_id=rp_id,
            expected_origin=origin,
        )
        profile, _ = EmployeeProfile.objects.get_or_create(
            user=request.user,
            defaults={"employee_id": request.user.username, "role": "VIEWER"},
        )
        profile.webauthn_credential_id = _b64url_encode(verification.credential_id)
        profile.webauthn_public_key = _b64url_encode(verification.credential_public_key)
        profile.webauthn_sign_count = verification.sign_count
        profile.save(update_fields=[
            "webauthn_credential_id", "webauthn_public_key", "webauthn_sign_count"
        ])
        request.session.pop("passkey_reg_challenge", None)
        return JsonResponse({"ok": True})
    except Exception:
        return JsonResponse({
            "ok": False,
            "error": "We couldn't verify this passkey. Please try again or sign in with your password.",
        }, status=400)

def passkey_login_options(request):
    """Issue a fresh challenge restricted to the credential belonging to this Employee ID."""
    employee_id = request.GET.get("employee_id", "").strip()
    profile = EmployeeProfile.objects.filter(employee_id__iexact=employee_id).exclude(
        webauthn_credential_id__isnull=True
    ).exclude(webauthn_credential_id="").first()
    if not profile:
        return JsonResponse({
            "ok": False,
            "error": "No passkey is linked to this Employee ID yet. Sign in with your password and add one from your profile.",
        }, status=404)
    challenge = secrets.token_bytes(32)
    rp_id, _origin = _webauthn_configuration()
    options = generate_authentication_options(
        rp_id=rp_id,
        challenge=challenge,
        allow_credentials=[
            PublicKeyCredentialDescriptor(id=base64url_to_bytes(profile.webauthn_credential_id))
        ],
    )
    request.session["passkey_login_challenge"] = _b64url_encode(challenge)
    request.session["passkey_login_employee_id"] = profile.employee_id
    payload = json.loads(options_to_json(options))
    payload["ok"] = True
    return JsonResponse(payload)

def passkey_login_verify(request):
    if request.method != "POST":
        return JsonResponse({"ok": False}, status=405)
    expected_challenge = request.session.get("passkey_login_challenge")
    employee_id = request.session.get("passkey_login_employee_id")
    if not expected_challenge or not employee_id:
        return JsonResponse({"ok": False, "error": "No passkey sign-in in progress. Please try again."}, status=400)
    try:
        data = json.loads(request.body or "{}")
        profile = EmployeeProfile.objects.select_related("user").get(employee_id__iexact=employee_id)
        if not profile.webauthn_public_key or not profile.webauthn_credential_id:
            raise ValueError("No usable passkey is registered.")
        rp_id, origin = _webauthn_configuration()
        verification = verify_authentication_response(
            credential=data,
            expected_challenge=base64url_to_bytes(expected_challenge),
            expected_rp_id=rp_id,
            expected_origin=origin,
            credential_public_key=base64url_to_bytes(profile.webauthn_public_key),
            credential_current_sign_count=profile.webauthn_sign_count,
        )
        if _b64url_encode(verification.credential_id) != profile.webauthn_credential_id:
            raise ValueError("Credential does not belong to this account.")
        profile.webauthn_sign_count = verification.new_sign_count
        profile.save(update_fields=["webauthn_sign_count"])
    except Exception:
        return JsonResponse({
            "ok": False,
            "error": "We couldn't verify this passkey. Try again or sign in with your password.",
        }, status=401)

    request.session.pop("passkey_login_challenge", None)
    request.session.pop("passkey_login_employee_id", None)
    login(request, profile.user, backend="assets.backends.EmployeeAuthBackend")
    return JsonResponse({"ok": True, "redirect": "/"})


# ──────────────────── DASHBOARD ────────────────────

@login_required
def profile_view(request):
    try:
        profile = request.user.profile
    except EmployeeProfile.DoesNotExist:
        profile = None

    if request.method == "POST":
        form = EmployeeProfileForm(request.POST, request.FILES, instance=profile)
        if form.is_valid():
            p = form.save(commit=False)
            p.user = request.user
            if not p.employee_id:
                p.employee_id = request.user.username
            if profile is None:
                p.role = "VIEWER"
            p.save()
            request.user.first_name = form.cleaned_data.get("first_name","")
            request.user.last_name  = form.cleaned_data.get("last_name","")
            request.user.email      = form.cleaned_data.get("email","")
            request.user.save()
            messages.success(request, "Your profile details have been saved.")
            return redirect("profile")
    else:
        initial = {"first_name":request.user.first_name,
                   "last_name": request.user.last_name,
                   "email":     request.user.email}
        form = EmployeeProfileForm(instance=profile, initial=initial)

    recent_logs = AssetLog.objects.filter(performed_by=request.user).select_related("asset")[:10]
    ctx = {"form":form,"profile":profile,"recent_logs":recent_logs}
    return render(request, "assets/profile.html", ctx)


# ──────────────────── ACTIVITY / AUDIT LOG ────────────────────
