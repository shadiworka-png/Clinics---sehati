"use client";

import { use } from "react";
import { PrintInvoice } from "@/components/billing/PrintInvoice";

type Query = Record<string, string | string[] | undefined>;

export default function PrintFacilityInvoice({
  params,
  searchParams,
}: {
  params: Promise<{ fid: string; iid: string }>;
  searchParams: Promise<Query>;
}) {
  const { fid, iid } = use(params);
  const query = use(searchParams);
  const receipt = typeof query.receipt === "string" ? Number(query.receipt) || null : null;
  return (
    <PrintInvoice
      path={`facilities/${Number(fid)}/invoices/${Number(iid)}`}
      receiptId={receipt}
      size={query.size === "80" ? "80" : query.size === "a4" ? "a4" : "a5"}
    />
  );
}
