import { useEffect, useState } from "react";
import { api } from "../services/api";
import type { ReportsOverview } from "../types";

export default function ReportsPage() {
  const [data, setData] = useState<ReportsOverview | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    api.reportsOverview().then((result) => active && setData(result))
      .catch((err) => active && setError(err instanceof Error ? err.message : "Unable to load reports"))
      .finally(() => active && setLoading(false));
    return () => { active = false; };
  }, []);

  if (loading) return <p className="text-sm text-slate-500">Loading reports…</p>;
  if (error) return <div role="alert" className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">{error}</div>;
  if (!data) return null;

  return <div className="space-y-5">
    <div><h1 className="text-2xl font-bold text-slate-900">Reports</h1><p className="text-sm text-slate-500">Department distribution, asset value, spending and location utilisation.</p></div>
    <section className="card overflow-x-auto p-0">
      <div className="border-b border-slate-200 px-4 py-3"><h2 className="font-semibold text-slate-900">Department summary</h2><p className="text-xs text-slate-500">Unassigned assets: {data.unassigned_assets}</p></div>
      <table className="w-full text-left text-sm"><thead className="bg-slate-50 text-xs uppercase text-slate-500"><tr><th className="px-4 py-3">Department</th><th className="px-4 py-3">Total</th><th className="px-4 py-3">In use</th><th className="px-4 py-3">Maintenance</th><th className="px-4 py-3">Retired</th><th className="px-4 py-3">Overdue</th><th className="px-4 py-3">Current value</th></tr></thead>
        <tbody className="divide-y divide-slate-100">{data.departments.map((row) => <tr key={row.id}><td className="px-4 py-3 font-medium">{row.department}</td><td className="px-4 py-3">{row.total}</td><td className="px-4 py-3">{row.in_use}</td><td className="px-4 py-3">{row.maintenance}</td><td className="px-4 py-3">{row.retired}</td><td className="px-4 py-3">{row.overdue}</td><td className="px-4 py-3">₹{row.current_value.toLocaleString("en-IN")}</td></tr>)}</tbody>
      </table>
    </section>
    <section className="card overflow-x-auto p-0">
      <div className="border-b border-slate-200 px-4 py-3"><h2 className="font-semibold text-slate-900">Quarterly spend by department</h2></div>
      <table className="w-full text-left text-sm"><thead className="bg-slate-50 text-xs uppercase text-slate-500"><tr><th className="px-4 py-3">Department</th>{data.budget.labels.map((label) => <th className="px-4 py-3" key={label}>{label}</th>)}<th className="px-4 py-3">Total</th></tr></thead>
        <tbody className="divide-y divide-slate-100">{data.budget.rows.map((row) => <tr key={row.department}><td className="px-4 py-3 font-medium">{row.department}</td>{row.spend_per_quarter.map((value, index) => <td className="px-4 py-3" key={index}>₹{value.toLocaleString("en-IN")}</td>)}<td className="px-4 py-3 font-semibold">₹{row.total_spend.toLocaleString("en-IN")}</td></tr>)}</tbody>
      </table>
    </section>
    <section className="card overflow-x-auto p-0">
      <div className="border-b border-slate-200 px-4 py-3"><h2 className="font-semibold text-slate-900">Utilisation by location</h2></div>
      <table className="w-full text-left text-sm"><thead className="bg-slate-50 text-xs uppercase text-slate-500"><tr><th className="px-4 py-3">Location</th><th className="px-4 py-3">Total</th><th className="px-4 py-3">In use</th><th className="px-4 py-3">Maintenance</th><th className="px-4 py-3">Retired</th><th className="px-4 py-3">Idle score</th></tr></thead>
        <tbody className="divide-y divide-slate-100">{data.utilization.map((row) => <tr key={row.location}><td className="px-4 py-3 font-medium">{row.location}</td><td className="px-4 py-3">{row.total}</td><td className="px-4 py-3">{row.in_use}</td><td className="px-4 py-3">{row.maintenance}</td><td className="px-4 py-3">{row.retired}</td><td className="px-4 py-3">{row.idle_score}%</td></tr>)}</tbody>
      </table>
    </section>
  </div>;
}
