"use client";

import { useTranslations } from "next-intl";
import { useState, type FormEvent } from "react";
import { Alert, Button, Card, SelectField, TextField } from "@/components/ui";
import { api } from "@/lib/client";
import { formatDate, todayInAden } from "@/lib/format";
import { useApi } from "@/lib/hooks/useApi";
import type {
  Page,
  SettlementMethod,
  SettlementOverviewRow,
  SettlementPeriod,
  SettlementStatement,
  SettlementTerms,
} from "@/lib/types";
import { Tile } from "./ReportPanel";
import { errorText, Yer } from "./common";

type Message = { tone: "info" | "error"; text: string } | null;

export const PERIODS: Record<SettlementPeriod, string> = {
  weekly: "أسبوعيًا",
  monthly: "شهريًا",
  quarterly: "كل ثلاثة أشهر",
  manual: "حسب الاتفاق (يدويًا)",
};
export const METHODS: Record<SettlementMethod, string> = {
  cash: "نقدًا",
  bank_transfer: "تحويل بنكي",
  wallet: "محفظة إلكترونية",
  remittance: "حوالة عبر صرافة",
  offset: "خصم من مستحقات المنشأة",
};

const day = (iso: string) => formatDate(`${iso}T12:00:00Z`);

function StatusPill({ st }: { st: SettlementStatement }) {
  const t = useTranslations("billing.settle");
  const tone =
    st.status === "paid"
      ? "bg-green-50 text-ok border-green-200"
      : st.overdue
        ? "bg-red-50 text-danger border-red-200"
        : "bg-amber-50 text-warn border-amber-200";
  return (
    <span className={`inline-flex rounded-full border px-3 py-1 text-sm font-medium ${tone}`}>
      {st.overdue && st.status !== "paid" ? t("overdue") : st.status_label}
    </span>
  );
}

function PayForm({ st, onDone }: { st: SettlementStatement; onDone: () => Promise<void> }) {
  const t = useTranslations("billing.settle");
  const tc = useTranslations("common");
  const [form, setForm] = useState({
    amount: String(st.balance),
    method: st.method,
    paid_on: todayInAden(),
    reference: "",
    note: "",
  });
  const [error, setError] = useState<string | null>(null);
  async function submit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      await api(`admin/settlements/${st.id}/payments`, {
        method: "POST",
        json: { ...form, amount: Number(form.amount) },
      });
      await onDone();
    } catch (err) {
      setError(errorText(err, tc("error")));
    }
  }
  return (
    <form
      onSubmit={(e) => void submit(e)}
      className="grid gap-2 sm:grid-cols-3"
      data-testid="settlement-pay"
    >
      <TextField
        label={t("amount")}
        value={form.amount}
        inputMode="numeric"
        dir="ltr"
        onChange={(e) => setForm({ ...form, amount: e.target.value })}
      />
      <SelectField
        label={t("method")}
        value={form.method}
        onChange={(e) => setForm({ ...form, method: e.target.value as SettlementMethod })}
      >
        {Object.entries(METHODS).map(([k, v]) => (
          <option key={k} value={k}>
            {v}
          </option>
        ))}
      </SelectField>
      <TextField
        label={t("paidOn")}
        type="date"
        max={todayInAden()}
        value={form.paid_on}
        onChange={(e) => setForm({ ...form, paid_on: e.target.value })}
      />
      <TextField
        label={t("reference")}
        value={form.reference}
        onChange={(e) => setForm({ ...form, reference: e.target.value })}
      />
      <TextField
        label={t("note")}
        value={form.note}
        onChange={(e) => setForm({ ...form, note: e.target.value })}
      />
      <div className="flex items-end">
        <Button type="submit">{t("recordPayment")}</Button>
      </div>
      {error && (
        <div className="sm:col-span-3">
          <Alert tone="error">{error}</Alert>
        </div>
      )}
    </form>
  );
}

export function StatementCard({
  st,
  admin,
  onChanged,
}: {
  st: SettlementStatement;
  admin: boolean;
  onChanged?: () => Promise<void>;
}) {
  const t = useTranslations("billing.settle");
  const [paying, setPaying] = useState(false);
  return (
    <Card className="space-y-2" data-testid="settlement-statement">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <p className="font-bold">
            <bdi dir="ltr">{st.number}</bdi> {admin && <>· {st.facility_name}</>}
          </p>
          <p className="text-sm text-ink-muted">
            {t("periodRange", { from: day(st.period_start), to: day(st.period_end) })} ·{" "}
            {t("invoicesN", { n: st.invoices })} · {t("dueOn", { date: day(st.due_on) })} ·{" "}
            {st.method_label}
          </p>
        </div>
        <div className="flex items-center gap-3">
          <div className="text-end">
            <Yer amount={st.amount} className="font-bold" />
            {st.status !== "paid" && st.paid > 0 && (
              <p className="text-sm text-ink-muted">
                {t("remaining")}: <Yer amount={st.balance} />
              </p>
            )}
          </div>
          <StatusPill st={st} />
          {admin && st.status !== "paid" && !paying && (
            <Button variant="secondary" onClick={() => setPaying(true)}>
              {t("recordPayment")}
            </Button>
          )}
        </div>
      </div>
      {st.payments.length > 0 && (
        <ul className="space-y-1 text-sm">
          {st.payments.map((p) => (
            <li key={p.id} className="text-ink-muted">
              {day(p.paid_on)} · <Yer amount={p.amount} /> · {p.method_label}
              {p.reference && (
                <>
                  {" "}
                  · <bdi dir="ltr">{p.reference}</bdi>
                </>
              )}
              {p.note && <> · {p.note}</>}
            </li>
          ))}
        </ul>
      )}
      {admin && paying && onChanged && (
        <PayForm
          st={st}
          onDone={async () => {
            setPaying(false);
            await onChanged();
          }}
        />
      )}
    </Card>
  );
}

function TermsEditor({
  facilityId,
  onSaved,
}: {
  facilityId: number;
  onSaved: () => Promise<void>;
}) {
  const tc = useTranslations("common");
  const current = useApi<SettlementTerms>(`admin/settlement-terms/${facilityId}`);
  if (!current.data) return <p className="text-ink-muted">{tc("loading")}</p>;
  return <TermsForm initial={current.data} facilityId={facilityId} onSaved={onSaved} />;
}

function TermsForm({
  initial,
  facilityId,
  onSaved,
}: {
  initial: SettlementTerms;
  facilityId: number;
  onSaved: () => Promise<void>;
}) {
  const t = useTranslations("billing.settle");
  const tc = useTranslations("common");
  const [form, setForm] = useState({
    period: initial.period,
    method: initial.method,
    due_days: String(initial.due_days),
    payment_details: initial.payment_details,
    note: initial.note,
  });
  const [message, setMessage] = useState<Message>(null);
  async function save(e: FormEvent) {
    e.preventDefault();
    try {
      await api(`admin/settlement-terms/${facilityId}`, {
        method: "PUT",
        json: { ...form, due_days: Number(form.due_days) || 0 },
      });
      setMessage({ tone: "info", text: tc("saved") });
      await onSaved();
    } catch (err) {
      setMessage({ tone: "error", text: errorText(err, tc("error")) });
    }
  }
  return (
    <form
      onSubmit={(e) => void save(e)}
      className="grid gap-2 sm:grid-cols-2"
      data-testid="settlement-terms"
    >
      <SelectField
        label={t("period")}
        value={form.period}
        onChange={(e) => setForm({ ...form, period: e.target.value as SettlementPeriod })}
      >
        {Object.entries(PERIODS).map(([k, v]) => (
          <option key={k} value={k}>
            {v}
          </option>
        ))}
      </SelectField>
      <SelectField
        label={t("method")}
        value={form.method}
        onChange={(e) => setForm({ ...form, method: e.target.value as SettlementMethod })}
      >
        {Object.entries(METHODS).map(([k, v]) => (
          <option key={k} value={k}>
            {v}
          </option>
        ))}
      </SelectField>
      <TextField
        label={t("dueDays")}
        value={form.due_days}
        inputMode="numeric"
        dir="ltr"
        onChange={(e) => setForm({ ...form, due_days: e.target.value })}
      />
      <TextField
        label={t("paymentDetails")}
        value={form.payment_details}
        onChange={(e) => setForm({ ...form, payment_details: e.target.value })}
      />
      <div className="sm:col-span-2">
        <TextField
          label={t("note")}
          value={form.note}
          onChange={(e) => setForm({ ...form, note: e.target.value })}
        />
      </div>
      {message && (
        <div className="sm:col-span-2">
          <Alert tone={message.tone}>{message.text}</Alert>
        </div>
      )}
      <div>
        <Button type="submit">{t("saveTerms")}</Button>
      </div>
    </form>
  );
}

function FacilityRow({
  row,
  onChanged,
}: {
  row: SettlementOverviewRow;
  onChanged: () => Promise<void>;
}) {
  const t = useTranslations("billing.settle");
  const tc = useTranslations("common");
  const [editing, setEditing] = useState(false);
  const [until, setUntil] = useState(todayInAden());
  const [message, setMessage] = useState<Message>(null);
  async function bill() {
    setMessage(null);
    try {
      await api("admin/settlements", {
        method: "POST",
        json: { facility: row.facility.id, until },
      });
      setMessage({ tone: "info", text: t("statementMade") });
      await onChanged();
    } catch (err) {
      setMessage({ tone: "error", text: errorText(err, tc("error")) });
    }
  }
  return (
    <li className="space-y-2 rounded-xl border border-line p-3" data-testid="settlement-row">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <p className="font-bold">{row.facility.name}</p>
          <p className="text-sm text-ink-muted">
            {row.terms.agreed ? "" : `${t("defaultTerms")} · `}
            {row.terms.period_label} · {row.terms.method_label} ·{" "}
            {t("dueDaysN", { n: row.terms.due_days })}
            {row.terms.payment_details && <> · {row.terms.payment_details}</>}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-4 text-sm">
          <span>
            {t("unbilled")}: <Yer amount={row.unbilled} className="font-bold" />
          </span>
          <span>
            {t("owed")}: <Yer amount={row.owed} className="font-bold" />
          </span>
          {row.overdue > 0 && (
            <span className="text-danger">
              {t("overdue")}: <Yer amount={row.overdue} className="font-bold" />
            </span>
          )}
          <Button variant="secondary" onClick={() => setEditing(!editing)}>
            {t("editTerms")}
          </Button>
        </div>
      </div>
      {row.unbilled > 0 && (
        <div className="flex flex-wrap items-end gap-2">
          <TextField
            label={t("billUntil")}
            type="date"
            max={todayInAden()}
            value={until}
            onChange={(e) => setUntil(e.target.value)}
          />
          <Button onClick={() => void bill()}>{t("makeStatement")}</Button>
        </div>
      )}
      {message && <Alert tone={message.tone}>{message.text}</Alert>}
      {editing && (
        <TermsEditor
          facilityId={row.facility.id}
          onSaved={async () => {
            setEditing(false);
            await onChanged();
          }}
        />
      )}
    </li>
  );
}

/** Platform admin: terms per facility as negotiated, statements and payments received. */
export function AdminSettlements() {
  const t = useTranslations("billing.settle");
  const [version, setVersion] = useState(0);
  const [filter, setFilter] = useState("unpaid");
  const [message, setMessage] = useState<Message>(null);
  const rows = useApi<SettlementOverviewRow[]>(`admin/settlements/overview?v=${version}`);
  const statements = useApi<Page<SettlementStatement>>(
    `admin/settlements?${filter ? `status=${filter}&` : ""}v=${version}`,
  );
  const bump = async () => setVersion((v) => v + 1);
  const totals = (rows.data ?? []).reduce(
    (a, r) => ({
      unbilled: a.unbilled + r.unbilled,
      owed: a.owed + r.owed,
      overdue: a.overdue + r.overdue,
    }),
    { unbilled: 0, owed: 0, overdue: 0 },
  );
  async function generate() {
    const done = await api<{ created: number }>("admin/settlements/generate", { method: "POST" });
    setMessage({ tone: "info", text: t("generated", { n: done.created }) });
    await bump();
  }
  return (
    <div className="space-y-4" data-testid="settlements">
      <Alert>{t("hint")}</Alert>
      <div className="grid grid-cols-3 gap-2">
        <Tile label={t("unbilled")}>
          <Yer amount={totals.unbilled} />
        </Tile>
        <Tile label={t("owed")}>
          <Yer amount={totals.owed} />
        </Tile>
        <Tile label={t("overdue")}>
          <Yer amount={totals.overdue} />
        </Tile>
      </div>
      <Card className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="font-bold">{t("facilities")}</h2>
          <Button onClick={() => void generate()}>{t("generateAll")}</Button>
        </div>
        {message && <Alert tone={message.tone}>{message.text}</Alert>}
        {rows.data?.length === 0 && <p className="text-ink-muted">{t("noFacilities")}</p>}
        <ul className="space-y-2">
          {rows.data?.map((row) => (
            <FacilityRow key={row.facility.id} row={row} onChanged={bump} />
          ))}
        </ul>
      </Card>
      <div className="flex flex-wrap items-end justify-between gap-2">
        <h2 className="text-lg font-bold">{t("statements")}</h2>
        <div className="w-56">
          <SelectField
            label=""
            data-testid="settlement-filter"
            value={filter}
            onChange={(e) => setFilter(e.target.value)}
          >
            <option value="unpaid">{t("unpaidOnly")}</option>
            <option value="">{t("all")}</option>
            <option value="paid">{t("paidOnly")}</option>
          </SelectField>
        </div>
      </div>
      {statements.data?.results.length === 0 && (
        <p className="text-ink-muted">{t("noStatements")}</p>
      )}
      <div className="space-y-2">
        {statements.data?.results.map((st) => (
          <StatementCard key={st.id} st={st} admin onChanged={bump} />
        ))}
      </div>
    </div>
  );
}

type Mine = { terms: SettlementTerms; unbilled: number; statements: SettlementStatement[] };

/** Facility owner: the agreed terms and the platform's statements, read-only. */
export function FacilitySettlements({ facilityId }: { facilityId: number }) {
  const t = useTranslations("billing.settle");
  const tc = useTranslations("common");
  const mine = useApi<Mine>(`facilities/${facilityId}/settlements`);
  if (mine.loading) return <p className="text-ink-muted">{tc("loading")}</p>;
  if (!mine.data) return null;
  const { terms, unbilled, statements } = mine.data;
  const owed = statements.reduce((s, st) => s + (st.status === "paid" ? 0 : st.balance), 0);
  return (
    <div className="space-y-4" data-testid="facility-settlements">
      <Card className="space-y-2">
        <h2 className="font-bold">{t("agreement")}</h2>
        <p>
          {terms.period_label} · {terms.method_label} · {t("dueDaysN", { n: terms.due_days })}
        </p>
        {terms.payment_details && <p className="text-ink-muted">{terms.payment_details}</p>}
      </Card>
      <div className="grid grid-cols-2 gap-2">
        <Tile label={t("owed")}>
          <Yer amount={owed} />
        </Tile>
        <Tile label={t("unbilledMine")}>
          <Yer amount={unbilled} />
        </Tile>
      </div>
      {statements.length === 0 && <p className="text-ink-muted">{t("noStatements")}</p>}
      {statements.map((st) => (
        <StatementCard key={st.id} st={st} admin={false} />
      ))}
    </div>
  );
}
