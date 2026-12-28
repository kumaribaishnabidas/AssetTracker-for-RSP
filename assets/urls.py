from django.shortcuts import redirect
from django.urls import path

from . import views

urlpatterns = [
    path("app/",                          views.frontend_app,            name="frontend_app"),
    path("app/<path:anything>",           views.frontend_app),
    path("",                              lambda request: redirect("frontend_app"), name="dashboard"),
    path("legacy-dashboard/",             views.dashboard,               name="legacy_dashboard"),
    path("assets/",                       views.asset_list,              name="asset_list"),
    path("assets/add/",                   views.asset_add,               name="asset_add"),
    path("assets/bulk-import/",           views.bulk_import,             name="bulk_import"),
    path("assets/scan/",                  views.scan_asset,              name="scan_asset"),
    path("assets/<str:asset_id>/scan-hit/", views.scan_hit,              name="scan_hit"),
    path("assets/<str:asset_id>/",        views.asset_detail,            name="asset_detail"),
    path("assets/<str:asset_id>/label/",  views.qr_label,                name="qr_label"),
    path("assets/<str:asset_id>/transfer/", views.transfer_request_create, name="transfer_create"),
    path("assets/<str:asset_id>/delete/", views.asset_delete,            name="asset_delete"),
    path("assets/<str:asset_id>/restore/", views.asset_restore,          name="asset_restore"),
    path("qr-labels/",                    views.qr_label_bulk,           name="qr_label_bulk"),
    path("recycle-bin/",                  views.recycle_bin,             name="recycle_bin"),
    path("maintenance/",                  views.maintenance_list,        name="maintenance_list"),
    path("reports/departments/",          views.department_summary,      name="department_summary"),
    path("reports/budget/",               views.budget_report,           name="budget_report"),
    path("reports/utilization/",          views.utilization_heatmap,     name="utilization_heatmap"),
    path("activity-log/",                 views.activity_log,            name="activity_log"),
    path("consumables/",                  views.consumables_list,        name="consumables_list"),
    path("consumables/add/",              views.consumable_add,          name="consumable_add"),
    path("consumables/<int:pk>/adjust/",  views.consumable_adjust,       name="consumable_adjust"),
    path("notifications/",                views.notification_center,     name="notification_center"),
    path("notifications/<int:pk>/read/",  views.notification_mark_read,  name="notification_mark_read"),
    path("transfers/",                    views.transfer_request_list,   name="transfer_list"),
    path("transfers/<int:pk>/resolve/",   views.transfer_request_resolve, name="transfer_resolve"),
    path("profile/",                      views.profile_view,            name="profile"),
    path("search/",                       views.global_search,           name="global_search"),

    # Auth extras
    path("register/",                     views.register_view,           name="register"),
    path("otp/verify/",                   views.otp_verify_view,         name="otp_verify"),
    path("otp/resend/",                   views.otp_resend_view,         name="otp_resend"),

    # Optional convenience sign-in endpoints
    path("api/passkey/register-options/", views.passkey_register_options, name="passkey_register_options"),
    path("api/passkey/register-verify/",  views.passkey_register_verify,  name="passkey_register_verify"),
    path("api/passkey/login-options/",    views.passkey_login_options,    name="passkey_login_options"),
    path("api/passkey/login-verify/",     views.passkey_login_verify,     name="passkey_login_verify"),
]
