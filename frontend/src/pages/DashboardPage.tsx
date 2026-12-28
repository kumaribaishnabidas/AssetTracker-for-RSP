import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../services/api";
import type { DashboardStats, RealtimeSnapshot } from "../types";

function formatRelative(iso: string | null): string {
  if (!iso) return "";
  const diffSec = Math.floor((Date.now() - new Date(iso).getTime()) / 1000);
  if (diffSec < 60) return "just now";
  const diffMin = Math.floor(diffSec / 60);
  if (diffMin < 60) return `${diffMin}m ago`;
  const diffHr = Math.floor(diffMin / 60);
  if (diffHr < 24) return `${diffHr}h ago`;
  const diffDay = Math.floor(diffHr / 24);
  return `${diffDay}d ago`;
}

function StatCard({
  label,
  value,
  tone = "slate",
  to,
  hint,
}: {
  label: string;
  value: string | number;
  tone?: "slate" | "blue" | "red" | "amber" | "green";
  to?: string;
  hint?: string;
}) {
  const tones: Record<string, { text: string; bar: string }> = {
    slate: { text: "text-slate-900", bar: "bg-slate-400" },
    blue: { text: "text-blue-700", bar: "bg-blue-500" },
    red: { text: "text-red-600", bar: "bg-red-500" },
    amber: { text: "text-amber-600", bar: "bg-amber-500" },
    green: { text: "text-emerald-600", bar: "bg-emerald-500" },
  };
  const body = (
    <div className={`card relative overflow-hidden ${to ? "card-hover cursor-pointer" : ""}`}>
      <span className={`absolute inset-x-0 top-0 h-1 ${tones[tone].bar}`} />
      <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">{label}</p>
      <p className={`mt-2 text-3xl font-bold tracking-tight ${tones[tone].text}`}>{value}</p>
      {hint && <p className="mt-1 text-xs text-slate-500">{hint}</p>}
    </div>
  );
  return to ? <Link to={to}>{body}</Link> : body;
}

export default function DashboardPage() {
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [snapshot, setSnapshot] = useState<RealtimeSnapshot | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [lastUpdated, setLastUpdated] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    const refresh = () => {
      Promise.all([api.stats(), api.realtimeSnapshot()])
        .then(([statsData, snapData]) => {
          if (!active) return;
          setStats(statsData);
          setSnapshot(snapData);
          setLastUpdated(new Date().toISOString());
          setError(null);
        })
        .catch((err) => {
          if (!active) return;
          setError(err instanceof Error ? err.message : "Failed to load dashboard");
        })
        .finally(() => active && setLoading(false));
    };
    refresh();
    const poll = window.setInterval(refresh, 30000);
    return () => {
      active = false;
      window.clearInterval(poll);
    };
  }, []);

  if (error && !stats) {
    return (
      <div className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">
        {error}
      </div>
    );
  }

  const total = stats?.total_assets ?? 0;
  const statusSegments = [
    { key: "IN_USE", label: "In Use", count: stats?.by_status.IN_USE ?? 0, color: "bg-emerald-500" },
    { key: "MAINTENANCE", label: "Maintenance", count: stats?.by_status.MAINTENANCE ?? 0, color: "bg-amber-500" },
    { key: "TRANSFERRED", label: "Transferred", count: stats?.by_status.TRANSFERRED ?? 0, color: "bg-blue-500" },
    { key: "RETIRED", label: "Retired", count: stats?.by_status.RETIRED ?? 0, color: "bg-slate-400" },
  ];
  const maxDeptCount = Math.max(1, ...(stats?.by_department?.map((d) => d.asset_count) ?? [1]));

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">Dashboard</h1>
          <p className="text-sm text-slate-500">Live overview of the RSP asset register</p>
        </div>
        <div className="flex items-center gap-2">
          <span className="badge bg-emerald-50 text-emerald-700 border border-emerald-200">
            <span className="mr-1.5 inline-block h-2 w-2 rounded-full bg-emerald-500" />
            {lastUpdated ? `Updated ${formatRelative(lastUpdated)}` : "Syncing…"}
          </span>
          <Link to="/assets" className="btn-primary btn-sm">
            Manage assets
          </Link>
        </div>
      </div>

      {loading ? (
        <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
          {Array.from({ length: 8 }).map((_, i) => (
            <div key={i} className="card space-y-3">
              <div className="skeleton h-3 w-24" />
              <div className="skeleton h-8 w-16" />
            </div>
          ))}
        </div>
      ) : (
        <>
          <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
            <StatCard label="Total assets" value={total} tone="blue" to="/assets" hint="Active register items" />
            <StatCard
              label="In use"
              value={stats?.by_status.IN_USE ?? 0}
              tone="green"
              to="/assets?status=IN_USE"
              hint={total > 0 ? `${Math.round(((stats?.by_status.IN_USE ?? 0) / total) * 100)}% of fleet` : undefined}
            />
            <StatCard
              label="Under maintenance"
              value={stats?.by_status.MAINTENANCE ?? 0}
              tone="amber"
              to="/assets?status=MAINTENANCE"
            />
            <StatCard
              label="Register value"
              value={`₹${(stats?.total_purchase_value ?? 0).toLocaleString("en-IN")}`}
              hint="Original purchase cost"
            />
          </div>

          <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
            <StatCard
              label="Overdue service"
              value={stats?.maintenance_overdue ?? 0}
              tone="red"
              to="/assets?overdue=1"
              hint="Needs immediate attention"
            />
            <StatCard
              label="Warranties expiring"
              value={stats?.warranty_expiring_soon ?? 0}
              tone="amber"
              to="/assets?warranty_expiring=1"
              hint="Next 30 days"
            />
            <StatCard
              label="Low-stock supplies"
              value={stats?.low_stock_consumables ?? 0}
              tone="amber"
              to="/consumables"
            />
            <StatCard
              label="Pending transfers"
              value={stats?.pending_transfers ?? snapshot?.pending_transfers ?? 0}
              tone="blue"
              to="/transfers"
            />
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            <section className="card space-y-4">
              <div className="flex items-center justify-between">
                <h2 className="font-semibold text-slate-900">Asset status mix</h2>
                <span className="text-xs text-slate-500">{total} total</span>
              </div>
              <div className="flex h-3.5 w-full overflow-hidden rounded-full bg-slate-100">
                {total > 0 &&
                  statusSegments.map((seg) =>
                    seg.count > 0 ? (
                      <div
                        key={seg.key}
                        className={`${seg.color} transition-all`}
                        style={{ width: `${(seg.count / total) * 100}%` }}
                        title={`${seg.label}: ${seg.count}`}
                      />
                    ) : null,
                  )}
              </div>
              <div className="grid grid-cols-2 gap-3 text-sm sm:grid-cols-4">
                {statusSegments.map((seg) => (
                  <Link
                    key={seg.key}
                    to={`/assets?status=${seg.key}`}
                    className="rounded-lg border border-slate-100 bg-slate-50/60 p-2.5 transition hover:border-slate-300"
                  >
                    <div className="flex items-center gap-1.5 text-xs text-slate-500">
                      <span className={`h-2 w-2 rounded-full ${seg.color}`} />
                      {seg.label}
                    </div>
                    <p className="mt-1 text-lg font-bold text-slate-900">{seg.count}</p>
                  </Link>
                ))}
              </div>
            </section>

            <section className="card space-y-3">
              <div className="flex items-center justify-between">
                <h2 className="font-semibold text-slate-900">Top departments</h2>
                <span className="text-xs text-slate-500">By active assets</span>
              </div>
              {stats?.by_department?.length ? (
                <div className="space-y-2.5">
                  {stats.by_department.map((dept) => (
                    <div key={dept.id} className="space-y-1">
                      <div className="flex items-center justify-between text-xs">
                        <span className="font-medium text-slate-700">{dept.name}</span>
                        <span className="font-semibold text-slate-900">{dept.asset_count}</span>
                      </div>
                      <div className="h-2 w-full overflow-hidden rounded-full bg-slate-100">
                        <div
                          className="h-full rounded-full bg-gradient-to-r from-blue-500 to-indigo-500"
                          style={{ width: `${Math.max(4, (dept.asset_count / maxDeptCount) * 100)}%` }}
                        />
                      </div>
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-sm text-slate-500">No department allocations yet.</p>
              )}
            </section>
          </div>
        </>
      )}

      <div className="grid gap-6 lg:grid-cols-2">
        <section className="card">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="font-semibold text-slate-900">Recent activity</h2>
            <Link to="/assets" className="text-xs font-medium text-blue-600 hover:underline">
              View assets →
            </Link>
          </div>
          {snapshot?.recent_activity?.length ? (
            <ul className="divide-y divide-slate-100">
              {snapshot.recent_activity.map((log) => (
                <li key={log.id} className="flex items-start justify-between gap-3 py-2.5 text-sm">
                  <div className="min-w-0">
                    <p className="truncate font-medium text-slate-800">
                      {log.asset__name ?? log.asset__asset_id}{" "}
                      <span className="font-normal text-slate-500">
                        · {log.action.replaceAll("_", " ").toLowerCase()}
                      </span>
                    </p>
                    <p className="truncate text-xs text-slate-500">{log.remarks || "—"}</p>
                  </div>
                  <span className="shrink-0 text-[11px] text-slate-400">
                    {formatRelative(log.timestamp)}
                  </span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-sm text-slate-500">No recent activity recorded yet.</p>
          )}
        </section>

        <section className="card">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="font-semibold text-slate-900">Unread notifications</h2>
            <Link to="/notifications" className="text-xs font-medium text-blue-600 hover:underline">
              Open inbox →
            </Link>
          </div>
          {snapshot?.latest_notifications?.length ? (
            <ul className="divide-y divide-slate-100">
              {snapshot.latest_notifications.map((item) => (
                <li key={item.id} className="flex items-start justify-between gap-3 py-2.5 text-sm">
                  <div className="min-w-0">
                    <p className="truncate font-medium text-slate-800">{item.title}</p>
                    <p className="truncate text-xs text-slate-500">{item.message}</p>
                  </div>
                  <span className="shrink-0 text-[11px] text-slate-400">
                    {formatRelative(item.created_at)}
                  </span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-sm text-slate-500">You&apos;re all caught up.</p>
          )}
        </section>
      </div>
    </div>
  );
}
