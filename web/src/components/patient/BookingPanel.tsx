"use client";

import { useTranslations } from "next-intl";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useMemo, useState } from "react";
import { Alert, Button, Card, SelectField, Tabs } from "@/components/ui";
import { api, ApiError } from "@/lib/client";
import { addDays, dayLabel, todayInAden } from "@/lib/format";
import { useApi } from "@/lib/hooks/useApi";
import type { Appointment, DoctorProfile, Patient, SlotDay } from "@/lib/types";

const WINDOW_DAYS = 14;

type Mode = "slot" | "queue";

export function BookingPanel({ doctor, signedIn }: { doctor: DoctorProfile; signedIn: boolean }) {
  const t = useTranslations("doctor");
  const tc = useTranslations("common");
  const router = useRouter();
  const queueAvailable =
    doctor.today.works_today && doctor.today.remote_queue && doctor.today.queue_status === "open";
  const [mode, setMode] = useState<Mode>("slot");
  const [service, setService] = useState<string>("");
  const today = todayInAden();
  const days = useMemo(
    () => Array.from({ length: WINDOW_DAYS }, (_, i) => addDays(today, i)),
    [today],
  );
  const [day, setDay] = useState(today);
  const [slot, setSlot] = useState<string | null>(null);
  const [patient, setPatient] = useState<string>("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<{ message: string; code?: string } | null>(null);

  const slotPath =
    mode === "slot"
      ? `public/doctors/${doctor.id}/slots?date=${day}${service ? `&service=${service}` : ""}`
      : null;
  const { data: slotDay, loading: slotsLoading } = useApi<SlotDay>(slotPath);
  const { data: self } = useApi<Patient>(signedIn ? "me/patient" : null);
  const { data: family } = useApi<Patient[]>(signedIn ? "me/dependents" : null);

  const here = typeof window === "undefined" ? `/doctors/${doctor.id}` : window.location.pathname;

  async function book() {
    setBusy(true);
    setError(null);
    const body: Record<string, unknown> = {
      kind: mode === "slot" ? "scheduled" : "queue",
      doctor: doctor.id,
      source: "web",
    };
    if (service) body.service = Number(service);
    if (patient) body.patient = Number(patient);
    if (mode === "slot") {
      body.date = day;
      body.slot_start = slot;
    }
    try {
      const created = await api<Appointment>("appointments", { method: "POST", json: body });
      router.push(`/appointments/${created.id}?new=1`);
    } catch (e) {
      if (e instanceof ApiError) {
        setError({ message: e.firstMessage ?? tc("error"), code: String(e.data.code ?? "") });
      } else setError({ message: tc("error") });
    } finally {
      setBusy(false);
    }
  }

  const queueNote = !doctor.today.works_today
    ? t("notWorkingToday")
    : !doctor.today.remote_queue
      ? t("remoteQueueOff")
      : doctor.today.queue_status === "paused"
        ? t("queuePaused")
        : doctor.today.queue_status === "closed"
          ? t("queueClosed")
          : null;

  return (
    <Card className="space-y-4" data-testid="booking-panel">
      <h2 className="text-xl font-bold">{t("bookTitle")}</h2>
      <Tabs<Mode>
        tabs={[
          { id: "slot", label: t("bookTime") },
          { id: "queue", label: t("joinQueue") },
        ]}
        active={mode}
        onChange={(m) => {
          setMode(m);
          setError(null);
        }}
      />

      {doctor.services.length > 0 && (
        <SelectField
          label={t("service")}
          value={service}
          onChange={(e) => setService(e.target.value)}
        >
          <option value="">{t("noService")}</option>
          {doctor.services.map((s) => (
            <option key={s.id} value={s.id}>
              {s.name} · {s.price_yer} {tc("yer")}
            </option>
          ))}
        </SelectField>
      )}

      {mode === "slot" ? (
        <div className="space-y-3">
          <div>
            <p className="font-medium">{t("day")}</p>
            <div
              className="mt-1 flex gap-2 overflow-x-auto pb-1"
              role="listbox"
              aria-label={t("day")}
            >
              {days.map((d, i) => (
                <button
                  key={d}
                  type="button"
                  role="option"
                  aria-selected={d === day}
                  onClick={() => {
                    setDay(d);
                    setSlot(null);
                  }}
                  className={`min-h-12 shrink-0 rounded-xl border px-3 text-sm ${
                    d === day
                      ? "border-brand-600 bg-brand-50 font-bold text-brand-700"
                      : "border-line"
                  }`}
                >
                  {i === 0 ? t("today") : i === 1 ? t("tomorrow") : dayLabel(d)}
                </button>
              ))}
            </div>
          </div>
          <div>
            <p className="font-medium">{t("chooseSlot")}</p>
            {slotsLoading && <p className="text-ink-muted">{tc("loading")}</p>}
            {slotDay && slotDay.slots.filter((s) => s.available).length === 0 && (
              <p className="text-ink-muted">{t("noSlots")}</p>
            )}
            <div className="mt-1 grid grid-cols-3 gap-2 sm:grid-cols-5">
              {slotDay?.slots
                .filter((s) => s.available)
                .map((s) => (
                  <button
                    key={s.start}
                    type="button"
                    aria-pressed={slot === s.start}
                    onClick={() => setSlot(s.start)}
                    className={`min-h-12 rounded-xl border font-medium ${
                      slot === s.start ? "border-brand-600 bg-brand-600 text-white" : "border-line"
                    }`}
                    dir="ltr"
                  >
                    {s.start}
                  </button>
                ))}
            </div>
          </div>
        </div>
      ) : (
        <div className="space-y-2">
          <p>{t("queueNow", { waiting: doctor.today.waiting })}</p>
          {doctor.today.serving_number !== null && (
            <p className="text-ink-muted">
              {t("serving", { number: doctor.today.serving_number })}
            </p>
          )}
          {queueNote && <Alert tone="warn">{queueNote}</Alert>}
        </div>
      )}

      {signedIn ? (
        <>
          {(self || (family && family.length > 0)) && (
            <SelectField
              label={t("forWhom")}
              value={patient}
              onChange={(e) => setPatient(e.target.value)}
            >
              <option value="">{t("self")}</option>
              {family?.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.full_name}
                  {p.relationship ? ` (${p.relationship})` : ""}
                </option>
              ))}
            </SelectField>
          )}
          {error && (
            <Alert tone="error">
              {error.code === "patient_profile_required" ? t("profileRequired") : error.message}
              {error.code === "patient_profile_required" && (
                <>
                  {" "}
                  <Link href={`/profile?next=${encodeURIComponent(here)}`} className="underline">
                    {t("completeProfile")}
                  </Link>
                </>
              )}
            </Alert>
          )}
          <Button
            className="w-full"
            disabled={busy || (mode === "slot" ? !slot : !queueAvailable)}
            onClick={book}
          >
            {mode === "slot" ? t("confirmBooking") : t("confirmJoin")}
          </Button>
        </>
      ) : (
        <Link
          href={`/login?next=${encodeURIComponent(here)}`}
          className="flex min-h-12 w-full items-center justify-center rounded-xl bg-brand-600 px-5 font-medium text-white hover:bg-brand-700"
        >
          {t("loginToBook")}
        </Link>
      )}
    </Card>
  );
}
