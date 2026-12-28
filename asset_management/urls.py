from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import include, path
from assets import views as av

urlpatterns = [
    path("admin/",   admin.site.urls),
    path("login/",   av.login_view,  name="login"),
    path("logout/",  av.logout_view, name="logout"),

    # Forgot-password flow (Django's built-in views; templates in registration/password_reset_*.html).
    # Uses the console email backend in development — see settings.py EMAIL_BACKEND.
    path("password-reset/", auth_views.PasswordResetView.as_view(
        template_name="registration/password_reset_form.html",
        email_template_name="registration/password_reset_email.html",
        subject_template_name="registration/password_reset_subject.txt",
        success_url="/password-reset/done/",
    ), name="password_reset"),
    path("password-reset/done/", auth_views.PasswordResetDoneView.as_view(
        template_name="registration/password_reset_done.html"
    ), name="password_reset_done"),
    path("password-reset/confirm/<uidb64>/<token>/", auth_views.PasswordResetConfirmView.as_view(
        template_name="registration/password_reset_confirm.html",
        success_url="/password-reset/complete/",
    ), name="password_reset_confirm"),
    path("password-reset/complete/", auth_views.PasswordResetCompleteView.as_view(
        template_name="registration/password_reset_complete.html"
    ), name="password_reset_complete"),

    path("",         include("assets.urls")),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
