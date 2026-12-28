# ruff: noqa: F405
"""Transfers views for AssetTrack."""
from ._shared import *  # noqa: F403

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
