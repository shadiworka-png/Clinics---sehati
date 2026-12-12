"use client";

import { useTranslations } from "next-intl";
import { useState, type ReactNode } from "react";
import { Alert, Button, Card } from "@/components/ui";
import { api, ApiError } from "@/lib/client";
import { useApi } from "@/lib/hooks/useApi";
import type { Legal, Me } from "@/lib/types";
import { LegalText } from "./LegalText";

/** Before a user first opens their medical record, explain in plain words who can see it. */
export function RecordConsent({ children }: { children: ReactNode }) {
  const t = useTranslations("legal");
  const tc = useTranslations("common");
  const { data: me, error, setData } = useApi<Me>("me");
  const legal = useApi<Legal>(me && !me.record_consent_current ? "legal/" : null);
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState<string | null>(null);

  if (!me && !error) return <p className="text-ink-muted">{tc("loading")}</p>;
  if (!me || me.record_consent_current) return <>{children}</>;

  async function accept() {
    setBusy(true);
    setFailed(null);
    try {
      setData(await api<Me>("me/record-consent/", { method: "POST" }));
    } catch (e) {
      setFailed(e instanceof ApiError ? (e.firstMessage ?? tc("error")) : tc("error"));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card className="mx-auto max-w-xl space-y-4" data-testid="record-consent">
      {legal.data ? (
        <LegalText doc={legal.data.record_consent} />
      ) : (
        <p className="text-ink-muted">{legal.error ? t("unavailable") : tc("loading")}</p>
      )}
      {failed && <Alert tone="error">{failed}</Alert>}
      <Button className="w-full" onClick={accept} disabled={busy || !legal.data}>
        {t("consentAccept")}
      </Button>
    </Card>
  );
}
