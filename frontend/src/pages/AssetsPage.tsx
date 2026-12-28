import { useCallback, useEffect, useState } from "react";
import type { FormEvent } from "react";
import { useAuth } from "../auth";
import { api } from "../services/api";
import type { Asset, Department } from "../types";

const statuses = ["", "IN_USE", "MAINTENANCE", "RETIRED", "TRANSFERRED"];
const categories = ["IT_EQUIPMENT", "MACHINERY", "TOOL", "FURNITURE", "OTHER"];

export default function AssetsPage() {
  const { user } = useAuth();
  const [assets, setAssets] = useState<Asset[]>([]);
  const [departments, setDepartments] = useState<Department[]>([]);
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [showForm, setShowForm] = useState(false);
  const canWrite = user?.role === "ADMIN" || user?.role === "STAFF";
  const canDelete = user?.role === "ADMIN";

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await api.assets({ search: search || undefined, status: status || undefined, page });
      setAssets(data.results);
      setCount(data.count);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load assets");
    } finally {
      setLoading(false);
    }
  }, [search, status, page]);

  useEffect(() => {
    const timer = window.setTimeout(() => void load(), 250);
    return () => window.clearTimeout(timer);
  }, [load]);

  useEffect(() => {
    api.departments().then((data) => setDepartments(data.results)).catch(() => undefined);
  }, []);

  const handleCreate = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const payload: Record<string, unknown> = {
      name: form.get("name"),
      category: form.get("category"),
      status: form.get("status"),
      location: form.get("location") || "",
      purchase_cost: form.get("purchase_cost") || null,
      department: form.get("department") ? Number(form.get("department")) : null,
    };
    if (form.get("next_maintenance_date")) payload.next_maintenance_date = form.get("next_maintenance_date");
    try {
      await api.createAsset(payload);
      event.currentTarget.reset();
      setShowForm(false);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create asset");
    }
  };

  const handleDelete = async (assetId: string, name: string) => {
    if (!window.confirm(`Move "${name}" to the recycle bin?`)) return;
    try {
      await api.deleteAsset(assetId);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete asset");
    }
  };

  const totalPages = Math.max(1, Math.ceil(count / 25));

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Assets</h1>
          <p className="text-sm text-slate-500">{count} active assets in the register</p>
        </div>
        {canWrite && (
          <button type="button" className="btn-primary" onClick={() => setShowForm((v) => !v)}>
            {showForm ? "Close" : "Register asset"}
          </button>
        )}
      </div>

      {error && <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">{error}</div>}

      {showForm && canWrite && (
        <form onSubmit={handleCreate} className="card grid gap-4 md:grid-cols-3">
          <div>
            <label className="mb-1 block text-sm font-medium">Name</label>
            <input name="name" className="input" required placeholder="e.g. Dell Latitude 5540" />
          </div>
          <div>
            <label className="mb-1 block text-sm font-medium">Category</label>
            <select name="category" className="input" defaultValue="IT_EQUIPMENT">
              {categories.map((c) => (
                <option key={c} value={c}>{c.replaceAll("_", " ")}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="mb-1 block text-sm font-medium">Status</label>
            <select name="status" className="input" defaultValue="IN_USE">
              {statuses.filter(Boolean).map((s) => (
                <option key={s} value={s}>{s.replaceAll("_", " ")}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="mb-1 block text-sm font-medium">Department</label>
            <select name="department" className="input" defaultValue="">
              <option value="">Unassigned</option>
              {departments.map((d) => (
                <option key={d.id} value={d.id}>{d.name}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="mb-1 block text-sm font-medium">Location</label>
            <input name="location" className="input" placeholder="Room / block" />
          </div>
          <div>
            <label className="mb-1 block text-sm font-medium">Purchase cost (₹)</label>
            <input name="purchase_cost" type="number" min="0" step="0.01" className="input" />
          </div>
          <div>
            <label className="mb-1 block text-sm font-medium">Next maintenance</label>
            <input name="next_maintenance_date" type="date" className="input" />
          </div>
          <div className="flex items-end md:col-span-3">
            <button type="submit" className="btn-primary">Save asset</button>
          </div>
        </form>
      )}

      <div className="card flex flex-wrap gap-3">
        <input
          className="input max-w-xs"
          placeholder="Search name, ID or location…"
          value={search}
          onChange={(e) => {
            setPage(1);
            setSearch(e.target.value);
          }}
        />
        <select
          className="input max-w-[200px]"
          value={status}
          onChange={(e) => {
            setPage(1);
            setStatus(e.target.value);
          }}
        >
          <option value="">All statuses</option>
          {statuses.filter(Boolean).map((s) => (
            <option key={s} value={s}>{s.replaceAll("_", " ")}</option>
          ))}
        </select>
      </div>

      <div className="card overflow-x-auto p-0">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
            <tr>
              <th className="px-4 py-3">Asset</th>
              <th className="px-4 py-3">Department</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3">Location</th>
              <th className="px-4 py-3">Next maintenance</th>
              <th className="px-4 py-3">Value</th>
              {canDelete && <th className="px-4 py-3" />}
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {loading && (
              <tr><td colSpan={7} className="px-4 py-8 text-center text-slate-500">Loading…</td></tr>
            )}
            {!loading && assets.length === 0 && (
              <tr><td colSpan={7} className="px-4 py-8 text-center text-slate-500">No assets found.</td></tr>
            )}
            {!loading && assets.map((asset) => (
              <tr key={asset.asset_id} className="hover:bg-slate-50">
                <td className="px-4 py-3">
                  <p className="font-medium text-slate-900">{asset.name}</p>
                  <p className="text-xs text-slate-500">{asset.asset_id} · {asset.category_display}</p>
                </td>
                <td className="px-4 py-3">{asset.department_name ?? "—"}</td>
                <td className="px-4 py-3">
                  <span className={`badge ${
                    asset.status === "IN_USE" ? "bg-emerald-50 text-emerald-700"
                    : asset.status === "MAINTENANCE" ? "bg-amber-50 text-amber-700"
                    : asset.status === "RETIRED" ? "bg-slate-200 text-slate-700"
                    : "bg-blue-50 text-blue-700"
                  }`}>
                    {asset.status_display}
                  </span>
                </td>
                <td className="px-4 py-3">{asset.location || "—"}</td>
                <td className="px-4 py-3">
                  {asset.next_maintenance_date ? (
                    <span className={asset.is_maintenance_overdue ? "font-medium text-red-600" : ""}>
                      {asset.next_maintenance_date}
                    </span>
                  ) : "—"}
                </td>
                <td className="px-4 py-3">
                  {asset.depreciated_value != null ? `₹${asset.depreciated_value.toLocaleString("en-IN")}` : "—"}
                </td>
                {canDelete && (
                  <td className="px-4 py-3 text-right">
                    <button
                      type="button"
                      className="text-xs font-medium text-red-600 hover:underline"
                      onClick={() => void handleDelete(asset.asset_id, asset.name)}
                    >
                      Delete
                    </button>
                  </td>
                )}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {totalPages > 1 && (
        <div className="flex items-center justify-between text-sm">
          <button className="btn-secondary" disabled={page <= 1} onClick={() => setPage((p) => p - 1)}>Previous</button>
          <span className="text-slate-500">Page {page} of {totalPages}</span>
          <button className="btn-secondary" disabled={page >= totalPages} onClick={() => setPage((p) => p + 1)}>Next</button>
        </div>
      )}
    </div>
  );
}
