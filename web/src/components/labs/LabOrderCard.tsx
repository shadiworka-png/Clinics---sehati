"use client";

import { useTranslations } from "next-intl";
import type { ReactNode } from "react";
import { Card } from "@/components/ui";
import { formatDate, formatYER } from "@/lib/format";
import type { LabOrder, LabOrderItem } from "@/lib/types";

const statusTone: Record<string, string> = {
  ready: "bg-green-50 text-ok border-green-200",
  cancelled: "bg-surface text-ink-muted border-line",
  expired: "bg-surface text-ink-muted border-line",
};

export function LabStatusBadge({ order }: { order: LabOrder }) {
  const t = useTranslations("labs");
  return (
    <span
      className={`inline-flex rounded-full border px-3 py-1 text-sm font-medium ${
        statusTone[order.status] ?? "bg-amber-50 text-warn border-amber-200"
      }`}
      data-testid="lab-status"
    >
      {t(`status.${order.status}`)}
    </span>
  );
}

export function reference(item: LabOrderItem): string {
  const { low, high, normal_text: text, unit } = item.test;
  if (text) return text;
  const fmt = (v: string) => String(Number(v));
  if (low && high) return `${fmt(low)} – ${fmt(high)} ${unit}`.trim();
  if (high) return `< ${fmt(high)} ${unit}`.trim();
  if (low) return `> ${fmt(low)} ${unit}`.trim();
  return "";
}

/** One result row: value with unit, low/high in red, and the normal range. */
export function ResultRow({ item }: { item: LabOrderItem }) {
  const t = useTranslations("labs");
  const abnormal = item.flag === "low" || item.flag === "high";
  return (
    <tr className="border-t border-line" data-testid="lab-result">
      <td className="py-2 pe-2">{item.test.name_ar}</td>
      <td className={`py-2 pe-2 font-medium ${abnormal ? "text-danger" : ""}`}>
        {item.value ? (
          <>
            <span dir="auto">{item.value}</span>{" "}
            {item.test.result_kind === "number" && (
              <span className="text-sm text-ink-muted" dir="ltr">
                {item.test.unit}
              </span>
            )}
            {abnormal && item.flag && (
              <span className="ms-2 text-sm" data-testid="lab-flag">
                {t(`flags.${item.flag}`)}
              </span>
            )}
          </>
        ) : (
          "—"
        )}
      </td>
      <td className="py-2 text-sm text-ink-muted" dir="auto">
        {reference(item)}
      </td>
    </tr>
  );
}

/** A lab order as the patient or a doctor sees it. Values show once the lab releases them. */
export function LabOrderCard({
  order,
  reportHref,
  actions,
}: {
  order: LabOrder;
  reportHref?: string;
  actions?: ReactNode;
}) {
  const t = useTranslations("labs");
  const ready = order.status === "ready";
  return (
    <Card className="space-y-2" data-testid="lab-order">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <p className="font-bold">
            {formatDate(order.created_at)}
            {order.priority === "urgent" && <span className="ms-2 text-danger">{t("urgent")}</span>}
          </p>
          <p className="text-sm text-ink-muted">
            {t("orderedBy", { doctor: order.doctor.full_name, facility: order.facility.name })}
            {order.lab ? ` · ${t("at", { lab: order.lab.name })}` : null}
          </p>
        </div>
        <LabStatusBadge order={order} />
      </div>
      {order.status === "ordered" && (
        <p>
          {t("code")}:{" "}
          <span className="font-mono text-lg font-bold" dir="ltr" data-testid="lab-code">
            {order.code}
          </span>
        </p>
      )}
      <table className="w-full text-start">
        <tbody>
          {order.items.map((item) => (
            <ResultRow key={item.id} item={item} />
          ))}
        </tbody>
      </table>
      {!ready && order.status !== "cancelled" && order.status !== "expired" && (
        <p className="text-sm text-ink-muted">{t("resultsLater")}</p>
      )}
      {order.corrected_at && <p className="text-sm text-warn">{t("corrected")}</p>}
      {order.total !== null && (
        <p className="text-sm text-ink-muted">{t("total", { amount: formatYER(order.total) })}</p>
      )}
      {ready && order.report && reportHref && (
        <a
          href={reportHref}
          className="inline-flex min-h-11 items-center text-brand-700 underline"
          data-testid="lab-report"
        >
          {t("report")}
        </a>
      )}
      {actions}
    </Card>
  );
}
