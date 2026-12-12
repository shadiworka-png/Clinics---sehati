"use client";

import { useTranslations } from "next-intl";
import { useState } from "react";
import { Button } from "@/components/ui";
import { formatDate } from "@/lib/format";
import { useApi } from "@/lib/hooks/useApi";
import type { PharmacyChoice, Page, Prescription } from "@/lib/types";
import { drugLabel } from "./DrugPicker";
import { PrescriptionCard, isOpen } from "./PrescriptionCard";

function Pharmacies({ rx }: { rx: Prescription }) {
  const t = useTranslations("rx");
  const tc = useTranslations("common");
  const list = useApi<PharmacyChoice[]>(`me/prescriptions/${rx.id}/pharmacies`);
  const due = rx.items.filter((i) => i.due > 0);
  const names = (ids: number[]) =>
    due
      .filter((i) => ids.includes(i.drug.id))
      .map((i) => drugLabel(i.drug))
      .join("، ");

  if (list.loading) return <p className="text-ink-muted">{tc("loading")}</p>;
  return (
    <div className="space-y-2" data-testid="rx-pharmacies">
      <p className="text-sm text-ink-muted">{t("pharmaciesHint")}</p>
      {list.data?.length === 0 && <p>{t("noPharmacies")}</p>}
      <ul className="space-y-2">
        {list.data?.map((p) => {
          const have = p.available.length + p.limited.length;
          return (
            <li
              key={p.id}
              className="space-y-1 rounded-xl border border-line p-3"
              data-testid="rx-pharmacy"
            >
              <p className="font-medium">{p.name}</p>
              <p className="text-sm text-ink-muted">
                {p.district} · {p.address} · <span dir="ltr">{p.phone}</span>
              </p>
              <p className={`text-sm ${p.missing.length === 0 ? "text-ok" : ""}`}>
                {p.missing.length === 0
                  ? t("hasAll")
                  : t("hasSome", { count: have, total: due.length })}
              </p>
              {p.limited.length > 0 && (
                <p className="text-sm text-warn">{t("limitedNote", { names: names(p.limited) })}</p>
              )}
              {p.missing.length > 0 && (
                <p className="text-sm text-ink-muted">
                  {t("missingNote", { names: names(p.missing) })}
                </p>
              )}
              <p className="text-xs text-ink-muted">
                {t("updated", { date: formatDate(p.updated_at) })}
              </p>
            </li>
          );
        })}
      </ul>
    </div>
  );
}

/** The patient's prescriptions: code to show at the pharmacy, and pharmacies with the medicines. */
export function PatientPrescriptions({ query }: { query: string }) {
  const t = useTranslations("rx");
  const tc = useTranslations("common");
  const list = useApi<Page<Prescription>>(`me/prescriptions${query}`);
  const [showing, setShowing] = useState<number | null>(null);

  if (list.loading) return <p className="text-ink-muted">{tc("loading")}</p>;
  const rows = list.data?.results ?? [];
  return (
    <div className="space-y-3">
      {rows.length === 0 && <p className="text-ink-muted">{t("noneYet")}</p>}
      {rows.map((rx) => (
        <PrescriptionCard
          key={rx.id}
          rx={rx}
          actions={
            isOpen(rx) ? (
              <div className="space-y-2">
                <Button
                  variant="secondary"
                  onClick={() => setShowing(showing === rx.id ? null : rx.id)}
                  data-testid="find-pharmacy"
                >
                  {t("findPharmacy")}
                </Button>
                {showing === rx.id && <Pharmacies rx={rx} />}
              </div>
            ) : undefined
          }
        />
      ))}
    </div>
  );
}
