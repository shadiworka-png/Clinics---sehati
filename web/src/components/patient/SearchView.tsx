"use client";

import { useTranslations } from "next-intl";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useState, type FormEvent } from "react";
import { Button, Card, Icon, SelectField, TextField } from "@/components/ui";
import { useApi } from "@/lib/hooks/useApi";
import type { DoctorCard, Named, Page } from "@/lib/types";

export function SearchView() {
  const t = useTranslations("search");
  const tc = useTranslations("common");
  const tw = useTranslations();
  const router = useRouter();
  const params = useSearchParams();
  const [q, setQ] = useState(params.get("q") ?? "");
  const [specialty, setSpecialty] = useState(params.get("specialty") ?? "");
  const [district, setDistrict] = useState(params.get("district") ?? "");
  const [today, setToday] = useState(params.get("available_today") === "1");
  const { data: specialties } = useApi<Named[]>("specialties");
  const { data: districts } = useApi<Named[]>("districts");

  const query = params.toString();
  const { data: page, loading, error } = useApi<Page<DoctorCard>>(`search/doctors?${query}`);

  function submit(event: FormEvent) {
    event.preventDefault();
    const next = new URLSearchParams();
    if (q.trim()) next.set("q", q.trim());
    if (specialty) next.set("specialty", specialty);
    if (district) next.set("district", district);
    if (today) next.set("available_today", "1");
    router.replace(`/search?${next.toString()}`);
  }

  const weekdays = tw.raw("weekdays") as string[];

  return (
    <div className="space-y-5">
      <header className="space-y-1">
        <h1 className="text-2xl font-bold">{t("title")}</h1>
        <p className="text-ink-muted">{t("intro")}</p>
      </header>

      <Card>
        <form onSubmit={submit} className="grid gap-3 sm:grid-cols-2" role="search">
          <div className="sm:col-span-2">
            <TextField
              label={t("q")}
              placeholder={t("qPlaceholder")}
              value={q}
              onChange={(e) => setQ(e.target.value)}
              type="search"
              name="q"
            />
          </div>
          <SelectField
            label={t("specialty")}
            value={specialty}
            onChange={(e) => setSpecialty(e.target.value)}
          >
            <option value="">{t("all")}</option>
            {specialties?.map((s) => (
              <option key={s.id} value={s.id}>
                {s.name}
              </option>
            ))}
          </SelectField>
          <SelectField
            label={t("district")}
            value={district}
            onChange={(e) => setDistrict(e.target.value)}
          >
            <option value="">{t("all")}</option>
            {districts?.map((d) => (
              <option key={d.id} value={d.id}>
                {d.name}
              </option>
            ))}
          </SelectField>
          <label className="flex min-h-12 items-center gap-2">
            <input
              type="checkbox"
              className="size-5"
              checked={today}
              onChange={(e) => setToday(e.target.checked)}
            />
            {t("availableToday")}
          </label>
          <Button type="submit" className="sm:justify-self-end">
            {tc("search")}
          </Button>
        </form>
      </Card>

      {loading && <p className="text-ink-muted">{tc("loading")}</p>}
      {error && <p className="text-danger">{tc("error")}</p>}
      {page && (
        <section className="space-y-3" aria-live="polite">
          <p className="font-medium">{t("results", { count: page.count })}</p>
          {page.count === 0 && <p className="text-ink-muted">{t("noResults")}</p>}
          <ul className="grid gap-3 sm:grid-cols-2">
            {page.results.map((doctor) => (
              <li key={doctor.id}>
                <Link href={`/doctors/${doctor.id}`} className="block" data-testid="doctor-card">
                  <Card className="space-y-2 hover:border-brand-500">
                    <p className="text-lg font-bold">{doctor.full_name}</p>
                    <p className="text-brand-700">
                      {doctor.specialties.map((s) => s.name).join("، ")}
                    </p>
                    <p className="flex items-center gap-1.5 text-sm text-ink-muted">
                      <Icon name="building" size={16} />
                      {doctor.facility.name} · {doctor.facility.district_name}
                    </p>
                    <p className="text-sm text-ink-muted">
                      {[...new Set(doctor.working_hours.map((h) => h.weekday))]
                        .map((d) => weekdays[d])
                        .join("، ")}
                    </p>
                    <span className="inline-flex min-h-11 items-center rounded-xl bg-brand-600 px-4 font-medium text-white">
                      {t("book")}
                    </span>
                  </Card>
                </Link>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}
