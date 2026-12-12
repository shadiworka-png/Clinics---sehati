"use client";

import { useTranslations } from "next-intl";
import { useState } from "react";
import { Alert, Button, Card, Tabs, TextField } from "@/components/ui";
import { api, ApiError } from "@/lib/client";
import { useApi } from "@/lib/hooks/useApi";
import type { EmergencyRow, Page } from "@/lib/types";

function Row({ row, onDone }: { row: EmergencyRow; onDone: () => void }) {
  const t = useTranslations("emergencyReview");
  const tc = useTranslations("common");
  const [note, setNote] = useState("");
  const [error, setError] = useState<string | null>(null);
  async function review(outcome: "justified" | "not_justified") {
    if (outcome === "not_justified" && !note.trim()) {
      setError(t("noteRequired"));
      return;
    }
    try {
      await api(`admin/emergency-access/${row.id}/review`, {
        method: "POST",
        json: { outcome, note },
      });
      onDone();
    } catch (e) {
      setError((e instanceof ApiError && e.firstMessage) || tc("error"));
    }
  }
  const when = new Date(row.starts_at).toLocaleString("ar-YE", {
    timeZone: "Asia/Aden",
    numberingSystem: "latn",
  });
  return (
    <Card className="space-y-2" data-testid="emergency-row">
      <p className="font-medium">
        {row.doctor?.full_name} · {row.facility?.name} · {t("patient", { id: row.patient ?? 0 })}
      </p>
      <p className="text-sm text-ink-muted">{when}</p>
      <p>
        <span className="text-ink-muted">{t("reason")}: </span>
        {row.reason}
      </p>
      {row.review === "pending" ? (
        <>
          <TextField label={t("note")} value={note} onChange={(e) => setNote(e.target.value)} />
          <div className="flex gap-2">
            <Button onClick={() => review("justified")}>{t("justified")}</Button>
            <Button
              variant="secondary"
              className="text-danger"
              onClick={() => review("not_justified")}
            >
              {t("notJustified")}
            </Button>
          </div>
        </>
      ) : (
        <p className="text-sm">
          {t("reviewed", {
            outcome: row.review === "justified" ? t("justified") : t("notJustified"),
          })}
          {row.review_note ? ` · ${row.review_note}` : null}
        </p>
      )}
      {error && <Alert tone="error">{error}</Alert>}
    </Card>
  );
}

export default function EmergencyReviewPage() {
  const t = useTranslations("emergencyReview");
  const tc = useTranslations("common");
  const [tab, setTab] = useState<"pending" | "all">("pending");
  const list = useApi<Page<EmergencyRow>>(
    tab === "pending" ? "admin/emergency-access?review=pending" : "admin/emergency-access",
  );
  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-bold">{t("title")}</h1>
      <Tabs
        tabs={[
          { id: "pending", label: t("pending") },
          { id: "all", label: t("all") },
        ]}
        active={tab}
        onChange={setTab}
      />
      {list.error && <Alert tone="error">{tc("error")}</Alert>}
      {list.data?.results.length === 0 && <p className="text-ink-muted">{t("empty")}</p>}
      {list.data?.results.map((row) => (
        <Row key={row.id} row={row} onDone={() => void list.reload()} />
      ))}
    </div>
  );
}
