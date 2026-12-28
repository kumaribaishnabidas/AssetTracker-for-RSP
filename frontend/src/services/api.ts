import type {
  Asset,
  AuthUser,
  Consumable,
  DashboardStats,
  Department,
  NotificationItem,
  Paginated,
  RealtimeSnapshot,
  TransferRequest,
} from "../types";

const API_BASE = (import.meta.env.VITE_API_BASE_URL as string | undefined) || "/api/v1";
const TOKEN_KEY = "assettrack_token";
const USER_KEY = "assettrack_user";

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function setSession(user: AuthUser) {
  localStorage.setItem(TOKEN_KEY, user.token);
  localStorage.setItem(USER_KEY, JSON.stringify(user));
}

export function clearSession() {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(USER_KEY);
}

export function getStoredUser(): AuthUser | null {
  const raw = localStorage.getItem(USER_KEY);
  if (!raw) return null;
  try {
    return JSON.parse(raw) as AuthUser;
  } catch {
    return null;
  }
}

export class ApiError extends Error {
  status: number;
  data: unknown;
  constructor(message: string, status: number, data?: unknown) {
    super(message);
    this.status = status;
    this.data = data;
  }
}

function extractError(data: unknown, fallback: string): string {
  if (!data || typeof data !== "object") return fallback;
  const record = data as Record<string, unknown>;
  if (typeof record.detail === "string") return record.detail;
  for (const value of Object.values(record)) {
    if (typeof value === "string") return value;
    if (Array.isArray(value) && typeof value[0] === "string") return value[0];
  }
  return fallback;
}

export async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = getToken();
  const headers = new Headers(init.headers);
  if (!headers.has("Content-Type") && init.body) headers.set("Content-Type", "application/json");
  if (token) headers.set("Authorization", `Token ${token}`);

  const response = await fetch(`${API_BASE}${path}`, { ...init, headers });
  const text = await response.text();
  let data: unknown = null;
  if (text) {
    try {
      data = JSON.parse(text);
    } catch {
      data = text;
    }
  }
  if (!response.ok) {
    if (response.status === 401 && path !== "/auth/token/") {
      clearSession();
    }
    throw new ApiError(extractError(data, `Request failed (${response.status})`), response.status, data);
  }
  return data as T;
}

export const api = {
  login: (username: string, password: string) =>
    request<AuthUser>("/auth/token/", {
      method: "POST",
      body: JSON.stringify({ username, password }),
    }),
  stats: () => request<DashboardStats>("/dashboard/stats/"),

  assets: (params: { search?: string; status?: string; page?: number } = {}) => {
    const query = new URLSearchParams();
    if (params.search) query.set("search", params.search);
    if (params.status) query.set("status", params.status);
    if (params.page) query.set("page", String(params.page));
    const qs = query.toString();
    return request<Paginated<Asset>>(`/assets/${qs ? `?${qs}` : ""}`);
  },
  createAsset: (payload: Record<string, unknown>) =>
    request<Asset>("/assets/", { method: "POST", body: JSON.stringify(payload) }),
  deleteAsset: (assetId: string) =>
    request<void>(`/assets/${encodeURIComponent(assetId)}/`, { method: "DELETE" },),
  departments: () => request<Paginated<Department>>("/departments/"),

  transfers: (status?: string) =>
    request<Paginated<TransferRequest>>(`/transfer-requests/${status ? `?status=${status}` : ""}`),
  resolveTransfer: (id: number, action: "approve" | "reject", rejection_reason?: string) =>
    request<TransferRequest>(`/transfer-requests/${id}/${action}/`, {
      method: "POST",
      body: JSON.stringify(rejection_reason ? { rejection_reason } : {}),
    }),

  consumables: () => request<Paginated<Consumable>>("/consumables/"),
  adjustConsumable: (id: number, delta: number) =>
    request<Consumable>(`/consumables/${id}/adjust/`, {
      method: "POST",
      body: JSON.stringify({ delta }),
    }),

  notifications: () => request<Paginated<NotificationItem>>("/notifications/"),
  markNotificationRead: (id: number) =>
    request<NotificationItem>(`/notifications/${id}/read/`, { method: "POST", body: "{}" }),

  realtimeSnapshot: () => request<RealtimeSnapshot>("/realtime/events/?once=1"),
};

/**
 * Subscribe to the Server-Sent Events stream at `/api/v1/realtime/events/`.
 * Uses fetch so the Token auth header can be sent (EventSource cannot set headers).
 * Returns an abort function.
 */
export function subscribeRealtime(
  onSnapshot: (snapshot: RealtimeSnapshot) => void,
  onStatus?: (connected: boolean) => void,
): () => void {
  const controller = new AbortController();
  const token = getToken();

  const run = async () => {
    try {
      const response = await fetch(`${API_BASE}/realtime/events/`, {
        headers: token ? { Authorization: `Token ${token}` } : {},
        signal: controller.signal,
      });
      if (!response.ok || !response.body) {
        throw new Error(`Realtime stream failed (${response.status})`);
      }
      onStatus?.(true);
      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const frames = buffer.split("\n\n");
        buffer = frames.pop() ?? "";
        for (const frame of frames) {
          const dataLine = frame
            .split("\n")
            .find((line) => line.startsWith("data: "));
          if (!dataLine) continue;
          try {
            onSnapshot(JSON.parse(dataLine.slice(6)) as RealtimeSnapshot);
          } catch {
            // ignore malformed frame
          }
        }
      }
    } catch {
      if (!controller.signal.aborted) onStatus?.(false);
    }
  };
  void run();
  return () => controller.abort();
}
