"use client";

import { useTranslations } from "next-intl";
import { ApiError } from "@/lib/client";
import { formatYER } from "@/lib/format";
import type { InvoiceStatus } from "@/lib/types";

export function errorText(e: unknown, fallback: string): string {
  return e instanceof ApiError ? (e.firstMessage ?? fallback) : fallback;
}

const tones: Record<InvoiceStatus, string> = {
  draft: "bg-slate-50 text-ink-muted border-line",
  issued: "bg-amber-50 text-warn border-amber-200",
  partly_paid: "bg-amber-50 text-warn border-amber-200",
  paid: "bg-green-50 text-ok border-green-200",
  void: "bg-red-50 text-danger border-red-200",
};

export function InvoiceStatusBadge({ status }: { status: InvoiceStatus }) {
  const t = useTranslations("billing.status");
  return (
    <span
      className={`inline-flex items-center rounded-full border px-3 py-1 text-sm font-medium ${tones[status]}`}
      data-testid="invoice-status"
    >
      {t(status)}
    </span>
  );
}

/** An amount in Rials; digits stay left-to-right inside Arabic text. */
export function Yer({ amount, className = "" }: { amount: number; className?: string }) {
  const t = useTranslations("common");
  return (
    <span className={className}>
      <bdi dir="ltr">{formatYER(amount)}</bdi> {t("yer")}
    </span>
  );
}

/** Wraps codes such as invoice numbers so they keep their order inside Arabic sentences. */
export function ltr(text: string): string {
  return `\u2066${text}\u2069`;
}
