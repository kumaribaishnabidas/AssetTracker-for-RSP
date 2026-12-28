import { useCallback, useEffect, useState } from "react";
import { api } from "../services/api";
import type { NotificationItem } from "../types";

export default function NotificationsPage() {
  const [items, setItems] = useState<NotificationItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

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

  useEffect(() => {
    void load();
  }, [load]);

  const markRead = async (id: number) => {
    try {
      await api.markNotificationRead(id);
      setItems((prev) => prev.map((n) => (n.id === id ? { ...n, is_read: true } : n)));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to mark read");
    }
  };

  const markAllRead = async () => {
    setBusy(true);
    try {
      await api.markAllNotificationsRead();
      setItems((prev) => prev.map((n) => ({ ...n, is_read: true })));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to mark all read");
    } finally {
      setBusy(false);
    }
  };

  const unreadCount = items.filter((i) => !i.is_read).length;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">Notifications</h1>
          <p className="text-sm text-slate-500">
            {unreadCount > 0 ? `${unreadCount} unread alert${unreadCount === 1 ? "" : "s"}` : "All alerts read"}
          </p>
        </div>
        {unreadCount > 0 && (
          <button type="button" className="btn-secondary btn-sm" disabled={busy} onClick={() => void markAllRead()}>
            Mark all read
          </button>
        )}
      </div>

      {error && (
        <div className="rounded-xl border border-red-200 bg-red-50 px-3.5 py-2.5 text-sm text-red-700">
          {error}
        </div>
      )}

      <div className="card divide-y divide-slate-100 p-0">
        {loading && <p className="px-4 py-8 text-center text-sm text-slate-500">Loading…</p>}
        {!loading && items.length === 0 && (
          <p className="px-4 py-8 text-center text-sm text-slate-500">No notifications yet.</p>
        )}
        {!loading &&
          items.map((item) => (
            <div
              key={item.id}
              className={`flex flex-wrap items-start justify-between gap-3 px-4 py-3.5 transition ${
                item.is_read ? "bg-white" : "bg-blue-50/40"
              }`}
            >
              <div className="min-w-0 flex-1 space-y-1">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="badge bg-slate-100 text-slate-600">{item.category_display}</span>
                  <span className="font-medium text-slate-900">{item.title}</span>
                  {!item.is_read && (
                    <span className="h-2 w-2 rounded-full bg-blue-600" aria-label="Unread" />
                  )}
                </div>
                <p className="text-sm text-slate-600">{item.message}</p>
                <p className="text-xs text-slate-400">
                  {new Date(item.created_at).toLocaleString("en-IN")}
                </p>
              </div>
              {!item.is_read && (
                <button type="button" className="btn-secondary btn-sm" onClick={() => void markRead(item.id)}>
                  Mark read
                </button>
              )}
            </div>
          ))}
      </div>
    </div>
  );
}
