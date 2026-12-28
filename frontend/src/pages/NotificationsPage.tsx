import { useCallback, useEffect, useState } from "react";
import { api } from "../services/api";
import type { NotificationItem } from "../types";

export default function NotificationsPage() {
  const [items, setItems] = useState<NotificationItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await api.notifications();
      setItems(data.results);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load notifications");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { void load(); }, [load]);

  const markRead = async (id: number) => {
    try {
      await api.markNotificationRead(id);
      setItems((prev) => prev.map((n) => (n.id === id ? { ...n, is_read: true } : n)));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to mark as read");
    }
  };

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Notifications</h1>
        <p className="text-sm text-slate-500">Maintenance overdue, expiring warranties and low stock alerts</p>
      </div>
      {error && <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">{error}</div>}
      {loading && <div className="card text-sm text-slate-500">Loading…</div>}
      {!loading && items.length === 0 && <div className="card text-sm text-slate-500">No notifications yet.</div>}
      <div className="space-y-3">
        {items.map((n) => (
          <div key={n.id} className={`card flex items-start justify-between gap-4 ${n.is_read ? "opacity-60" : ""}`}>
            <div>
              <div className="mb-1 flex items-center gap-2">
                <span className="badge bg-blue-50 text-blue-700">{n.category_display}</span>
                {!n.is_read && <span className="h-2 w-2 rounded-full bg-blue-600" />}
              </div>
              <p className="font-medium text-slate-900">{n.title}</p>
              <p className="text-sm text-slate-600">{n.message}</p>
              <p className="mt-1 text-xs text-slate-400">{new Date(n.created_at).toLocaleString()}</p>
            </div>
            {!n.is_read && (
              <button className="btn-secondary shrink-0 !px-3 !py-1.5" onClick={() => void markRead(n.id)}>
                Mark read
              </button>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}
