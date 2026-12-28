import json
import random
from datetime import timedelta

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.hashers import make_password
from django.contrib.auth.models import User
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Q, Sum
from django.http import FileResponse, HttpResponse, JsonResponse
from rest_framework.response import Response
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from .serializers import (AssetSerializer, AssetLogSerializer,
                          DepartmentSerializer, EmployeeProfileSerializer,
                          TransferRequestSerializer, ConsumableSerializer,
                          NotificationSerializer)
from .decorators import role_required
from .forms import (AssetForm, AssetStatusUpdateForm, BulkAssetUploadForm, ConsumableForm,
                    EmployeeLoginForm, EmployeeProfileForm, EmployeeRegistrationForm,
                    ManualScanForm, OTPVerifyForm, TransferRequestForm)
from .models import (Asset, AssetLog, Consumable, DailySeedLog, Department, EmployeeProfile,
                     LoginOTP, Notification, ScanLog, TransferRequest)
from .utils import (asset_health_breakdown, budget_by_department_quarter, build_assets_from_rows,
                    export_assets_csv, export_assets_pdf, export_assets_xlsx,
                    fail_to_maintain_trend, generate_sample_assets, generate_system_notifications,
                    maintenance_accuracy_series, parse_bulk_upload, send_login_otp,
                    utilization_by_location, verify_login_otp)


# ──────────────────── Sample-data seeding ────────────────────
def _ensure_daily_seed():
    """Seed a small batch of sample assets once per day, and a starter set on first launch.

    Set DAILY_SEED_COUNT=0 in settings to disable this entirely for a real deployment.
    Guarded by a unique daily log row so concurrent requests never double-seed.
    """
    today = timezone.now().date()
    if DailySeedLog.objects.filter(date_seeded=today).exists():
        return
    with transaction.atomic():
        _, created = DailySeedLog.objects.get_or_create(date_seeded=today, defaults={"count_added": 0})
        if not created:
            return  # another request already claimed today's seed run
        count = getattr(settings, "DAILY_SEED_COUNT", 100)
        if Asset.objects.count() == 0:
            count = max(count, 50)  # first-run bootstrap
        new_assets = generate_sample_assets(count)
        Asset.objects.bulk_create(new_assets)
        # bulk_create skips save(), so QR codes need generating individually
        for a in Asset.objects.filter(asset_id__in=[x.asset_id for x in new_assets]):
            a.generate_qr_code()
        DailySeedLog.objects.filter(date_seeded=today).update(count_added=count)


# ──────────────────── AUTH ────────────────────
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


def employee_suggest(request):
    """Lightweight typeahead used on the login screen: as the user types an Employee ID,
    suggest matching IDs/names so returning employees can autocomplete instead of retyping."""
    q = request.GET.get("q", "").strip()
    results = []
    if len(q) >= 1:
        profiles = EmployeeProfile.objects.filter(
            employee_id__icontains=q
        ).select_related("user")[:8]
        results = [{"employee_id": p.employee_id,
                    "name": p.user.get_full_name() or p.user.username} for p in profiles]
    return JsonResponse({"results": results})


# ──────────────────── Passkey sign-in (WebAuthn / ES256) ────────────────────
# Verification lives in assets/webauthn_utils.py; see its docstring for scope limits.
import base64


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def _b64url_decode(s: str) -> bytes:
    padded = s + "=" * (-len(s) % 4)
    return base64.urlsafe_b64decode(padded)


@login_required
def passkey_register_options(request):
    challenge = _b64url_encode(random.getrandbits(256).to_bytes(32, "big"))
    request.session["passkey_reg_challenge"] = challenge
    return JsonResponse({
        "challenge": challenge,
        "rp": {"name": "AssetTrack"},
        "user": {
            "id": _b64url_encode(str(request.user.id).encode()),
            "name": request.user.username,
            "displayName": request.user.get_full_name() or request.user.username,
        },
        "pubKeyCredParams": [{"type": "public-key", "alg": -7}],  # ES256 only
        "authenticatorSelection": {"userVerification": "preferred"},
        "timeout": 60000,
    })


@login_required
def passkey_register_verify(request):
    if request.method != "POST":
        return JsonResponse({"ok": False}, status=405)
    from . import webauthn_utils as wa

    data = json.loads(request.body or "{}")
    expected_challenge = request.session.get("passkey_reg_challenge")
    if not expected_challenge:
        return JsonResponse({"ok": False, "error": "No registration in progress. Please try again."}, status=400)

    try:
        client_data_bytes = _b64url_decode(data["client_data_json"])
        client_data = json.loads(client_data_bytes.decode("utf-8"))
        if client_data.get("type") != "webauthn.create":
            return JsonResponse({"ok": False, "error": "That didn't look like a passkey setup request. Please try again from your profile."}, status=400)
        received_challenge = client_data.get("challenge", "").rstrip("=")
        if received_challenge != expected_challenge.rstrip("="):
            return JsonResponse({"ok": False, "error": "Your passkey request expired. Please try setting it up again."}, status=400)

        attestation_object_bytes = _b64url_decode(data["attestation_object"])
        credential_id_bytes, public_key_dict = wa.process_registration(attestation_object_bytes)
    except KeyError:
        return JsonResponse({"ok": False, "error": "We couldn't read the passkey response. Please try again."}, status=400)
    except Exception:
        return JsonResponse({"ok": False, "error": "We couldn't verify your passkey on this device. Please try again or sign in with your password."}, status=400)

    profile, _ = EmployeeProfile.objects.get_or_create(user=request.user, defaults={"employee_id": request.user.username, "role": "VIEWER"})
    profile.webauthn_credential_id = _b64url_encode(credential_id_bytes)
    profile.webauthn_public_key = json.dumps(public_key_dict)
    profile.webauthn_sign_count = 0
    profile.save()
    request.session.pop("passkey_reg_challenge", None)
    return JsonResponse({"ok": True})


def passkey_login_options(request):
    """Step 1 of passkey sign-in: looks up the stored credential for the given Employee ID and
    issues a fresh challenge, restricting the assertion to that one credential (allowCredentials),
    which is broadly compatible with platform authenticators without needing discoverable
    credentials support."""
    employee_id = request.GET.get("employee_id", "").strip()
    profile = EmployeeProfile.objects.filter(employee_id__iexact=employee_id).exclude(
        webauthn_credential_id__isnull=True).exclude(webauthn_credential_id="").first()
    if not profile:
        return JsonResponse({"ok": False, "error": "No passkey is linked to this Employee ID yet. You can set one up from your profile after signing in with your password."}, status=404)

    challenge = _b64url_encode(random.getrandbits(256).to_bytes(32, "big"))
    request.session["passkey_login_challenge"] = challenge
    request.session["passkey_login_employee_id"] = employee_id
    return JsonResponse({
        "ok": True,
        "challenge": challenge,
        "allowCredentials": [{"type": "public-key", "id": profile.webauthn_credential_id}],
        "userVerification": "preferred",
        "timeout": 60000,
    })


def passkey_login_verify(request):
    """Step 2: verifies the browser's signed assertion against the stored public key."""
    if request.method != "POST":
        return JsonResponse({"ok": False}, status=405)
    from . import webauthn_utils as wa

    expected_challenge = request.session.get("passkey_login_challenge")
    employee_id = request.session.get("passkey_login_employee_id")
    if not expected_challenge or not employee_id:
        return JsonResponse({"ok": False, "error": "No passkey sign-in in progress. Please try again."}, status=400)

    data = json.loads(request.body or "{}")
    try:
        profile = EmployeeProfile.objects.select_related("user").get(employee_id__iexact=employee_id)
        public_key_dict = json.loads(profile.webauthn_public_key)
        authenticator_data_bytes = _b64url_decode(data["authenticator_data"])
        client_data_json_bytes = _b64url_decode(data["client_data_json"])
        signature_bytes = _b64url_decode(data["signature"])
    except (KeyError, EmployeeProfile.DoesNotExist, TypeError, ValueError):
        return JsonResponse({"ok": False, "error": "We couldn't read your passkey response. Please try again or use your password."}, status=400)

    ok, err = wa.verify_assertion(
        public_key_dict, authenticator_data_bytes, client_data_json_bytes,
        signature_bytes, expected_challenge,
    )
    if not ok:
        return JsonResponse({"ok": False, "error": err}, status=401)

    request.session.pop("passkey_login_challenge", None)
    request.session.pop("passkey_login_employee_id", None)
    login(request, profile.user, backend="assets.backends.EmployeeAuthBackend")
    return JsonResponse({"ok": True, "redirect": "/"})


# ──────────────────── Face sign-in (convenience, browser-side descriptors) ────────────────────
# The browser computes the face descriptor with face-api.js; only numeric vectors reach the
# server, never images. Matching uses a simple Euclidean distance threshold, so treat this as
# a convenience login rather than hardened biometric access control.
@login_required
def face_enroll(request):
    if request.method != "POST":
        return JsonResponse({"ok": False}, status=405)
    data = json.loads(request.body or "{}")
    descriptor = data.get("descriptor")
    if not descriptor:
        return JsonResponse({"ok": False, "error": "We couldn't see your face clearly. Make sure your camera is on and try again."}, status=400)
    profile, _ = EmployeeProfile.objects.get_or_create(user=request.user, defaults={"employee_id": request.user.username, "role": "VIEWER"})
    profile.face_descriptor = json.dumps(descriptor)
    profile.save()
    return JsonResponse({"ok": True})


def face_login_verify(request):
    if not getattr(settings, "ALLOW_FACE_LOGIN", False):
        return JsonResponse({"ok": False, "error": "Face sign-in is disabled."}, status=403)
    if request.method != "POST":
        return JsonResponse({"ok": False}, status=405)
    data = json.loads(request.body or "{}")
    descriptor = data.get("descriptor")
    if not descriptor:
        return JsonResponse({"ok": False, "error": "We couldn't capture a face just now. Try facing the camera in good lighting."}, status=400)

    best_match, best_dist = None, 999
    for profile in EmployeeProfile.objects.exclude(face_descriptor__isnull=True).exclude(face_descriptor="").select_related("user"):
        try:
            stored = json.loads(profile.face_descriptor)
            dist = sum((a - b) ** 2 for a, b in zip(stored, descriptor)) ** 0.5
        except Exception:
            continue
        if dist < best_dist:
            best_dist, best_match = dist, profile

    THRESHOLD = 0.5  # typical face-api.js euclidean-distance threshold for a same-person match
    if best_match and best_dist < THRESHOLD:
        login(request, best_match.user, backend="django.contrib.auth.backends.ModelBackend")
        return JsonResponse({"ok": True, "redirect": "/"})
    return JsonResponse({"ok": False, "error": "We couldn't confirm a match. Sign in with your Employee ID and password, or enrol your face again from your profile."}, status=401)


# ──────────────────── DASHBOARD ────────────────────
@login_required
def dashboard(request):
    _ensure_daily_seed()
    generate_system_notifications()

    total   = Asset.objects.count()
    in_use  = Asset.objects.filter(status="IN_USE").count()
    maint   = Asset.objects.filter(status="MAINTENANCE").count()
    retired = Asset.objects.filter(status="RETIRED").count()
    transf  = Asset.objects.filter(status="TRANSFERRED").count()
    today   = timezone.now().date()
    overdue = Asset.objects.filter(next_maintenance_date__lt=today).exclude(status="RETIRED").count()

    status_chart = json.dumps({
        "labels": ["In Use","Under Maintenance","Retired","Transferred"],
        "data":   [in_use, maint, retired, transf],
        "colors": ["#10b981","#f59e0b","#64748b","#3b82f6"],
    })
    dept_qs = Department.objects.annotate(cnt=Count("assets")).order_by("-cnt")[:8]
    dept_chart = json.dumps({
        "labels": [d.name for d in dept_qs],
        "data":   [d.cnt  for d in dept_qs],
    })

    accuracy_chart = json.dumps(maintenance_accuracy_series(6))
    health_chart   = json.dumps(asset_health_breakdown())
    fail_chart     = json.dumps(fail_to_maintain_trend(6))

    # ── Week-wise maintenance load for the current month (Week 1-4) ──
    month_assets = Asset.objects.filter(
        next_maintenance_date__gte=today, next_maintenance_date__lte=today + timedelta(days=30)
    ).exclude(status="RETIRED").select_related("department").order_by("next_maintenance_date")
    week_counts = [0, 0, 0, 0]
    for a in month_assets:
        idx = min((a.next_maintenance_date - today).days // 7, 3)
        week_counts[idx] += 1
    week_chart = json.dumps({"labels": ["Week 1","Week 2","Week 3","Week 4"], "data": week_counts})
    month_table = list(month_assets[:12])

    # ── Asset lifecycle timeline (top assets by age, % of useful life elapsed) ──
    timeline_assets = list(Asset.objects.exclude(status="RETIRED").exclude(purchase_date__isnull=True)
                            .select_related("department").order_by("-purchase_date")[:8])
    timeline_chart = json.dumps({
        "labels": [a.name[:22] for a in timeline_assets],
        "data":   [a.life_progress_pct for a in timeline_assets],
    })

    overdue_assets = Asset.objects.filter(
        next_maintenance_date__lt=today
    ).exclude(status="RETIRED").select_related("department")[:5]

    due_soon = Asset.objects.filter(
        next_maintenance_date__gte=today,
        next_maintenance_date__lte=today + timedelta(days=7),
    ).select_related("department")[:5]

    warranty_expiring = Asset.objects.filter(
        warranty_expiry_date__gte=today,
        warranty_expiry_date__lte=today + timedelta(days=30),
    ).select_related("department")[:5]

    recent_logs = AssetLog.objects.select_related("asset","performed_by")[:8]
    pending_transfers = TransferRequest.objects.filter(status="PENDING").count()

    total_value = Asset.objects.exclude(status="RETIRED").aggregate(v=Sum("purchase_cost"))["v"] or 0
    current_value = sum(a.depreciated_value or 0 for a in Asset.objects.exclude(status="RETIRED").only(
        "purchase_cost","useful_life_years","salvage_value_pct","purchase_date"))

    low_stock = [c for c in Consumable.objects.select_related("department") if c.is_low_stock][:6]
    low_stock_count = len(low_stock)

    ctx = {
        "total":total,"in_use":in_use,"maint":maint,
        "retired":retired,"transf":transf,"overdue":overdue,
        "status_chart":status_chart,"dept_chart":dept_chart,
        "accuracy_chart":accuracy_chart,"health_chart":health_chart,"fail_chart":fail_chart,
        "week_chart":week_chart,"timeline_chart":timeline_chart,
        "month_table":month_table,"month_total":month_assets.count(),
        "overdue_assets":overdue_assets,"due_soon":due_soon,"warranty_expiring":warranty_expiring,
        "recent_logs":recent_logs,"pending_transfers":pending_transfers,
        "total_value":total_value,"current_value":round(current_value,2),
        "low_stock":low_stock,"low_stock_count":low_stock_count,
    }
    return render(request, "assets/dashboard.html", ctx)


# ──────────────────── ASSET LIST + EXPORT + PAGINATION ────────────────────
@login_required
def asset_list(request):
    q      = request.GET.get("q","")
    status = request.GET.get("status","")
    dept   = request.GET.get("department","")

    assets = Asset.objects.select_related("department")
    if q:
        assets = assets.filter(Q(asset_id__icontains=q)|Q(name__icontains=q)|Q(location__icontains=q))
    if status:
        assets = assets.filter(status=status)
    if dept:
        assets = assets.filter(department__id=dept)

    if request.GET.get("export") == "pdf":
        return export_assets_pdf(assets)
    if request.GET.get("export") == "csv":
        return export_assets_csv(assets)
    if request.GET.get("export") == "xlsx":
        return export_assets_xlsx(assets)

    paginator   = Paginator(assets, 25)
    page_number = request.GET.get("page", 1)
    page_obj    = paginator.get_page(page_number)

    querystring = request.GET.copy()
    querystring.pop("page", None)

    ctx = {
        "assets": page_obj, "page_obj": page_obj, "paginator": paginator,
        "querystring": querystring.urlencode(),
        "departments":Department.objects.all(),
        "status_choices":Asset.STATUS_CHOICES,
        "q":q,"selected_status":status,"selected_dept":dept,
        "total_matching": assets.count(),
    }
    return render(request, "assets/asset_list.html", ctx)


# ──────────────────── GLOBAL SEARCH (navbar) ────────────────────
@login_required
def global_search(request):
    q = request.GET.get("q", "").strip()
    if q:
        return redirect(f"/assets/?q={q}")
    return redirect("asset_list")


# ──────────────────── ADD ASSET ────────────────────
@login_required
@role_required("ADMIN","STAFF")
def asset_add(request):
    if request.method == "POST":
        form = AssetForm(request.POST)
        if form.is_valid():
            asset = form.save()
            AssetLog.objects.create(asset=asset, action="CREATED",
                                    remarks="Asset registered in system",
                                    performed_by=request.user)
            messages.success(request, f"{asset.name} ({asset.asset_id}) is now in the register, with its QR label ready to print.")
            return redirect("asset_detail", asset_id=asset.asset_id)
    else:
        form = AssetForm()
    return render(request, "assets/asset_form.html", {"form":form})


# ──────────────────── BULK IMPORT (up to 5,000 rows) ────────────────────
@login_required
@role_required("ADMIN","STAFF")
def bulk_import(request):
    max_rows = getattr(settings, "BULK_UPLOAD_MAX_ROWS", 5000)
    result = None
    if request.method == "POST":
        form = BulkAssetUploadForm(request.POST, request.FILES)
        if form.is_valid():
            rows, errors = parse_bulk_upload(form.cleaned_data["file"], max_rows=max_rows)
            if errors:
                for e in errors:
                    messages.error(request, e)
            else:
                new_assets = build_assets_from_rows(rows, default_department=form.cleaned_data.get("default_department"))
                with transaction.atomic():
                    Asset.objects.bulk_create(new_assets)
                for a in Asset.objects.filter(asset_id__in=[x.asset_id for x in new_assets]):
                    a.generate_qr_code()
                AssetLog.objects.bulk_create([
                    AssetLog(asset=a, action="CREATED", remarks="Bulk-imported", performed_by=request.user)
                    for a in Asset.objects.filter(asset_id__in=[x.asset_id for x in new_assets])
                ])
                result = {"count": len(new_assets)}
                messages.success(request, f"All {len(new_assets)} assets were added to the register. You can print their QR labels whenever you're ready.")
    else:
        form = BulkAssetUploadForm()
    return render(request, "assets/bulk_import.html", {"form": form, "max_rows": max_rows, "result": result})


# ──────────────────── DEPARTMENT-WISE SUMMARY REPORT ────────────────────
@login_required
def department_summary(request):
    today = timezone.now().date()
    rows = []
    for dept in Department.objects.all():
        qs = Asset.objects.filter(department=dept)
        total_value = sum(a.depreciated_value or 0 for a in qs.exclude(status="RETIRED").only(
            "purchase_cost","useful_life_years","salvage_value_pct","purchase_date"))
        rows.append({
            "department": dept,
            "total": qs.count(),
            "in_use": qs.filter(status="IN_USE").count(),
            "maintenance": qs.filter(status="MAINTENANCE").count(),
            "retired": qs.filter(status="RETIRED").count(),
            "overdue": qs.filter(next_maintenance_date__lt=today).exclude(status="RETIRED").count(),
            "warranty_soon": qs.filter(warranty_expiry_date__gte=today,
                                        warranty_expiry_date__lte=today+timedelta(days=30)).count(),
            "current_value": round(total_value, 2),
        })
    rows.sort(key=lambda r: r["total"], reverse=True)
    unassigned = Asset.objects.filter(department__isnull=True).count()
    return render(request, "assets/department_summary.html", {"rows": rows, "unassigned": unassigned})


# ──────────────────── ASSET DETAIL + UPDATE ────────────────────
@login_required
def asset_detail(request, asset_id):
    asset = get_object_or_404(Asset.objects.select_related("department"), asset_id=asset_id)
    if request.method == "POST":
        role = "ADMIN" if request.user.is_superuser else getattr(getattr(request.user, "profile", None), "role", None)
        if role not in {"ADMIN", "STAFF"}:
            messages.error(request, "You do not have permission to update assets.")
            return redirect("asset_detail", asset_id=asset.asset_id)
        form = AssetStatusUpdateForm(request.POST, instance=asset)
        if form.is_valid():
            with transaction.atomic():
                locked = Asset.objects.select_for_update().get(pk=asset.pk)
                form.instance = locked
                old_status = locked.status
                old_dept   = locked.department_id
                old_location = locked.location
                old_next = locked.next_maintenance_date
                remarks    = form.cleaned_data.get("remarks","")
                updated    = form.save()
                if updated.status != old_status:
                    AssetLog.objects.create(asset=updated, action="STATUS_CHANGE",
                        remarks=remarks or f"Status → {updated.get_status_display()}",
                        performed_by=request.user)
                if updated.department_id != old_dept:
                    AssetLog.objects.create(asset=updated, action="DEPARTMENT_TRANSFER",
                        remarks=remarks or f"Transferred to {updated.department}",
                        performed_by=request.user)
                if updated.location != old_location:
                    AssetLog.objects.create(asset=updated, action="LOCATION_CHANGE",
                        remarks=remarks or f"Location → {updated.location}",
                        performed_by=request.user)
                if updated.next_maintenance_date and updated.next_maintenance_date != old_next:
                    AssetLog.objects.create(asset=updated, action="MAINTENANCE_SCHEDULED",
                        remarks=f"Next maintenance: {updated.next_maintenance_date}",
                        performed_by=request.user)
            messages.success(request, "Saved. The asset record now reflects your changes.")
            return redirect("asset_detail", asset_id=asset.asset_id)
    else:
        form = AssetStatusUpdateForm(instance=asset)
    logs = asset.logs.select_related("performed_by")
    can_edit = request.user.is_superuser or getattr(getattr(request.user, "profile", None), "role", None) in {"ADMIN", "STAFF"}
    return render(request, "assets/asset_detail.html", {"asset":asset,"form":form,"logs":logs,"can_edit":can_edit})


# ──────────────────── QR SCANNER (full-screen, beep, manual fallback, history) ────────────────────
@login_required
def scan_asset(request):
    manual_form = ManualScanForm()
    error = None
    if request.method == "POST":
        manual_form = ManualScanForm(request.POST)
        if manual_form.is_valid():
            asset_id = manual_form.cleaned_data["asset_id"].strip().upper()
            asset = Asset.objects.filter(asset_id__iexact=asset_id).first()
            if asset:
                ScanLog.objects.create(asset=asset, scanned_by=request.user, method="MANUAL")
                return redirect("asset_detail", asset_id=asset.asset_id)
            error = f"No asset found with ID '{asset_id}'."

    history = ScanLog.objects.filter(scanned_by=request.user).select_related("asset","asset__department")[:10]
    return render(request, "assets/scan.html", {"manual_form": manual_form, "error": error, "history": history})


@login_required
def scan_hit(request, asset_id):
    """Called by the client-side QR decoder the moment a code is successfully read, so the
    scan is logged and the browser can then navigate to the asset detail page."""
    asset = get_object_or_404(Asset, asset_id=asset_id)
    ScanLog.objects.create(asset=asset, scanned_by=request.user, method="QR")
    return JsonResponse({"ok": True, "redirect": asset.get_absolute_url()})


# ──────────────────── QR LABEL PRINT ────────────────────
@login_required
def qr_label(request, asset_id):
    asset = get_object_or_404(Asset, asset_id=asset_id)
    return render(request, "assets/qr_label.html", {"asset":asset})


@login_required
def qr_label_bulk(request):
    ids    = request.GET.get("ids","")
    id_list = [i.strip() for i in ids.split(",") if i.strip()]
    assets  = Asset.objects.filter(asset_id__in=id_list) if id_list else Asset.objects.all()[:20]
    return render(request, "assets/qr_label_bulk.html", {"assets":assets})


# ──────────────────── MAINTENANCE ────────────────────
@login_required
def maintenance_list(request):
    today = timezone.now().date()
    overdue   = Asset.objects.filter(next_maintenance_date__lt=today).exclude(status="RETIRED").select_related("department")
    due_soon  = Asset.objects.filter(
        next_maintenance_date__gte=today, next_maintenance_date__lte=today + timedelta(days=7)
    ).select_related("department")
    scheduled = Asset.objects.filter(next_maintenance_date__gt=today + timedelta(days=7)).select_related("department")
    warranty_expiring = Asset.objects.filter(
        warranty_expiry_date__gte=today, warranty_expiry_date__lte=today + timedelta(days=30)
    ).select_related("department")
    warranty_expired = Asset.objects.filter(warranty_expiry_date__lt=today).exclude(status="RETIRED").select_related("department")

    # ── This month's maintenance, broken down week-by-week (Week 1-4) ──
    month_assets = Asset.objects.filter(
        next_maintenance_date__gte=today, next_maintenance_date__lte=today + timedelta(days=30)
    ).exclude(status="RETIRED").select_related("department").order_by("next_maintenance_date")
    weeks = [[], [], [], []]
    for a in month_assets:
        delta_days = (a.next_maintenance_date - today).days
        idx = min(delta_days // 7, 3)
        weeks[idx].append(a)
    week_labels = [
        f"Week 1 ({today.strftime('%d %b')} – {(today+timedelta(days=6)).strftime('%d %b')})",
        f"Week 2 ({(today+timedelta(days=7)).strftime('%d %b')} – {(today+timedelta(days=13)).strftime('%d %b')})",
        f"Week 3 ({(today+timedelta(days=14)).strftime('%d %b')} – {(today+timedelta(days=20)).strftime('%d %b')})",
        f"Week 4 ({(today+timedelta(days=21)).strftime('%d %b')} – {(today+timedelta(days=30)).strftime('%d %b')})",
    ]
    month_weeks = list(zip(week_labels, weeks))

    ctx = {"overdue":overdue,"due_soon":due_soon,"scheduled":scheduled,
           "warranty_expiring": warranty_expiring, "warranty_expired": warranty_expired,
           "month_weeks": month_weeks, "month_total": month_assets.count()}
    return render(request, "assets/maintenance.html", ctx)


# ──────────────────── TRANSFER REQUESTS ────────────────────
@login_required
def transfer_request_list(request):
    requests = TransferRequest.objects.select_related(
        "asset","from_department","to_department","requested_by")
    return render(request, "assets/transfer_list.html", {"requests":requests})


@login_required
@role_required("ADMIN","STAFF")
def transfer_request_create(request, asset_id):
    asset = get_object_or_404(Asset, asset_id=asset_id)
    if request.method == "POST":
        form = TransferRequestForm(request.POST)
        if form.is_valid():
            tr = form.save(commit=False)
            tr.asset           = asset
            tr.from_department = asset.department
            tr.requested_by    = request.user
            tr.save()
            messages.success(request, "Transfer request sent. The receiving department can now review and approve it.")
            return redirect("transfer_list")
    else:
        form = TransferRequestForm()
    return render(request, "assets/transfer_form.html", {"form":form,"asset":asset})


@login_required
@role_required("ADMIN")
def transfer_request_resolve(request, pk):
    tr = get_object_or_404(TransferRequest.objects.select_related("asset", "to_department"), pk=pk)
    if request.method == "POST":
        action = request.POST.get("action")
        with transaction.atomic():
            tr = TransferRequest.objects.select_for_update().select_related("asset", "to_department").get(pk=pk)
            if tr.status != "PENDING":
                messages.error(request, f"This request has already been {tr.status.lower()}.")
                return redirect("transfer_list")
            if action == "approve":
                tr.status      = "APPROVED"
                tr.resolved_at = timezone.now()
                tr.resolved_by = request.user
                tr.save()
                asset = tr.asset
                old_dept = asset.department
                asset.department = tr.to_department
                asset.save(update_fields=["department", "updated_at"])
                AssetLog.objects.create(asset=asset, action="DEPARTMENT_TRANSFER",
                    remarks=f"Transfer approved: {old_dept} → {tr.to_department}", performed_by=request.user)
                Notification.objects.create(
                    recipient=tr.requested_by,
                    category="SYSTEM",
                    title="Transfer approved",
                    message=f"{asset.name} ({asset.asset_id}) moved to {tr.to_department}.",
                    asset=asset,
                    dedupe_key=f"transfer-approved-{tr.pk}",
                )
                messages.success(request, "Transfer approved — the asset now belongs to its new department.")
            elif action == "reject":
                tr.status           = "REJECTED"
                tr.resolved_at      = timezone.now()
                tr.resolved_by      = request.user
                tr.rejection_reason = request.POST.get("rejection_reason","")
                tr.save()
                if tr.requested_by:
                    Notification.objects.create(
                        recipient=tr.requested_by,
                        category="SYSTEM",
                        title="Transfer rejected",
                        message=f"Transfer of {tr.asset.name} ({tr.asset.asset_id}) to {tr.to_department} was rejected.",
                        asset=tr.asset,
                        dedupe_key=f"transfer-rejected-{tr.pk}",
                    )
                messages.info(request, "Transfer request declined. The asset stays where it is.")
        return redirect("transfer_list")
    return render(request, "assets/transfer_resolve.html", {"tr":tr})


# ──────────────────── PROFILE ────────────────────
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
@login_required
def activity_log(request):
    logs = AssetLog.objects.select_related("asset", "performed_by")

    user_id = request.GET.get("user", "")
    action  = request.GET.get("action", "")
    date_from = request.GET.get("date_from", "")
    date_to   = request.GET.get("date_to", "")
    q = request.GET.get("q", "")

    if user_id:
        logs = logs.filter(performed_by_id=user_id)
    if action:
        logs = logs.filter(action=action)
    if date_from:
        logs = logs.filter(timestamp__date__gte=date_from)
    if date_to:
        logs = logs.filter(timestamp__date__lte=date_to)
    if q:
        logs = logs.filter(Q(asset__asset_id__icontains=q) | Q(asset__name__icontains=q) | Q(remarks__icontains=q))

    if request.GET.get("export") == "csv":
        response = HttpResponse(content_type="text/csv")
        response["Content-Disposition"] = 'attachment; filename="Activity_Log.csv"'
        import csv as _csv
        writer = _csv.writer(response)
        writer.writerow(["Timestamp","Asset ID","Asset Name","Action","Remarks","Performed By"])
        for log in logs:
            writer.writerow([log.timestamp.strftime("%Y-%m-%d %H:%M"), log.asset.asset_id, log.asset.name,
                             log.get_action_display(), log.remarks,
                             log.performed_by.get_full_name() if log.performed_by else "System"])
        return response

    paginator = Paginator(logs, 30)
    page_obj = paginator.get_page(request.GET.get("page", 1))
    querystring = request.GET.copy()
    querystring.pop("page", None)

    ctx = {
        "logs": page_obj, "page_obj": page_obj, "paginator": paginator,
        "querystring": querystring.urlencode(),
        "action_choices": AssetLog.ACTION_CHOICES,
        "users": User.objects.filter(id__in=AssetLog.objects.values_list("performed_by_id", flat=True).distinct()),
        "selected_user": user_id, "selected_action": action,
        "date_from": date_from, "date_to": date_to, "q": q,
        "total_matching": logs.count(),
    }
    return render(request, "assets/activity_log.html", ctx)


# ──────────────────── CONSUMABLES / LOW-STOCK TRACKER ────────────────────
@login_required
def consumables_list(request):
    items = Consumable.objects.select_related("department")
    q = request.GET.get("q", "")
    if q:
        items = items.filter(Q(name__icontains=q) | Q(location__icontains=q))
    low_only = request.GET.get("low") == "1"
    items = list(items)
    if low_only:
        items = [c for c in items if c.is_low_stock]
    low_count = sum(1 for c in Consumable.objects.all() if c.is_low_stock)
    return render(request, "assets/consumables_list.html", {"items": items, "q": q, "low_only": low_only, "low_count": low_count})


@login_required
@role_required("ADMIN","STAFF")
def consumable_add(request):
    if request.method == "POST":
        form = ConsumableForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "Added to the consumables list.")
            return redirect("consumables_list")
    else:
        form = ConsumableForm()
    return render(request, "assets/consumable_form.html", {"form": form})


@login_required
@role_required("ADMIN","STAFF")
def consumable_adjust(request, pk):
    item = get_object_or_404(Consumable, pk=pk)
    if request.method == "POST":
        try:
            delta = float(request.POST.get("delta", 0))
        except ValueError:
            delta = 0
        item.quantity_on_hand = max(0, float(item.quantity_on_hand) + delta)
        item.save(update_fields=["quantity_on_hand", "updated_at"])
    return redirect("consumables_list")


# ──────────────────── NOTIFICATION CENTER (persisted in-app queue) ────────────────────
@login_required
def notification_center(request):
    notes = Notification.objects.filter(Q(recipient__isnull=True) | Q(recipient=request.user)).select_related("asset","consumable")
    if request.method == "POST" and request.POST.get("action") == "mark_all_read":
        notes.update(is_read=True)
        return redirect("notification_center")
    paginator = Paginator(notes, 25)
    page_obj = paginator.get_page(request.GET.get("page", 1))
    return render(request, "assets/notification_center.html", {"notes": page_obj, "page_obj": page_obj})


@login_required
def notification_mark_read(request, pk):
    note = get_object_or_404(Notification, pk=pk)
    note.is_read = True
    note.save(update_fields=["is_read"])
    if note.asset:
        return redirect("asset_detail", asset_id=note.asset.asset_id)
    return redirect("notification_center")


# ──────────────────── BUDGET / COST-CENTRE REPORT ────────────────────
def _json_safe(obj):
    """Recursively convert model instances (e.g. Department) to plain, JSON-serializable
    values so a context dict can be reused for both template rendering and json.dumps()
    without the template losing access to the real objects (this only touches a copy)."""
    if isinstance(obj, dict):
        return {k: _json_safe(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_json_safe(v) for v in obj]
    if isinstance(obj, Department):
        return obj.name
    return obj


@login_required
def budget_report(request):
    data = budget_by_department_quarter(quarters=4)
    return render(request, "assets/budget_report.html", {
        "data": data,
        "chart_json": json.dumps(_json_safe(data)),
    })


# ──────────────────── ASSET UTILIZATION HEATMAP ────────────────────
@login_required
def utilization_heatmap(request):
    rows = utilization_by_location()
    return render(request, "assets/utilization_heatmap.html", {"rows": rows})


# ──────────────────── SOFT DELETE / RECYCLE BIN ────────────────────
@login_required
@role_required("ADMIN")
def asset_delete(request, asset_id):
    asset = get_object_or_404(Asset, asset_id=asset_id)
    if request.method == "POST":
        AssetLog.objects.create(asset=asset, action="STATUS_CHANGE",
            remarks="Moved to Recycle Bin (soft-deleted)", performed_by=request.user)
        asset.soft_delete(user=request.user)
        messages.success(request, f"{asset.name} was moved to the recycle bin. You can restore it from there if you need it back.")
        return redirect("asset_list")
    return render(request, "assets/asset_confirm_delete.html", {"asset": asset})


@login_required
@role_required("ADMIN")
def recycle_bin(request):
    deleted = Asset.all_objects.filter(is_deleted=True).select_related("department", "deleted_by")
    return render(request, "assets/recycle_bin.html", {"assets": deleted})


@login_required
@role_required("ADMIN")
def asset_restore(request, asset_id):
    asset = get_object_or_404(Asset.all_objects, asset_id=asset_id, is_deleted=True)
    if request.method == "POST":
        asset.restore()
        AssetLog.objects.create(asset=asset, action="STATUS_CHANGE",
            remarks="Restored from Recycle Bin", performed_by=request.user)
        messages.success(request, f"{asset.name} is back in the asset register.")
    return redirect("recycle_bin")


# ──────────────────── React SPA shell (/app/) ────────────────────
def frontend_app(request, *args, **kwargs):
    """Serve the built React single-page application shell (client-side routing under /app/)."""
    index = settings.BASE_DIR / "frontend" / "dist" / "index.html"
    if not index.exists():
        return HttpResponse(
            "Frontend has not been built yet. Run npm install and npm run build inside frontend/.",
            status=404,
        )
    return FileResponse(open(index, "rb"), content_type="text/html")
