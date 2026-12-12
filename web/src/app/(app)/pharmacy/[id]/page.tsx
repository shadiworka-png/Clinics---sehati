"use client";

import { useTranslations } from "next-intl";
import { use, useState } from "react";
import { PharmacyStock } from "@/components/pharmacy/PharmacyStock";
import { PharmacyHistory, PharmacyWork } from "@/components/pharmacy/PharmacyWork";
import { Alert, Tabs } from "@/components/ui";
import { useApi } from "@/lib/hooks/useApi";
import type { MyFacility } from "@/lib/types";

type Tab = "work" | "stock" | "history";

/** The pharmacy dashboard: dispensing for pharmacists, stock for pharmacists and the owner. */
export default function PharmacyPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const t = useTranslations("rx");
  const tc = useTranslations("common");
  const mine = useApi<MyFacility[]>("me/facilities");
  const facility = mine.data?.find((f) => f.id === Number(id));
  const pharmacist = facility?.roles.includes("pharmacist") ?? false;
  const [chosen, setChosen] = useState<Tab | null>(null);

  if (mine.loading) return <p className="text-ink-muted">{tc("loading")}</p>;
  if (!facility || facility.kind !== "pharmacy" || facility.status !== "approved") {
    return <Alert tone="error">{tc("error")}</Alert>;
  }
  const tabs: { id: Tab; label: string }[] = [
    ...(pharmacist ? [{ id: "work" as const, label: t("work") }] : []),
    { id: "stock", label: t("stock") },
    ...(pharmacist ? [{ id: "history" as const, label: t("history") }] : []),
  ];
  const tab: Tab = chosen ?? (pharmacist ? "work" : "stock");

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-bold">{facility.name}</h1>
      <Tabs tabs={tabs} active={tab} onChange={setChosen} />
      {tab === "work" && <PharmacyWork pharmacyId={facility.id} />}
      {tab === "stock" && <PharmacyStock pharmacyId={facility.id} />}
      {tab === "history" && <PharmacyHistory pharmacyId={facility.id} />}
    </div>
  );
}
