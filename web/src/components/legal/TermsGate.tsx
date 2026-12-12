"use client";

import { useTranslations } from "next-intl";
import Link from "next/link";
import { useState, type ReactNode } from "react";
import { Alert, Button, Card } from "@/components/ui";
import { api, ApiError } from "@/lib/client";
import { useApi } from "@/lib/hooks/useApi";
import type { Me } from "@/lib/types";

/**
 * Signed-in pages need the current terms and privacy policy accepted. Users accept on the
 * sign-in screen; this only shows after a new version is published.
 */
export function TermsGate({ children }: { children: ReactNode }) {
  const t = useTranslations("legal");
  const tf = useTranslations("footer");
  const tc = useTranslations("common");
  const { data: me, error, setData } = useApi<Me>("me");
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState<string | null>(null);

  if (!me && !error) return <p className="text-ink-muted">{tc("loading")}</p>;
  if (!me || me.terms_current) return <>{children}</>;

  async function accept() {
    setBusy(true);
    setFailed(null);
    try {
      setData(await api<Me>("me/terms/", { method: "POST" }));
    } catch (e) {
      setFailed(e instanceof ApiError ? (e.firstMessage ?? tc("error")) : tc("error"));
    } finally {
      setBusy(false);
    }
  }

  const link = "font-medium text-brand-700 underline";
  return (
    <Card className="mx-auto max-w-xl space-y-4" data-testid="terms-gate">
      <h1 className="text-xl font-bold">{t("gateTitle")}</h1>
      <p>{t("gateBody")}</p>
      <ul className="list-inside list-disc space-y-1">
        <li>
          <Link href="/terms" target="_blank" className={link}>
            {tf("terms")}
          </Link>
        </li>
        <li>
          <Link href="/privacy" target="_blank" className={link}>
            {tf("privacy")}
          </Link>
        </li>
      </ul>
      {failed && <Alert tone="error">{failed}</Alert>}
      <Button className="w-full" onClick={accept} disabled={busy}>
        {t("accept")}
      </Button>
    </Card>
  );
}
