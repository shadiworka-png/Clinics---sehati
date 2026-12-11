"use client";

import { useTranslations } from "next-intl";
import { Card } from "@/components/ui";
import type { MedicalProfile } from "@/lib/types";

/** Allergies first and in red: the one thing every doctor must see. */
export function ProfileSummary({ profile }: { profile: MedicalProfile }) {
  const t = useTranslations("record");
  const tv = useTranslations("visit");
  const row = (label: string, value: string) => (
    <div>
      <dt className="text-sm text-ink-muted">{label}</dt>
      <dd>{value || t("unknown")}</dd>
    </div>
  );
  return (
    <Card className="space-y-3" data-testid="medical-profile">
      <div
        className={`rounded-xl border px-3 py-2 ${profile.allergies ? "border-red-200 bg-red-50 text-danger" : "border-line"}`}
      >
        <p className="text-sm font-medium">{tv("allergiesFirst")}</p>
        <p className="font-bold" data-testid="allergies">
          {profile.allergies || tv("noAllergies")}
        </p>
      </div>
      <dl className="grid gap-2 sm:grid-cols-2">
        {row(t("chronic"), profile.chronic_conditions)}
        {row(t("medications"), profile.medications)}
        {row(t("bloodType"), profile.blood_type)}
      </dl>
    </Card>
  );
}
