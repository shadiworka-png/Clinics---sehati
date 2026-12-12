export type Me = {
  id: number;
  phone: string;
  full_name: string;
  is_platform_admin: boolean;
  has_totp: boolean;
  terms_version_accepted: string;
  terms_current: boolean;
  record_consent_current: boolean;
};

export type LegalSection = { heading: string; body: string[] };
export type LegalDoc = { title: string; sections: LegalSection[] };
export type Legal = {
  terms_version: string;
  record_consent_version: string;
  draft: boolean;
  terms: LegalDoc;
  privacy: LegalDoc;
  record_consent: LegalDoc;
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

export type MyFacility = Facility & { roles: Role[]; doctor_id?: number };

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

// --- Phase 4: medical record ----------------------------------------------------------------

export type Person = { id: number; full_name: string };
export type Icd10 = { id: number; code: string; label_ar: string; label_en: string };
export type DiagnosisRow = {
  code: string;
  label_ar: string;
  label_en: string;
  is_primary: boolean;
  note: string;
};
export type AddendumRow = { id: number; text: string; doctor: Person | null; created_at: string };
export type VisitRow = {
  id: number;
  visit_date: string;
  facility: Named;
  doctor: Person | null;
  complaint: string;
  examination: string;
  plan: string;
  follow_up_date: string | null;
  diagnoses: DiagnosisRow[];
  addenda: AddendumRow[];
  created_at: string;
  updated_at: string;
  edited: boolean;
  editable: boolean;
};
export type MedicalProfile = {
  blood_type: string;
  chronic_conditions: string;
  allergies: string;
  medications: string;
  updated_at?: string | null;
};
export type AccessLevel = "none" | "facility" | "full" | "emergency";
export type DoctorRecord = {
  patient: { id: number; full_name: string; date_of_birth: string; sex: "male" | "female" };
  level: AccessLevel;
  can_write: boolean;
  profile: MedicalProfile | null;
  visits: VisitRow[];
  lab_orders: LabOrder[];
  prescriptions: Prescription[];
};
export type RecordAccess = {
  level: AccessLevel;
  can_write: boolean;
  consent: Consent | null;
  emergency_until: string | null;
  pending_request: { id: number; expires_at: string; sms: boolean } | null;
};
export type AttachmentRow = {
  id: number;
  title: string;
  content_type: string;
  size: number;
  visit: number | null;
  facility: Named | null;
  by_patient: boolean;
  uploaded_by: string;
  created_at: string;
};
export type Consent = {
  id: number;
  patient: Person;
  facility: Named;
  doctor: Person | null;
  method: "app" | "web" | "sms";
  starts_at: string;
  ends_at: string | null;
  revoked_at: string | null;
  active: boolean;
};
export type ConsentRequestRow = {
  id: number;
  patient: Person;
  facility: Named;
  doctor: Person | null;
  scope: "facility" | "doctor";
  duration: "until_revoked" | "visit";
  status: string;
  expires_at: string;
  created_at: string;
};
export type MyRecord = {
  patient: Person;
  profile: MedicalProfile;
  visits: VisitRow[];
  lab_orders: LabOrder[];
  prescriptions: Prescription[];
};
export type AccessLogRow = {
  id: number;
  at: string;
  event: string;
  label: string;
  who: string;
  facility: string | null;
  emergency: boolean;
  by_sms_code: boolean;
};
export type EmergencyRow = {
  id: number;
  patient?: number;
  facility?: Named;
  doctor: Person | null;
  reason?: string;
  starts_at: string;
  ends_at?: string;
  review: "pending" | "justified" | "not_justified";
  review_note: string;
  reviewed_by?: string | null;
  reviewed_at: string | null;
};
export type VisitTemplate = {
  id: number;
  name: string;
  complaint: string;
  examination: string;
  plan: string;
};

// Phase 5: labs.
export type LabTest = {
  id: number;
  code: string;
  name_ar: string;
  name_en?: string;
  sample: string;
  unit: string;
  result_kind: "number" | "text" | "file";
  low: string | null;
  high: string | null;
  normal_text: string;
};
export type LabStatus =
  "ordered" | "received" | "sample_taken" | "in_progress" | "ready" | "cancelled" | "expired";
export type LabOrderItem = {
  id: number;
  test: LabTest;
  price: string | null;
  value: string | null;
  flag: "low" | "normal" | "high" | "" | null;
};
export type LabOrder = {
  id: number;
  code: string;
  status: LabStatus;
  status_label: string;
  priority: "routine" | "urgent";
  note: string;
  patient: { id: number; full_name: string; sex: "male" | "female"; age: number };
  doctor: { id: number; full_name: string };
  facility: { id: number; name: string };
  lab: { id: number; name: string; phone: string; address: string } | null;
  items: LabOrderItem[];
  total: number | null;
  report: number | null;
  created_at: string;
  expires_at: string;
  received_at: string | null;
  ready_at: string | null;
  corrected_at: string | null;
  events: { status: LabStatus; kind: string; note: string; at: string }[];
};
export type LabChoice = {
  id: number;
  name: string;
  district: string;
  address: string;
  phone: string;
  total: number;
  turnaround_hours: number;
};
export type LabOffer = {
  id: number;
  test: LabTest;
  price: string;
  turnaround_hours: number;
  is_available: boolean;
};

// Phase 6: prescriptions and pharmacies.
export type Drug = {
  id: number;
  code: string;
  generic_name: string;
  name_ar: string;
  form: string;
  strength: string;
  brands?: string;
  is_active?: boolean;
  controlled?: boolean;
};
export type StockStatus = "available" | "limited" | "unavailable";
export type StockRow = {
  id: number;
  drug: Drug;
  status: StockStatus;
  status_label: string;
  updated_at: string;
};
export type StockUploadResult = {
  updated: number;
  errors: { row: number; code: string; error: string }[];
};
export type RxStatus = "active" | "partly_dispensed" | "dispensed" | "cancelled" | "expired";
export type RxItem = {
  id: number;
  drug: Drug;
  dose: string;
  frequency: string;
  duration: string;
  quantity: number;
  instructions: string;
  dispensed: number;
  due: number;
};
export type RxItemInput = {
  drug: number;
  dose: string;
  frequency: string;
  duration: string;
  quantity: number;
  instructions: string;
};
export type DispenseRow = {
  id: number;
  pharmacy: { id: number; name: string; phone: string };
  pharmacist: string;
  at: string;
  note: string;
  lines: { item: number; quantity: number }[];
};
export type Prescription = {
  id: number;
  code: string;
  status: RxStatus;
  status_label: string;
  note: string;
  patient: { id: number; full_name: string; sex: "male" | "female"; age: number };
  doctor: { id: number; full_name: string };
  facility: { id: number; name: string };
  items: RxItem[];
  dispenses: DispenseRow[];
  issued_at: string;
  valid_until: string;
};
export type PharmacyChoice = {
  id: number;
  name: string;
  district: string;
  address: string;
  phone: string;
  available: number[];
  limited: number[];
  missing: number[];
  updated_at: string;
};
export type RxTemplate = {
  id: number;
  name: string;
  items: RxItemInput[];
  drugs: Drug[];
  created_at: string;
};

// --- Phase 7: billing ---------------------------------------------------------------------

export type InvoiceStatus = "draft" | "issued" | "partly_paid" | "paid" | "void";

export type InvoiceLine = {
  id: number;
  description: string;
  quantity: number;
  unit_price: number;
  total: number;
  service: number | null;
  is_platform_fee: boolean;
};

export type Payment = {
  id: number;
  amount: number;
  method: "cash" | "wallet";
  method_label: string;
  status: "pending" | "succeeded" | "failed";
  status_label: string;
  provider: string;
  reference: string;
  receipt_number: string;
  note: string;
  received_by: string | null;
  created_at: string;
  completed_at: string | null;
};

export type Invoice = {
  id: number;
  number: string;
  status: InvoiceStatus;
  status_label: string;
  facility: {
    id: number;
    name: string;
    kind: FacilityKind;
    address: string;
    phone: string;
    district: string;
  };
  patient: number | null;
  customer_name: string;
  customer_phone: string;
  appointment: number | null;
  lab_order: number | null;
  lines: InvoiceLine[];
  total: number;
  paid: number;
  balance: number;
  payments: Payment[];
  created_at: string;
  issued_at: string | null;
  void_reason: string;
};

export type DraftLine = {
  service?: number | null;
  description?: string;
  quantity: number;
  unit_price?: number | null;
};

export type WalletStart = Payment & { mock_confirm: boolean };

export type Plan = {
  id: number;
  name: string;
  monthly_price: number;
  max_doctors: number;
  max_staff: number;
  is_active: boolean;
};

export type Subscription = {
  id: number;
  facility: number;
  facility_name: string;
  plan: number;
  plan_name: string;
  starts_on: string;
  ends_on: string;
  monthly_price: number;
  note: string;
  created_at: string;
};

export type Money = {
  total: number;
  cash: number;
  wallet: number;
  by_day: { day: string; amount: number }[];
};

export type FacilityReport = {
  facility: { id: number; name: string; kind: FacilityKind };
  from: string;
  to: string;
  appointments: {
    total: number;
    done: number;
    no_show: number;
    cancelled: number;
    average_wait_minutes: number | null;
  };
  invoices: { issued: number; void: number; billed: number; outstanding: number };
  payments: Money;
  lab_orders: { ordered: number; received: number };
  prescriptions: { issued: number; dispensed: number };
  platform_fees: PlatformFees;
};

export type PlatformFees = {
  total: number;
  collected: number;
  from_patients: number;
  from_facility: number;
};

export type ServiceType = "booking" | "clinic_service" | "lab" | "pharmacy";
export type BorneBy = "facility" | "patient";

export type CommissionRule = {
  id: number;
  facility: number | null;
  facility_name: string | null;
  service_type: ServiceType;
  service_type_label: string;
  percent: number;
  fixed_fee: number;
  max_fee: number | null;
  borne_by: BorneBy;
  borne_by_label: string;
  effective_from: string;
  ends_on: string | null;
  state: "active" | "upcoming" | "ended";
  note: string;
  created_by_name: string;
  created_at: string;
};

export type EffectiveCommission = {
  service_type: ServiceType;
  label: string;
  source: "facility" | "default" | "none";
  rule: CommissionRule | null;
};

export type CommissionBucket = {
  invoices: number;
  billed: number;
  commission: number;
  collected: number;
};

export type CommissionReport = {
  from: string;
  to: string;
  totals: CommissionBucket & { from_patients: number; from_facility: number };
  by_service: (CommissionBucket & { service_type: ServiceType; label: string })[];
  by_facility: (CommissionBucket & { id: number; name: string; kind: FacilityKind })[];
  by_month: (CommissionBucket & { month: string })[];
};

export type AdminReport = {
  from: string;
  to: string;
  facilities: Partial<Record<FacilityKind, Partial<Record<FacilityStatus, number>>>>;
  users: number;
  patients: number;
  appointments: number;
  subscriptions: { active: number; monthly_total: number; without: number };
  payments: Money;
};

export type HealthStatRow = {
  district: string;
  month: string;
  code: string;
  label: string;
  patients: number;
};

export type SettlementPeriod = "weekly" | "monthly" | "quarterly" | "manual";
export type SettlementMethod = "cash" | "bank_transfer" | "wallet" | "remittance" | "offset";

export type SettlementTerms = {
  period: SettlementPeriod;
  period_label: string;
  method: SettlementMethod;
  method_label: string;
  due_days: number;
  payment_details: string;
  note: string;
  updated_at?: string;
};

export type SettlementPayment = {
  id: number;
  amount: number;
  method: SettlementMethod;
  method_label: string;
  reference: string;
  paid_on: string;
  note: string;
  recorded_by: string;
  created_at: string;
};

export type SettlementStatement = {
  id: number;
  number: string;
  facility: number;
  facility_name: string;
  period_start: string;
  period_end: string;
  invoices: number;
  billed: number;
  amount: number;
  paid: number;
  balance: number;
  status: "open" | "partly_paid" | "paid";
  status_label: string;
  method: SettlementMethod;
  method_label: string;
  due_on: string;
  overdue: boolean;
  payments: SettlementPayment[];
  created_at: string;
};

export type SettlementOverviewRow = {
  facility: { id: number; name: string; kind: FacilityKind };
  terms: SettlementTerms & { agreed: boolean };
  unbilled: number;
  owed: number;
  open_statements: number;
  overdue: number;
};
