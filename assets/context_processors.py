from django.utils import timezone


def notifications(request):
    """Adds overdue-maintenance, warranty-expiring, and low-stock counts/lists to every
    template's context, powering the notification bell and Consumables badge in the navbar.
    Cheap enough to run per-request for a department-scale asset register; move to a
    cached/async job if the fleet grows very large."""
    if not request.user.is_authenticated:
        return {}
    try:
        from .models import Asset, Consumable, Notification
    except Exception:
        return {}

    today = timezone.now().date()
    overdue_qs = Asset.objects.filter(next_maintenance_date__lt=today).exclude(status="RETIRED")
    warranty_qs = Asset.objects.filter(
        warranty_expiry_date__gte=today,
        warranty_expiry_date__lte=today + timezone.timedelta(days=30),
    ).exclude(status="RETIRED")

    notif_items = []
    for a in overdue_qs.select_related("department")[:6]:
        notif_items.append({
            "icon": "bi-exclamation-triangle-fill", "color": "danger",
            "text": f"{a.name} ({a.asset_id}) is overdue for maintenance",
            "url_name": "asset_detail", "asset_id": a.asset_id,
        })
    for a in warranty_qs.select_related("department")[:6]:
        notif_items.append({
            "icon": "bi-shield-exclamation", "color": "warn",
            "text": f"Warranty for {a.name} ({a.asset_id}) expires {a.warranty_expiry_date:%d %b %Y}",
            "url_name": "asset_detail", "asset_id": a.asset_id,
        })

    # Persisted notification-centre unread count (broadcast + personally addressed)
    try:
        unread_center = Notification.objects.filter(is_read=False).filter(
            models_Q(recipient__isnull=True) | models_Q(recipient=request.user)
        ).count()
    except Exception:
        unread_center = 0

    try:
        low_stock_count = sum(1 for c in Consumable.objects.all() if c.is_low_stock)
    except Exception:
        low_stock_count = 0

    return {
        "notif_overdue_count": overdue_qs.count(),
        "notif_warranty_count": warranty_qs.count(),
        "notif_total_count": overdue_qs.count() + warranty_qs.count(),
        "notif_items": notif_items,
        "notif_center_unread": unread_center,
        "low_stock_count": low_stock_count,
    }


def models_Q(*args, **kwargs):
    from django.db.models import Q
    return Q(*args, **kwargs)
