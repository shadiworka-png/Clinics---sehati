"use client";

import { useTranslations } from "next-intl";
import type { ReactNode } from "react";
import { Card } from "@/components/ui";
import { formatDate } from "@/lib/format";
import type { VisitRow } from "@/lib/types";

function Section({ label, text }: { label: string; text: string }) {
  if (!text) return null;
  return (
    <div>
      <p className="text-sm font-medium text-ink-muted">{label}</p>
      <p className="whitespace-pre-line">{text}</p>
    </div>
  );
}

/** One visit as the patient or an allowed doctor reads it. */
export function VisitCard({ visit, actions }: { visit: VisitRow; actions?: ReactNode }) {
  const t = useTranslations("record");
  return (
    <Card className="space-y-3" data-testid="visit-card">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <p className="font-bold">
            {t("visitAt", { date: formatDate(visit.visit_date), facility: visit.facility.name })}
          </p>
          <p className="text-sm text-ink-muted">
            {visit.doctor?.full_name}
            {visit.edited ? ` · ${t("edited", { date: formatDate(visit.updated_at) })}` : null}
          </p>
        </div>
        {actions}
      </div>
      {visit.diagnoses.length > 0 && (
        <div>
          <p className="text-sm font-medium text-ink-muted">{t("diagnoses")}</p>
          <ul className="space-y-1" data-testid="visit-diagnoses">
            {visit.diagnoses.map((d) => (
              <li key={d.code}>
                <span className="font-mono text-sm" dir="ltr">
                  {d.code}
                </span>{" "}
                {d.label_ar}
                {d.is_primary && (
                  <span className="ms-2 rounded-full bg-brand-50 px-2 text-sm text-brand-700">
                    {t("primary")}
                  </span>
                )}
                {d.note && <span className="text-ink-muted"> · {d.note}</span>}
              </li>
            ))}
          </ul>
        </div>
      )}
      <Section label={t("complaint")} text={visit.complaint} />
      <Section label={t("examination")} text={visit.examination} />
      <Section label={t("plan")} text={visit.plan} />
      {visit.follow_up_date && (
        <p className="text-sm">
          {t("followUp")}: {formatDate(visit.follow_up_date)}
        </p>
      )}
      {visit.addenda.length > 0 && (
        <div className="space-y-2 border-t border-line pt-2">
          <p className="text-sm font-medium text-ink-muted">{t("addenda")}</p>
          {visit.addenda.map((a) => (
            <p key={a.id} className="whitespace-pre-line text-sm" data-testid="addendum">
              <span className="text-ink-muted">{formatDate(a.created_at)}: </span>
              {a.text}
            </p>
          ))}
        </div>
      )}
    </Card>
  );
}
