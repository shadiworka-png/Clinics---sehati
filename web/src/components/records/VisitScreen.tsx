"use client";

import { useTranslations } from "next-intl";
import { useId, useState, type FormEvent, type TextareaHTMLAttributes } from "react";
import { Alert, Button, Card, SelectField, TextField } from "@/components/ui";
import { api, ApiError } from "@/lib/client";
import { addDays, todayInAden } from "@/lib/format";
import { useApi } from "@/lib/hooks/useApi";
import type {
  AttachmentRow,
  DoctorRecord,
  Icd10,
  MedicalProfile,
  RecordAccess,
  VisitRow,
  VisitTemplate,
} from "@/lib/types";
import { LabOrderCard } from "@/components/labs/LabOrderCard";
import { LabOrderForm } from "@/components/labs/LabOrderForm";
import { PrescriptionCard, isOpen } from "@/components/pharmacy/PrescriptionCard";
import { PrescriptionForm } from "@/components/pharmacy/PrescriptionForm";
import { AttachmentList } from "./AttachmentList";
import { Icd10Picker } from "./Icd10Picker";
import { ProfileSummary } from "./ProfileSummary";
import { VisitCard } from "./VisitCard";

function TextArea({
  label,
  ...rest
}: TextareaHTMLAttributes<HTMLTextAreaElement> & { label: string }) {
  const id = useId();
  return (
    <label htmlFor={id} className="block">
      <span className="font-medium">{label}</span>
      <textarea
        id={id}
        rows={3}
        className="mt-1 block w-full rounded-xl border border-line bg-surface px-3 py-2 text-base focus:border-brand-500"
        {...rest}
      />
    </label>
  );
}

function errorText(e: unknown, fallback: string): string {
  return (e instanceof ApiError && e.firstMessage) || fallback;
}

function ageYears(dob: string): number {
  const today = todayInAden();
  const years = Number(today.slice(0, 4)) - Number(dob.slice(0, 4));
  return today.slice(5) < dob.slice(5) ? years - 1 : years;
}

type Picked = { code: string; label_ar: string; is_primary: boolean; note: string };
type Draft = {
  complaint: string;
  examination: string;
  plan: string;
  follow_up_date: string;
  diagnoses: Picked[];
};
const emptyDraft: Draft = {
  complaint: "",
  examination: "",
  plan: "",
  follow_up_date: "",
  diagnoses: [],
};

function draftFrom(v: VisitRow): Draft {
  return {
    complaint: v.complaint,
    examination: v.examination,
    plan: v.plan,
    follow_up_date: v.follow_up_date ?? "",
    diagnoses: v.diagnoses.map((d) => ({
      code: d.code,
      label_ar: d.label_ar,
      is_primary: d.is_primary,
      note: d.note,
    })),
  };
}

/** Consent request by SMS code, and emergency access. Shown until the doctor has full access. */
function AccessPanel({
  base,
  access,
  onChange,
}: {
  base: string;
  access: RecordAccess;
  onChange: () => void;
}) {
  const t = useTranslations("visit");
  const tc = useTranslations("common");
  const [scope, setScope] = useState<"facility" | "doctor">("facility");
  const [code, setCode] = useState("");
  const [reason, setReason] = useState("");
  const [sent, setSent] = useState<{ sms: boolean } | null>(access.pending_request);
  const [message, setMessage] = useState<{ tone: "info" | "error"; text: string } | null>(null);

  async function request() {
    try {
      const r = await api<{ sms: boolean }>(`${base}/consent-request`, {
        method: "POST",
        json: { scope },
      });
      setSent(r);
      setMessage(null);
    } catch (e) {
      setMessage({ tone: "error", text: errorText(e, tc("error")) });
    }
  }

  async function verify(e: FormEvent) {
    e.preventDefault();
    try {
      await api(`${base}/consent-request/verify`, { method: "POST", json: { code } });
      setMessage({ tone: "info", text: t("accessGranted") });
      onChange();
    } catch (err) {
      setMessage({ tone: "error", text: errorText(err, tc("error")) });
    }
  }

  async function emergency(e: FormEvent) {
    e.preventDefault();
    try {
      await api(`${base}/emergency-access`, { method: "POST", json: { reason } });
      onChange();
    } catch (err) {
      setMessage({ tone: "error", text: errorText(err, tc("error")) });
    }
  }

  return (
    <Card className="space-y-4" data-testid="access-panel">
      <div className="space-y-2">
        <SelectField
          label={t("requestAccess")}
          value={scope}
          onChange={(e) => setScope(e.target.value as "facility" | "doctor")}
        >
          <option value="facility">{t("scopeFacility")}</option>
          <option value="doctor">{t("scopeDoctor")}</option>
        </SelectField>
        <Button onClick={request} data-testid="request-access">
          {t("requestAccess")}
        </Button>
      </div>
      {sent && (
        <form onSubmit={verify} className="space-y-2">
          <Alert>{sent.sms ? t("requestSent") : t("requestNoSms")}</Alert>
          {sent.sms && (
            <>
              <TextField
                label={t("code")}
                inputMode="numeric"
                autoComplete="one-time-code"
                maxLength={6}
                value={code}
                onChange={(e) => setCode(e.target.value.replace(/\D/g, ""))}
                dir="ltr"
              />
              <Button type="submit" disabled={code.length !== 6}>
                {t("verify")}
              </Button>
            </>
          )}
        </form>
      )}
      {access.level !== "emergency" && (
        <form onSubmit={emergency} className="space-y-2 border-t border-line pt-3">
          <p className="font-bold text-danger">{t("emergency")}</p>
          <p className="text-sm text-ink-muted">{t("emergencyHint")}</p>
          <TextArea
            label={t("emergencyReason")}
            value={reason}
            onChange={(e) => setReason(e.target.value)}
            minLength={10}
            required
          />
          <Button type="submit" variant="secondary" className="text-danger">
            {t("emergencyOpen")}
          </Button>
        </form>
      )}
      {message && <Alert tone={message.tone}>{message.text}</Alert>}
    </Card>
  );
}

function ProfileEditor({
  base,
  profile,
  onSaved,
}: {
  base: string;
  profile: MedicalProfile;
  onSaved: () => void;
}) {
  const t = useTranslations("record");
  const tv = useTranslations("visit");
  const tc = useTranslations("common");
  const [open, setOpen] = useState(false);
  const [value, setValue] = useState(profile);
  const [error, setError] = useState<string | null>(null);
  if (!open) {
    return (
      <Button variant="secondary" onClick={() => setOpen(true)}>
        {tv("editProfile")}
      </Button>
    );
  }
  async function save(e: FormEvent) {
    e.preventDefault();
    try {
      await api(`${base}/profile`, { method: "PUT", json: value });
      setOpen(false);
      onSaved();
    } catch (err) {
      setError(errorText(err, tc("error")));
    }
  }
  const set = (k: keyof MedicalProfile) => (e: { target: { value: string } }) =>
    setValue({ ...value, [k]: e.target.value });
  return (
    <form onSubmit={save} className="space-y-2" data-testid="profile-editor">
      <TextArea label={t("allergies")} value={value.allergies} onChange={set("allergies")} />
      <TextArea
        label={t("chronic")}
        value={value.chronic_conditions}
        onChange={set("chronic_conditions")}
      />
      <TextArea label={t("medications")} value={value.medications} onChange={set("medications")} />
      <SelectField label={t("bloodType")} value={value.blood_type} onChange={set("blood_type")}>
        <option value="">{t("unknown")}</option>
        {["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"].map((b) => (
          <option key={b} value={b}>
            {b}
          </option>
        ))}
      </SelectField>
      <div className="flex gap-2">
        <Button type="submit">{tc("save")}</Button>
        <Button variant="secondary" onClick={() => setOpen(false)}>
          {tc("cancel")}
        </Button>
      </div>
      {error && <Alert tone="error">{error}</Alert>}
    </form>
  );
}

function VisitForm({
  base,
  editing,
  onSaved,
}: {
  base: string;
  editing: VisitRow | null;
  onSaved: () => void;
}) {
  const t = useTranslations("visit");
  const tr = useTranslations("record");
  const tc = useTranslations("common");
  const templates = useApi<VisitTemplate[]>("me/visit-templates");
  const [draft, setDraft] = useState<Draft>(editing ? draftFrom(editing) : emptyDraft);
  const [finish, setFinish] = useState(true);
  const [templateName, setTemplateName] = useState("");
  const [message, setMessage] = useState<{ tone: "info" | "error"; text: string } | null>(null);
  const [busy, setBusy] = useState(false);

  const setText =
    (k: "complaint" | "examination" | "plan" | "follow_up_date") =>
    (e: { target: { value: string } }) =>
      setDraft({ ...draft, [k]: e.target.value });

  function applyTemplate(id: string) {
    const tpl = templates.data?.find((x) => x.id === Number(id));
    if (tpl) {
      setDraft({
        ...draft,
        complaint: tpl.complaint,
        examination: tpl.examination,
        plan: tpl.plan,
      });
    }
  }

  function pick(c: Icd10) {
    setDraft({
      ...draft,
      diagnoses: [
        ...draft.diagnoses,
        { code: c.code, label_ar: c.label_ar, is_primary: draft.diagnoses.length === 0, note: "" },
      ],
    });
  }

  async function save(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    const body = {
      complaint: draft.complaint,
      examination: draft.examination,
      plan: draft.plan,
      follow_up_date: draft.follow_up_date || null,
      diagnoses: draft.diagnoses.map(({ code, is_primary, note }) => ({ code, is_primary, note })),
      ...(editing ? {} : { finish_appointment: finish }),
    };
    try {
      if (editing) {
        await api(`${base}/visits/${editing.id}`, { method: "PATCH", json: body });
      } else {
        await api(`${base}/visits`, { method: "POST", json: body });
      }
      setMessage({ tone: "info", text: t("visitSaved") });
      onSaved();
    } catch (err) {
      setMessage({ tone: "error", text: errorText(err, tc("error")) });
    } finally {
      setBusy(false);
    }
  }

  async function saveTemplate() {
    try {
      await api("me/visit-templates", {
        method: "POST",
        json: {
          name: templateName,
          complaint: draft.complaint,
          examination: draft.examination,
          plan: draft.plan,
        },
      });
      setTemplateName("");
      await templates.reload();
    } catch (err) {
      setMessage({ tone: "error", text: errorText(err, tc("error")) });
    }
  }

  return (
    <form onSubmit={save} className="space-y-3" data-testid="visit-form">
      <h2 className="text-xl font-bold">{editing ? t("editVisit") : t("newVisit")}</h2>
      {!editing && (templates.data?.length ?? 0) > 0 && (
        <SelectField
          label={t("template")}
          defaultValue=""
          onChange={(e) => applyTemplate(e.target.value)}
        >
          <option value="">{t("noTemplate")}</option>
          {templates.data?.map((tpl) => (
            <option key={tpl.id} value={tpl.id}>
              {tpl.name}
            </option>
          ))}
        </SelectField>
      )}
      <TextArea label={tr("complaint")} value={draft.complaint} onChange={setText("complaint")} />
      <TextArea
        label={tr("examination")}
        value={draft.examination}
        onChange={setText("examination")}
      />
      <div className="space-y-2">
        <p className="font-medium">{tr("diagnoses")}</p>
        <ul className="space-y-1" data-testid="picked-diagnoses">
          {draft.diagnoses.map((d, i) => (
            <li
              key={d.code}
              className="flex flex-wrap items-center gap-2 rounded-lg border border-line px-2 py-1"
            >
              <span className="font-mono text-sm" dir="ltr">
                {d.code}
              </span>
              <span className="grow">{d.label_ar}</span>
              {d.is_primary ? (
                <span className="rounded-full bg-brand-50 px-2 text-sm text-brand-700">
                  {tr("primary")}
                </span>
              ) : (
                <button
                  type="button"
                  className="min-h-11 px-2 text-sm text-brand-700 underline"
                  onClick={() =>
                    setDraft({
                      ...draft,
                      diagnoses: draft.diagnoses.map((x, j) => ({ ...x, is_primary: i === j })),
                    })
                  }
                >
                  {t("makePrimary")}
                </button>
              )}
              <button
                type="button"
                className="min-h-11 px-2 text-sm text-danger"
                onClick={() =>
                  setDraft({ ...draft, diagnoses: draft.diagnoses.filter((_, j) => j !== i) })
                }
              >
                {tc("remove")}
              </button>
            </li>
          ))}
        </ul>
        <Icd10Picker onPick={pick} exclude={draft.diagnoses.map((d) => d.code)} />
      </div>
      <TextArea label={tr("plan")} value={draft.plan} onChange={setText("plan")} />
      <TextField
        label={tr("followUp")}
        type="date"
        min={addDays(todayInAden(), 1)}
        value={draft.follow_up_date}
        onChange={setText("follow_up_date")}
      />
      {!editing && (
        <label className="flex min-h-11 items-center gap-2">
          <input type="checkbox" checked={finish} onChange={(e) => setFinish(e.target.checked)} />
          {t("finish")}
        </label>
      )}
      <Button type="submit" disabled={busy} data-testid="save-visit">
        {t("saveVisit")}
      </Button>
      {message && <Alert tone={message.tone}>{message.text}</Alert>}
      {!editing && (
        <div className="flex flex-wrap items-end gap-2 border-t border-line pt-3">
          <div className="grow">
            <TextField
              label={t("templateName")}
              value={templateName}
              onChange={(e) => setTemplateName(e.target.value)}
            />
          </div>
          <Button variant="secondary" onClick={saveTemplate} disabled={!templateName.trim()}>
            {t("saveTemplate")}
          </Button>
        </div>
      )}
    </form>
  );
}

function Addendum({
  base,
  visit,
  onSaved,
}: {
  base: string;
  visit: VisitRow;
  onSaved: () => void;
}) {
  const t = useTranslations("record");
  const tc = useTranslations("common");
  const [text, setText] = useState("");
  const [error, setError] = useState<string | null>(null);
  async function add(e: FormEvent) {
    e.preventDefault();
    try {
      await api(`${base}/visits/${visit.id}/addenda`, { method: "POST", json: { text } });
      setText("");
      onSaved();
    } catch (err) {
      setError(errorText(err, tc("error")));
    }
  }
  return (
    <form onSubmit={add} className="flex flex-wrap items-end gap-2">
      <div className="grow">
        <TextField label={t("addendum")} value={text} onChange={(e) => setText(e.target.value)} />
      </div>
      <Button variant="secondary" type="submit" disabled={!text.trim()}>
        {t("addAddendum")}
      </Button>
      {error && <Alert tone="error">{error}</Alert>}
    </form>
  );
}

/** The doctor's visit screen: summary and history on one side, today's visit on the other. */
function CancelRx({
  base,
  rx,
  label,
  onDone,
}: {
  base: string;
  rx: number;
  label: string;
  onDone: () => void;
}) {
  const tc = useTranslations("common");
  const [error, setError] = useState<string | null>(null);
  async function cancel() {
    try {
      await api(`${base}/prescriptions/${rx}/cancel`, { method: "POST", json: {} });
      onDone();
    } catch (e) {
      setError(errorText(e, tc("error")));
    }
  }
  return (
    <div className="space-y-2">
      <Button variant="secondary" className="text-danger" onClick={() => void cancel()}>
        {label}
      </Button>
      {error && <Alert tone="error">{error}</Alert>}
    </div>
  );
}

export function VisitScreen({
  facilityId,
  patientId,
  doctorId,
}: {
  facilityId: number;
  patientId: number;
  doctorId?: number;
}) {
  const t = useTranslations("visit");
  const tc = useTranslations("common");
  const tl = useTranslations("labs");
  const trx = useTranslations("rx");
  const base = `facilities/${facilityId}/patients/${patientId}`;
  const record = useApi<DoctorRecord>(`${base}/record`);
  const access = useApi<RecordAccess>(`${base}/access`);
  const files = useApi<AttachmentRow[]>(`${base}/attachments`);
  const [editingId, setEditingId] = useState<number | null>(null);

  function reload() {
    void record.reload();
    void access.reload();
    void files.reload();
  }

  if (record.error) return <Alert tone="error">{record.error.message || tc("error")}</Alert>;
  if (!record.data || !access.data) return <p className="text-ink-muted">{tc("loading")}</p>;
  const r = record.data;
  const today = todayInAden();
  const mineToday = r.visits.find(
    (v) => v.visit_date === today && v.editable && v.doctor?.id === doctorId,
  );
  const editing = r.visits.find((v) => v.id === editingId) ?? null;
  const tone = r.level === "emergency" ? "error" : r.level === "full" ? "info" : "warn";

  return (
    <div className="grid gap-6 lg:grid-cols-2">
      <section className="space-y-4" aria-label={t("summary")}>
        <div>
          <h1 className="text-2xl font-bold" data-testid="patient-name">
            {r.patient.full_name}
          </h1>
          <p className="text-ink-muted">
            {t(`sex.${r.patient.sex}`)} · {t("age", { years: ageYears(r.patient.date_of_birth) })}
          </p>
        </div>
        <Alert tone={tone}>
          <span data-testid="access-level">{t(`levels.${r.level}`)}</span>
          {access.data.emergency_until && (
            <span>
              {" · "}
              {t("emergencyUntil", {
                time: new Date(access.data.emergency_until).toLocaleString("ar-YE", {
                  timeZone: "Asia/Aden",
                  numberingSystem: "latn",
                }),
              })}
            </span>
          )}
        </Alert>
        {r.profile ? (
          <>
            <ProfileSummary profile={r.profile} />
            {r.level === "full" && (
              <ProfileEditor
                key={r.profile.updated_at ?? ""}
                base={base}
                profile={r.profile}
                onSaved={reload}
              />
            )}
          </>
        ) : (
          <Alert tone="warn">{t("profileHidden")}</Alert>
        )}
        {r.level !== "full" && <AccessPanel base={base} access={access.data} onChange={reload} />}
        {r.lab_orders.length > 0 && (
          <div className="space-y-3" data-testid="patient-lab-orders">
            <h2 className="text-xl font-bold">{tl("title")}</h2>
            {r.lab_orders.map((order) => (
              <LabOrderCard
                key={order.id}
                order={order}
                reportHref={`/api/backend/${base}/lab-orders/${order.id}/report/`}
              />
            ))}
          </div>
        )}
        {r.prescriptions.length > 0 && (
          <div className="space-y-3" data-testid="patient-prescriptions">
            <h2 className="text-xl font-bold">{trx("title")}</h2>
            {r.prescriptions.map((rx) => (
              <PrescriptionCard
                key={rx.id}
                rx={rx}
                showNote
                actions={
                  isOpen(rx) ? (
                    <CancelRx
                      base={base}
                      rx={rx.id}
                      label={trx("cancel")}
                      onDone={() => void record.reload()}
                    />
                  ) : undefined
                }
              />
            ))}
          </div>
        )}
        <h2 className="text-xl font-bold">{t("previous")}</h2>
        <div className="space-y-3" data-testid="previous-visits">
          {r.visits.length === 0 && <p className="text-ink-muted">{t("profileHidden")}</p>}
          {r.visits.map((v) => (
            <div key={v.id} className="space-y-2">
              <VisitCard
                visit={v}
                actions={
                  v.editable && v.id !== mineToday?.id ? (
                    <Button variant="secondary" onClick={() => setEditingId(v.id)}>
                      {tc("edit")}
                    </Button>
                  ) : undefined
                }
              />
              {v.doctor?.id === doctorId && <Addendum base={base} visit={v} onSaved={reload} />}
            </div>
          ))}
        </div>
      </section>
      <section className="space-y-4">
        {editing ? (
          <Card>
            <VisitForm
              key={`edit-${editing.id}`}
              base={base}
              editing={editing}
              onSaved={() => {
                setEditingId(null);
                reload();
              }}
            />
          </Card>
        ) : r.can_write ? (
          <Card>
            <VisitForm
              key={mineToday ? `today-${mineToday.id}` : "new"}
              base={base}
              editing={mineToday ?? null}
              onSaved={reload}
            />
          </Card>
        ) : (
          <Alert tone="warn">{t("cannotWrite")}</Alert>
        )}
        {r.can_write && (
          <Card>
            <LabOrderForm base={base} onSent={() => void record.reload()} />
          </Card>
        )}
        {r.can_write && (
          <Card>
            <PrescriptionForm base={base} onSent={() => void record.reload()} />
          </Card>
        )}
        <Card className="space-y-3">
          <h2 className="text-xl font-bold">{t("attachments")}</h2>
          <AttachmentList
            rows={files.data ?? []}
            downloadBase={`/api/backend/${base}/attachments`}
            uploadPath={r.can_write ? `${base}/attachments` : undefined}
            extraFields={mineToday ? { visit: String(mineToday.id) } : undefined}
            onUploaded={() => void files.reload()}
          />
        </Card>
      </section>
    </div>
  );
}
