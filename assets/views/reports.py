# ruff: noqa: F405
"""Reports views for AssetTrack."""
from ._shared import *  # noqa: F403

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
