import { useCallback, useEffect, useState } from "react";
import type { FormEvent } from "react";
import { useAuth } from "../auth";
import { api } from "../services/api";
import type { Asset, Department, TransferRequest } from "../types";

export default function TransfersPage() {
  const { user } = useAuth();
  const [items, setItems] = useState<TransferRequest[]>([]);
  const [assets, setAssets] = useState<Asset[]>([]);
  const [departments, setDepartments] = useState<Department[]>([]);
  const [assetId, setAssetId] = useState("");
  const [departmentId, setDepartmentId] = useState("");
  const [reason, setReason] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const canWrite = user?.role === "ADMIN" || user?.role === "STAFF";
  const isAdmin = user?.role === "ADMIN";

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [transferData, assetData, departmentData] = await Promise.all([
        api.transfers(), api.assets({ page: 1 }), api.departments(),
      ]);
      setItems(transferData.results);
      setAssets(assetData.results);
      setDepartments(departmentData.results);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load transfers");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { void load(); }, [load]);

  const create = async (event: FormEvent) => {
    event.preventDefault();
    if (!assetId || !departmentId) return;
    setSaving(true);
    setError(null);
    setNotice(null);
    try {
      await api.createTransfer({ asset: assetId, to_department: Number(departmentId), reason: reason.trim() });
      setAssetId("");
      setDepartmentId("");
      setReason("");
      setNotice("Transfer request submitted.");
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not submit transfer request");
    } finally {
      setSaving(false);
    }
  };

  const resolve = async (id: number, action: "approve" | "reject") => {
    let rejection_reason: string | undefined;
    if (action === "reject") {
      rejection_reason = window.prompt("Reason for rejection (optional)") ?? undefined;
      if (rejection_reason === undefined) return;
    }
    try {
      await api.resolveTransfer(id, action, rejection_reason);
      setNotice(action === "approve" ? "Transfer approved." : "Transfer rejected.");
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update transfer");
    }
  };

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Transfer requests</h1>
        <p className="text-sm text-slate-500">Request a department move and track its approval.</p>
      </div>
      {error && <div role="alert" className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">{error}</div>}
      {notice && <div role="status" className="rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-sm text-emerald-700">{notice}</div>}

      {canWrite && (
        <form onSubmit={(event) => void create(event)} className="card grid gap-3 md:grid-cols-4">
          <div className="md:col-span-4">
            <h2 className="font-semibold text-slate-900">New transfer request</h2>
            <p className="text-xs text-slate-500">The asset remains in its current department until an administrator approves the request.</p>
          </div>
          <label className="block text-sm">
            <span className="mb-1 block text-slate-600">Asset</span>
            <select required className="input w-full" value={assetId} onChange={(e) => setAssetId(e.target.value)}>
              <option value="">Select an asset</option>
              {assets.map((asset) => <option key={asset.asset_id} value={asset.asset_id}>{asset.asset_id} · {asset.name}</option>)}
            </select>
          </label>
          <label className="block text-sm">
            <span className="mb-1 block text-slate-600">Destination department</span>
            <select required className="input w-full" value={departmentId} onChange={(e) => setDepartmentId(e.target.value)}>
              <option value="">Select department</option>
              {departments.map((department) => <option key={department.id} value={department.id}>{department.name}</option>)}
            </select>
          </label>
          <label className="block text-sm md:col-span-2">
            <span className="mb-1 block text-slate-600">Reason</span>
            <input className="input w-full" value={reason} onChange={(e) => setReason(e.target.value)} maxLength={500} placeholder="Reason for the move" />
          </label>
          <div className="md:col-span-4">
            <button className="btn-primary btn-sm" disabled={saving || !assetId || !departmentId}>{saving ? "Submitting…" : "Submit request"}</button>
          </div>
        </form>
      )}

      <div className="card overflow-x-auto p-0">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
            <tr>
              <th className="px-4 py-3">Asset</th><th className="px-4 py-3">From → To</th>
              <th className="px-4 py-3">Requested by</th><th className="px-4 py-3">Reason</th>
              <th className="px-4 py-3">Status</th>{isAdmin && <th className="px-4 py-3">Actions</th>}
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {loading && <tr><td colSpan={6} className="px-4 py-8 text-center text-slate-500">Loading…</td></tr>}
            {!loading && items.length === 0 && <tr><td colSpan={6} className="px-4 py-8 text-center text-slate-500">No transfer requests.</td></tr>}
            {items.map((tr) => (
              <tr key={tr.id} className="hover:bg-slate-50">
                <td className="px-4 py-3"><p className="font-medium text-slate-900">{tr.asset_name}</p><p className="text-xs text-slate-500">{tr.asset_code}</p></td>
                <td className="px-4 py-3">{tr.from_department_name ?? "—"} → {tr.to_department_name ?? "—"}</td>
                <td className="px-4 py-3">{tr.requested_by_name ?? "—"}</td>
                <td className="max-w-xs truncate px-4 py-3" title={tr.reason}>{tr.reason}</td>
                <td className="px-4 py-3"><span className={`badge ${tr.status === "PENDING" ? "bg-amber-50 text-amber-700" : tr.status === "APPROVED" ? "bg-emerald-50 text-emerald-700" : "bg-red-50 text-red-700"}`}>{tr.status}</span></td>
                {isAdmin && <td className="px-4 py-3">{tr.status === "PENDING" ? <div className="flex gap-2"><button className="btn-primary btn-sm" onClick={() => void resolve(tr.id, "approve")}>Approve</button><button className="btn-secondary btn-sm" onClick={() => void resolve(tr.id, "reject")}>Reject</button></div> : "—"}</td>}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
