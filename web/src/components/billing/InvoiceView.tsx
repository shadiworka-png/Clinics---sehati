"use client";

import { useTranslations } from "next-intl";
import Link from "next/link";
import { useState, type FormEvent } from "react";
import { Alert, Button, Card, TextField } from "@/components/ui";
import { api } from "@/lib/client";
import { formatDate } from "@/lib/format";
import type { Invoice } from "@/lib/types";
import { InvoiceForm } from "./InvoiceForm";
import { errorText, InvoiceStatusBadge, ltr, Yer } from "./common";

type Message = { tone: "info" | "error"; text: string } | null;

export function InvoiceLines({ invoice }: { invoice: Invoice }) {
  const t = useTranslations("billing");
  return (
    <table className="w-full text-start text-sm" data-testid="invoice-lines">
      <thead>
        <tr className="border-b border-line text-ink-muted">
          <th className="py-2 text-start font-medium">{t("description")}</th>
          <th className="py-2 text-start font-medium">{t("quantity")}</th>
          <th className="py-2 text-start font-medium">{t("unitPrice")}</th>
          <th className="py-2 text-start font-medium">{t("lineTotal")}</th>
        </tr>
      </thead>
      <tbody>
        {invoice.lines.map((line) => (
          <tr key={line.id} className="border-b border-line">
            <td className="py-2">{line.description}</td>
            <td className="py-2">
              <bdi dir="ltr">{line.quantity}</bdi>
            </td>
            <td className="py-2">
              <Yer amount={line.unit_price} />
            </td>
            <td className="py-2">
              <Yer amount={line.total} />
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

export function Totals({ invoice }: { invoice: Invoice }) {
  const t = useTranslations("billing");
  return (
    <dl className="grid grid-cols-3 gap-2 text-center" data-testid="invoice-totals">
      <div className="rounded-xl bg-brand-50 p-2">
        <dt className="text-sm text-ink-muted">{t("total")}</dt>
        <dd className="text-lg font-bold">
          <Yer amount={invoice.total} />
        </dd>
      </div>
      <div className="rounded-xl bg-green-50 p-2">
        <dt className="text-sm text-ink-muted">{t("paid")}</dt>
        <dd className="text-lg font-bold">
          <Yer amount={invoice.paid} />
        </dd>
      </div>
      <div className="rounded-xl bg-amber-50 p-2">
        <dt className="text-sm text-ink-muted">{t("balance")}</dt>
        <dd className="text-lg font-bold" data-testid="invoice-balance">
          <Yer amount={invoice.balance} />
        </dd>
      </div>
    </dl>
  );
}

function ActionForm({
  label,
  fields,
  submit,
  testId,
}: {
  label: string;
  fields: { name: string; label: string; numeric?: boolean; initial?: string }[];
  submit: (values: Record<string, string>) => Promise<void>;
  testId: string;
}) {
  const [values, setValues] = useState<Record<string, string>>(() =>
    Object.fromEntries(fields.map((f) => [f.name, f.initial ?? ""])),
  );
  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    await submit(values);
  }
  return (
    <form onSubmit={(e) => void onSubmit(e)} className="space-y-2" data-testid={testId}>
      <div className="grid gap-2 sm:grid-cols-2">
        {fields.map((f) => (
          <TextField
            key={f.name}
            label={f.label}
            value={values[f.name] ?? ""}
            inputMode={f.numeric ? "numeric" : undefined}
            dir={f.numeric ? "ltr" : undefined}
            onChange={(e) => setValues((v) => ({ ...v, [f.name]: e.target.value }))}
          />
        ))}
      </div>
      <Button type="submit">{label}</Button>
    </form>
  );
}

/** One invoice for the facility: lines, payments, and what may be done next. */
export function InvoiceView({
  facilityId,
  invoice,
  isOwner,
  onChange,
}: {
  facilityId: number;
  invoice: Invoice;
  isOwner: boolean;
  onChange: (invoice: Invoice) => void;
}) {
  const t = useTranslations("billing");
  const tc = useTranslations("common");
  const [message, setMessage] = useState<Message>(null);
  const [editing, setEditing] = useState(false);
  const base = `facilities/${facilityId}/invoices/${invoice.id}`;
  const open = invoice.status === "issued" || invoice.status === "partly_paid";
  const voidable =
    (invoice.status === "draft" || invoice.status === "issued") && invoice.paid === 0;
  const lastReceipt = [...invoice.payments]
    .filter((p) => p.status === "succeeded" && p.receipt_number)
    .pop();

  async function post(action: string, json: unknown, done: (i: Invoice) => string) {
    setMessage(null);
    try {
      const updated = await api<Invoice>(`${base}/${action}`, { method: "POST", json });
      setMessage({ tone: "info", text: done(updated) });
      onChange(updated);
    } catch (e) {
      setMessage({ tone: "error", text: errorText(e, tc("error")) });
    }
  }

  if (editing) {
    return (
      <InvoiceForm
        facilityId={facilityId}
        draft={invoice}
        onSaved={(updated) => {
          setEditing(false);
          onChange(updated);
        }}
      />
    );
  }

  return (
    <Card className="space-y-4" data-testid="invoice-view">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <p className="text-lg font-bold">
            {invoice.number ? (
              <>
                {t("number")}: <bdi dir="ltr">{invoice.number}</bdi>
              </>
            ) : (
              t("draftNo")
            )}
          </p>
          <p className="text-ink-muted">
            {t("customer")}: {invoice.customer_name}
            {invoice.customer_phone && (
              <>
                {" · "}
                <bdi dir="ltr">{invoice.customer_phone}</bdi>
              </>
            )}
          </p>
          {invoice.issued_at && (
            <p className="text-sm text-ink-muted">
              {t("issuedAt")}: {formatDate(invoice.issued_at)}
            </p>
          )}
        </div>
        <InvoiceStatusBadge status={invoice.status} />
      </div>
      {invoice.status === "void" && (
        <Alert tone="error">{t("voided", { reason: invoice.void_reason })}</Alert>
      )}
      <InvoiceLines invoice={invoice} />
      <Totals invoice={invoice} />
      {message && <Alert tone={message.tone}>{message.text}</Alert>}

      <div className="flex flex-wrap gap-2">
        {invoice.status === "draft" && (
          <>
            <Button
              onClick={() => void post("issue", {}, (i) => t("issued", { number: ltr(i.number) }))}
              data-testid="invoice-issue-draft"
            >
              {t("issue")}
            </Button>
            <Button variant="secondary" onClick={() => setEditing(true)}>
              {tc("edit")}
            </Button>
          </>
        )}
        {invoice.status !== "draft" && invoice.status !== "void" && (
          <Link
            href={`/print/invoice/${facilityId}/${invoice.id}`}
            target="_blank"
            className="inline-flex min-h-12 items-center rounded-xl border border-line px-5 font-medium hover:bg-brand-50"
            data-testid="invoice-print"
          >
            {t("print")}
          </Link>
        )}
        {lastReceipt && (
          <Link
            href={`/print/invoice/${facilityId}/${invoice.id}?receipt=${lastReceipt.id}&size=80`}
            target="_blank"
            className="inline-flex min-h-12 items-center rounded-xl border border-line px-5 font-medium hover:bg-brand-50"
            data-testid="receipt-print"
          >
            {t("printReceipt")}
          </Link>
        )}
      </div>

      {open && (
        <section className="space-y-2">
          <h3 className="font-bold">{t("payCash")}</h3>
          <ActionForm
            key={invoice.balance}
            testId="cash-form"
            label={t("record")}
            fields={[
              {
                name: "amount",
                label: t("amount"),
                numeric: true,
                initial: String(invoice.balance),
              },
              { name: "note", label: t("note") },
            ]}
            submit={(v) =>
              post("pay", { amount: Number(v.amount), note: v.note }, (i) =>
                t("cashDone", {
                  receipt: ltr(
                    [...i.payments].filter((p) => p.receipt_number).pop()?.receipt_number ?? "",
                  ),
                }),
              )
            }
          />
        </section>
      )}

      <section className="space-y-2">
        <h3 className="font-bold">{t("payments")}</h3>
        {invoice.payments.length === 0 && <p className="text-ink-muted">{t("noPayments")}</p>}
        <ul className="divide-y divide-line" data-testid="invoice-payments">
          {invoice.payments.map((p) => (
            <li key={p.id} className="flex flex-wrap items-center justify-between gap-2 py-2">
              <span>
                {p.amount < 0 ? t("refundLabel") : p.method_label} · {p.status_label}
                {p.receipt_number && (
                  <>
                    {" · "}
                    <bdi dir="ltr">{p.receipt_number}</bdi>
                  </>
                )}
                {p.received_by && ` · ${t("receivedBy")}: ${p.received_by}`}
              </span>
              <span className="flex items-center gap-2">
                <Yer amount={p.amount} className="font-bold" />
                {p.status === "succeeded" && p.receipt_number && (
                  <Link
                    href={`/print/invoice/${facilityId}/${invoice.id}?receipt=${p.id}&size=80`}
                    target="_blank"
                    className="text-sm text-brand-700 underline"
                  >
                    {t("receipt")}
                  </Link>
                )}
              </span>
            </li>
          ))}
        </ul>
      </section>

      {isOwner && voidable && (
        <details className="rounded-xl border border-line p-3">
          <summary className="cursor-pointer font-medium text-danger">{t("void")}</summary>
          <ActionForm
            testId="void-form"
            label={t("void")}
            fields={[{ name: "reason", label: t("voidReason") }]}
            submit={(v) => post("void", { reason: v.reason }, () => t("voidDone"))}
          />
        </details>
      )}
      {isOwner && invoice.paid > 0 && (
        <details className="rounded-xl border border-line p-3">
          <summary className="cursor-pointer font-medium">{t("refund")}</summary>
          <ActionForm
            testId="refund-form"
            label={t("refund")}
            fields={[
              { name: "amount", label: t("amount"), numeric: true },
              { name: "reason", label: t("refundReason") },
            ]}
            submit={(v) =>
              post("refund", { amount: Number(v.amount), reason: v.reason }, () => t("refundDone"))
            }
          />
        </details>
      )}
    </Card>
  );
}
