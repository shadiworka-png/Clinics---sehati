"use client";

import { useTranslations } from "next-intl";
import type { ReactNode } from "react";
import { Card } from "@/components/ui";
import { formatDate } from "@/lib/format";
import type { Prescription, RxItem } from "@/lib/types";
import { drugLabel } from "./DrugPicker";

const statusTone: Record<string, string> = {
  dispensed: "bg-green-50 text-ok border-green-200",
  cancelled: "bg-surface text-ink-muted border-line",
  expired: "bg-surface text-ink-muted border-line",
};

export function RxStatusBadge({ rx }: { rx: Prescription }) {
  const t = useTranslations("rx");
  return (
    <span
      className={`inline-flex rounded-full border px-3 py-1 text-sm font-medium ${
        statusTone[rx.status] ?? "bg-amber-50 text-warn border-amber-200"
      }`}
      data-testid="rx-status"
    >
      {t(`status.${rx.status}`)}
    </span>
  );
}

export function isOpen(rx: Prescription): boolean {
  return (
    (rx.status === "active" || rx.status === "partly_dispensed") &&
    new Date(rx.valid_until) > new Date()
  );
}

/** One medicine: name, how to take it, and how much was handed over. */
export function RxItemLine({ item, children }: { item: RxItem; children?: ReactNode }) {
  const t = useTranslations("rx");
  return (
    <li className="space-y-1 border-t border-line pt-2" data-testid="rx-item">
      <p className="font-medium">{drugLabel(item.drug)}</p>
      {item.drug.controlled && (
        <p className="text-sm font-medium text-warn" data-testid="rx-controlled">
          {t("controlled")}
        </p>
      )}
      <p className="text-sm">
        {[item.dose, item.frequency, item.duration].filter(Boolean).join(" · ")}
      </p>
      {item.instructions && <p className="text-sm text-ink-muted">{item.instructions}</p>}
      <p className="text-sm text-ink-muted">
        {t("dueLine", { dispensed: item.dispensed, quantity: item.quantity })}
      </p>
      {children}
    </li>
  );
}

/** A prescription as the patient, a doctor or a pharmacist sees it. */
export function PrescriptionCard({
  rx,
  showNote = false,
  showPatient = false,
  actions,
}: {
  rx: Prescription;
  showNote?: boolean;
  showPatient?: boolean;
  actions?: ReactNode;
}) {
  const t = useTranslations("rx");
  return (
    <Card className="space-y-2" data-testid="prescription">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          {showPatient && (
            <p className="font-bold">
              {t("patientLine", {
                name: rx.patient.full_name,
                sex: t(`sex.${rx.patient.sex}`),
                age: rx.patient.age,
              })}
            </p>
          )}
          <p className={showPatient ? "text-sm" : "font-bold"}>{formatDate(rx.issued_at)}</p>
          <p className="text-sm text-ink-muted">
            {t("prescribedBy", { doctor: rx.doctor.full_name, facility: rx.facility.name })}
          </p>
        </div>
        <RxStatusBadge rx={rx} />
      </div>
      {isOpen(rx) && (
        <p>
          {t("code")}:{" "}
          <span className="font-mono text-lg font-bold" dir="ltr" data-testid="rx-code">
            {rx.code}
          </span>{" "}
          <span className="text-sm text-ink-muted">
            {t("validUntil", { date: formatDate(rx.valid_until) })}
          </span>
        </p>
      )}
      {showNote && rx.note && (
        <p>
          <span className="font-medium">{t("doctorNote")}: </span>
          {rx.note}
        </p>
      )}
      <ul className="space-y-2">
        {rx.items.map((item) => (
          <RxItemLine key={item.id} item={item} />
        ))}
      </ul>
      {rx.dispenses.length > 0 && (
        <ul className="space-y-1 text-sm text-ink-muted" data-testid="rx-dispenses">
          {rx.dispenses.map((d) => (
            <li key={d.id}>
              {t("dispensedAt", { pharmacy: d.pharmacy.name, date: formatDate(d.at) })}
            </li>
          ))}
        </ul>
      )}
      {actions}
    </Card>
  );
}
