"use client";

import { useTranslations } from "next-intl";
import { useState, type FormEvent } from "react";
import { Alert, Button, Card, SelectField, TextField } from "@/components/ui";
import { api } from "@/lib/client";
import { useApi } from "@/lib/hooks/useApi";
import type { DraftLine, Invoice, Service } from "@/lib/types";
import { errorText, Yer } from "./common";

type Row = { key: number; service: string; description: string; quantity: string; price: string };
type Suggest = {
  patient: { id: number; full_name: string } | null;
  lines: DraftLine[];
};
export type Source = { appointment?: number; lab_order?: number };

let nextKey = 1;
const blank = (): Row => ({
  key: nextKey++,
  service: "",
  description: "",
  quantity: "1",
  price: "",
});

function fromDraft(line: DraftLine): Row {
  return {
    key: nextKey++,
    service: line.service ? String(line.service) : "",
    description: line.description ?? "",
    quantity: String(line.quantity ?? 1),
    price: line.unit_price != null ? String(line.unit_price) : "",
  };
}

function priceOf(row: Row, services: Service[]): number {
  if (row.price.trim() !== "") return Number(row.price) || 0;
  return services.find((s) => String(s.id) === row.service)?.price_yer ?? 0;
}

type Props = {
  facilityId: number;
  source?: Source;
  draft?: Invoice;
  onSaved: (invoice: Invoice) => void;
};

/** A new invoice (or an edit of a draft): lines from services or free text, then save or issue. */
export function InvoiceForm(props: Props) {
  const tc = useTranslations("common");
  const { facilityId, source, draft } = props;
  const query = source?.appointment
    ? `?appointment=${source.appointment}`
    : source?.lab_order
      ? `?lab_order=${source.lab_order}`
      : null;
  const suggest = useApi<Suggest>(
    query && !draft ? `facilities/${facilityId}/invoices/suggest${query}` : null,
  );
  if (suggest.loading) return <p className="text-ink-muted">{tc("loading")}</p>;
  return <Form {...props} suggest={suggest.data} />;
}

function Form({
  facilityId,
  source,
  draft,
  onSaved,
  suggest,
}: Props & { suggest: Suggest | null }) {
  const t = useTranslations("billing");
  const tc = useTranslations("common");
  const base = `facilities/${facilityId}/invoices`;
  const services = useApi<Service[]>(`facilities/${facilityId}/services`);
  const [rows, setRows] = useState<Row[]>(() =>
    draft
      ? draft.lines.filter((l) => !l.is_platform_fee).map((l) => fromDraft({ ...l, service: null }))
      : suggest && suggest.lines.length > 0
        ? suggest.lines.map(fromDraft)
        : [blank()],
  );
  const [name, setName] = useState(draft?.customer_name ?? "");
  const [phone, setPhone] = useState(draft?.customer_phone ?? "");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const list = (services.data ?? []).filter((s) => s.is_active);
  const patient = suggest?.patient ?? null;
  const linked = Boolean(source?.appointment || source?.lab_order || draft?.patient);
  const total = rows.reduce((sum, r) => sum + priceOf(r, list) * (Number(r.quantity) || 0), 0);

  function update(key: number, change: Partial<Row>) {
    setRows((current) => current.map((r) => (r.key === key ? { ...r, ...change } : r)));
  }

  async function save(event: FormEvent, issue: boolean) {
    event.preventDefault();
    setError(null);
    setBusy(true);
    const lines: DraftLine[] = rows.map((r) => ({
      service: r.service ? Number(r.service) : null,
      description: r.description.trim() || undefined,
      quantity: Number(r.quantity) || 1,
      unit_price: r.price.trim() === "" ? null : Number(r.price),
    }));
    const body = {
      lines,
      customer_name: name,
      customer_phone: phone,
      appointment: draft?.appointment ?? source?.appointment ?? null,
      lab_order: draft?.lab_order ?? source?.lab_order ?? null,
      patient: draft?.patient ?? null,
    };
    try {
      let invoice = draft
        ? await api<Invoice>(`${base}/${draft.id}`, { method: "PUT", json: body })
        : await api<Invoice>(base, { method: "POST", json: body });
      if (issue) {
        invoice = await api<Invoice>(`${base}/${invoice.id}/issue`, { method: "POST" });
      }
      onSaved(invoice);
    } catch (e) {
      setError(errorText(e, tc("error")));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card>
      <form
        className="space-y-4"
        onSubmit={(e) => void save(e, true)}
        data-testid="invoice-form"
        noValidate
      >
        <h2 className="text-lg font-bold">
          {source?.appointment
            ? t("fromAppointment")
            : source?.lab_order
              ? t("fromLabOrder")
              : t("tabs.new")}
        </h2>
        {patient && <p className="font-medium">{t("patientFrom", { name: patient.full_name })}</p>}
        {!linked && (
          <div className="grid gap-3 sm:grid-cols-2">
            <TextField
              label={t("customerName")}
              value={name}
              onChange={(e) => setName(e.target.value)}
              data-testid="invoice-customer"
            />
            <TextField
              label={t("customerPhone")}
              value={phone}
              dir="ltr"
              inputMode="tel"
              onChange={(e) => setPhone(e.target.value)}
            />
          </div>
        )}
        <fieldset className="space-y-3">
          <legend className="font-bold">{t("lines")}</legend>
          {rows.map((row, index) => (
            <div
              key={row.key}
              className="grid items-end gap-2 rounded-xl border border-line p-3 sm:grid-cols-[2fr_2fr_1fr_1fr_auto]"
              data-testid="invoice-line"
            >
              <SelectField
                label={t("service")}
                value={row.service}
                onChange={(e) => update(row.key, { service: e.target.value, price: "" })}
              >
                <option value="">{t("freeLine")}</option>
                {list.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name}
                  </option>
                ))}
              </SelectField>
              <TextField
                label={t("description")}
                value={row.description}
                placeholder={list.find((s) => String(s.id) === row.service)?.name ?? ""}
                onChange={(e) => update(row.key, { description: e.target.value })}
              />
              <TextField
                label={t("quantity")}
                value={row.quantity}
                inputMode="numeric"
                dir="ltr"
                onChange={(e) => update(row.key, { quantity: e.target.value })}
              />
              <TextField
                label={t("unitPrice")}
                value={row.price}
                inputMode="numeric"
                dir="ltr"
                placeholder={String(priceOf(row, list) || "")}
                onChange={(e) => update(row.key, { price: e.target.value })}
                data-testid="invoice-line-price"
              />
              <button
                type="button"
                className="min-h-12 rounded-xl border border-line px-3 text-danger disabled:opacity-40"
                disabled={rows.length === 1}
                onClick={() => setRows((current) => current.filter((r) => r.key !== row.key))}
                aria-label={`${t("removeLine")} ${index + 1}`}
              >
                ×
              </button>
            </div>
          ))}
          <Button
            variant="secondary"
            onClick={() => setRows((current) => [...current, blank()])}
            data-testid="invoice-add-line"
          >
            {t("addLine")}
          </Button>
          <p className="text-sm text-ink-muted">{t("discountHint")}</p>
        </fieldset>
        <p className="text-xl font-bold" data-testid="invoice-form-total">
          {t("total")}: <Yer amount={total} />
        </p>
        {error && <Alert tone="error">{error}</Alert>}
        <div className="flex flex-wrap gap-2">
          <Button type="submit" disabled={busy} data-testid="invoice-issue">
            {t("saveIssue")}
          </Button>
          <Button
            variant="secondary"
            disabled={busy}
            onClick={(e) => void save(e, false)}
            data-testid="invoice-save-draft"
          >
            {t("saveDraft")}
          </Button>
        </div>
      </form>
    </Card>
  );
}
