import { useCallback, useEffect, useState } from "react";
import type { FormEvent } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { useAuth } from "../auth";
import { api } from "../services/api";
import type { Asset, AssetLogItem, Department } from "../types";

const statuses = ["", "IN_USE", "MAINTENANCE", "RETIRED", "TRANSFERRED"];
const categories = ["IT_EQUIPMENT", "MACHINERY", "TOOL", "FURNITURE", "OTHER"];

function statusBadge(status: Asset["status"]) {
  if (status === "IN_USE") return "bg-emerald-50 text-emerald-700 border border-emerald-200";
  if (status === "MAINTENANCE") return "bg-amber-50 text-amber-700 border border-amber-200";
  if (status === "RETIRED") return "bg-slate-100 text-slate-700 border border-slate-200";
  return "bg-blue-50 text-blue-700 border border-blue-200";
}

function AssetDetailDrawer({
  asset,
  onClose,
  canEdit,
  onEdit,
}: {
  asset: Asset;
  onClose: () => void;
  canEdit: boolean;
  onEdit: () => void;
}) {
  const [logs, setLogs] = useState<AssetLogItem[]>([]);
  const [loadingLogs, setLoadingLogs] = useState(true);

  useEffect(() => {
    let active = true;
    setLoadingLogs(true);
    api
      .assetLogs(asset.asset_id)
      .then((data) => active && setLogs(data))
      .catch(() => active && setLogs([]))
      .finally(() => active && setLoadingLogs(false));
    return () => {
      active = false;
    };
  }, [asset.asset_id]);

  return (
    <div className="fixed inset-0 z-40 flex justify-end bg-slate-900/40 backdrop-blur-[1px]" onClick={onClose}>
      <aside
        className="flex h-full w-full max-w-lg flex-col bg-white shadow-2xl"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-start justify-between gap-4 border-b border-slate-200 px-6 py-4">
          <div className="min-w-0">
            <p className="text-xs font-semibold uppercase tracking-wide text-blue-600">{asset.asset_id}</p>
            <h2 className="truncate text-lg font-bold text-slate-900">{asset.name}</h2>
            <div className="mt-1 flex flex-wrap items-center gap-2">
              <span className={`badge ${statusBadge(asset.status)}`}>{asset.status_display}</span>
              <span className="badge bg-slate-100 text-slate-600">{asset.category_display}</span>
            </div>
          </div>
          <div className="flex items-center gap-2">
            {canEdit && <button type="button" onClick={onEdit} className="btn-secondary btn-sm">Edit asset</button>}
            <button
              type="button"
              onClick={onClose}
              className="inline-flex h-8 w-8 items-center justify-center rounded-lg border border-slate-200 text-slate-500 hover:bg-slate-100"
              aria-label="Close asset details"
            >
              Close
            </button>
          </div>
        </div>

        <div className="flex-1 space-y-6 overflow-y-auto px-6 py-5 text-sm">
          {asset.qr_code && (
            <div className="flex items-center gap-4 rounded-xl border border-slate-200 bg-slate-50 p-3">
              <img src={asset.qr_code} alt={`QR code for ${asset.asset_id}`} className="h-20 w-20 rounded-lg border bg-white p-1" />
              <div className="space-y-1 text-xs text-slate-600">
                <p className="font-semibold text-slate-800">Asset QR Label</p>
                <p>Scan to open this asset&apos;s record and history from any device.</p>
                <a
                  href={`/app/labels?ids=${encodeURIComponent(asset.asset_id)}`}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-block font-medium text-blue-600 hover:underline"
                >
                  Print QR label
                </a>
              </div>
            </div>
          )}

          <dl className="grid grid-cols-2 gap-x-4 gap-y-3">
            <div>
              <dt className="text-xs text-slate-500">Department</dt>
              <dd className="font-medium text-slate-900">{asset.department_name ?? "Unassigned"}</dd>
            </div>
            <div>
              <dt className="text-xs text-slate-500">Location</dt>
              <dd className="font-medium text-slate-900">{asset.location || "—"}</dd>
            </div>
            <div>
              <dt className="text-xs text-slate-500">Purchase date</dt>
              <dd className="font-medium text-slate-900">{asset.purchase_date || "—"}</dd>
            </div>
            <div>
              <dt className="text-xs text-slate-500">Age</dt>
              <dd className="font-medium text-slate-900">{asset.age_years_months || "—"}</dd>
            </div>
            <div>
              <dt className="text-xs text-slate-500">Purchase cost</dt>
              <dd className="font-medium text-slate-900">
                {asset.purchase_cost != null ? `₹${Number(asset.purchase_cost).toLocaleString("en-IN")}` : "—"}
              </dd>
            </div>
            <div>
              <dt className="text-xs text-slate-500">Current value</dt>
              <dd className="font-medium text-slate-900">
                {asset.depreciated_value != null ? `₹${asset.depreciated_value.toLocaleString("en-IN")}` : "—"}
              </dd>
            </div>
            <div>
              <dt className="text-xs text-slate-500">Next maintenance</dt>
              <dd className={asset.is_maintenance_overdue ? "font-semibold text-red-600" : "font-medium text-slate-900"}>
                {asset.next_maintenance_date || "—"}
                {asset.is_maintenance_overdue && " (Overdue)"}
              </dd>
            </div>
            <div>
              <dt className="text-xs text-slate-500">Warranty expiry</dt>
              <dd className={asset.is_warranty_expired ? "font-semibold text-red-600" : asset.warranty_expiring_soon ? "font-semibold text-amber-600" : "font-medium text-slate-900"}>
                {asset.warranty_expiry_date || "—"}
              </dd>
            </div>
          </dl>

          <div className="space-y-1.5">
            <div className="flex items-center justify-between text-xs">
              <span className="font-medium text-slate-600">Useful life elapsed</span>
              <span className="font-semibold text-slate-900">{asset.life_progress_pct ?? 0}%</span>
            </div>
            <div className="h-2.5 w-full overflow-hidden rounded-full bg-slate-100">
              <div
                className={`h-full rounded-full ${
                  (asset.life_progress_pct ?? 0) >= 85
                    ? "bg-red-500"
                    : (asset.life_progress_pct ?? 0) >= 60
                      ? "bg-amber-500"
                      : "bg-blue-600"
                }`}
                style={{ width: `${asset.life_progress_pct ?? 0}%` }}
              />
            </div>
          </div>

          {asset.maintenance_notes && (
            <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
              <p className="text-xs font-semibold text-slate-600">Maintenance notes</p>
              <p className="mt-1 whitespace-pre-line text-slate-700">{asset.maintenance_notes}</p>
            </div>
          )}

          <div>
            <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">Activity history</h3>
            {loadingLogs ? (
              <p className="text-xs text-slate-500">Loading history…</p>
            ) : logs.length === 0 ? (
              <p className="text-xs text-slate-500">No activity recorded yet.</p>
            ) : (
              <ol className="space-y-3 border-l-2 border-slate-200 pl-4">
                {logs.map((log) => (
                  <li key={log.id} className="relative">
                    <span className="absolute -left-[21px] top-1.5 h-2.5 w-2.5 rounded-full border-2 border-white bg-blue-600" />
                    <p className="font-medium text-slate-800">{log.action_display}</p>
                    {log.remarks && <p className="text-xs text-slate-600">{log.remarks}</p>}
                    <p className="text-[11px] text-slate-400">
                      {log.performed_by_name ? `${log.performed_by_name} · ` : ""}
                      {new Date(log.timestamp).toLocaleString("en-IN")}
                    </p>
                  </li>
                ))}
              </ol>
            )}
          </div>
        </div>
      </aside>
    </div>
  );
}

function EditAssetModal({
  asset,
  departments,
  onClose,
  onSave,
}: {
  asset: Asset;
  departments: Department[];
  onClose: () => void;
  onSave: (payload: Record<string, unknown>) => Promise<void>;
}) {
  const [saving, setSaving] = useState(false);
  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const payload: Record<string, unknown> = {
      name: String(form.get("name") || "").trim(),
      category: form.get("category"),
      status: form.get("status"),
      department: form.get("department") ? Number(form.get("department")) : null,
      location: form.get("location") || "",
      purchase_date: form.get("purchase_date") || null,
      purchase_cost: form.get("purchase_cost") || null,
      next_maintenance_date: form.get("next_maintenance_date") || null,
      warranty_expiry_date: form.get("warranty_expiry_date") || null,
      maintenance_notes: form.get("maintenance_notes") || "",
    };
    setSaving(true);
    try { await onSave(payload); } finally { setSaving(false); }
  };
  return <div className="fixed inset-0 z-50 flex items-center justify-center overflow-y-auto bg-slate-900/50 p-4">
    <form onSubmit={(event) => void submit(event)} className="my-8 grid w-full max-w-2xl gap-3 rounded-xl bg-white p-6 shadow-xl sm:grid-cols-2">
      <div className="sm:col-span-2"><div className="flex items-start justify-between"><div><h2 className="text-lg font-bold text-slate-900">Edit asset</h2><p className="text-xs text-slate-500">{asset.asset_id}</p></div><button type="button" className="btn-secondary btn-sm" onClick={onClose}>Close</button></div></div>
      <label className="text-sm"><span className="mb-1 block text-slate-600">Name</span><input className="input w-full" name="name" required defaultValue={asset.name} /></label>
      <label className="text-sm"><span className="mb-1 block text-slate-600">Category</span><select className="input w-full" name="category" defaultValue={asset.category}>{categories.map((item) => <option key={item} value={item}>{item.replaceAll("_"," ")}</option>)}</select></label>
      <label className="text-sm"><span className="mb-1 block text-slate-600">Status</span><select className="input w-full" name="status" defaultValue={asset.status}>{statuses.filter(Boolean).map((item) => <option key={item} value={item}>{item.replaceAll("_"," ")}</option>)}</select></label>
      <label className="text-sm"><span className="mb-1 block text-slate-600">Department</span><select className="input w-full" name="department" defaultValue={asset.department ?? ""}><option value="">Unassigned</option>{departments.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label>
      <label className="text-sm"><span className="mb-1 block text-slate-600">Location</span><input className="input w-full" name="location" defaultValue={asset.location} /></label>
      <label className="text-sm"><span className="mb-1 block text-slate-600">Purchase date</span><input className="input w-full" type="date" name="purchase_date" defaultValue={asset.purchase_date ?? ""} /></label>
      <label className="text-sm"><span className="mb-1 block text-slate-600">Purchase cost</span><input className="input w-full" type="number" min="0" step="0.01" name="purchase_cost" defaultValue={asset.purchase_cost ?? ""} /></label>
      <label className="text-sm"><span className="mb-1 block text-slate-600">Next maintenance</span><input className="input w-full" type="date" name="next_maintenance_date" defaultValue={asset.next_maintenance_date ?? ""} /></label>
      <label className="text-sm"><span className="mb-1 block text-slate-600">Warranty expiry</span><input className="input w-full" type="date" name="warranty_expiry_date" defaultValue={asset.warranty_expiry_date ?? ""} /></label>
      <label className="text-sm sm:col-span-2"><span className="mb-1 block text-slate-600">Maintenance notes</span><textarea className="input w-full" name="maintenance_notes" defaultValue={asset.maintenance_notes} /></label>
      <div className="flex justify-end gap-2 sm:col-span-2"><button type="button" className="btn-secondary btn-sm" onClick={onClose}>Cancel</button><button className="btn-primary btn-sm" disabled={saving}>Save changes</button></div>
    </form>
  </div>;
}

export default function AssetsPage() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const [tab, setTab] = useState<"active" | "trash">("active");

  const [assets, setAssets] = useState<Asset[]>([]);
  const [deletedAssets, setDeletedAssets] = useState<Asset[]>([]);
  const [departments, setDepartments] = useState<Department[]>([]);
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);

  const [search, setSearch] = useState(searchParams.get("search") || "");
  const [status, setStatus] = useState(searchParams.get("status") || "");
  const [category, setCategory] = useState(searchParams.get("category") || "");
  const [overdueOnly, setOverdueOnly] = useState(searchParams.get("overdue") === "1");
  const [warrantyOnly, setWarrantyOnly] = useState(searchParams.get("warranty_expiring") === "1");

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [showForm, setShowForm] = useState(false);
  const [selectedAsset, setSelectedAsset] = useState<Asset | null>(null);
  const [editingAsset, setEditingAsset] = useState<Asset | null>(null);
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [bulkStatus, setBulkStatus] = useState("MAINTENANCE");
  const [exporting, setExporting] = useState(false);

  const canWrite = user?.role === "ADMIN" || user?.role === "STAFF";
  const canDelete = user?.role === "ADMIN";

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      if (tab === "trash" && canDelete) {
        const data = await api.recycleBin();
        setDeletedAssets(data.results);
        setCount(data.count);
      } else {
        const data = await api.assets({
          search: search || undefined,
          status: status || undefined,
          category: category || undefined,
          overdue: overdueOnly || undefined,
          warranty_expiring: warrantyOnly || undefined,
          page,
        });
        setAssets(data.results);
        setCount(data.count);
        setSelectedIds([]);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load assets");
    } finally {
      setLoading(false);
    }
  }, [tab, canDelete, search, status, category, overdueOnly, warrantyOnly, page]);

  useEffect(() => {
    const timer = window.setTimeout(() => void load(), 220);
    return () => window.clearTimeout(timer);
  }, [load]);

  useEffect(() => {
    api.departments().then((data) => setDepartments(data.results)).catch(() => undefined);
  }, []);

  const clearFilters = () => {
    setSearch("");
    setStatus("");
    setCategory("");
    setOverdueOnly(false);
    setWarrantyOnly(false);
    setPage(1);
    setSearchParams({});
  };

  const handleCreate = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const formElement = event.currentTarget;
    const form = new FormData(formElement);
    const payload: Record<string, unknown> = {
      name: form.get("name"),
      category: form.get("category"),
      status: form.get("status"),
      location: form.get("location") || "",
      purchase_cost: form.get("purchase_cost") || null,
      department: form.get("department") ? Number(form.get("department")) : null,
    };
    if (form.get("next_maintenance_date")) payload.next_maintenance_date = form.get("next_maintenance_date");
    if (form.get("warranty_expiry_date")) payload.warranty_expiry_date = form.get("warranty_expiry_date");
    try {
      await api.createAsset(payload);
      formElement.reset();
      setShowForm(false);
      setNotice("Asset registered successfully.");
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create asset");
    }
  };

  const handleUpdate = async (assetId: string, payload: Record<string, unknown>) => {
    try {
      const updated = await api.updateAsset(assetId, payload);
      setEditingAsset(null);
      setSelectedAsset(updated);
      setNotice("Asset details updated.");
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update asset");
    }
  };

  const handleDelete = async (assetId: string, name: string) => {
    if (!window.confirm(`Move "${name}" to the recycle bin?`)) return;
    try {
      await api.deleteAsset(assetId);
      setNotice(`"${name}" moved to Recycle Bin.`);
      if (selectedAsset?.asset_id === assetId) setSelectedAsset(null);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete asset");
    }
  };

  const handleRestore = async (assetId: string, name: string) => {
    try {
      await api.restoreAsset(assetId);
      setNotice(`"${name}" restored to the active register.`);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to restore asset");
    }
  };

  const handleBulkStatus = async () => {
    if (!selectedIds.length) return;
    try {
      const res = await api.bulkUpdateStatus(selectedIds, bulkStatus);
      setNotice(`Updated ${res.updated} asset${res.updated === 1 ? "" : "s"} to ${bulkStatus.replaceAll("_", " ")}.`);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Bulk update failed");
    }
  };

  const handleExport = async () => {
    setExporting(true);
    setError(null);
    try {
      await api.exportAssetsCsv({
        search: search || undefined,
        status: status || undefined,
        category: category || undefined,
        overdue: overdueOnly || undefined,
        warranty_expiring: warrantyOnly || undefined,
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : "CSV export failed");
    } finally {
      setExporting(false);
    }
  };

  const toggleSelectAll = () => {
    if (selectedIds.length === assets.length) {
      setSelectedIds([]);
    } else {
      setSelectedIds(assets.map((a) => a.asset_id));
    }
  };

  const toggleOne = (id: string) => {
    setSelectedIds((prev) => (prev.includes(id) ? prev.filter((item) => item !== id) : [...prev, id]));
  };

  const totalPages = Math.max(1, Math.ceil(count / 25));
  const hasFilters = Boolean(search || status || category || overdueOnly || warrantyOnly);

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">Assets</h1>
          <p className="text-sm text-slate-500">
            {tab === "trash" ? `${count} item${count === 1 ? "" : "s"} in Recycle Bin` : `${count} active assets in the register`}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {tab === "active" && (
            <>
              <button type="button" className="btn-secondary btn-sm" onClick={() => navigate("/scan")}>Scan asset</button>
              {canWrite && <button type="button" className="btn-secondary btn-sm" onClick={() => navigate("/assets/import")}>Bulk import</button>}
              {selectedIds.length > 0 && <button type="button" className="btn-secondary btn-sm" onClick={() => navigate(`/labels?ids=${encodeURIComponent(selectedIds.join(","))}`)}>Print selected labels ({selectedIds.length})</button>}
              <button type="button" className="btn-secondary btn-sm" disabled={exporting} onClick={() => void handleExport()}>
                {exporting ? "Exporting…" : "Export CSV"}
              </button>
            </>
          )}
          {canWrite && tab === "active" && (
            <button type="button" className="btn-primary btn-sm" onClick={() => setShowForm((v) => !v)}>
              {showForm ? "Close form" : "+ Register asset"}
            </button>
          )}
        </div>
      </div>

      {canDelete && (
        <div className="inline-flex rounded-lg border border-slate-200 bg-white p-1 text-sm">
          <button
            type="button"
            className={`rounded-md px-3 py-1.5 font-medium transition ${tab === "active" ? "bg-blue-600 text-white" : "text-slate-600 hover:text-slate-900"}`}
            onClick={() => { setTab("active"); setPage(1); }}
          >
            Active register
          </button>
          <button
            type="button"
            className={`rounded-md px-3 py-1.5 font-medium transition ${tab === "trash" ? "bg-blue-600 text-white" : "text-slate-600 hover:text-slate-900"}`}
            onClick={() => { setTab("trash"); setPage(1); }}
          >
            Recycle bin
          </button>
        </div>
      )}

      {error && (
        <div className="rounded-xl border border-red-200 bg-red-50 px-3.5 py-2.5 text-sm text-red-700">{error}</div>
      )}
      {notice && (
        <div className="flex items-center justify-between rounded-xl border border-emerald-200 bg-emerald-50 px-3.5 py-2.5 text-sm text-emerald-700">
          <span>{notice}</span>
          <button type="button" className="text-xs font-semibold hover:underline" onClick={() => setNotice(null)}>Dismiss</button>
        </div>
      )}

      {tab === "active" && showForm && canWrite && (
        <form onSubmit={handleCreate} className="card grid gap-4 md:grid-cols-3">
          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-600">Name *</label>
            <input name="name" className="input" required placeholder="e.g. Dell Latitude 5540" />
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-600">Category</label>
            <select name="category" className="input" defaultValue="IT_EQUIPMENT">
              {categories.map((c) => (
                <option key={c} value={c}>{c.replaceAll("_", " ")}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-600">Status</label>
            <select name="status" className="input" defaultValue="IN_USE">
              {statuses.filter(Boolean).map((s) => (
                <option key={s} value={s}>{s.replaceAll("_", " ")}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-600">Department</label>
            <select name="department" className="input" defaultValue="">
              <option value="">Unassigned</option>
              {departments.map((d) => (
                <option key={d.id} value={d.id}>{d.name}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-600">Location</label>
            <input name="location" className="input" placeholder="Room / block" />
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-600">Purchase cost (₹)</label>
            <input name="purchase_cost" type="number" min="0" step="0.01" className="input" />
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-600">Next maintenance</label>
            <input name="next_maintenance_date" type="date" className="input" />
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-600">Warranty expiry</label>
            <input name="warranty_expiry_date" type="date" className="input" />
          </div>
          <div className="flex items-end">
            <button type="submit" className="btn-primary w-full">Save asset</button>
          </div>
        </form>
      )}

      {tab === "active" && (
        <div className="card flex flex-wrap items-center gap-3">
          <input
            className="input min-w-[200px] flex-1"
            placeholder="Search name, ID or location…"
            value={search}
            onChange={(e) => { setPage(1); setSearch(e.target.value); }}
          />
          <select
            className="input w-auto min-w-[150px]"
            value={status}
            onChange={(e) => { setPage(1); setStatus(e.target.value); }}
          >
            <option value="">All statuses</option>
            {statuses.filter(Boolean).map((s) => (
              <option key={s} value={s}>{s.replaceAll("_", " ")}</option>
            ))}
          </select>
          <select
            className="input w-auto min-w-[150px]"
            value={category}
            onChange={(e) => { setPage(1); setCategory(e.target.value); }}
          >
            <option value="">All categories</option>
            {categories.map((c) => (
              <option key={c} value={c}>{c.replaceAll("_", " ")}</option>
            ))}
          </select>
          <label className="inline-flex cursor-pointer items-center gap-1.5 text-sm text-slate-700">
            <input
              type="checkbox"
              checked={overdueOnly}
              onChange={(e) => { setPage(1); setOverdueOnly(e.target.checked); }}
              className="rounded border-slate-300"
            />
            Overdue only
          </label>
          {hasFilters && (
            <button type="button" className="text-xs font-medium text-blue-600 hover:underline" onClick={clearFilters}>
              Reset filters
            </button>
          )}
        </div>
      )}

      {tab === "active" && canWrite && selectedIds.length > 0 && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-blue-200 bg-blue-50 px-4 py-2.5 text-sm">
          <span className="font-medium text-blue-900">
            {selectedIds.length} asset{selectedIds.length === 1 ? "" : "s"} selected
          </span>
          <div className="flex items-center gap-2">
            <select
              className="input w-auto py-1.5"
              value={bulkStatus}
              onChange={(e) => setBulkStatus(e.target.value)}
            >
              {statuses.filter(Boolean).map((s) => (
                <option key={s} value={s}>{s.replaceAll("_", " ")}</option>
              ))}
            </select>
            <button type="button" className="btn-primary btn-sm" onClick={() => void handleBulkStatus()}>
              Apply status
            </button>
          </div>
        </div>
      )}

      <div className="card overflow-x-auto p-0">
        {tab === "active" ? (
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 bg-slate-50/90 text-xs uppercase tracking-wide text-slate-500">
              <tr>
                {canWrite && (
                  <th className="w-10 px-4 py-3">
                    <input
                      type="checkbox"
                      aria-label="Select all visible assets"
                      checked={assets.length > 0 && selectedIds.length === assets.length}
                      onChange={toggleSelectAll}
                    />
                  </th>
                )}
                <th className="px-4 py-3">Asset</th>
                <th className="px-4 py-3">Department</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Location</th>
                <th className="px-4 py-3">Next service</th>
                <th className="px-4 py-3">Value</th>
                <th className="px-4 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {loading && (
                <tr><td colSpan={8} className="px-4 py-10 text-center text-slate-500">Loading assets…</td></tr>
              )}
              {!loading && assets.length === 0 && (
                <tr><td colSpan={8} className="px-4 py-10 text-center text-slate-500">No assets match the current filters.</td></tr>
              )}
              {!loading && assets.map((asset) => (
                <tr key={asset.asset_id} className="transition hover:bg-slate-50/80">
                  {canWrite && (
                    <td className="px-4 py-3">
                      <input
                        type="checkbox"
                        aria-label={`Select ${asset.name}`}
                        checked={selectedIds.includes(asset.asset_id)}
                        onChange={() => toggleOne(asset.asset_id)}
                      />
                    </td>
                  )}
                  <td className="px-4 py-3">
                    <button
                      type="button"
                      className="text-left group"
                      onClick={() => setSelectedAsset(asset)}
                    >
                      <p className="font-semibold text-slate-900 group-hover:text-blue-600">{asset.name}</p>
                      <p className="text-xs text-slate-500">{asset.asset_id} · {asset.category_display}</p>
                    </button>
                  </td>
                  <td className="px-4 py-3 text-slate-700">{asset.department_name ?? "—"}</td>
                  <td className="px-4 py-3">
                    <span className={`badge ${statusBadge(asset.status)}`}>{asset.status_display}</span>
                  </td>
                  <td className="px-4 py-3 text-slate-700">{asset.location || "—"}</td>
                  <td className="px-4 py-3">
                    {asset.next_maintenance_date ? (
                      <span className={asset.is_maintenance_overdue ? "font-semibold text-red-600" : "text-slate-700"}>
                        {asset.next_maintenance_date}
                      </span>
                    ) : "—"}
                  </td>
                  <td className="px-4 py-3 font-medium text-slate-800">
                    {asset.depreciated_value != null ? `₹${asset.depreciated_value.toLocaleString("en-IN")}` : "—"}
                  </td>
                  <td className="px-4 py-3 text-right whitespace-nowrap space-x-2">
                    <button
                      type="button"
                      className="text-xs font-medium text-blue-600 hover:underline"
                      onClick={() => setSelectedAsset(asset)}
                    >
                      View
                    </button>
                    {canDelete && (
                      <button
                        type="button"
                        className="text-xs font-medium text-red-600 hover:underline"
                        onClick={() => void handleDelete(asset.asset_id, asset.name)}
                      >
                        Delete
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        ) : (
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 bg-slate-50/90 text-xs uppercase tracking-wide text-slate-500">
              <tr>
                <th className="px-4 py-3">Asset</th>
                <th className="px-4 py-3">Department</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {loading && (
                <tr><td colSpan={4} className="px-4 py-10 text-center text-slate-500">Loading Recycle Bin…</td></tr>
              )}
              {!loading && deletedAssets.length === 0 && (
                <tr><td colSpan={4} className="px-4 py-10 text-center text-slate-500">Recycle Bin is empty.</td></tr>
              )}
              {!loading && deletedAssets.map((asset) => (
                <tr key={asset.asset_id} className="hover:bg-slate-50/80">
                  <td className="px-4 py-3">
                    <p className="font-medium text-slate-900">{asset.name}</p>
                    <p className="text-xs text-slate-500">{asset.asset_id}</p>
                  </td>
                  <td className="px-4 py-3 text-slate-700">{asset.department_name ?? "—"}</td>
                  <td className="px-4 py-3">
                    <span className={`badge ${statusBadge(asset.status)}`}>{asset.status_display}</span>
                  </td>
                  <td className="px-4 py-3 text-right">
                    <button
                      type="button"
                      className="btn-secondary btn-sm"
                      onClick={() => void handleRestore(asset.asset_id, asset.name)}
                    >
                      Restore
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      {totalPages > 1 && tab === "active" && (
        <div className="flex items-center justify-between text-sm">
          <button className="btn-secondary btn-sm" disabled={page <= 1} onClick={() => setPage((p) => p - 1)}>
            Previous
          </button>
          <span className="text-slate-500">Page {page} of {totalPages}</span>
          <button className="btn-secondary btn-sm" disabled={page >= totalPages} onClick={() => setPage((p) => p + 1)}>
            Next
          </button>
        </div>
      )}

      {selectedAsset && (
        <AssetDetailDrawer asset={selectedAsset} canEdit={canWrite} onEdit={() => setEditingAsset(selectedAsset)} onClose={() => setSelectedAsset(null)} />
      )}
      {editingAsset && (
        <EditAssetModal
          asset={editingAsset}
          departments={departments}
          onClose={() => setEditingAsset(null)}
          onSave={(payload) => handleUpdate(editingAsset.asset_id, payload)}
        />
      )}
    </div>
  );
}
