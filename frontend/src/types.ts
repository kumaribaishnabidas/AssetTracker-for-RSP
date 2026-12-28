export interface AuthUser {
  user_id: number;
  username: string;
  email: string;
  employee_id: string | null;
  role: "ADMIN" | "STAFF" | "VIEWER" | null;
  token: string;
}

export interface Paginated<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

export interface Department {
  id: number;
  name: string;
  asset_count?: number;
}

export interface Asset {
  asset_id: string;
  name: string;
  category: string;
  category_display: string;
  department: number | null;
  department_name: string | null;
  purchase_date: string | null;
  status: "IN_USE" | "MAINTENANCE" | "RETIRED" | "TRANSFERRED";
  status_display: string;
  location: string;
  next_maintenance_date: string | null;
  warranty_expiry_date: string | null;
  purchase_cost: string | null;
  depreciated_value: number | null;
  maintenance_notes: string;
  is_maintenance_overdue: boolean;
  maintenance_due_soon: boolean;
  is_warranty_expired: boolean;
  warranty_expiring_soon: boolean;
  created_at: string;
}

export interface TransferRequest {
  id: number;
  asset: string;
  asset_name: string;
  asset_code: string;
  from_department: number | null;
  from_department_name: string | null;
  to_department: number | null;
  to_department_name: string | null;
  requested_by_name: string | null;
  reason: string;
  status: "PENDING" | "APPROVED" | "REJECTED";
  requested_at: string;
  resolved_at: string | null;
  rejection_reason: string;
}

export interface Consumable {
  id: number;
  name: string;
  department: number | null;
  department_name: string | null;
  location: string;
  unit: string;
  unit_display: string;
  quantity_on_hand: string;
  reorder_threshold: string;
  is_low_stock: boolean;
  unit_cost: string | null;
  notes: string;
}

export interface NotificationItem {
  id: number;
  category: string;
  category_display: string;
  title: string;
  message: string;
  asset_name: string | null;
  consumable_name: string | null;
  is_read: boolean;
  created_at: string;
}

export interface DashboardStats {
  total_assets: number;
  by_status: {
    IN_USE: number;
    MAINTENANCE: number;
    RETIRED: number;
    TRANSFERRED: number;
  };
  total_purchase_value: number;
  maintenance_overdue: number;
  warranty_expiring_soon: number;
  low_stock_consumables: number;
  unread_notifications: number;
  generated_at: string;
}

export interface RealtimeSnapshot {
  type: string;
  timestamp: string;
  total_assets: number;
  assets_in_maintenance: number;
  maintenance_overdue: number;
  low_stock_consumables: number;
  pending_transfers: number;
  unread_notifications: number;
  recent_activity: Array<{
    id: number;
    asset__asset_id: string;
    asset__name: string;
    action: string;
    remarks: string;
    timestamp: string | null;
  }>;
  latest_notifications: Array<{
    id: number;
    category: string;
    title: string;
    message: string;
    created_at: string | null;
  }>;
}
