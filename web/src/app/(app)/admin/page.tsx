"use client";

import { useTranslations } from "next-intl";
import Link from "next/link";
import { Card, IconLabel } from "@/components/ui";
import { formatDate } from "@/lib/format";
import { useApi } from "@/lib/hooks/useApi";
import type { Facility, FacilityStatus, Page } from "@/lib/types";

type Stats = {
  users: number;
  patients: number;
  facilities_by_status: Partial<Record<FacilityStatus, number>>;
  open_duplicates: number;
};

export default function AdminHome() {
  const t = useTranslations("admin");
  const ts = useTranslations("facilityStatus");
  const tk = useTranslations("kinds");
  const tc = useTranslations("common");
  const { data: stats } = useApi<Stats>("admin/stats");
  const { data: pending, loading } = useApi<Page<Facility>>("admin/facilities?status=pending");

  const tiles = stats
    ? [
        { label: t("users"), value: stats.users },
        { label: t("patients"), value: stats.patients },
        { label: t("openDuplicates"), value: stats.open_duplicates },
      ]
    : [];

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">{t("title")}</h1>
      <section aria-label={t("stats")} className="grid grid-cols-3 gap-3">
        {tiles.map((tile) => (
          <Card key={tile.label} className="text-center">
            <p className="text-2xl font-bold">{tile.value}</p>
            <p className="text-sm text-ink-muted">{tile.label}</p>
          </Card>
        ))}
      </section>
      {stats && (
        <Card>
          <h2 className="mb-2 font-bold">{t("facilitiesByStatus")}</h2>
          <ul className="flex flex-wrap gap-3 text-sm">
            {Object.entries(stats.facilities_by_status).map(([status, n]) => (
              <li key={status}>
                {ts(status as FacilityStatus)}: <strong>{n}</strong>
              </li>
            ))}
          </ul>
        </Card>
      )}
      <section className="space-y-3">
        <h2 className="text-xl font-bold">{t("pending")}</h2>
        {loading && <p className="text-ink-muted">{tc("loading")}</p>}
        {pending?.results.length === 0 && <p className="text-ink-muted">{t("noPending")}</p>}
        <ul className="space-y-2" data-testid="pending-list">
          {pending?.results.map((f) => (
            <li key={f.id}>
              <Link href={`/admin/facilities/${f.id}`} className="block">
                <Card className="flex flex-wrap items-center justify-between gap-2 hover:border-brand-500">
                  <IconLabel icon="building">{f.name}</IconLabel>
                  <span className="text-sm text-ink-muted">
                    {tk(f.kind)} · {f.district_name} · {formatDate(f.created_at)}
                  </span>
                </Card>
              </Link>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}
