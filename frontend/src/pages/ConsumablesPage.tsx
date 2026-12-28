import { useCallback, useEffect, useState } from "react";
import { useAuth } from "../auth";
import { api } from "../services/api";
import type { Consumable } from "../types";

export default function ConsumablesPage() {
  const { user } = useAuth();
  const [items, setItems] = useState<Consumable[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const canWrite = user?.role === "ADMIN" || user?.role === "STAFF";

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await api.consumables();
      setItems(data.results);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load consumables");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { void load(); }, [load]);

  const adjust = async (id: number, delta: number) => {
    try {
      await api.adjustConsumable(id, delta);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Adjustment failed");
    }
  };

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Consumables</h1>
        <p className="text-sm text-slate-500">Track stock levels and low-stock alerts</p>
      </div>
      {error && <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">{error}</div>}
      <div className="card overflow-x-auto p-0">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
            <tr>
              <th className="px-4 py-3">Item</th>
              <th className="px-4 py-3">Department</th>
              <th className="px-4 py-3">Quantity</th>
              <th className="px-4 py-3">Reorder level</th>
              <th className="px-4 py-3">Status</th>
              {canWrite && <th className="px-4 py-3">Adjust</th>}
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {loading && <tr><td colSpan={6} className="px-4 py-8 text-center text-slate-500">Loading…</td></tr>}
            {!loading && items.length === 0 && <tr><td colSpan={6} className="px-4 py-8 text-center text-slate-500">No consumables tracked yet.</td></tr>}
            {items.map((item) => (
              <tr key={item.id} className="hover:bg-slate-50">
                <td className="px-4 py-3">
                  <p className="font-medium text-slate-900">{item.name}</p>
                  <p className="text-xs text-slate-500">{item.location || "—"}</p>
                </td>
                <td className="px-4 py-3">{item.department_name ?? "—"}</td>
                <td className="px-4 py-3 font-medium">{Number(item.quantity_on_hand)} {item.unit_display}</td>
                <td className="px-4 py-3">{Number(item.reorder_threshold)}</td>
                <td className="px-4 py-3">
                  <span className={`badge ${item.is_low_stock ? "bg-red-50 text-red-700" : "bg-emerald-50 text-emerald-700"}`}>
                    {item.is_low_stock ? "Low stock" : "OK"}
                  </span>
                </td>
                {canWrite && (
                  <td className="px-4 py-3">
                    <div className="flex gap-2">
                      <button className="btn-secondary btn-sm" onClick={() => void adjust(item.id, 1)}>+1</button>
                      <button className="btn-secondary btn-sm" onClick={() => void adjust(item.id, -1)}>−1</button>
                    </div>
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
