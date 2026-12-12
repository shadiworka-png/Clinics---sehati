"use client";

import { useTranslations } from "next-intl";
import { formatDate } from "@/lib/format";
import { useApi } from "@/lib/hooks/useApi";
import type { Invoice } from "@/lib/types";
import { InvoiceLines, Totals } from "./InvoiceView";
import { ltr, Yer } from "./common";

/**
 * A printable invoice (A5) or a receipt for one payment (80 mm thermal paper).
 * Plain black on white; the buttons are hidden when printing.
 */
export function PrintInvoice({
  path,
  receiptId,
  size,
}: {
  path: string;
  receiptId: number | null;
  size: "a4" | "a5" | "80";
}) {
  const t = useTranslations("billing");
  const th = useTranslations("header");
  const tc = useTranslations("common");
  const { data: invoice, error } = useApi<Invoice>(path);
  const receipt = invoice?.payments.find((p) => p.id === receiptId) ?? null;
  const narrow = size === "80";

  if (error) return <p className="p-6">{tc("error")}</p>;
  if (!invoice) return <p className="p-6">{tc("loading")}</p>;

  return (
    <div
      className={`mx-auto bg-white p-4 text-black ${narrow ? "max-w-[80mm] text-sm" : size === "a4" ? "max-w-[190mm]" : "max-w-[148mm]"}`}
      data-testid={receipt ? "print-receipt" : "print-invoice"}
    >
      <style>{`@page { size: ${narrow ? "80mm auto" : size.toUpperCase()}; margin: ${narrow ? "3mm" : "10mm"}; }`}</style>
      <div className="mb-4 flex flex-wrap gap-2 print:hidden">
        {!receipt &&
          (["a5", "a4"] as const).map((s) => (
            <a
              key={s}
              href={`?size=${s}`}
              aria-current={size === s ? "page" : undefined}
              className={`inline-flex min-h-11 items-center rounded-lg border px-4 ${size === s ? "border-brand-600 font-bold" : "border-line"}`}
            >
              {s.toUpperCase()}
            </a>
          ))}
        <button
          type="button"
          onClick={() => window.print()}
          className="min-h-11 rounded-lg bg-brand-600 px-4 font-bold text-white"
        >
          {t("printNow")}
        </button>
      </div>
      <header className="border-b border-black pb-2 text-center">
        <p className="text-lg font-bold">{invoice.facility.name}</p>
        <p>
          {invoice.facility.district} · {invoice.facility.address}
        </p>
        <p>
          <bdi dir="ltr">{invoice.facility.phone}</bdi>
        </p>
      </header>
      <h1 className="my-3 text-center text-xl font-bold">
        {receipt ? t("receiptTitle") : t("invoiceTitle")}
      </h1>
      {receipt ? (
        <div className="space-y-2">
          <p>
            {t("receiptNo")}: <bdi dir="ltr">{receipt.receipt_number}</bdi>
          </p>
          <p>
            {t("date")}: {formatDate(receipt.completed_at ?? receipt.created_at)}
          </p>
          <p className="text-base font-bold" data-testid="receipt-line">
            {receipt.amount < 0
              ? `${t("refundLabel")}: `
              : `${t("receivedFrom", { name: invoice.customer_name })} `}
            <Yer amount={Math.abs(receipt.amount)} />
          </p>
          <p>{t("forInvoice", { number: ltr(invoice.number) })}</p>
          <p>
            {t("method")}: {receipt.method_label}
          </p>
          {receipt.received_by && (
            <p>
              {t("receivedBy")}: {receipt.received_by}
            </p>
          )}
          <p>
            {t("balance")}: <Yer amount={invoice.balance} />
          </p>
        </div>
      ) : (
        <div className="space-y-3">
          <p>
            {t("number")}: <bdi dir="ltr">{invoice.number}</bdi>
          </p>
          <p>
            {t("issuedAt")}: {invoice.issued_at ? formatDate(invoice.issued_at) : "—"}
          </p>
          <p>
            {t("customer")}: {invoice.customer_name}
          </p>
          <InvoiceLines invoice={invoice} />
          <Totals invoice={invoice} />
        </div>
      )}
      <footer className="mt-4 border-t border-black pt-2 text-center">
        <p>{t("thanks")}</p>
        <p className="text-xs">{th("brand")}</p>
      </footer>
    </div>
  );
}
