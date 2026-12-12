"use client";

import { useTranslations } from "next-intl";
import { useState } from "react";
import { Card, SelectField, TextField } from "@/components/ui";
import { formatDate } from "@/lib/format";
import { useApi } from "@/lib/hooks/useApi";
import type { Invoice, InvoiceStatus, Page } from "@/lib/types";
import { InvoiceView } from "./InvoiceView";
import { InvoiceStatusBadge, Yer } from "./common";

const STATUSES: InvoiceStatus[] = ["draft", "issued", "partly_paid", "paid", "void"];

/** The facility's invoices, newest first, with a status filter and a search box. */
export function InvoiceList({
  facilityId,
  isOwner,
  openId,
  onOpen,
}: {
  facilityId: number;
  isOwner: boolean;
  openId: number | null;
  onOpen: (id: number | null) => void;
}) {
  const t = useTranslations("billing");
  const tc = useTranslations("common");
  const [status, setStatus] = useState("");
  const [q, setQ] = useState("");
  const params = new URLSearchParams();
  if (status) params.set("status", status);
  if (q.trim()) params.set("q", q.trim());
  const list = useApi<Page<Invoice>>(`facilities/${facilityId}/invoices?${params.toString()}`);
  const rows = list.data?.results ?? [];
  const open = useApi<Invoice>(openId ? `facilities/${facilityId}/invoices/${openId}` : null);

  return (
    <div className="space-y-4">
      {open.data && openId === open.data.id && (
        <InvoiceView
          key={open.data.id}
          facilityId={facilityId}
          invoice={open.data}
          isOwner={isOwner}
          onChange={(updated) => {
            open.setData(updated);
            void list.reload();
          }}
        />
      )}
      <div className="grid gap-3 sm:grid-cols-2">
        <SelectField
          label={t("tabs.list")}
          value={status}
          onChange={(e) => setStatus(e.target.value)}
        >
          <option value="">{t("all")}</option>
          {STATUSES.map((s) => (
            <option key={s} value={s}>
              {t(`status.${s}`)}
            </option>
          ))}
        </SelectField>
        <TextField
          label={tc("search")}
          placeholder={t("searchHint")}
          value={q}
          onChange={(e) => setQ(e.target.value)}
          data-testid="invoice-search"
        />
      </div>
      {list.loading && <p className="text-ink-muted">{tc("loading")}</p>}
      {list.data && rows.length === 0 && <p className="text-ink-muted">{t("empty")}</p>}
      <ul className="space-y-2" data-testid="invoice-list">
        {rows.map((invoice) => (
          <li key={invoice.id}>
            <button
              type="button"
              className="block w-full text-start"
              onClick={() => onOpen(openId === invoice.id ? null : invoice.id)}
              data-testid="invoice-row"
            >
              <Card className="flex flex-wrap items-center justify-between gap-2 hover:border-brand-500">
                <div>
                  <p className="font-medium">{invoice.customer_name}</p>
                  <p className="text-sm text-ink-muted">
                    {invoice.number ? <bdi dir="ltr">{invoice.number}</bdi> : t("draftNo")} ·{" "}
                    {formatDate(invoice.issued_at ?? invoice.created_at)}
                  </p>
                </div>
                <div className="flex items-center gap-3">
                  <Yer amount={invoice.total} className="font-bold" />
                  <InvoiceStatusBadge status={invoice.status} />
                </div>
              </Card>
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}
