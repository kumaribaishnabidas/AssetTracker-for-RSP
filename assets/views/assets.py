# ruff: noqa: F405
"""Assets views for AssetTrack."""
from ._shared import *  # noqa: F403

@login_required
def dashboard(request):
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
def notification_center(request):
    notes = Notification.objects.filter(Q(recipient__isnull=True) | Q(recipient=request.user)).select_related("asset","consumable")
    if request.method == "POST" and request.POST.get("action") == "mark_all_read":
        notes.update(is_read=True)
        return redirect("notification_center")
    paginator = Paginator(notes, 25)
    page_obj = paginator.get_page(request.GET.get("page", 1))
    return render(request, "assets/notification_center.html", {"notes": page_obj, "page_obj": page_obj})

@login_required
@require_POST
def notification_mark_read(request, pk):
    note = get_object_or_404(
        Notification.objects.filter(Q(recipient__isnull=True) | Q(recipient=request.user)),
        pk=pk,
    )
    if not note.is_read:
        note.is_read = True
        note.save(update_fields=["is_read"])
    if note.asset:
        return redirect("asset_detail", asset_id=note.asset.asset_id)
    return redirect("notification_center")


# ──────────────────── BUDGET / COST-CENTRE REPORT ────────────────────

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
