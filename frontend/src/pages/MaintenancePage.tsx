import { useEffect, useState } from "react";
import { api } from "../services/api";
import type { Asset, MaintenanceOverview } from "../types";

function AssetTable({ title, items, tone }: { title: string; items: Asset[]; tone: string }) {
  return (
    <section className="card overflow-hidden p-0">
      <div className="flex items-center justify-between border-b border-slate-200 px-4 py-3">
        <h2 className="font-semibold text-slate-900">{title}</h2>
        <span className={`badge ${tone}`}>{items.length}</span>
      </div>
      <div className="overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead className="bg-slate-50 text-xs uppercase text-slate-500"><tr><th className="px-4 py-3">Asset</th><th className="px-4 py-3">Department</th><th className="px-4 py-3">Location</th><th className="px-4 py-3">Due / expiry</th><th className="px-4 py-3">Status</th></tr></thead>
          <tbody className="divide-y divide-slate-100">
            {items.map((asset) => <tr key={asset.asset_id}>
              <td className="px-4 py-3"><p className="font-medium text-slate-900">{asset.name}</p><p className="text-xs text-slate-500">{asset.asset_id}</p></td>
              <td className="px-4 py-3">{asset.department_name ?? "—"}</td>
              <td className="px-4 py-3">{asset.location || "—"}</td>
              <td className="px-4 py-3">{asset.next_maintenance_date || asset.warranty_expiry_date || "—"}</td>
              <td className="px-4 py-3">{asset.status_display}</td>
            </tr>)}
            {items.length === 0 && <tr><td colSpan={5} className="px-4 py-7 text-center text-slate-500">Nothing to show in this group.</td></tr>}
          </tbody>
        </table>
      </div>
    </section>
  );
}

export default function MaintenancePage() {
  const [data, setData] = useState<MaintenanceOverview | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    api.maintenanceOverview().then((result) => active && setData(result))
      .catch((err) => active && setError(err instanceof Error ? err.message : "Unable to load maintenance overview"))
      .finally(() => active && setLoading(false));
    return () => { active = false; };
  }, []);

  if (loading) return <p className="text-sm text-slate-500">Loading maintenance overview…</p>;
  if (error) return <div role="alert" className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">{error}</div>;
  if (!data) return null;

  return <div className="space-y-5">
    <div><h1 className="text-2xl font-bold text-slate-900">Maintenance and warranties</h1><p className="text-sm text-slate-500">Overdue work, upcoming service dates and warranty deadlines.</p></div>
    <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
      {[["Overdue", data.overdue.length, "text-red-700"], ["Due in 7 days", data.due_soon.length, "text-amber-700"], ["Warranties expiring", data.warranty_expiring.length, "text-amber-700"], ["Expired warranties", data.warranty_expired.length, "text-red-700"]].map(([label, count, color]) => <div key={String(label)} className="card"><p className="text-sm text-slate-500">{label}</p><p className={`mt-1 text-2xl font-bold ${color}`}>{count}</p></div>)}
    </div>
    <AssetTable title="Overdue maintenance" items={data.overdue} tone="bg-red-50 text-red-700" />
    <AssetTable title="Due within seven days" items={data.due_soon} tone="bg-amber-50 text-amber-700" />
    <AssetTable title="Warranties expiring within 30 days" items={data.warranty_expiring} tone="bg-amber-50 text-amber-700" />
    <AssetTable title="Expired warranties" items={data.warranty_expired} tone="bg-red-50 text-red-700" />
    <AssetTable title="Scheduled beyond seven days" items={data.scheduled} tone="bg-slate-100 text-slate-700" />
  </div>;
}
