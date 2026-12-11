"use client";

import { useTranslations } from "next-intl";
import { useState } from "react";
import { Card, TextField } from "@/components/ui";
import { todayInAden } from "@/lib/format";
import { useApi } from "@/lib/hooks/useApi";
import type { MyFacility } from "@/lib/types";

type Dashboard = {
  date: string;
  total: number;
  by_status: Record<string, number>;
  by_source: Record<string, number>;
  waiting_now: number;
  avg_wait_minutes: number | null;
  avg_consult_minutes: number | null;
  doctors: { doctor: number; name: string; total: number; done: number }[];
};

function Stat({ label, value }: { label: string; value: string | number }) {
  return (
    <Card className="text-center">
      <p className="text-sm text-ink-muted">{label}</p>
      <p className="text-3xl font-bold">{value}</p>
    </Card>
  );
}

export function TodayTab({ facility }: { facility: MyFacility }) {
  const t = useTranslations("ownerDashboard");
  const tc = useTranslations("common");
  const [date, setDate] = useState(todayInAden());
  const { data } = useApi<Dashboard>(`facilities/${facility.id}/dashboard?date=${date}`);
  const minutes = (value: number | null) =>
    value === null ? t("none") : t("minutes", { count: value });

  return (
    <div className="space-y-4" data-testid="owner-dashboard">
      <div className="max-w-xs">
        <TextField
          label={t("date")}
          type="date"
          value={date}
          onChange={(e) => setDate(e.target.value)}
        />
      </div>
      {!data && <p className="text-ink-muted">{tc("loading")}</p>}
      {data && (
        <>
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            <Stat label={t("total")} value={data.total} />
            <Stat label={t("done")} value={data.by_status.done ?? 0} />
            <Stat label={t("noShows")} value={data.by_status.no_show ?? 0} />
            <Stat label={t("cancelled")} value={data.by_status.cancelled ?? 0} />
            <Stat label={t("waitingNow")} value={data.waiting_now} />
            <Stat label={t("avgWait")} value={minutes(data.avg_wait_minutes)} />
            <Stat label={t("avgConsult")} value={minutes(data.avg_consult_minutes)} />
          </div>
          <Card>
            <h2 className="font-bold">{t("bySource")}</h2>
            <ul className="mt-2 grid grid-cols-2 gap-2 sm:grid-cols-5">
              {Object.entries(data.by_source).map(([source, count]) => (
                <li
                  key={source}
                  className="flex justify-between gap-2 rounded-lg bg-brand-50 px-3 py-2"
                >
                  <span>{t(`sources.${source}`)}</span>
                  <span className="font-bold">{count}</span>
                </li>
              ))}
            </ul>
          </Card>
          <Card>
            <h2 className="font-bold">{t("byDoctor")}</h2>
            <ul className="mt-2 divide-y divide-line">
              {data.doctors.map((d) => (
                <li key={d.doctor} className="flex justify-between gap-2 py-2">
                  <span>{d.name}</span>
                  <span>{t("doctorRow", { done: d.done, total: d.total })}</span>
                </li>
              ))}
            </ul>
          </Card>
        </>
      )}
    </div>
  );
}
