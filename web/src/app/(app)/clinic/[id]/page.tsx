"use client";

import { useTranslations } from "next-intl";
import Link from "next/link";
import { use } from "react";
import { Alert, Card } from "@/components/ui";
import { useApi } from "@/lib/hooks/useApi";
import type { LabOrder, MyFacility } from "@/lib/types";
import { formatTime } from "@/lib/format";

type Entry = {
  id: number;
  status: string;
  queue_number: number | null;
  slot_start: string | null;
  patient: { id: number; full_name: string };
};

/** The doctor's own list for today; each patient opens the visit screen. */
export default function ClinicTodayPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const t = useTranslations("clinic");
  const tc = useTranslations("common");
  const ta = useTranslations("appointments");
  const tl = useTranslations("labs");
  const mine = useApi<MyFacility[]>("me/facilities");
  const facility = mine.data?.find((f) => f.id === Number(id));
  const queue = useApi<{ entries: Entry[] }>(
    facility?.doctor_id ? `facilities/${id}/doctors/${facility.doctor_id}/queue` : null,
  );

  const results = useApi<LabOrder[]>(facility?.doctor_id ? `facilities/${id}/lab-results` : null);
  if (mine.loading) return <p className="text-ink-muted">{tc("loading")}</p>;
  if (!facility?.doctor_id) return <Alert tone="error">{tc("error")}</Alert>;
  const entries = (queue.data?.entries ?? []).filter((e) => e.status !== "cancelled");

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-bold">
        {t("title")} · {facility.name}
      </h1>
      {queue.loading && <p className="text-ink-muted">{tc("loading")}</p>}
      {queue.data && entries.length === 0 && <p className="text-ink-muted">{t("empty")}</p>}
      <ul className="space-y-2">
        {entries.map((e) => (
          <li key={e.id}>
            <Link
              href={`/clinic/${id}/patients/${e.patient.id}`}
              className="block"
              data-testid="clinic-patient"
            >
              <Card className="flex items-center justify-between gap-2 hover:border-brand-500">
                <div>
                  <p className="font-medium">{e.patient.full_name}</p>
                  <p className="text-sm text-ink-muted">
                    {e.queue_number ? t("number", { n: e.queue_number }) : formatTime(e.slot_start)}{" "}
                    · {ta(`status.${e.status}`)}
                  </p>
                </div>
                <span className="text-brand-700 underline">{t("open")}</span>
              </Card>
            </Link>
          </li>
        ))}
      </ul>
      <h2 className="text-xl font-bold">{tl("readyTitle")}</h2>
      {results.data?.length === 0 && <p className="text-ink-muted">{tl("readyEmpty")}</p>}
      <ul className="space-y-2" data-testid="lab-ready-list">
        {results.data?.map((o) => (
          <li key={o.id}>
            <Link href={`/clinic/${id}/patients/${o.patient.id}`} className="block">
              <Card className="hover:border-brand-500">
                <p className="font-medium">{o.patient.full_name}</p>
                <p className="text-sm text-ink-muted">
                  {o.lab?.name} · {o.items.map((i) => i.test.name_ar).join("، ")}
                  {o.items.some((i) => i.flag === "low" || i.flag === "high") && (
                    <span className="ms-2 text-danger">{tl("abnormal")}</span>
                  )}
                </p>
              </Card>
            </Link>
          </li>
        ))}
      </ul>
    </div>
  );
}
