"use client";

import { useTranslations } from "next-intl";
import { use, useState } from "react";
import { InvoiceForm, type Source } from "@/components/billing/InvoiceForm";
import { InvoiceList } from "@/components/billing/InvoiceList";
import { ReportPanel, SubscriptionCard } from "@/components/billing/ReportPanel";
import { FacilitySettlements } from "@/components/billing/Settlements";
import { Alert, Tabs } from "@/components/ui";
import { useApi } from "@/lib/hooks/useApi";
import type { MyFacility, Role } from "@/lib/types";

type Tab = "list" | "new" | "report" | "subscription" | "settlements";
const BILLING: Role[] = ["owner", "receptionist", "lab_staff", "pharmacist"];

function sourceFrom(query: Record<string, string | string[] | undefined>): Source | undefined {
  const pick = (name: string) => {
    const value = query[name];
    return typeof value === "string" && /^\d+$/.test(value) ? Number(value) : undefined;
  };
  const appointment = pick("appointment");
  const lab_order = pick("lab_order");
  return appointment || lab_order ? { appointment, lab_order } : undefined;
}

/** Invoices and cash for the front desk; reports and the subscription for the owner. */
export default function BillingPage({
  params,
  searchParams,
}: {
  params: Promise<{ id: string }>;
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const { id } = use(params);
  const source = sourceFrom(use(searchParams));
  const t = useTranslations("billing");
  const tc = useTranslations("common");
  const mine = useApi<MyFacility[]>("me/facilities");
  const [tab, setTab] = useState<Tab>(source ? "new" : "list");
  const [openId, setOpenId] = useState<number | null>(null);
  const [formKey, setFormKey] = useState(0);

  const facility = mine.data?.find((f) => f.id === Number(id));
  if (mine.loading) return <p className="text-ink-muted">{tc("loading")}</p>;
  if (
    !facility ||
    facility.status !== "approved" ||
    !facility.roles.some((r) => BILLING.includes(r))
  ) {
    return <Alert tone="error">{tc("error")}</Alert>;
  }
  const isOwner = facility.roles.includes("owner");
  const tabs: { id: Tab; label: string }[] = [
    { id: "list", label: t("tabs.list") },
    { id: "new", label: t("tabs.new") },
    ...(isOwner
      ? [
          { id: "report" as const, label: t("tabs.report") },
          { id: "subscription" as const, label: t("tabs.subscription") },
          { id: "settlements" as const, label: t("tabs.settlements") },
        ]
      : []),
  ];

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-bold">
        {t("title")} · {facility.name}
      </h1>
      <Tabs tabs={tabs} active={tab} onChange={setTab} />
      {tab === "list" && (
        <InvoiceList
          facilityId={facility.id}
          isOwner={isOwner}
          openId={openId}
          onOpen={setOpenId}
        />
      )}
      {tab === "new" && (
        <InvoiceForm
          key={formKey}
          facilityId={facility.id}
          source={formKey === 0 ? source : undefined}
          onSaved={(invoice) => {
            setOpenId(invoice.id);
            setFormKey((k) => k + 1);
            setTab("list");
          }}
        />
      )}
      {tab === "report" && <ReportPanel facilityId={facility.id} />}
      {tab === "subscription" && <SubscriptionCard facilityId={facility.id} />}
      {tab === "settlements" && <FacilitySettlements facilityId={facility.id} />}
    </div>
  );
}
