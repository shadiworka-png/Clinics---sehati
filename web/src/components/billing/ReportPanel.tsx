"use client";

import { useTranslations } from "next-intl";
import { useState, type FormEvent, type ReactNode } from "react";
import { Alert, Button, Card, TextField } from "@/components/ui";
import { addDays, formatDate, todayInAden } from "@/lib/format";
import { useApi } from "@/lib/hooks/useApi";
import type { FacilityReport, Money, Subscription } from "@/lib/types";
import { errorText, Yer } from "./common";

export type Range = { from: string; to: string };

export function defaultRange(): Range {
  const to = todayInAden();
  return { from: addDays(to, -29), to };
}

/** Dates for a report, and the Excel link for the same dates. */
export function RangeForm({
  range,
  onChange,
  exportHref,
  extra,
}: {
  range: Range;
  onChange: (range: Range) => void;
  exportHref: string;
  extra?: Record<string, string>;
}) {
  const t = useTranslations("billing.report");
  const [draft, setDraft] = useState(range);
  function submit(e: FormEvent) {
    e.preventDefault();
    onChange(draft);
  }
  const query = new URLSearchParams({ ...range, ...extra }).toString();
  return (
    <form onSubmit={submit} className="flex flex-wrap items-end gap-2" data-testid="report-range">
      <TextField
        label={t("from")}
        type="date"
        value={draft.from}
        onChange={(e) => setDraft({ ...draft, from: e.target.value })}
      />
      <TextField
        label={t("to")}
        type="date"
        value={draft.to}
        onChange={(e) => setDraft({ ...draft, to: e.target.value })}
      />
      <Button type="submit">{t("show")}</Button>
      <a
        href={`/api/backend/${exportHref}?${query}`}
        className="inline-flex min-h-12 items-center rounded-xl border border-line px-5 font-medium hover:bg-brand-50"
        data-testid="report-excel"
        download
      >
        {t("excel")}
      </a>
    </form>
  );
}

export function Tile({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="rounded-xl border border-line bg-surface p-3 text-center">
      <p className="text-xl font-bold">{children}</p>
      <p className="text-sm text-ink-muted">{label}</p>
    </div>
  );
}

export function MoneySection({ money }: { money: Money }) {
  const t = useTranslations("billing.report");
  return (
    <Card className="space-y-3">
      <h2 className="font-bold">{t("income")}</h2>
      <div className="grid grid-cols-3 gap-2" data-testid="report-income">
        <Tile label={t("total")}>
          <Yer amount={money.total} />
        </Tile>
        <Tile label={t("cash")}>
          <Yer amount={money.cash} />
        </Tile>
        <Tile label={t("wallet")}>
          <Yer amount={money.wallet} />
        </Tile>
      </div>
      {money.by_day.length > 0 && (
        <details>
          <summary className="cursor-pointer font-medium">{t("byDay")}</summary>
          <table className="mt-2 w-full text-sm">
            <thead>
              <tr className="border-b border-line text-ink-muted">
                <th className="py-1 text-start font-medium">{t("day")}</th>
                <th className="py-1 text-start font-medium">{t("total")}</th>
              </tr>
            </thead>
            <tbody>
              {money.by_day.map((row) => (
                <tr key={row.day} className="border-b border-line">
                  <td className="py-1">{formatDate(`${row.day}T12:00:00Z`)}</td>
                  <td className="py-1">
                    <Yer amount={row.amount} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </details>
      )}
    </Card>
  );
}

/** The owner's report: visits, invoices, money, labs and prescriptions for a period. */
export function ReportPanel({ facilityId }: { facilityId: number }) {
  const t = useTranslations("billing.report");
  const tc = useTranslations("common");
  const [range, setRange] = useState(defaultRange);
  const query = new URLSearchParams(range).toString();
  const report = useApi<FacilityReport>(`facilities/${facilityId}/reports/summary?${query}`);
  const r = report.data;

  return (
    <div className="space-y-4" data-testid="facility-report">
      <RangeForm
        range={range}
        onChange={setRange}
        exportHref={`facilities/${facilityId}/reports/export/`}
      />
      {report.loading && <p className="text-ink-muted">{tc("loading")}</p>}
      {report.error && <Alert tone="error">{errorText(report.error, tc("error"))}</Alert>}
      {r && (
        <>
          <MoneySection money={r.payments} />
          <Card className="space-y-3">
            <h2 className="font-bold">{t("invoices")}</h2>
            <div className="grid grid-cols-2 gap-2 sm:grid-cols-4" data-testid="report-invoices">
              <Tile label={t("issued")}>{r.invoices.issued}</Tile>
              <Tile label={t("void")}>{r.invoices.void}</Tile>
              <Tile label={t("billed")}>
                <Yer amount={r.invoices.billed} />
              </Tile>
              <Tile label={t("outstanding")}>
                <Yer amount={r.invoices.outstanding} />
              </Tile>
            </div>
          </Card>
          <Card className="space-y-3">
            <h2 className="font-bold">{t("platformFees")}</h2>
            <div className="grid grid-cols-2 gap-2 sm:grid-cols-4" data-testid="report-fees">
              <Tile label={t("total")}>
                <Yer amount={r.platform_fees.total} />
              </Tile>
              <Tile label={t("feesCollected")}>
                <Yer amount={r.platform_fees.collected} />
              </Tile>
              <Tile label={t("feesFacility")}>
                <Yer amount={r.platform_fees.from_facility} />
              </Tile>
              <Tile label={t("feesPatients")}>
                <Yer amount={r.platform_fees.from_patients} />
              </Tile>
            </div>
          </Card>
          {r.facility.kind === "clinic" && (
            <Card className="space-y-3">
              <h2 className="font-bold">{t("appointments")}</h2>
              <div className="grid grid-cols-2 gap-2 sm:grid-cols-5">
                <Tile label={t("total")}>{r.appointments.total}</Tile>
                <Tile label={t("done")}>{r.appointments.done}</Tile>
                <Tile label={t("noShow")}>{r.appointments.no_show}</Tile>
                <Tile label={t("cancelled")}>{r.appointments.cancelled}</Tile>
                <Tile label={t("avgWait")}>
                  {r.appointments.average_wait_minutes == null
                    ? "—"
                    : t("minutes", { n: r.appointments.average_wait_minutes })}
                </Tile>
              </div>
            </Card>
          )}
          <Card className="space-y-3">
            <h2 className="font-bold">{r.facility.kind === "pharmacy" ? t("rx") : t("labs")}</h2>
            <div className="grid grid-cols-2 gap-2">
              {r.facility.kind === "pharmacy" ? (
                <Tile label={t("dispensed")}>{r.prescriptions.dispensed}</Tile>
              ) : r.facility.kind === "lab" ? (
                <Tile label={t("received")}>{r.lab_orders.received}</Tile>
              ) : (
                <>
                  <Tile label={t("ordered")}>{r.lab_orders.ordered}</Tile>
                  <Tile label={`${t("rx")} · ${t("rxIssued")}`}>{r.prescriptions.issued}</Tile>
                </>
              )}
            </div>
          </Card>
        </>
      )}
    </div>
  );
}

type SubscriptionState = {
  state: "active" | "ending" | "ended" | "none";
  subscription: Subscription | null;
};

/** The owner sees the facility's plan and when it ends. */
export function SubscriptionCard({ facilityId }: { facilityId: number }) {
  const t = useTranslations("billing.subscription");
  const tc = useTranslations("common");
  const sub = useApi<SubscriptionState>(`facilities/${facilityId}/subscription`);
  if (sub.loading) return <p className="text-ink-muted">{tc("loading")}</p>;
  if (!sub.data) return null;
  const { state, subscription } = sub.data;
  const tone = state === "active" ? "info" : state === "none" ? "error" : "warn";
  return (
    <Card className="space-y-2" data-testid="subscription-card">
      <h2 className="font-bold">{t("title")}</h2>
      <Alert tone={tone}>{t(state)}</Alert>
      {subscription && (
        <dl className="space-y-1">
          <div>
            <dt className="inline font-medium">{t("plan")}: </dt>
            <dd className="inline">{subscription.plan_name}</dd>
          </div>
          <p>
            {t("period", {
              from: formatDate(`${subscription.starts_on}T12:00:00Z`),
              to: formatDate(`${subscription.ends_on}T12:00:00Z`),
            })}
          </p>
          <p>
            <Yer amount={subscription.monthly_price} />
          </p>
        </dl>
      )}
    </Card>
  );
}
