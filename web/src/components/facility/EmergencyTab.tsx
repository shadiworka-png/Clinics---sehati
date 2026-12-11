"use client";

import { useTranslations } from "next-intl";
import { Alert, Card } from "@/components/ui";
import { formatDate } from "@/lib/format";
import { useApi } from "@/lib/hooks/useApi";
import type { EmergencyRow, MyFacility, Page } from "@/lib/types";

/** For owners: their doctors' emergency uses judged not justified (no reasons, no patients). */
export function EmergencyTab({ facility }: { facility: MyFacility }) {
  const t = useTranslations("emergencyReview");
  const { data } = useApi<Page<EmergencyRow>>(`facilities/${facility.id}/emergency-access`);
  return (
    <div className="space-y-3">
      <Alert>{t("ownerIntro")}</Alert>
      {data?.results.length === 0 && <p className="text-ink-muted">{t("ownerEmpty")}</p>}
      {data?.results.map((row) => (
        <Card key={row.id}>
          <p className="font-medium">
            {row.doctor?.full_name} · {formatDate(row.starts_at)}
          </p>
          <p className="text-sm">{row.review_note}</p>
        </Card>
      ))}
    </div>
  );
}
