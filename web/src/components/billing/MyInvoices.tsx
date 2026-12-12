"use client";

import { useTranslations } from "next-intl";
import Link from "next/link";
import { useState, type FormEvent } from "react";
import { Alert, Button, Card, SelectField, TextField } from "@/components/ui";
import { api } from "@/lib/client";
import { formatDate } from "@/lib/format";
import { useApi } from "@/lib/hooks/useApi";
import type { Invoice, Me, Page, Patient, Payment, WalletStart } from "@/lib/types";
import { InvoiceLines, Totals } from "./InvoiceView";
import { errorText, InvoiceStatusBadge, Yer } from "./common";

type Message = { tone: "info" | "error"; text: string } | null;

/** Pay the whole balance from a wallet. Until real wallets are chosen, a mock wallet asks here. */
function PayBox({ invoice, onDone }: { invoice: Invoice; onDone: (m: Message) => void }) {
  const t = useTranslations("billing.my");
  const tc = useTranslations("common");
  const me = useApi<Me>("me");
  const [phone, setPhone] = useState<string | null>(null);
  const [pending, setPending] = useState<WalletStart | null>(null);
  const [error, setError] = useState<string | null>(null);
  const value = phone ?? me.data?.phone ?? "";

  async function start(e: FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      const started = await api<WalletStart>(`me/invoices/${invoice.id}/pay`, {
        method: "POST",
        json: { provider: "mock", phone: value },
      });
      setPending(started);
    } catch (err) {
      setError(errorText(err, tc("error")));
    }
  }

  async function answer(result: "succeeded" | "failed") {
    if (!pending) return;
    try {
      const done = await api<Payment>(`payments/mock/${pending.reference}/confirm`, {
        method: "POST",
        json: { result },
      });
      onDone(
        done.status === "succeeded"
          ? { tone: "info", text: t("succeeded") }
          : { tone: "error", text: t("failed") },
      );
    } catch (err) {
      setError(errorText(err, tc("error")));
    }
  }

  if (pending) {
    return (
      <div className="space-y-2" data-testid="wallet-pending">
        <Alert tone="warn">{t("pending")}</Alert>
        {pending.mock_confirm && (
          <Card className="space-y-2 border-dashed" data-testid="mock-wallet">
            <p className="font-bold">{t("mockTitle")}</p>
            <p className="text-sm text-ink-muted">{t("mockHint")}</p>
            <p>
              <Yer amount={pending.amount} className="text-lg font-bold" /> ·{" "}
              <bdi dir="ltr">{pending.reference}</bdi>
            </p>
            <div className="flex gap-2">
              <Button onClick={() => void answer("succeeded")} data-testid="mock-confirm">
                {t("confirm")}
              </Button>
              <Button variant="secondary" onClick={() => void answer("failed")}>
                {t("decline")}
              </Button>
            </div>
          </Card>
        )}
        {error && <Alert tone="error">{error}</Alert>}
      </div>
    );
  }

  return (
    <form onSubmit={(e) => void start(e)} className="space-y-2" data-testid="wallet-form">
      <p className="font-bold">{t("payTitle")}</p>
      <p className="text-sm text-ink-muted">
        {t("payHint", { amount: invoice.balance.toLocaleString("en") })}
      </p>
      <TextField
        label={t("walletPhone")}
        value={value}
        dir="ltr"
        inputMode="tel"
        onChange={(e) => setPhone(e.target.value)}
      />
      {error && <Alert tone="error">{error}</Alert>}
      <Button type="submit" data-testid="wallet-start">
        {t("start")}
      </Button>
    </form>
  );
}

function MyInvoiceCard({ invoice, onChange }: { invoice: Invoice; onChange: () => void }) {
  const t = useTranslations("billing");
  const [open, setOpen] = useState(false);
  const [paying, setPaying] = useState(false);
  const [message, setMessage] = useState<Message>(null);
  const payable = invoice.status === "issued" || invoice.status === "partly_paid";
  return (
    <Card className="space-y-3" data-testid="my-invoice">
      <button
        type="button"
        className="flex w-full flex-wrap items-center justify-between gap-2 text-start"
        onClick={() => setOpen(!open)}
      >
        <div>
          <p className="font-medium">{invoice.facility.name}</p>
          <p className="text-sm text-ink-muted">
            <bdi dir="ltr">{invoice.number}</bdi> ·{" "}
            {formatDate(invoice.issued_at ?? invoice.created_at)}
          </p>
        </div>
        <div className="flex items-center gap-3">
          <Yer amount={invoice.total} className="font-bold" />
          <InvoiceStatusBadge status={invoice.status} />
        </div>
      </button>
      {message && <Alert tone={message.tone}>{message.text}</Alert>}
      {open && (
        <div className="space-y-3">
          <InvoiceLines invoice={invoice} />
          <Totals invoice={invoice} />
          <div className="flex flex-wrap gap-2">
            {payable && !paying && (
              <Button onClick={() => setPaying(true)} data-testid="my-invoice-pay">
                {t("my.pay")}
              </Button>
            )}
            <Link
              href={`/print/mine/${invoice.id}`}
              target="_blank"
              className="inline-flex min-h-12 items-center rounded-xl border border-line px-5 font-medium hover:bg-brand-50"
            >
              {t("print")}
            </Link>
          </div>
          {payable && paying && (
            <PayBox
              invoice={invoice}
              onDone={(m) => {
                setPaying(false);
                setMessage(m);
                onChange();
              }}
            />
          )}
        </div>
      )}
    </Card>
  );
}

/** "فواتيري": the account's issued invoices, and the family's. */
export function MyInvoices() {
  const t = useTranslations("billing.my");
  const tr = useTranslations("record");
  const tc = useTranslations("common");
  const [who, setWho] = useState("");
  const family = useApi<Patient[]>("me/dependents");
  const list = useApi<Page<Invoice>>(`me/invoices${who ? `?patient=${who}` : ""}`);
  const rows = list.data?.results ?? [];
  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-bold">{t("title")}</h1>
      {(family.data?.length ?? 0) > 0 && (
        <div className="max-w-xs">
          <SelectField label={tr("whose")} value={who} onChange={(e) => setWho(e.target.value)}>
            <option value="">{tr("self")}</option>
            {family.data?.map((p) => (
              <option key={p.id} value={p.id}>
                {p.full_name}
              </option>
            ))}
          </SelectField>
        </div>
      )}
      {list.loading && <p className="text-ink-muted">{tc("loading")}</p>}
      {(list.error || (list.data && rows.length === 0)) && (
        <p className="text-ink-muted">{t("empty")}</p>
      )}
      <ul className="space-y-2">
        {rows.map((invoice) => (
          <li key={invoice.id}>
            <MyInvoiceCard invoice={invoice} onChange={() => void list.reload()} />
          </li>
        ))}
      </ul>
    </div>
  );
}
