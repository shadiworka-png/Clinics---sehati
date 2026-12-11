"use client";

import { useTranslations } from "next-intl";
import { use, useState } from "react";
import { DoctorsTab } from "@/components/facility/DoctorsTab";
import { ProfileTab } from "@/components/facility/ProfileTab";
import { ServicesTab } from "@/components/facility/ServicesTab";
import { StaffTab } from "@/components/facility/StaffTab";
import { Alert, Tabs } from "@/components/ui";
import { useApi } from "@/lib/hooks/useApi";
import type { MyFacility } from "@/lib/types";

type Tab = "profile" | "staff" | "doctors" | "services";

export default function FacilityPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const t = useTranslations("facility");
  const tc = useTranslations("common");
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
  }

  return (
    <div className="space-y-4">
      <Tabs tabs={tabs} active={tab} onChange={setTab} />
      {!approved && isOwner && <Alert tone="warn">{t("notApprovedYet")}</Alert>}
      {tab === "profile" && (
        <ProfileTab facility={facility} isOwner={isOwner} onChange={() => void mine.reload()} />
      )}
      {tab === "staff" && <StaffTab facility={facility} />}
      {tab === "doctors" && <DoctorsTab facility={facility} isOwner={isOwner} />}
      {tab === "services" && <ServicesTab facility={facility} isOwner={isOwner} />}
    </div>
  );
}
