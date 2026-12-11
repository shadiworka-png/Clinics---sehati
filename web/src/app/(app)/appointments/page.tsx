"use client";

import { useTranslations } from "next-intl";
import Link from "next/link";
import { useState } from "react";
import { AppointmentCard } from "@/components/patient/AppointmentCard";
import { Alert, Tabs } from "@/components/ui";
import { api, ApiError } from "@/lib/client";
import { useApi } from "@/lib/hooks/useApi";
import type { Appointment, Page } from "@/lib/types";

type When = "upcoming" | "past";

export default function AppointmentsPage() {
  const t = useTranslations("appointments");
  const tc = useTranslations("common");
  const [when, setWhen] = useState<When>("upcoming");
  const { data, loading, reload } = useApi<Page<Appointment>>(`me/appointments?when=${when}`);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<{ tone: "info" | "error"; text: string } | null>(null);

  async function cancel(a: Appointment) {
    if (!window.confirm(t("cancelConfirm"))) return;
    setBusy(true);
    try {
      await api(`appointments/${a.id}/cancel`, { method: "POST", json: {} });
      setMessage({ tone: "info", text: t("cancelled") });
      await reload();
    } catch (e) {
      setMessage({ tone: "error", text: (e instanceof ApiError && e.firstMessage) || tc("error") });
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h1 className="text-2xl font-bold">{t("title")}</h1>
        <Link
          href="/search"
          className="inline-flex min-h-12 items-center rounded-xl bg-brand-600 px-4 font-medium text-white"
        >
          {t("findDoctor")}
        </Link>
      </div>
      <Tabs<When>
        tabs={[
          { id: "upcoming", label: t("upcoming") },
          { id: "past", label: t("past") },
        ]}
        active={when}
        onChange={setWhen}
      />
      {message && <Alert tone={message.tone}>{message.text}</Alert>}
      {loading && <p className="text-ink-muted">{tc("loading")}</p>}
      {data?.results.length === 0 && <p className="text-ink-muted">{t("none")}</p>}
      <ul className="space-y-3">
        {data?.results.map((a) => (
          <li key={a.id}>
            <AppointmentCard appointment={a} onCancel={cancel} busy={busy} />
          </li>
        ))}
      </ul>
    </div>
  );
}
