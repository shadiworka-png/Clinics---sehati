"use client";

import { useTranslations } from "next-intl";
import { useState, type FormEvent } from "react";
import { Alert, Button, Card, SelectField, Tabs, TextField } from "@/components/ui";
import { api } from "@/lib/client";
import { addDays, formatDate, todayInAden } from "@/lib/format";
import { useApi } from "@/lib/hooks/useApi";
import type {
  AdminReport,
  Facility,
  HealthStatRow,
  Named,
  Page,
  Plan,
  Subscription,
} from "@/lib/types";
import { CommissionEarnings, CommissionRules } from "./Commissions";
import { AdminSettlements } from "./Settlements";
import { MoneySection, RangeForm, Tile, defaultRange } from "./ReportPanel";
import { errorText, Yer } from "./common";

type Tab =
  "report" | "earnings" | "commissions" | "settlements" | "plans" | "subscriptions" | "stats";
type Message = { tone: "info" | "error"; text: string } | null;

function Plans() {
  const t = useTranslations("billing.admin");
  const tc = useTranslations("common");
  const plans = useApi<Plan[]>("admin/plans");
  const empty = { name: "", monthly_price: "", max_doctors: "5", max_staff: "10" };
  const [form, setForm] = useState(empty);
  const [message, setMessage] = useState<Message>(null);

  async function create(e: FormEvent) {
    e.preventDefault();
    try {
      await api("admin/plans", {
        method: "POST",
        json: {
          name: form.name,
          monthly_price: Number(form.monthly_price),
          max_doctors: Number(form.max_doctors),
          max_staff: Number(form.max_staff),
          is_active: true,
        },
      });
      setForm(empty);
      setMessage({ tone: "info", text: tc("saved") });
      await plans.reload();
    } catch (err) {
      setMessage({ tone: "error", text: errorText(err, tc("error")) });
    }
  }

  async function toggle(plan: Plan) {
    await api(`admin/plans/${plan.id}`, { method: "PATCH", json: { is_active: !plan.is_active } });
    await plans.reload();
  }

  return (
    <div className="space-y-4">
      <ul className="space-y-2" data-testid="plan-list">
        {plans.data?.map((plan) => (
          <li key={plan.id}>
            <Card className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <p className="font-bold">{plan.name}</p>
                <p className="text-sm text-ink-muted">
                  <Yer amount={plan.monthly_price} /> · {t("maxDoctors")}: {plan.max_doctors} ·{" "}
                  {t("maxStaff")}: {plan.max_staff}
                </p>
              </div>
              <div className="flex items-center gap-2">
                <span className={plan.is_active ? "text-ok" : "text-ink-muted"}>
                  {plan.is_active ? t("active") : t("inactive")}
                </span>
                <Button variant="secondary" onClick={() => void toggle(plan)}>
                  {t("toggle")}
                </Button>
              </div>
            </Card>
          </li>
        ))}
      </ul>
      <Card>
        <form onSubmit={(e) => void create(e)} className="space-y-3" data-testid="plan-form">
          <h2 className="font-bold">{t("newPlan")}</h2>
          <div className="grid gap-3 sm:grid-cols-2">
            <TextField
              label={t("planName")}
              value={form.name}
              onChange={(e) => setForm({ ...form, name: e.target.value })}
            />
            {(["monthly_price", "max_doctors", "max_staff"] as const).map((key) => (
              <TextField
                key={key}
                label={t(
                  key === "monthly_price"
                    ? "monthlyPrice"
                    : key === "max_doctors"
                      ? "maxDoctors"
                      : "maxStaff",
                )}
                value={form[key]}
                inputMode="numeric"
                dir="ltr"
                onChange={(e) => setForm({ ...form, [key]: e.target.value })}
              />
            ))}
          </div>
          {message && <Alert tone={message.tone}>{message.text}</Alert>}
          <Button type="submit">{tc("add")}</Button>
        </form>
      </Card>
    </div>
  );
}

function Subscriptions() {
  const t = useTranslations("billing.admin");
  const tc = useTranslations("common");
  const subs = useApi<Page<Subscription>>("admin/subscriptions");
  const plans = useApi<Plan[]>("admin/plans");
  const [q, setQ] = useState("");
  const facilities = useApi<Page<Facility>>(
    `admin/facilities?status=approved${q.trim() ? `&q=${encodeURIComponent(q.trim())}` : ""}`,
  );
  const today = todayInAden();
  const empty = { facility: "", plan: "", starts_on: today, ends_on: addDays(today, 29), note: "" };
  const [form, setForm] = useState(empty);
  const [message, setMessage] = useState<Message>(null);

  async function create(e: FormEvent) {
    e.preventDefault();
    try {
      await api("admin/subscriptions", {
        method: "POST",
        json: { ...form, facility: Number(form.facility), plan: Number(form.plan) },
      });
      setForm(empty);
      setMessage({ tone: "info", text: tc("saved") });
      await subs.reload();
    } catch (err) {
      setMessage({ tone: "error", text: errorText(err, tc("error")) });
    }
  }

  const day = (iso: string) => formatDate(`${iso}T12:00:00Z`);
  return (
    <div className="space-y-4">
      <Card>
        <form
          onSubmit={(e) => void create(e)}
          className="space-y-3"
          data-testid="subscription-form"
        >
          <h2 className="font-bold">{t("newSubscription")}</h2>
          <div className="grid gap-3 sm:grid-cols-2">
            <TextField label={tc("search")} value={q} onChange={(e) => setQ(e.target.value)} />
            <SelectField
              label={t("facility")}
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
            <SelectField
              label={t("choosePlan")}
              value={form.plan}
              onChange={(e) => setForm({ ...form, plan: e.target.value })}
            >
              <option value="">{t("choosePlan")}</option>
              {plans.data
                ?.filter((p) => p.is_active)
                .map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name}
                  </option>
                ))}
            </SelectField>
            <TextField
              label={t("startsOn")}
              type="date"
              value={form.starts_on}
              onChange={(e) => setForm({ ...form, starts_on: e.target.value })}
            />
            <TextField
              label={t("endsOn")}
              type="date"
              value={form.ends_on}
              onChange={(e) => setForm({ ...form, ends_on: e.target.value })}
            />
            <TextField
              label={t("note")}
              value={form.note}
              onChange={(e) => setForm({ ...form, note: e.target.value })}
            />
          </div>
          {message && <Alert tone={message.tone}>{message.text}</Alert>}
          <Button type="submit">{tc("add")}</Button>
        </form>
      </Card>
      {subs.data?.results.length === 0 && <p className="text-ink-muted">{t("noSubscriptions")}</p>}
      <ul className="space-y-2" data-testid="subscription-list">
        {subs.data?.results.map((s) => (
          <li key={s.id}>
            <Card className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <p className="font-bold">{s.facility_name}</p>
                <p className="text-sm text-ink-muted">
                  {s.plan_name} · {day(s.starts_on)} – {day(s.ends_on)}
                </p>
              </div>
              <Yer amount={s.monthly_price} className="font-bold" />
            </Card>
          </li>
        ))}
      </ul>
    </div>
  );
}

function PlatformReport() {
  const t = useTranslations("billing.admin");
  const tk = useTranslations("kinds");
  const ts = useTranslations("facilityStatus");
  const tc = useTranslations("common");
  const [range, setRange] = useState(defaultRange);
  const report = useApi<AdminReport>(
    `admin/reports/summary?${new URLSearchParams(range).toString()}`,
  );
  const r = report.data;
  return (
    <div className="space-y-4" data-testid="admin-report">
      <RangeForm range={range} onChange={setRange} exportHref="admin/reports/export/" />
      {report.error && <Alert tone="error">{errorText(report.error, tc("error"))}</Alert>}
      {r && (
        <>
          <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
            <Tile label={t("users")}>{r.users}</Tile>
            <Tile label={t("patients")}>{r.patients}</Tile>
            <Tile label={t("appointments")}>{r.appointments}</Tile>
            <Tile label={t("activeSubs")}>{r.subscriptions.active}</Tile>
            <Tile label={t("monthlyTotal")}>
              <Yer amount={r.subscriptions.monthly_total} />
            </Tile>
            <Tile label={t("without")}>{r.subscriptions.without}</Tile>
          </div>
          <MoneySection money={r.payments} />
          <Card>
            <h2 className="mb-2 font-bold">{t("facilities")}</h2>
            <ul className="space-y-1">
              {Object.entries(r.facilities).map(([kind, counts]) => (
                <li key={kind}>
                  <strong>{tk(kind as Facility["kind"])}</strong>:{" "}
                  {Object.entries(counts ?? {})
                    .map(([status, n]) => `${ts(status as Facility["status"])} ${n}`)
                    .join("، ")}
                </li>
              ))}
            </ul>
          </Card>
        </>
      )}
    </div>
  );
}

type Stats = { min_cell: number; from: string; to: string; rows: HealthStatRow[] };

function HealthStats() {
  const t = useTranslations("billing.admin");
  const [range, setRange] = useState(defaultRange);
  const [district, setDistrict] = useState("");
  const districts = useApi<Named[]>("districts");
  const params = new URLSearchParams(range);
  if (district) params.set("district", district);
  const stats = useApi<Stats>(`admin/health-stats?${params.toString()}`);
  return (
    <div className="space-y-4" data-testid="health-stats">
      <Alert>{t("statsHint", { n: stats.data?.min_cell ?? 5 })}</Alert>
      <RangeForm range={range} onChange={setRange} exportHref="admin/reports/export/" />
      <div className="max-w-xs">
        <SelectField
          label={t("district")}
          value={district}
          onChange={(e) => setDistrict(e.target.value)}
        >
          <option value="">{t("allDistricts")}</option>
          {districts.data?.map((d) => (
            <option key={d.id} value={d.id}>
              {d.name}
            </option>
          ))}
        </SelectField>
      </div>
      {stats.data?.rows.length === 0 && <p className="text-ink-muted">{t("noStats")}</p>}
      {(stats.data?.rows.length ?? 0) > 0 && (
        <Card>
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-line text-ink-muted">
                <th className="py-1 text-start font-medium">{t("district")}</th>
                <th className="py-1 text-start font-medium">{t("month")}</th>
                <th className="py-1 text-start font-medium">{t("diagnosis")}</th>
                <th className="py-1 text-start font-medium">{t("patientsCount")}</th>
              </tr>
            </thead>
            <tbody>
              {stats.data?.rows.map((row) => (
                <tr
                  key={`${row.district}-${row.month}-${row.code}`}
                  className="border-b border-line"
                >
                  <td className="py-1">{row.district}</td>
                  <td className="py-1">
                    <bdi dir="ltr">{row.month}</bdi>
                  </td>
                  <td className="py-1">
                    {row.label} (<bdi dir="ltr">{row.code}</bdi>)
                  </td>
                  <td className="py-1 font-bold">{row.patients}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}
    </div>
  );
}

/** Platform admin: the platform report, commissions and earnings, plans, subscriptions and health statistics. */
export function AdminBilling() {
  const t = useTranslations("billing.admin");
  const [tab, setTab] = useState<Tab>("report");
  const tabs: { id: Tab; label: string }[] = [
    { id: "report", label: t("report") },
    { id: "earnings", label: t("earnings") },
    { id: "commissions", label: t("commissions") },
    { id: "settlements", label: t("settlements") },
    { id: "plans", label: t("plans") },
    { id: "subscriptions", label: t("subscriptions") },
    { id: "stats", label: t("stats") },
  ];
  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-bold">{t("title")}</h1>
      <Tabs tabs={tabs} active={tab} onChange={setTab} />
      {tab === "report" && <PlatformReport />}
      {tab === "earnings" && <CommissionEarnings />}
      {tab === "commissions" && <CommissionRules />}
      {tab === "settlements" && <AdminSettlements />}
      {tab === "plans" && <Plans />}
      {tab === "subscriptions" && <Subscriptions />}
      {tab === "stats" && <HealthStats />}
    </div>
  );
}
