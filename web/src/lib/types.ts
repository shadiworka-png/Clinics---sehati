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

// --- Phase 2: search, booking, queue ---------------------------------------------------------

export type FacilityBrief = {
  id: number;
  kind: FacilityKind;
  name: string;
  district: number;
  district_name: string;
  address: string;
  landmark: string;
};

export type PublicService = {
  id: number;
  name: string;
  price_yer: number;
  duration_minutes: number;
};

export type DoctorCard = {
  id: number;
  full_name: string;
  specialties: Named[];
  facility: FacilityBrief;
  working_hours: Slot[];
};

export type QueueStatus = "open" | "paused" | "closed";

export type DoctorProfile = DoctorCard & {
  bio: string;
  services: PublicService[];
  facility_phone: string;
  today: {
    date: string;
    works_today: boolean;
    remote_queue: boolean;
    queue_id: number | null;
    queue_status: QueueStatus;
    waiting: number;
    serving_number: number | null;
  };
};

export type FacilityProfile = FacilityBrief & {
  phone: string;
  description: string;
  services: PublicService[];
  doctors: { id: number; full_name: string; specialties: Named[] }[];
};

export type TimeSlot = { start: string; end: string; available: boolean };
export type SlotDay = { date: string; minutes: number; slots: TimeSlot[] };

export type AppointmentStatus =
  "booked" | "checked_in" | "called" | "in_consultation" | "done" | "cancelled" | "no_show";

export type Appointment = {
  id: number;
  kind: "scheduled" | "queue";
  status: AppointmentStatus;
  date: string;
  slot_start: string | null;
  slot_end: string | null;
  queue_number: number | null;
  source: string;
  patient: { id: number; full_name: string };
  doctor: { id: number; full_name: string };
  facility: { id: number; name: string; address: string; landmark: string };
  service: { id: number; name: string; price_yer: number } | null;
  can_cancel: boolean;
  created_at: string;
  cancelled_at: string | null;
};

export type Position = {
  queue_status: QueueStatus;
  status: AppointmentStatus;
  queue_number: number | null;
  serving_number: number | null;
  ahead: number | null;
  wait_min: number | null;
  wait_max: number | null;
};

export type Patient = {
  id: number;
  full_name: string;
  date_of_birth: string;
  sex: "male" | "female";
  phone: string;
  relationship: string;
  created_at: string;
};
