"use client";

import { useTranslations } from "next-intl";
import Link from "next/link";
import { Card, Icon } from "@/components/ui";
import { useApi } from "@/lib/hooks/useApi";
import type { FacilityProfile } from "@/lib/types";

export function FacilityView({ id }: { id: number }) {
  const t = useTranslations("facilityPublic");
  const tc = useTranslations("common");
  const tk = useTranslations("kinds");
  const { data: facility, error } = useApi<FacilityProfile>(`public/facilities/${id}`);

  if (error) return <p className="text-danger">{tc("error")}</p>;
  if (!facility) return <p className="text-ink-muted">{tc("loading")}</p>;

  return (
    <div className="space-y-4">
      <header className="space-y-1">
        <h1 className="text-2xl font-bold">{facility.name}</h1>
        <p className="text-ink-muted">
          {tk(facility.kind)} · {facility.district_name} · {facility.address}
        </p>
        {facility.landmark && <p>{t("landmark", { landmark: facility.landmark })}</p>}
        <p className="flex items-center gap-1.5">
          <Icon name="phone" size={18} />
          <a href={`tel:${facility.phone}`} dir="ltr">
            {facility.phone}
          </a>
        </p>
      </header>
      {facility.description && (
        <Card>
          <p className="whitespace-pre-line">{facility.description}</p>
        </Card>
      )}
      <Card>
        <h2 className="font-bold">{t("doctors")}</h2>
        <ul className="mt-2 divide-y divide-line">
          {facility.doctors.map((d) => (
            <li key={d.id}>
              <Link
                href={`/doctors/${d.id}`}
                className="flex min-h-12 items-center justify-between gap-2"
              >
                <span className="font-medium">{d.full_name}</span>
                <span className="text-sm text-brand-700">
                  {d.specialties.map((s) => s.name).join("، ")}
                </span>
              </Link>
            </li>
          ))}
        </ul>
      </Card>
      {facility.services.length > 0 && (
        <Card>
          <h2 className="font-bold">{t("services")}</h2>
          <ul className="mt-2 divide-y divide-line">
            {facility.services.map((s) => (
              <li key={s.id} className="flex justify-between gap-2 py-2">
                <span>{s.name}</span>
                <span>
                  {s.price_yer} {tc("yer")}
                </span>
              </li>
            ))}
          </ul>
        </Card>
      )}
    </div>
  );
}
