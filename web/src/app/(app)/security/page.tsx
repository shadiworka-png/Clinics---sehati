"use client";

import { useTranslations } from "next-intl";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense } from "react";
import { TwoFactorSetup } from "@/components/auth/TwoFactorSetup";
import { Alert, Card } from "@/components/ui";
import { useApi } from "@/lib/hooks/useApi";
import type { Me } from "@/lib/types";

function SecurityContent() {
  const t = useTranslations("twofa");
  const router = useRouter();
  const next = useSearchParams().get("next");
  const { data: me } = useApi<Me>("me");
  const safeNext = next && next.startsWith("/") && !next.startsWith("//") ? next : "/dashboard";

  return (
    <Card className="mx-auto max-w-md space-y-4">
      {me?.has_totp ? (
        <Alert>{t("enabled")}</Alert>
      ) : (
        me && (
          <>
            {next && <Alert tone="warn">{t("stepUpIntro")}</Alert>}
            <TwoFactorSetup onDone={() => router.replace(safeNext)} />
          </>
        )
      )}
    </Card>
  );
}

export default function SecurityPage() {
  return (
    <Suspense>
      <SecurityContent />
    </Suspense>
  );
}
