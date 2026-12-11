"use client";

import { useTranslations } from "next-intl";
import Link from "next/link";
import { Card, Icon } from "@/components/ui";
import { useApi } from "@/lib/hooks/useApi";
import type { DoctorProfile } from "@/lib/types";
import { BookingPanel } from "./BookingPanel";

export function DoctorView({ id, signedIn }: { id: number; signedIn: boolean }) {
  const t = useTranslations("doctor");
  const tc = useTranslations("common");
  const tw = useTranslations();
  const { data: doctor, error } = useApi<DoctorProfile>(`public/doctors/${id}`);
  const weekdays = tw.raw("weekdays") as string[];

  if (error) return <p className="text-danger">{tc("error")}</p>;
  if (!doctor) return <p className="text-ink-muted">{tc("loading")}</p>;

  return (
    <div className="grid gap-5 lg:grid-cols-[1fr_24rem]">
      <div className="min-w-0 space-y-4">
        <header className="space-y-1">
          <h1 className="text-2xl font-bold">{doctor.full_name}</h1>
          <p className="text-lg text-brand-700">
            {doctor.specialties.map((s) => s.name).join("، ")}
          </p>
        </header>

        <Card className="space-y-1">
          <h2 className="font-bold">{t("facility")}</h2>
          <Link
            href={`/clinics/${doctor.facility.id}`}
            className="flex items-center gap-1.5 underline"
          >
            <Icon name="building" size={18} />
            {doctor.facility.name}
          </Link>
          <p className="text-ink-muted">
            {doctor.facility.district_name} · {doctor.facility.address}
            {doctor.facility.landmark ? ` · ${doctor.facility.landmark}` : ""}
          </p>
          <p className="flex items-center gap-1.5">
            <Icon name="phone" size={18} />
            <a href={`tel:${doctor.facility_phone}`} dir="ltr">
              {doctor.facility_phone}
            </a>
          </p>
        </Card>

        {doctor.bio && (
          <Card>
            <h2 className="font-bold">{t("about")}</h2>
            <p className="mt-1 whitespace-pre-line">{doctor.bio}</p>
          </Card>
        )}

        <Card>
          <h2 className="font-bold">{t("hours")}</h2>
          <ul className="mt-2 space-y-1">
            {doctor.working_hours.map((h) => (
              <li key={`${h.weekday}-${h.start_time}`} className="flex justify-between gap-2">
                <span>{weekdays[h.weekday]}</span>
                <span dir="ltr">
                  {h.start_time.slice(0, 5)}–{h.end_time.slice(0, 5)}
                </span>
              </li>
            ))}
          </ul>
        </Card>

        {doctor.services.length > 0 && (
          <Card>
            <h2 className="font-bold">{t("services")}</h2>
            <ul className="mt-2 divide-y divide-line">
              {doctor.services.map((s) => (
                <li key={s.id} className="flex justify-between gap-2 py-2">
                  <span>{s.name}</span>
                  <span>
                    {s.price_yer} {tc("yer")} · {t("minutes", { count: s.duration_minutes })}
                  </span>
                </li>
              ))}
            </ul>
          </Card>
        )}
      </div>
      <div className="min-w-0">
        <BookingPanel doctor={doctor} signedIn={signedIn} />
      </div>
    </div>
  );
}
