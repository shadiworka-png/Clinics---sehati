"use client";

import { useTranslations } from "next-intl";
import { useState, type FormEvent } from "react";
import { Alert, Button, Card, SelectField, TextField } from "@/components/ui";
import { api } from "@/lib/client";
import { formatDate, formatYER, todayInAden } from "@/lib/format";
import { useApi } from "@/lib/hooks/useApi";
import type {
  BorneBy,
  CommissionBucket,
  CommissionReport,
  CommissionRule,
  EffectiveCommission,
  Facility,
  Page,
  ServiceType,
} from "@/lib/types";
import { RangeForm, Tile, defaultRange } from "./ReportPanel";
import { errorText, Yer } from "./common";

type Message = { tone: "info" | "error"; text: string } | null;

const SERVICE_TYPES: ServiceType[] = ["booking", "clinic_service", "lab", "pharmacy"];
const SERVICE_LABELS: Record<ServiceType, string> = {
  booking: "الحجوزات والمواعيد",
  clinic_service: "خدمات العيادات الأخرى",
  lab: "المختبرات",
  pharmacy: "الصيدليات",
};
const BORNE_LABELS: Record<BorneBy, string> = {
  facility: "المنشأة (تُخصم من دخلها)",
  patient: "المريض (تُضاف إلى الفاتورة)",
};
const EXAMPLE_BASE = 10000;

const day = (iso: string) => formatDate(`${iso}T12:00:00Z`);

/** Same rounding as the server (apps/billing/commissions.py). */
function feeFor(base: number, percent: number, fixed: number, cap: number | null): number {
  if (base <= 0) return 0;
  const amount = Math.round((base * percent) / 100) + fixed;
  return cap === null ? amount : Math.min(amount, cap);
}

function Terms({ rule }: { rule: CommissionRule }) {
  const t = useTranslations("billing.admin");
  return (
    <span>
      <bdi dir="ltr">{rule.percent}%</bdi>
      {rule.fixed_fee > 0 && <> {t("fixedPart", { fee: formatYER(rule.fixed_fee) })}</>}
      {rule.max_fee !== null && <> · {t("capPart", { fee: formatYER(rule.max_fee) })}</>}
    </span>
  );
}

function StateBadge({ state }: { state: CommissionRule["state"] }) {
  const t = useTranslations("billing.admin");
  const tone = {
    active: "bg-green-50 text-ok border-green-200",
    upcoming: "bg-amber-50 text-warn border-amber-200",
    ended: "bg-slate-50 text-ink-muted border-line",
  }[state];
  const label = { active: "stateActive", upcoming: "stateUpcoming", ended: "stateEnded" } as const;
  return (
    <span className={`inline-flex rounded-full border px-3 py-1 text-sm font-medium ${tone}`}>
      {t(label[state])}
    </span>
  );
}

function useFacilities(q: string) {
  return useApi<Page<Facility>>(
    `admin/facilities?status=approved${q.trim() ? `&q=${encodeURIComponent(q.trim())}` : ""}`,
  );
}

function InForce({ version }: { version: number }) {
  const t = useTranslations("billing.admin");
  const [q, setQ] = useState("");
  const [facility, setFacility] = useState("");
  const facilities = useFacilities(q);
  const rows = useApi<EffectiveCommission[]>(
    `admin/commission-rules/effective?${facility ? `facility=${facility}&` : ""}v=${version}`,
  );
  const source = { facility: "fromFacility", default: "fromDefault", none: "noRule" } as const;
  return (
    <Card className="space-y-3" data-testid="commission-in-force">
      <h2 className="font-bold">{t("inForce")}</h2>
      <div className="grid gap-3 sm:grid-cols-2">
        <TextField label={t("forFacility")} value={q} onChange={(e) => setQ(e.target.value)} />
        <SelectField
          label={t("facility")}
          value={facility}
          onChange={(e) => setFacility(e.target.value)}
        >
          <option value="">{t("platformWide")}</option>
          {facilities.data?.results.map((f) => (
            <option key={f.id} value={f.id}>
              {f.name}
            </option>
          ))}
        </SelectField>
      </div>
      <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
        {rows.data?.map((row) => (
          <div
            key={row.service_type}
            className="rounded-xl border border-line bg-surface p-3"
            data-testid={`in-force-${row.service_type}`}
          >
            <p className="text-sm text-ink-muted">{row.label}</p>
            <p className="text-xl font-bold">
              {row.rule ? <Terms rule={row.rule} /> : <bdi dir="ltr">0%</bdi>}
            </p>
            <p className="text-sm text-ink-muted">
              {t(source[row.source])}
              {row.rule && <> · {BORNE_LABELS[row.rule.borne_by]}</>}
            </p>
          </div>
        ))}
      </div>
    </Card>
  );
}

function RuleForm({ onSaved }: { onSaved: () => Promise<void> }) {
  const t = useTranslations("billing.admin");
  const tc = useTranslations("common");
  const today = todayInAden();
  const empty = {
    scope: "all" as "all" | "one",
    facility: "",
    service_type: "booking" as ServiceType,
    percent: "",
    fixed_fee: "",
    max_fee: "",
    borne_by: "facility" as BorneBy,
    effective_from: today,
    note: "",
  };
  const [form, setForm] = useState(empty);
  const [q, setQ] = useState("");
  const facilities = useFacilities(q);
  const [message, setMessage] = useState<Message>(null);
  const [busy, setBusy] = useState(false);

  const percent = Number(form.percent.replace(",", ".")) || 0;
  const fixed = Number(form.fixed_fee) || 0;
  const cap = form.max_fee.trim() === "" ? null : Number(form.max_fee) || 0;
  const fee = feeFor(EXAMPLE_BASE, percent, fixed, cap);

  async function save(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setMessage(null);
    try {
      await api("admin/commission-rules", {
        method: "POST",
        json: {
          facility: form.scope === "one" ? Number(form.facility) || null : null,
          service_type: form.service_type,
          percent: form.percent.replace(",", ".") || "0",
          fixed_fee: fixed,
          max_fee: cap,
          borne_by: form.borne_by,
          effective_from: form.effective_from,
          note: form.note,
        },
      });
      setForm(empty);
      setMessage({ tone: "info", text: tc("saved") });
      await onSaved();
    } catch (err) {
      setMessage({ tone: "error", text: errorText(err, tc("error")) });
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card>
      <form onSubmit={(e) => void save(e)} className="space-y-3" data-testid="commission-form">
        <h2 className="font-bold">{t("newRule")}</h2>
        <div className="grid gap-3 sm:grid-cols-2">
          <SelectField
            label={t("scope")}
            value={form.scope}
            onChange={(e) => setForm({ ...form, scope: e.target.value as "all" | "one" })}
          >
            <option value="all">{t("allFacilities")}</option>
            <option value="one">{t("oneFacility")}</option>
          </SelectField>
          <SelectField
            label={t("serviceType")}
            value={form.service_type}
            onChange={(e) => setForm({ ...form, service_type: e.target.value as ServiceType })}
          >
            {SERVICE_TYPES.map((s) => (
              <option key={s} value={s}>
                {SERVICE_LABELS[s]}
              </option>
            ))}
          </SelectField>
          {form.scope === "one" && (
            <>
              <TextField label={tc("search")} value={q} onChange={(e) => setQ(e.target.value)} />
              <SelectField
                label={t("facility")}
                data-testid="commission-facility"
                value={form.facility}
                onChange={(e) => setForm({ ...form, facility: e.target.value })}
              >
                <option value="">{t("chooseFacility")}</option>
                {facilities.data?.results.map((f) => (
                  <option key={f.id} value={f.id}>
                    {f.name}
                  </option>
                ))}
              </SelectField>
            </>
          )}
          <TextField
            label={t("percent")}
            value={form.percent}
            inputMode="decimal"
            dir="ltr"
            placeholder="5"
            onChange={(e) => setForm({ ...form, percent: e.target.value })}
          />
          <TextField
            label={t("fixedFee")}
            value={form.fixed_fee}
            inputMode="numeric"
            dir="ltr"
            placeholder="0"
            onChange={(e) => setForm({ ...form, fixed_fee: e.target.value })}
          />
          <TextField
            label={t("maxFee")}
            value={form.max_fee}
            inputMode="numeric"
            dir="ltr"
            onChange={(e) => setForm({ ...form, max_fee: e.target.value })}
          />
          <SelectField
            label={t("borneBy")}
            value={form.borne_by}
            onChange={(e) => setForm({ ...form, borne_by: e.target.value as BorneBy })}
          >
            {(["facility", "patient"] as const).map((b) => (
              <option key={b} value={b}>
                {BORNE_LABELS[b]}
              </option>
            ))}
          </SelectField>
          <TextField
            label={t("effectiveFrom")}
            type="date"
            min={today}
            value={form.effective_from}
            onChange={(e) => setForm({ ...form, effective_from: e.target.value })}
          />
          <TextField
            label={t("note")}
            value={form.note}
            onChange={(e) => setForm({ ...form, note: e.target.value })}
          />
        </div>
        <div data-testid="commission-example">
          <Alert>
            {t("example", { base: formatYER(EXAMPLE_BASE), fee: formatYER(fee) })} ·{" "}
            {form.borne_by === "patient"
              ? t("examplePatient", { total: formatYER(EXAMPLE_BASE + fee) })
              : t("exampleFacility", { net: formatYER(EXAMPLE_BASE - fee) })}
          </Alert>
        </div>
        {message && <Alert tone={message.tone}>{message.text}</Alert>}
        <Button type="submit" disabled={busy}>
          {t("saveRule")}
        </Button>
      </form>
    </Card>
  );
}

function RuleList({ version, onChanged }: { version: number; onChanged: () => Promise<void> }) {
  const t = useTranslations("billing.admin");
  const tc = useTranslations("common");
  const [filter, setFilter] = useState("");
  const rules = useApi<Page<CommissionRule>>(
    `admin/commission-rules?${filter ? `facility=${filter}&` : ""}v=${version}`,
  );
  const [confirming, setConfirming] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function act(rule: CommissionRule, how: "end" | "delete") {
    setError(null);
    try {
      if (how === "end") {
        await api(`admin/commission-rules/${rule.id}/end`, { method: "POST", json: {} });
      } else {
        await api(`admin/commission-rules/${rule.id}`, { method: "DELETE" });
      }
      setConfirming(null);
      await onChanged();
    } catch (err) {
      setError(errorText(err, tc("error")));
    }
  }

  return (
    <Card className="space-y-3">
      <div className="flex flex-wrap items-end justify-between gap-2">
        <h2 className="font-bold">{t("rules")}</h2>
        <div className="w-56">
          <SelectField label="" value={filter} onChange={(e) => setFilter(e.target.value)}>
            <option value="">{t("filterAll")}</option>
            <option value="default">{t("filterDefault")}</option>
            <option value="overrides">{t("filterOverrides")}</option>
          </SelectField>
        </div>
      </div>
      {error && <Alert tone="error">{error}</Alert>}
      {rules.data?.results.length === 0 && <p className="text-ink-muted">{t("noRules")}</p>}
      <ul className="space-y-2" data-testid="commission-rules">
        {rules.data?.results.map((rule) => (
          <li
            key={rule.id}
            className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-line p-3"
          >
            <div className="space-y-1">
              <p className="font-bold">
                {rule.service_type_label} · {rule.facility_name ?? t("platformWide")}
              </p>
              <p className="text-sm">
                <Terms rule={rule} /> · {rule.borne_by_label}
              </p>
              <p className="text-sm text-ink-muted">
                {t("since", { date: day(rule.effective_from) })}
                {rule.ends_on && <> · {t("until", { date: day(rule.ends_on) })}</>}
                {rule.note && <> · {rule.note}</>}
              </p>
            </div>
            <div className="flex items-center gap-2">
              <StateBadge state={rule.state} />
              {rule.state === "upcoming" && (
                <Button variant="secondary" onClick={() => void act(rule, "delete")}>
                  {t("deleteRule")}
                </Button>
              )}
              {rule.state === "active" && !rule.ends_on && confirming !== rule.id && (
                <Button variant="secondary" onClick={() => setConfirming(rule.id)}>
                  {t("endRule")}
                </Button>
              )}
              {confirming === rule.id && (
                <>
                  <span className="text-sm">{t("endConfirm")}</span>
                  <Button onClick={() => void act(rule, "end")}>{t("endRule")}</Button>
                  <Button variant="secondary" onClick={() => setConfirming(null)}>
                    {tc("cancel")}
                  </Button>
                </>
              )}
            </div>
          </li>
        ))}
      </ul>
    </Card>
  );
}

/** Platform admin: the platform's cut per service type, defaults and per-facility rates. */
export function CommissionRules() {
  const t = useTranslations("billing.admin");
  const [version, setVersion] = useState(0);
  const bump = async () => setVersion((v) => v + 1);
  return (
    <div className="space-y-4" data-testid="commissions">
      <Alert>{t("commissionHint")}</Alert>
      <InForce version={version} />
      <RuleForm onSaved={bump} />
      <RuleList version={version} onChanged={bump} />
    </div>
  );
}

function BucketTable({
  title,
  rows,
  first,
}: {
  title: string;
  rows: (CommissionBucket & { key: string; name: string })[];
  first: string;
}) {
  const t = useTranslations("billing.admin");
  return (
    <Card className="overflow-x-auto">
      <h2 className="mb-2 font-bold">{title}</h2>
      <table className="w-full text-sm">
        <thead>
          <tr className="border-b border-line text-ink-muted">
            <th className="py-1 text-start font-medium">{first}</th>
            <th className="py-1 text-start font-medium">{t("invoicesCount")}</th>
            <th className="py-1 text-start font-medium">{t("billedBase")}</th>
            <th className="py-1 text-start font-medium">{t("commission")}</th>
            <th className="py-1 text-start font-medium">{t("collected")}</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.key} className="border-b border-line">
              <td className="py-1">{row.name}</td>
              <td className="py-1">{row.invoices}</td>
              <td className="py-1">
                <Yer amount={row.billed} />
              </td>
              <td className="py-1 font-bold">
                <Yer amount={row.commission} />
              </td>
              <td className="py-1">
                <Yer amount={row.collected} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </Card>
  );
}

/** Platform admin: what the platform earned, by service type, facility and month. */
export function CommissionEarnings() {
  const t = useTranslations("billing.admin");
  const tc = useTranslations("common");
  const tr = useTranslations("billing.report");
  const [range, setRange] = useState(defaultRange);
  const [q, setQ] = useState("");
  const [facility, setFacility] = useState("");
  const facilities = useFacilities(q);
  const params = new URLSearchParams(range);
  if (facility) params.set("facility", facility);
  const report = useApi<CommissionReport>(`admin/reports/commissions?${params.toString()}`);
  const r = report.data;
  return (
    <div className="space-y-4" data-testid="commission-report">
      <RangeForm
        range={range}
        onChange={setRange}
        exportHref={`admin/reports/commissions/export/`}
        extra={facility ? { facility } : undefined}
      />
      <div className="grid max-w-xl gap-3 sm:grid-cols-2">
        <TextField label={tc("search")} value={q} onChange={(e) => setQ(e.target.value)} />
        <SelectField
          label={t("facility")}
          value={facility}
          onChange={(e) => setFacility(e.target.value)}
        >
          <option value="">{t("allFacilitiesFilter")}</option>
          {facilities.data?.results.map((f) => (
            <option key={f.id} value={f.id}>
              {f.name}
            </option>
          ))}
        </SelectField>
      </div>
      {report.error && <Alert tone="error">{errorText(report.error, tc("error"))}</Alert>}
      {r && (
        <>
          <div className="grid grid-cols-2 gap-2 sm:grid-cols-3" data-testid="commission-totals">
            <Tile label={t("commission")}>
              <Yer amount={r.totals.commission} />
            </Tile>
            <Tile label={t("collected")}>
              <Yer amount={r.totals.collected} />
            </Tile>
            <Tile label={t("invoicesCount")}>{r.totals.invoices}</Tile>
            <Tile label={t("billedBase")}>
              <Yer amount={r.totals.billed} />
            </Tile>
            <Tile label={t("fromFacilities")}>
              <Yer amount={r.totals.from_facility} />
            </Tile>
            <Tile label={t("fromPatients")}>
              <Yer amount={r.totals.from_patients} />
            </Tile>
          </div>
          <p className="text-sm text-ink-muted">{t("collectedHint")}</p>
          <BucketTable
            title={t("byService")}
            first={t("serviceType")}
            rows={r.by_service.map((row) => ({ ...row, key: row.service_type, name: row.label }))}
          />
          {r.by_facility.length === 0 ? (
            <p className="text-ink-muted">{tr("noData")}</p>
          ) : (
            <BucketTable
              title={t("byFacility")}
              first={t("facility")}
              rows={r.by_facility.map((row) => ({ ...row, key: String(row.id) }))}
            />
          )}
          {r.by_month.length > 0 && (
            <BucketTable
              title={t("byMonth")}
              first={t("month")}
              rows={r.by_month.map((row) => ({ ...row, key: row.month, name: row.month }))}
            />
          )}
        </>
      )}
    </div>
  );
}
