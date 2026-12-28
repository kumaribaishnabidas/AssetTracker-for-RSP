import type {
  Asset,
  AssetLogItem,
  AuthUser,
  Consumable,
  CurrentProfile,
  DashboardStats,
  Department,
  NotificationItem,
  MaintenanceOverview,
  ReportsOverview,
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

export interface AssetQueryParams {
  search?: string;
  status?: string;
  category?: string;
  overdue?: boolean;
  warranty_expiring?: boolean;
  page?: number;
}

function buildAssetQuery(params: AssetQueryParams = {}): string {
  const query = new URLSearchParams();
  if (params.search) query.set("search", params.search);
  if (params.status) query.set("status", params.status);
  if (params.category) query.set("category", params.category);
  if (params.overdue) query.set("overdue", "1");
  if (params.warranty_expiring) query.set("warranty_expiring", "1");
  if (params.page) query.set("page", String(params.page));
  const qs = query.toString();
  return qs ? `?${qs}` : "";
}

export const api = {
  register: (payload: { email: string; first_name: string; last_name: string; password: string; password_confirm: string }) =>
    request<{ detail: string; employee_id: string }>("/auth/register/", { method: "POST", body: JSON.stringify(payload) }),
  passkeyRegistrationOptions: () => request<Record<string, unknown> & { challenge_token: string }>("/auth/passkey/register/options/"),
  verifyPasskeyRegistration: (challenge_token: string, credential: Record<string, unknown>) =>
    request<{ ok: boolean }>("/auth/passkey/register/verify/", { method: "POST", body: JSON.stringify({ challenge_token, credential }) }),
  passkeyLoginOptions: (employee_id: string) =>
    request<Record<string, unknown> & { challenge_token: string }>(`/auth/passkey/login/options/?employee_id=${encodeURIComponent(employee_id)}`),
  verifyPasskeyLogin: (challenge_token: string, credential: Record<string, unknown>) =>
    request<{ otp_required: true; challenge: string; detail: string }>("/auth/passkey/login/verify/", { method: "POST", body: JSON.stringify({ challenge_token, credential }) }),
  profile: () => request<CurrentProfile>("/profile/me/"),
  updateProfile: (payload: Partial<Pick<CurrentProfile, "phone" | "department" | "first_name" | "last_name">>) =>
    request<CurrentProfile>("/profile/me/", { method: "PATCH", body: JSON.stringify(payload) }),
  login: (username: string, password: string) =>
    request<{ otp_required: true; challenge: string; detail: string }>("/auth/token/", {
      method: "POST",
      body: JSON.stringify({ username, password }),
    }),
  verifyLoginOtp: (challenge: string, code: string) =>
    request<AuthUser>("/auth/token/verify/", {
      method: "POST",
      body: JSON.stringify({ challenge, code }),
    }),
  stats: () => request<DashboardStats>("/dashboard/stats/"),

  asset: (assetId: string) => request<Asset>(`/assets/${encodeURIComponent(assetId)}/`),
  assets: (params: AssetQueryParams = {}) =>
    request<Paginated<Asset>>(`/assets/${buildAssetQuery(params)}`),
  scanAsset: (asset_id: string) => request<{ asset_id: string; detail: string }>("/assets/scan/", { method: "POST", body: JSON.stringify({ asset_id }) }),
  uploadAssets: async (file: File, defaultDepartment?: number) => {
    const form = new FormData();
    form.append("file", file);
    if (defaultDepartment) form.append("default_department", String(defaultDepartment));
    const token = getToken();
    const response = await fetch(`${API_BASE}/assets/import/`, {
      method: "POST",
      headers: token ? { Authorization: `Token ${token}` } : {},
      body: form,
    });
    const data = await response.json().catch(() => null);
    if (!response.ok) throw new ApiError(extractError(data, `Import failed (${response.status})`), response.status, data);
    return data as { count: number; asset_ids: string[] };
  },
  createAsset: (payload: Record<string, unknown>) =>
    request<Asset>("/assets/", { method: "POST", body: JSON.stringify(payload) }),
  updateAsset: (assetId: string, payload: Record<string, unknown>) =>
    request<Asset>(`/assets/${encodeURIComponent(assetId)}/`, { method: "PATCH", body: JSON.stringify(payload) }),
  deleteAsset: (assetId: string) =>
    request<void>(`/assets/${encodeURIComponent(assetId)}/`, { method: "DELETE" }),
  assetLogs: (assetId: string) =>
    request<AssetLogItem[]>(`/assets/${encodeURIComponent(assetId)}/logs/`),
  bulkUpdateStatus: (assetIds: string[], status: string) =>
    request<{ updated: number; status: string }>("/assets/bulk-status/", {
      method: "POST",
      body: JSON.stringify({ asset_ids: assetIds, status }),
    }),
  recycleBin: () => request<Paginated<Asset>>("/assets/recycle-bin/"),
  restoreAsset: (assetId: string) =>
    request<Asset>(`/assets/${encodeURIComponent(assetId)}/restore/`, {
      method: "POST",
      body: "{}",
    }),
  exportAssetsCsv: async (params: AssetQueryParams = {}) => {
    const token = getToken();
    const response = await fetch(`${API_BASE}/assets/export-csv/${buildAssetQuery(params)}`, {
      headers: token ? { Authorization: `Token ${token}` } : {},
    });
    if (!response.ok) {
      throw new ApiError(`Export failed (${response.status})`, response.status);
    }
    const blob = await response.blob();
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = "assettrack-assets.csv";
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
  },

  departments: () => request<Paginated<Department>>("/departments/"),

  transfers: (status?: string) =>
    request<Paginated<TransferRequest>>(`/transfer-requests/${status ? `?status=${status}` : ""}`),
  createTransfer: (payload: { asset: string; to_department: number; reason: string }) =>
    request<TransferRequest>("/transfer-requests/", { method: "POST", body: JSON.stringify(payload) }),
  resolveTransfer: (id: number, action: "approve" | "reject", rejection_reason?: string) =>
    request<TransferRequest>(`/transfer-requests/${id}/${action}/`, {
      method: "POST",
      body: JSON.stringify(rejection_reason ? { rejection_reason } : {}),
    }),

  consumables: () => request<Paginated<Consumable>>("/consumables/"),
  createConsumable: (payload: Record<string, unknown>) =>
    request<Consumable>("/consumables/", { method: "POST", body: JSON.stringify(payload) }),
  adjustConsumable: (id: number, delta: number) =>
    request<Consumable>(`/consumables/${id}/adjust/`, {
      method: "POST",
      body: JSON.stringify({ delta }),
    }),

  notifications: () => request<Paginated<NotificationItem>>("/notifications/"),
  markNotificationRead: (id: number) =>
    request<NotificationItem>(`/notifications/${id}/read/`, { method: "POST", body: "{}" }),
  markAllNotificationsRead: () =>
    request<{ updated: number }>("/notifications/mark-all-read/", { method: "POST", body: "{}" }),

  maintenanceOverview: () => request<MaintenanceOverview>("/maintenance/overview/"),
  reportsOverview: () => request<ReportsOverview>("/reports/overview/"),
  activityLogs: (params: { search?: string; action?: string; date_from?: string; date_to?: string } = {}) => {
    const query = new URLSearchParams();
    Object.entries(params).forEach(([key, value]) => value && query.set(key, value));
    return request<Paginated<AssetLogItem>>(`/asset-logs/${query.size ? `?${query.toString()}` : ""}`);
  },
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
      if (!controller.signal.aborted) onStatus?.(false);
    } catch {
      if (!controller.signal.aborted) onStatus?.(false);
    }
  };
  void run();
  return () => controller.abort();
}
