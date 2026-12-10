"use client";

import { useTranslations } from "next-intl";
import { Button, Card } from "@/components/ui";
import { api } from "@/lib/client";
import { useApi } from "@/lib/hooks/useApi";
import type { Page } from "@/lib/types";

type P = { id: number; full_name: string; date_of_birth: string; phone: string };
type Dup = { id: number; patient_a: P; patient_b: P; reasons: string[] };

export default function DuplicatesPage() {
  const t = useTranslations("admin");
  const { data, reload } = useApi<Page<Dup>>("admin/duplicates?status=open");

  async function resolve(id: number, resolution: "not_duplicate" | "confirmed") {
    await api(`admin/duplicates/${id}/resolve`, { method: "POST", json: { resolution } });
    await reload();
  }

  const person = (p: P) => (
    <div>
      <p className="font-medium">{p.full_name}</p>
      <p className="text-sm text-ink-muted">
        <span dir="ltr">{p.date_of_birth}</span> · <span dir="ltr">{p.phone || "—"}</span>
      </p>
    </div>
  );

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-bold">{t("duplicatesTitle")}</h1>
      {data?.results.length === 0 && <p className="text-ink-muted">{t("noDuplicates")}</p>}
      {data?.results.map((d) => (
        <Card key={d.id} className="space-y-3">
          <div className="grid gap-3 sm:grid-cols-2">
            {person(d.patient_a)}
            {person(d.patient_b)}
          </div>
          <p className="text-sm">
            {d.reasons
              .map((r) => t(`reasons.${r as "name" | "date_of_birth" | "phone"}`))
              .join("، ")}
          </p>
          <div className="flex flex-wrap gap-2">
            <Button variant="secondary" onClick={() => resolve(d.id, "not_duplicate")}>
              {t("notDuplicate")}
            </Button>
            <Button onClick={() => resolve(d.id, "confirmed")}>{t("confirmDuplicate")}</Button>
          </div>
        </Card>
      ))}
    </div>
  );
}
