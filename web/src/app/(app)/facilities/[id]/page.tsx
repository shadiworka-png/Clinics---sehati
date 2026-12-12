"use client";

import { useTranslations } from "next-intl";
import Link from "next/link";
import { use, useState } from "react";
import { DoctorsTab } from "@/components/facility/DoctorsTab";
import { EmergencyTab } from "@/components/facility/EmergencyTab";
import { PolicyTab } from "@/components/facility/PolicyTab";
import { TodayTab } from "@/components/facility/TodayTab";
import { ProfileTab } from "@/components/facility/ProfileTab";
import { ServicesTab } from "@/components/facility/ServicesTab";
import { StaffTab } from "@/components/facility/StaffTab";
import { Alert, Tabs } from "@/components/ui";
import { useApi } from "@/lib/hooks/useApi";
import type { MyFacility } from "@/lib/types";

type Tab = "profile" | "staff" | "doctors" | "services" | "rules" | "today" | "emergency";

export default function FacilityPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const t = useTranslations("facility");
  const tc = useTranslations("common");
  const td = useTranslations("desk");
  const mine = useApi<MyFacility[]>("me/facilities");
  const [tab, setTab] = useState<Tab>("profile");

  const facility = mine.data?.find((f) => f.id === Number(id));
  if (mine.loading) return <p className="text-ink-muted">{tc("loading")}</p>;
  if (!facility) return <Alert tone="error">{tc("error")}</Alert>;

  const isOwner = facility.roles.includes("owner");
  const approved = facility.status === "approved";
  const tabs: { id: Tab; label: string }[] = [{ id: "profile", label: t("tabs.profile") }];
  if (approved) {
    if (isOwner) tabs.push({ id: "staff", label: t("tabs.staff") });
    if (facility.kind === "clinic") tabs.push({ id: "doctors", label: t("tabs.doctors") });
    tabs.push({ id: "services", label: t("tabs.services") });
    if (isOwner && facility.kind === "clinic") {
      tabs.push({ id: "today", label: t("tabs.today") });
      tabs.push({ id: "rules", label: t("tabs.rules") });
      tabs.push({ id: "emergency", label: t("tabs.emergency") });
    }
  }
  const frontDesk = facility.roles.includes("owner") || facility.roles.includes("receptionist");

  return (
    <div className="space-y-4">
      {approved && frontDesk && facility.kind === "clinic" && (
        <Link
          href={`/desk/${facility.id}`}
          className="flex min-h-14 items-center justify-center rounded-xl bg-brand-600 px-5 text-lg font-bold text-white hover:bg-brand-700"
          data-testid="open-desk"
        >
          {td("open")}
        </Link>
      )}
      {approved && facility.doctor_id && facility.kind === "clinic" && (
        <Link
          href={`/clinic/${facility.id}`}
          className="flex min-h-14 items-center justify-center rounded-xl bg-brand-600 px-5 text-lg font-bold text-white hover:bg-brand-700"
          data-testid="open-clinic"
        >
          {t("openClinic")}
        </Link>
      )}
      {approved &&
        facility.kind === "lab" &&
        (facility.roles.includes("owner") || facility.roles.includes("lab_staff")) && (
          <Link
            href={`/lab/${facility.id}`}
            className="flex min-h-14 items-center justify-center rounded-xl bg-brand-600 px-5 text-lg font-bold text-white hover:bg-brand-700"
            data-testid="open-lab"
          >
            {t("openLab")}
          </Link>
        )}
      {approved &&
        facility.kind === "pharmacy" &&
        (facility.roles.includes("owner") || facility.roles.includes("pharmacist")) && (
          <Link
            href={`/pharmacy/${facility.id}`}
            className="flex min-h-14 items-center justify-center rounded-xl bg-brand-600 px-5 text-lg font-bold text-white hover:bg-brand-700"
            data-testid="open-pharmacy"
          >
            {t("openPharmacy")}
          </Link>
        )}
      {approved &&
        facility.roles.some((r) =>
          ["owner", "receptionist", "lab_staff", "pharmacist"].includes(r),
        ) && (
          <Link
            href={`/billing/${facility.id}`}
            className="flex min-h-14 items-center justify-center rounded-xl border-2 border-brand-600 px-5 text-lg font-bold text-brand-700 hover:bg-brand-50"
            data-testid="open-billing"
          >
            {t("openBilling")}
          </Link>
        )}
      <Tabs tabs={tabs} active={tab} onChange={setTab} />
      {!approved && isOwner && <Alert tone="warn">{t("notApprovedYet")}</Alert>}
      {tab === "profile" && (
        <ProfileTab facility={facility} isOwner={isOwner} onChange={() => void mine.reload()} />
      )}
      {tab === "staff" && <StaffTab facility={facility} />}
      {tab === "doctors" && <DoctorsTab facility={facility} isOwner={isOwner} />}
      {tab === "services" && <ServicesTab facility={facility} isOwner={isOwner} />}
      {tab === "today" && <TodayTab facility={facility} />}
      {tab === "rules" && <PolicyTab facility={facility} />}
      {tab === "emergency" && <EmergencyTab facility={facility} />}
    </div>
  );
}
