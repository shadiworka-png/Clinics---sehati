"use client";

import { useTranslations } from "next-intl";
import type { FacilityStatus } from "@/lib/types";
import { StatusBadge } from "./ui";

const tone = {
  approved: "ok",
  pending: "warn",
  needs_info: "warn",
  rejected: "danger",
  suspended: "danger",
} as const;

export function FacilityStatusBadge({ status }: { status: FacilityStatus }) {
  const t = useTranslations("facilityStatus");
  return <StatusBadge tone={tone[status]} label={t(status)} />;
}
