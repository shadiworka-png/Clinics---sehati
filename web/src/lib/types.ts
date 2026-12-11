export type Me = {
  id: number;
  phone: string;
  full_name: string;
  is_platform_admin: boolean;
  has_totp: boolean;
};

export type FacilityStatus = "pending" | "needs_info" | "approved" | "rejected" | "suspended";
export type FacilityKind = "clinic" | "lab" | "pharmacy";
export type Role = "owner" | "receptionist" | "doctor" | "lab_staff" | "pharmacist";

export type Review = { id: number; decision: string; message: string; created_at: string };

export type Facility = {
  id: number;
  kind: FacilityKind;
  name: string;
  district: number;
  district_name: string;
  address: string;
  phone: string;
  description: string;
  status: FacilityStatus;
  created_at: string;
  approved_at: string | null;
  latest_review: Review | null;
};

export type MyFacility = Facility & { roles: Role[] };

export type License = {
  id: number;
  original_name: string;
  content_type: string;
  size: number;
  uploaded_at: string;
};

export type AdminFacility = Facility & {
  licenses: License[];
  reviews: Review[];
  owner_phone: string;
  owner_name: string;
};

export type Named = { id: number; name: string };
export type StaffMember = {
  id: number;
  user: number;
  phone: string;
  full_name: string;
  role: Role;
  is_active: boolean;
};
export type Slot = { weekday: number; start_time: string; end_time: string };
export type DoctorEntry = {
  id: number;
  phone: string;
  full_name: string;
  license_number: string;
  bio: string;
  specialties: Named[];
  working_hours: Slot[];
};
export type Service = {
  id: number;
  name: string;
  specialty: number | null;
  price_yer: number;
  duration_minutes: number;
  is_active: boolean;
};
export type Page<T> = { count: number; next: string | null; previous: string | null; results: T[] };
