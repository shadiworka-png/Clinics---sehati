"use client";

import { useTranslations } from "next-intl";
import { use, useState } from "react";
import { LabPrices } from "@/components/labs/LabPrices";
import { LabWork } from "@/components/labs/LabWork";
import { Alert, Tabs } from "@/components/ui";
import { useApi } from "@/lib/hooks/useApi";
import type { MyFacility } from "@/lib/types";

type Tab = "work" | "prices";

/** The lab dashboard: work list for lab staff, prices for staff and the owner. */
export default function LabPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const t = useTranslations("labs");
  const tc = useTranslations("common");
  const mine = useApi<MyFacility[]>("me/facilities");
  const facility = mine.data?.find((f) => f.id === Number(id));
  const staff = facility?.roles.includes("lab_staff") ?? false;
  const [chosen, setChosen] = useState<Tab | null>(null);

  if (mine.loading) return <p className="text-ink-muted">{tc("loading")}</p>;
  if (!facility || facility.kind !== "lab" || facility.status !== "approved") {
    return <Alert tone="error">{tc("error")}</Alert>;
  }
  const tabs: { id: Tab; label: string }[] = [
    ...(staff ? [{ id: "work" as const, label: t("work") }] : []),
    { id: "prices", label: t("prices") },
  ];
  const tab: Tab = chosen ?? (staff ? "work" : "prices");

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-bold">{facility.name}</h1>
      <Tabs tabs={tabs} active={tab} onChange={setChosen} />
      {tab === "work" && <LabWork labId={facility.id} />}
      {tab === "prices" && <LabPrices labId={facility.id} />}
    </div>
  );
}
