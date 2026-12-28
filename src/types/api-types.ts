/**
 * Shared TypeScript types for the AssetTracker-for-RSP API client.
 * Mapped from the Django models defined in assets/models.py.
 */

// ---------------------------------------------------
// General API response shape
// ---------------------------------------------------
export interface ApiError {
  message: string;
  code?: string;
  details?: unknown;
}

export interface BaseResponse<T> {
  success: boolean;
  data?: T;
  error?: ApiError;
}

// ---------------------------------------------------
// Departments
// ---------------------------------------------------
export interface Department {
  id: number;
  name: string;
}

// ---------------------------------------------------
// EmployeeProfile
// ---------------------------------------------------
export interface EmployeeProfile {
  id: number;
  employee_id: string;
  user?: {
    id: number;
    username: string;
    first_name?: string;
    last_name?: string;
    email?: string;
  };
  department?: Department;
  role: 'ADMIN' | 'STAFF' | 'VIEWER';
  phone?: string;
  profile_photo?: string; // URL path
}

// ---------------------------------------------------
// Asset
// ---------------------------------------------------
export interface Asset {
  id: number;
  asset_id: string;             // e.g. RSP-ABCD1234
  name: string;
  category: 'MACHINERY' | 'IT_EQUIPMENT' | 'TOOL' | 'FURNITURE' | 'OTHER';
  department?: Department;
  purchase_date?: string;      // ISO date string, nullable
  status: 'IN_USE' | 'MAINTENANCE' | 'RETIRED' | 'TRANSFERRED';
  location?: string;
  qr_code?: string;            // URL relative to media root
  barcode?: string;            // URL relative to media root
  next_maintenance_date?: string; // ISO date string, nullable
  maintenance_notes?: string;
  created_at?: string;         // ISO datetime
  updated_at?: string;         // ISO datetime
  is_deleted?: boolean;
  deleted_at?: string;         // ISO datetime, nullable
  deleted_by?: string;         // username or id
  purchase_cost?: number;      // in © or base currency
  useful_life_years?: number;
  salvage_value_pct?: number;
  warranty_expiry_date?: string; // ISO date string, nullable
}

// ---------------------------------------------------
// AssetLog
// ---------------------------------------------------
export interface AssetLog {
  id: number;
  asset_id: number;
  action: 'CREATED' | 'STATUS_CHANGE' | 'LOCATION_CHANGE' | 'DEPARTMENT_TRANSFER' | 'MAINTENANCE_SCHEDULED';
  remarks?: string;
  performed_by?: EmployeeProfile; // or a minimal user obj
  timestamp: string;               // ISO datetime
}

// ---------------------------------------------------
// TransferRequest
// ---------------------------------------------------
export interface TransferRequest {
  id: number;
  asset_id: number;
  from_department?: Department;
  to_department?: Department;
  requested_by?: EmployeeProfile;
  reason: string;
  status: 'PENDING' | 'APPROVED' | 'REJECTED';
  requested_at: string;            // ISO datetime
  resolved_at?: string;            // ISO datetime, nullable
  resolved_by?: EmployeeProfile;   // nullable
  rejection_reason?: string;       // nullable
}

// ---------------------------------------------------
// Consumable
// ---------------------------------------------------
export interface Consumable {
  id: number;
  name: string;
  department?: Department;
  location?: string;
  unit: 'PCS' | 'BOX' | 'SET' | 'L' | 'KG' | 'M' | 'ROLL';
  quantity_on_hand: number;
  reorder_threshold: number;
  unit_cost?: number;            // nullable
  notes?: string;
  created_at?: string;           // ISO datetime
  updated_at?: string;           // ISO datetime
  is_low_stock: boolean;         // computed property from model
}

// ---------------------------------------------------
// Notification
// ---------------------------------------------------
export interface Notification {
  id: number;
  recipient?: EmployeeProfile;     // nullable for broadcast
  category: 'MAINTENANCE_OVERDUE' | 'WARRANTY_EXPIRING' | 'LOW_STOCK' | 'SYSTEM';
  title: string;
  message: string;
  asset?: Asset;                   // nullable
  consumable?: Consumable;         // nullable
  is_read: boolean;
  created_at: string;              // ISO datetime
}

// ---------------------------------------------------
// LoginOTP
// ---------------------------------------------------
export interface LoginOTP {
  id: number;
  user?: EmployeeProfile;          // nullable maybe
  code_hash: string;               // hashed 6-digit code
  created_at: string;              // ISO datetime
  expires_at: string;              // ISO datetime
  is_used: boolean;
  attempts: number;
}
