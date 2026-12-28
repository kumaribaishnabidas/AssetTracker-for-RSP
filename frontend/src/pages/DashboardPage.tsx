import { useEffect, useState } from "react";
import { api, subscribeRealtime } from "../services/api";
import type { DashboardStats, RealtimeSnapshot } from "../types";

function StatCard({ label, value, tone = "slate" }: { label: string; value: string | number; tone?: "slate" | "blue" | "red" | "amber" | "green" }) {
  const tones: Record<string, string> = {
    slate: "text-slate-900",
    blue: "text-blue-700",
    red: "text-red-600",
    amber: "text-amber-600",
    green: "text-emerald-600",
  };
  return (
    <div className="card">
      <p className="text-xs font-medium uppercase tracking-wide text-slate-500">{label}</p>
      <p className={`mt-2 text-3xl font-bold ${tones[tone]}`}>{value}</p>
    </div>
  );
}

export default function DashboardPage() {
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [snapshot, setSnapshot] = useState<RealtimeSnapshot | null>(null);
  const [live, setLive] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    api
      .stats()
      .then((data) => active && setStats(data))
      .catch((err) => active && setError(err instanceof Error ? err.message : "Failed to load dashboard"));
    api.realtimeSnapshot().then((data) => active && setSnapshot(data)).catch(() => undefined);
    const unsubscribe = subscribeRealtime(
      (data) => active && setSnapshot(data),
      (connected) => active && setLive(connected),
    );
    const poll = window.setInterval(() => {
      api.realtimeSnapshot().then((data) => active && setSnapshot(data)).catch(() => undefined);
    }, 30000);
    return () => {
      active = false;
      unsubscribe();
      window.clearInterval(poll);
    };
  }, []);

  if (error) {
    return <div className="rounded-lg border border-red-200 bg-red-50 p-4 text-red-700">{error}</div>;
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Dashboard</h1>
          <p className="text-sm text-slate-500">Live overview of the asset register</p>
        </div>
        <span className={`badge ${live ? "bg-emerald-50 text-emerald-700" : "bg-slate-100 text-slate-600"}`}>
          <span className={`mr-1.5 inline-block h-2 w-2 rounded-full ${live ? "animate-pulse bg-emerald-500" : "bg-slate-400"}`} />
          {live ? "Realtime connected" : "Polling"}
        </span>
      </div>

      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <StatCard label="Total assets" value={stats?.total_assets ?? "…"} tone="blue" />
        <StatCard label="In use" value={stats?.by_status.IN_USE ?? "…"} tone="green" />
        <StatCard label="Under maintenance" value={stats?.by_status.MAINTENANCE ?? "…"} />
        <StatCard label="Retired" value={stats?.by_status.RETIRED ?? "…"} />
      </div>

      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <StatCard label="Overdue maintenance" value={stats?.maintenance_overdue ?? "…"} tone="red" />
        <StatCard label="Warranties expiring" value={stats?.warranty_expiring_soon ?? "…"} tone="amber" />
        <StatCard label="Low-stock consumables" value={stats?.low_stock_consumables ?? "…"} tone="amber" />
        <StatCard label="Pending transfers" value={snapshot?.pending_transfers ?? "…"} />
      </div>

      <div className="card">
        <p className="text-xs font-medium uppercase tracking-wide text-slate-500">Total purchase value</p>
        <p className="mt-1 text-2xl font-bold text-slate-900">
          ₹{(stats?.total_purchase_value ?? 0).toLocaleString("en-IN")}
        </p>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <section className="card">
          <h2 className="mb-3 font-semibold text-slate-900">Recent activity</h2>
          {snapshot?.recent_activity?.length ? (
            <ul className="divide-y divide-slate-100">
              {snapshot.recent_activity.map((log) => (
                <li key={log.id} className="py-2.5 text-sm">
                  <p className="font-medium text-slate-800">
                    {log.asset__name ?? log.asset__asset_id}{" "}
                    <span className="font-normal text-slate-500">· {log.action.replaceAll("_", " ").toLowerCase()}</span>
                  </p>
                  <p className="text-slate-500">{log.remarks || "—"}</p>
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-sm text-slate-500">No recent activity.</p>
          )}
        </section>

        <section className="card">
          <h2 className="mb-3 font-semibold text-slate-900">Unread notifications</h2>
          {snapshot?.latest_notifications?.length ? (
            <ul className="divide-y divide-slate-100">
              {snapshot.latest_notifications.map((item) => (
                <li key={item.id} className="py-2.5 text-sm">
                  <p className="font-medium text-slate-800">{item.title}</p>
                  <p className="text-slate-500">{item.message}</p>
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-sm text-slate-500">You're all caught up.</p>
          )}
        </section>
      </div>
    </div>
  );
}
