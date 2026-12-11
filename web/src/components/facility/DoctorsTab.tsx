"use client";

import { useTranslations } from "next-intl";
import { useState } from "react";
import { Alert, Button, Card, SelectField, TextField } from "@/components/ui";
import { api, ApiError } from "@/lib/client";
import { useApi } from "@/lib/hooks/useApi";
import type { DoctorEntry, Facility, Slot } from "@/lib/types";

function HoursEditor({
  facilityId,
  doctor,
  canEdit,
}: {
  facilityId: number;
  doctor: DoctorEntry;
  canEdit: boolean;
}) {
  const t = useTranslations("doctors");
  const tc = useTranslations("common");
  const tt = useTranslations();
  const weekdays = tt.raw("weekdays") as string[];
  const [slots, setSlots] = useState<Slot[]>(
    doctor.working_hours.map((s) => ({
      ...s,
      start_time: s.start_time.slice(0, 5),
      end_time: s.end_time.slice(0, 5),
    })),
  );
  const [message, setMessage] = useState<{ tone: "info" | "error"; text: string } | null>(null);

  const update = (i: number, patch: Partial<Slot>) =>
    setSlots(slots.map((s, j) => (i === j ? { ...s, ...patch } : s)));

  async function save() {
    try {
      await api(`facilities/${facilityId}/doctors/${doctor.id}/hours`, {
        method: "PUT",
        json: slots,
      });
      setMessage({ tone: "info", text: tc("saved") });
    } catch (e) {
      setMessage({
        tone: "error",
        text: e instanceof ApiError ? (e.firstMessage ?? tc("error")) : tc("error"),
      });
    }
  }

  if (!canEdit) {
    return slots.length === 0 ? (
      <p className="text-sm text-ink-muted">{t("noHours")}</p>
    ) : (
      <ul className="text-sm text-ink-muted">
        {slots.map((s, i) => (
          <li key={i}>
            {weekdays[s.weekday]}:{" "}
            <span dir="ltr">
              {s.start_time}–{s.end_time}
            </span>
          </li>
        ))}
      </ul>
    );
  }

  return (
    <div className="space-y-2">
      {message && <Alert tone={message.tone}>{message.text}</Alert>}
      {slots.map((s, i) => (
        <div key={i} className="grid grid-cols-[1fr_1fr_1fr_auto] items-end gap-2">
          <SelectField
            label=""
            aria-label={t("hours")}
            value={s.weekday}
            onChange={(e) => update(i, { weekday: Number(e.target.value) })}
          >
            {weekdays.map((d, idx) => (
              <option key={d} value={idx}>
                {d}
              </option>
            ))}
          </SelectField>
          <TextField
            label={t("from")}
            type="time"
            value={s.start_time}
            onChange={(e) => update(i, { start_time: e.target.value })}
          />
          <TextField
            label={t("to")}
            type="time"
            value={s.end_time}
            onChange={(e) => update(i, { end_time: e.target.value })}
          />
          <Button variant="secondary" onClick={() => setSlots(slots.filter((_, j) => j !== i))}>
            {tc("remove")}
          </Button>
        </div>
      ))}
      <div className="flex flex-wrap gap-2">
        <Button
          variant="secondary"
          onClick={() =>
            setSlots([...slots, { weekday: 0, start_time: "08:00", end_time: "12:00" }])
          }
        >
          {t("addSlot")}
        </Button>
        <Button onClick={save}>{t("saveHours")}</Button>
      </div>
    </div>
  );
}

export function DoctorsTab({ facility, isOwner }: { facility: Facility; isOwner: boolean }) {
  const t = useTranslations("doctors");
  const { data: doctors } = useApi<DoctorEntry[]>(`facilities/${facility.id}/doctors`);
  return (
    <div className="space-y-3">
      {doctors?.length === 0 && <p className="text-ink-muted">{t("empty")}</p>}
      {doctors?.map((d) => (
        <Card key={d.id} className="space-y-2">
          <p className="font-bold">{d.full_name}</p>
          <p className="text-sm text-ink-muted">{d.specialties.map((s) => s.name).join("، ")}</p>
          <h4 className="font-medium">{t("hours")}</h4>
          <HoursEditor facilityId={facility.id} doctor={d} canEdit={isOwner} />
        </Card>
      ))}
    </div>
  );
}
