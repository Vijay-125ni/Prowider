export type UserRole = "customer" | "provider" | "admin";

export interface ProviderProfile {
  id: string;
  user_id: string;
  provider_code: string;
  business_name: string;
  owner_name: string;
  phone_number: string;
  city: string;
  business_info: string;
  is_active: boolean;
  approval_status: "approved" | "pending" | "rejected";
  monthly_quota: number;
}

export interface AuthUser {
  id: string;
  full_name: string;
  email: string;
  phone_number: string;
  role: UserRole;
  account_status: string;
  email_verified: boolean;
  provider_profile?: ProviderProfile | null;
  created_at?: string | null;
  last_login_at?: string | null;
}

export interface ServiceItem {
  id: string;
  code: string;
  name: string;
  slug: string;
  description: string;
  icon: string;
  required_providers: number;
  is_active: boolean;
  mapped_provider_count?: number;
  mandatory_providers?: Array<{
    provider_id: string;
    provider_code: string;
    business_name: string;
    is_active: boolean;
  }>;
  optional_providers?: Array<{
    provider_id: string;
    provider_code: string;
    business_name: string;
    is_active: boolean;
  }>;
  total_enquiries?: number;
  rotation?: {
    last_provider_code: string | null;
    cursor_index: number;
    round_count: number;
  };
}

export interface NotificationItem {
  id: string;
  recipient_user_id: string;
  recipient_role: string;
  title: string;
  message: string;
  category: string;
  enquiry_id?: string | null;
  enquiry_reference?: string | null;
  is_read: boolean;
  read_at?: string | null;
  delivery_status: "pending" | "delivered" | "failed";
  retry_count: number;
  last_error?: string | null;
  created_at: string;
  recipient_email?: string;
  recipient_name?: string;
}

export function getDashboardPath(role: UserRole): string {
  switch (role) {
    case "customer":
      return "/customer/dashboard";
    case "provider":
      return "/provider/dashboard";
    case "admin":
      return "/admin/dashboard";
  }
}

export function formatDateTime(iso?: string | null): string {
  if (!iso) return "—";
  try {
    return new Intl.DateTimeFormat("en-IN", {
      day: "2-digit",
      month: "short",
      year: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    }).format(new Date(iso));
  } catch {
    return iso;
  }
}

export function formatCurrency(amount: number, currency = "INR"): string {
  try {
    return new Intl.NumberFormat("en-IN", {
      style: "currency",
      currency,
      maximumFractionDigits: 0,
    }).format(amount);
  } catch {
    return `${currency} ${amount}`;
  }
}
