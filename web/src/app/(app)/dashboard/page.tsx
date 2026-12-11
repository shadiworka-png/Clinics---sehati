"use client";

import { useTranslations } from "next-intl";
import Link from "next/link";
import { FacilityStatusBadge } from "@/components/FacilityStatusBadge";
import { Alert, Card, IconLabel } from "@/components/ui";
import { useApi } from "@/lib/hooks/useApi";
import type { Me, MyFacility } from "@/lib/types";

export default function DashboardPage() {
  const t = useTranslations("dashboard");
  const tr = useTranslations("roles");
  const tk = useTranslations("kinds");
  const tc = useTranslations("common");
  const { data: me } = useApi<Me>("me");
  const { data: facilities, loading } = useApi<MyFacility[]>("me/facilities");

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">
        {t("title", { name: me?.full_name || me?.phone || "" })}
      </h1>

      <div className="grid gap-3 sm:grid-cols-2">
        <Link href="/search" className="block">
          <Card className="hover:border-brand-500">
            <IconLabel icon="search">{t("findDoctor")}</IconLabel>
          </Card>
        </Link>
        <Link href="/appointments" className="block">
          <Card className="hover:border-brand-500">
            <IconLabel icon="calendar">{t("myAppointments")}</IconLabel>
          </Card>
        </Link>
      </div>

      {me?.is_platform_admin && (
        <Link href="/admin" className="block">
          <Card className="hover:border-brand-500">
            <IconLabel icon="shield">{t("openAdmin")}</IconLabel>
          </Card>
        </Link>
      )}

      <section className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-xl font-bold">{t("myFacilities")}</h2>
          <Link
            href="/facilities/new"
            className="inline-flex min-h-12 items-center rounded-xl bg-brand-600 px-4 font-medium text-white hover:bg-brand-700"
          >
            {t("registerFacility")}
          </Link>
        </div>
        {loading && <p className="text-ink-muted">{tc("loading")}</p>}
        {facilities?.length === 0 && <p className="text-ink-muted">{t("noFacilities")}</p>}
        <ul className="grid gap-3 sm:grid-cols-2">
          {facilities?.map((f) => (
            <li key={f.id}>
              <Link href={`/facilities/${f.id}`} className="block" data-testid="facility-card">
                <Card className="space-y-2 hover:border-brand-500">
                  <div className="flex items-start justify-between gap-2">
                    <IconLabel icon="building">{f.name}</IconLabel>
                    <FacilityStatusBadge status={f.status} />
                  </div>
                  <p className="text-sm text-ink-muted">
                    {tk(f.kind)} · {f.district_name} · {f.roles.map((r) => tr(r)).join("، ")}
                  </p>
                </Card>
              </Link>
            </li>
          ))}
        </ul>
      </section>
      <Alert>{t("patientNote")}</Alert>
    </div>
  );
}
