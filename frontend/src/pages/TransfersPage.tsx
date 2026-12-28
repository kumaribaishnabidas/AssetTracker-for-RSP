import { useCallback, useEffect, useState } from "react";
import { useAuth } from "../auth";
import { api } from "../services/api";
import type { TransferRequest } from "../types";

export default function TransfersPage() {
  const { user } = useAuth();
  const [items, setItems] = useState<TransferRequest[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const isAdmin = user?.role === "ADMIN";

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await api.transfers();
      setItems(data.results);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load transfers");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { void load(); }, [load]);

  const resolve = async (id: number, action: "approve" | "reject") => {
    let reason: string | undefined;
    if (action === "reject") {
      reason = window.prompt("Reason for rejection (optional)") ?? undefined;
    }
    try {
      await api.resolveTransfer(id, action, reason);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update transfer");
    }
  };

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Transfer requests</h1>
        <p className="text-sm text-slate-500">Approve or reject department transfer requests atomically</p>
      </div>
      {error && <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">{error}</div>}
      <div className="card overflow-x-auto p-0">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
            <tr>
              <th className="px-4 py-3">Asset</th>
              <th className="px-4 py-3">From → To</th>
              <th className="px-4 py-3">Requested by</th>
              <th className="px-4 py-3">Reason</th>
              <th className="px-4 py-3">Status</th>
              {isAdmin && <th className="px-4 py-3">Actions</th>}
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {loading && <tr><td colSpan={6} className="px-4 py-8 text-center text-slate-500">Loading…</td></tr>}
            {!loading && items.length === 0 && <tr><td colSpan={6} className="px-4 py-8 text-center text-slate-500">No transfer requests.</td></tr>}
            {items.map((tr) => (
              <tr key={tr.id} className="hover:bg-slate-50">
                <td className="px-4 py-3">
                  <p className="font-medium text-slate-900">{tr.asset_name}</p>
                  <p className="text-xs text-slate-500">{tr.asset_code}</p>
                </td>
                <td className="px-4 py-3">{tr.from_department_name ?? "—"} → {tr.to_department_name ?? "—"}</td>
                <td className="px-4 py-3">{tr.requested_by_name ?? "—"}</td>
                <td className="px-4 py-3 max-w-xs truncate" title={tr.reason}>{tr.reason}</td>
                <td className="px-4 py-3">
                  <span className={`badge ${
                    tr.status === "PENDING" ? "bg-amber-50 text-amber-700"
                    : tr.status === "APPROVED" ? "bg-emerald-50 text-emerald-700"
                    : "bg-red-50 text-red-700"
                  }`}>{tr.status}</span>
                </td>
                {isAdmin && (
                  <td className="px-4 py-3">
                    {tr.status === "PENDING" ? (
                      <div className="flex gap-2">
                        <button className="btn-primary btn-sm" onClick={() => void resolve(tr.id, "approve")}>Approve</button>
                        <button className="btn-secondary btn-sm" onClick={() => void resolve(tr.id, "reject")}>Reject</button>
                      </div>
                    ) : "—"}
                  </td>
                )}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
