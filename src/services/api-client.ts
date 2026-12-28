/**
 * API client for AssetTracker-for-RSP.
 * Uses fetch with a base URL from the environment variable VITE_API_BASE_URL.
 * All endpoints are prefixed with /api/v1/.
 *
 * This file should be placed in a TypeScript/React project that has the
 * Django backend serving JSON at /api/v1/... (or you can adapt the URLs
 * to match your actual API implementation.)
 */

// ---------------------------------------------------
// Imports & base URL
// ---------------------------------------------------
const BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api/v1';

export type Method = 'GET' | 'POST' | 'PUT' | 'DELETE';

// ---------------------------------------------------
// Generic fetch helper
// ---------------------------------------------------
async function fetchApi<T>(path: string, options: RequestInit = {}): Promise<BaseResponse<T>> {
  const url = new URL(path, BASE_URL).toString();
  const response = await fetch(url, {
    headers: {
      'Content-Type': 'application/json',
      ...(options.headers ?? {}),
    },
    ...options,
  });

  const data = (await response.json()) as any;

  if (!response.ok) {
    const err: ApiError = {
      message: data.detail || response.statusText || 'Request failed',
      code: response.status.toString(),
      details: data,
    };
    return { success: false, error: err };
  }

  return { success: true, data: data as T };
}

// ---------------------------------------------------
// Auth
// ---------------------------------------------------

export interface LoginRequest {
  employee_id: string;
  password: string;
  remember_me?: boolean;
}

export interface LoginResponse {
  access: string;
  refresh: string;
  user: EmployeeProfile;
}

export const auth = {
  login: (req: LoginRequest): Promise<BaseResponse<LoginResponse>> =>
    fetchApi<LoginResponse>('/auth/login', {
      method: 'POST',
      body: JSON.stringify(req),
    }),

  logout: (): Promise<BaseResponse<void>> =>
    fetchApi('/auth/logout', { method: 'POST' }),

  verifyOtp: (code: string): Promise<BaseResponse<EmployeeProfile>> =>
    fetchApi('/auth/verify-otp', {
      method: 'POST',
      body: JSON.stringify({ code }),
    }),

  resendOtp: (): Promise<BaseResponse<{ code: string }>> =>
    fetchApi('/auth/resend-otp', {
      method: 'POST',
    }),

  register: (req: {
    employee_id: string;
    password: string;
    first_name?: string;
    last_name?: string;
    email: string;
    department?: number; // Department id
    phone?: string;
    role?: string;
  }): Promise<BaseResponse<LoginResponse>> =>
    fetchApi('/auth/register', {
      method: 'POST',
      body: JSON.stringify(req),
    }),
};

// ---------------------------------------------------
// Assets
// ---------------------------------------------------

export interface AssetQuery {
  q?: string;
  status?: string;
  department?: number;
  page?: number;
  pageSize?: number;
}

export interface AssetListResponse {
  count: number;
  next: string | null;
  previous: string | null;
  results: Asset[];
}

export const assets = {
  list: (params: AssetQuery = {}): Promise<BaseResponse<AssetListResponse>> =>
    fetchApi('/assets/', {
      method: 'GET',
      // query params can be appended manually or via URLSearchParams
    }),

  create: (asset: Omit<Asset, 'id' | 'asset_id' | 'created_at' | 'updated_at' | 'is_deleted' | 'deleted_at' | 'deleted_by'>): Promise<BaseResponse<Asset>> =>
    fetchApi('/assets/', {
      method: 'POST',
      body: JSON.stringify(asset),
    }),

  detail: (assetId: string | number): Promise<BaseResponse<Asset>> =>
    fetchApi(/assets//, {
      method: 'GET',
    }),

  update: (assetId: string | number, data: Partial<Asset>): Promise<BaseResponse<Asset>> =>
    fetchApi(/assets//, {
      method: 'PUT',
      body: JSON.stringify(data),
    }),

  delete: (assetId: string | number): Promise<BaseResponse<Asset>> =>
    fetchApi(/assets//, {
      method: 'DELETE',
    }),

  export: (format: 'pdf' | 'csv' | 'xlsx'): Promise<BaseResponse<Blob>> =>
    fetchApi(/assets/export?format=, {
      method: 'GET',
      // response type blob for file download
      responseType: 'blob' as RequestResponseType,
    }),
};

// ---------------------------------------------------
// Transfer Requests
// ---------------------------------------------------

export interface TransferRequestCreate {
  asset_id: number | string;
  to_department: number | string;
  reason: string;
}

export interface TransferRequestListItem {
  id: number;
  asset_id: number;
  from_department?: Department;
  to_department?: Department;
  status: string;
  requested_at: string;
  resolved_at?: string;
}

export const transferRequests = {
  create: (data: TransferRequestCreate): Promise<BaseResponse<TransferRequestListItem>> =>
    fetchApi('/transfer-requests/', {
      method: 'POST',
      body: JSON.stringify(data),
    }),

  list: (): Promise<BaseResponse<TransferRequestListItem[]>> =>
    fetchApi('/transfer-requests/', {
      method: 'GET',
    }),

  resolve: (pk: number | string, action: 'approve' | 'reject', rejectionReason?: string): Promise<BaseResponse<TransferRequestListItem>> =>
    fetchApi(/transfer-requests//resolve/, {
      method: 'POST',
      body: JSON.stringify({ action, rejection_reason: rejectionReason || '' }),
    }),
};

// ---------------------------------------------------
// Maintenance
// ---------------------------------------------------

export interface MaintenanceListItem {
  id: number;
  asset_id: number;
  asset_name: string;
  next_maintenance_date: string;
  status: string;
}

export const maintenance = {
  list: (): Promise<BaseResponse<MaintenanceListItem[]>> =>
    fetchApi('/maintenance/', {
      method: 'GET',
    }),

  updateStatus: (assetId: number | string, status: string): Promise<BaseResponse<Asset>> =>
    fetchApi(/assets//, {
      method: 'PATCH',
      body: JSON.stringify({ status }),
    }),
};

// ---------------------------------------------------
// Warranties
// ---------------------------------------------------

export interface WarrantyCheckResult {
  assetId: number | string;
  warrantyExpiryDate: string;
  isExpired: boolean;
  daysUntilExpiry: number;
}

export const warranties = {
  list: (): Promise<BaseResponse<Asset[]>> =>
    fetchApi('/warranties/', {
      method: 'GET',
      // backend can filter by warranty_expiry_date
    }),

  checkExpiry: (assetId: number | string): Promise<BaseResponse<WarrantyCheckResult>> =>
    fetchApi(/warranties//check/, {
      method: 'GET',
    }),
};

// ---------------------------------------------------
// Notifications
// ---------------------------------------------------

export interface NotificationListItem {
  id: number;
  category: string;
  title: string;
  message: string;
  is_read: boolean;
  created_at: string;
  asset?: Asset;
  consumable?: Consumable;
}

export const notifications = {
  list: (): Promise<BaseResponse<NotificationListItem[]>> =>
    fetchApi('/notifications/', {
      method: 'GET',
    }),

  markRead: (pk: number | string): Promise<BaseResponse<NotificationListItem>> =>
    fetchApi(/notifications//read/, {
      method: 'POST',
    }),
};

// ---------------------------------------------------
// Consumables
// ---------------------------------------------------

export interface ConsumableQuery {
  q?: string;
  lowOnly?: boolean;
  page?: number;
  pageSize?: number;
}

export interface ConsumableListResponse {
  count: number;
  next: string | null;
  previous: string | null;
  results: Consumable[];
}

export const consumables = {
  list: (params: ConsumableQuery = {}): Promise<BaseResponse<ConsumableListResponse>> =>
    fetchApi('/consumables/', {
      method: 'GET',
    }),

  add: (data: Omit<Consumable, 'id' | 'created_at' | 'updated_at'>): Promise<BaseResponse<Consumable>> =>
    fetchApi('/consumables/', {
      method: 'POST',
      body: JSON.stringify(data),
    }),

  adjust: (pk: number | string, delta: number): Promise<BaseResponse<Consumable>> =>
    fetchApi(/consumables//adjust/, {
      method: 'POST',
      body: JSON.stringify({ delta }),
    }),
};
