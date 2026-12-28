import { useEffect, useState } from "react";
import { api } from "../services/api";
import type { AssetLogItem, Paginated } from "../types";

export default function ActivityPage() {
  const [data, setData] = useState<Paginated<AssetLogItem> | null>(null);
  const [search, setSearch] = useState("");
  const [action, setAction] = useState("");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [exporting, setExporting] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    setLoading(true); setError(null);
    try { setData(await api.activityLogs({ search, action, date_from: dateFrom, date_to: dateTo })); }
    catch (err) { setError(err instanceof Error ? err.message : "Unable to load activity"); }
    finally { setLoading(false); }
  };
  useEffect(() => { void load(); }, []);

  const exportCsv = async () => {
    setExporting(true);
    setError(null);
    try { await api.exportActivityCsv({ search, action, date_from: dateFrom, date_to: dateTo }); }
    catch (err) { setError(err instanceof Error ? err.message : "Activity export failed"); }
    finally { setExporting(false); }
  };

  return <div className="space-y-5">
    <div><h1 className="text-2xl font-bold text-slate-900">Activity log</h1><p className="text-sm text-slate-500">A searchable audit trail of asset changes.</p></div>
    <form className="card flex flex-wrap gap-3" onSubmit={(event) => { event.preventDefault(); void load(); }}>
      <input className="input min-w-[220px] flex-1" value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search asset, remarks or user" />
      <input className="input w-auto" type="date" aria-label="From date" value={dateFrom} onChange={(event) => setDateFrom(event.target.value)} />
      <input className="input w-auto" type="date" aria-label="To date" value={dateTo} onChange={(event) => setDateTo(event.target.value)} />
      <select className="input w-auto" value={action} onChange={(event) => setAction(event.target.value)}><option value="">All actions</option>{["CREATED","STATUS_CHANGE","LOCATION_CHANGE","DEPARTMENT_TRANSFER","MAINTENANCE_SCHEDULED"].map((value) => <option key={value} value={value}>{value.replaceAll("_"," ")}</option>)}</select>
      <button className="btn-primary btn-sm">Filter</button>
      <button type="button" className="btn-secondary btn-sm" disabled={exporting} onClick={() => void exportCsv()}>{exporting ? "Exporting…" : "Export CSV"}</button>
    </form>
    {error && <div role="alert" className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">{error}</div>}
    <div className="card overflow-x-auto p-0"><table className="w-full text-left text-sm">
      <thead className="bg-slate-50 text-xs uppercase text-slate-500"><tr><th className="px-4 py-3">When</th><th className="px-4 py-3">Asset</th><th className="px-4 py-3">Action</th><th className="px-4 py-3">Remarks</th><th className="px-4 py-3">Performed by</th></tr></thead>
      <tbody className="divide-y divide-slate-100">
        {loading && <tr><td colSpan={5} className="px-4 py-8 text-center text-slate-500">Loading…</td></tr>}
        {!loading && data?.results.length === 0 && <tr><td colSpan={5} className="px-4 py-8 text-center text-slate-500">No matching activity.</td></tr>}
        {data?.results.map((log) => <tr key={log.id}><td className="whitespace-nowrap px-4 py-3">{new Date(log.timestamp).toLocaleString("en-IN")}</td><td className="px-4 py-3">{log.asset_name}</td><td className="px-4 py-3">{log.action_display}</td><td className="px-4 py-3">{log.remarks || "—"}</td><td className="px-4 py-3">{log.performed_by_name || "System"}</td></tr>)}
      </tbody>
    </table></div>
    <p className="text-xs text-slate-500">Showing {data?.results.length ?? 0} of {data?.count ?? 0} matching entries.</p>
  </div>;
}
