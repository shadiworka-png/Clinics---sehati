"use client";

import { useTranslations } from "next-intl";
import { useParams, useSearchParams } from "next/navigation";
import { Suspense } from "react";
import { AppointmentCard } from "@/components/patient/AppointmentCard";
import { LivePosition } from "@/components/patient/LivePosition";
import { Alert } from "@/components/ui";
import { useApi } from "@/lib/hooks/useApi";
import type { Appointment } from "@/lib/types";

function AppointmentDetail() {
  const t = useTranslations("appointments");
  const tc = useTranslations("common");
  const { id } = useParams<{ id: string }>();
  const isNew = useSearchParams().get("new") === "1";
  const { data: appointment, error } = useApi<Appointment>(`appointments/${id}`);

  if (error) return <p className="text-danger">{tc("error")}</p>;
  if (!appointment) return <p className="text-ink-muted">{tc("loading")}</p>;
  return (
    <div className="space-y-4">
      {isNew && <Alert>{t("booked")}</Alert>}
      <LivePosition appointmentId={appointment.id} />
      <AppointmentCard appointment={appointment} />
    </div>
  );
}

export default function AppointmentPage() {
  return (
    <Suspense>
      <AppointmentDetail />
    </Suspense>
  );
}
