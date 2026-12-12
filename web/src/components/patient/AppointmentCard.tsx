"use client";

import { useTranslations } from "next-intl";
import Link from "next/link";
import { Card, Icon } from "@/components/ui";
import { dayLabel, formatTime } from "@/lib/format";
import type { Appointment } from "@/lib/types";

export function AppointmentCard({
  appointment: a,
  onCancel,
  busy,
}: {
  appointment: Appointment;
  onCancel?: (a: Appointment) => void;
  busy?: boolean;
}) {
  const t = useTranslations("appointments");
  const active = ["booked", "checked_in", "called", "in_consultation"].includes(a.status);
  return (
    <Card className="space-y-2" data-testid="appointment-card">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <p className="text-lg font-bold">{a.doctor.full_name}</p>
          <p className="text-ink-muted">{a.facility.name}</p>
        </div>
        <span className="rounded-full bg-brand-50 px-3 py-1 text-sm font-medium text-brand-700">
          {t(`status.${a.status}`)}
        </span>
      </div>
      <p className="flex flex-wrap items-center gap-x-3 gap-y-1">
        <span className="flex items-center gap-1.5">
          <Icon name="calendar" size={18} />
          {dayLabel(a.date)}
        </span>
        {a.slot_start && (
          <span className="flex items-center gap-1.5">
            <Icon name="clock" size={18} />
            {t("at", { time: formatTime(a.slot_start) })}
          </span>
        )}
        {a.queue_number !== null && (
          <span className="font-bold">{t("number", { number: a.queue_number })}</span>
        )}
        <span className="text-sm text-ink-muted">{t(`kind.${a.kind}`)}</span>
      </p>
      <p className="text-sm text-ink-muted">{a.patient.full_name}</p>
      {active && (
        <div className="flex flex-wrap gap-2 pt-1">
          <Link
            href={`/appointments/${a.id}`}
            className="inline-flex min-h-11 items-center rounded-xl bg-brand-600 px-4 font-medium text-white"
          >
            {t("follow")}
          </Link>
          {a.can_cancel && onCancel && (
            <button
              type="button"
              disabled={busy}
              onClick={() => onCancel(a)}
              className="inline-flex min-h-11 items-center rounded-xl border border-line px-4 text-danger"
            >
              {t("cancel")}
            </button>
          )}
        </div>
      )}
    </Card>
  );
}
