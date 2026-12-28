# ruff: noqa: F405
"""Consumables views for AssetTrack."""
from ._shared import *  # noqa: F403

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
@require_POST
def consumable_adjust(request, pk):
    try:
        delta = Decimal(request.POST.get("delta", ""))
    except (InvalidOperation, TypeError, ValueError):
        messages.error(request, "Enter a valid stock adjustment.")
        return redirect("consumables_list")

    if not delta.is_finite():
        messages.error(request, "Enter a finite stock adjustment.")
        return redirect("consumables_list")

    with transaction.atomic():
        item = get_object_or_404(Consumable.objects.select_for_update(), pk=pk)
        new_quantity = item.quantity_on_hand + delta
        if new_quantity < 0:
            messages.error(request, "This adjustment would make stock negative.")
            return redirect("consumables_list")
        item.quantity_on_hand = new_quantity
        item.save(update_fields=["quantity_on_hand", "updated_at"])

    return redirect("consumables_list")


# ──────────────────── NOTIFICATION CENTER (persisted in-app queue) ────────────────────
