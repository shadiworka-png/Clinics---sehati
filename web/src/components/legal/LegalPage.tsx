import { getTranslations } from "next-intl/server";
import { PageShell } from "@/components/PageShell";
import { PublicNav } from "@/components/PublicNav";
import { Alert, Card } from "@/components/ui";
import { getLegal } from "@/lib/api";
import { LegalText } from "./LegalText";

/** Public page for the terms of use or the privacy policy. */
export async function LegalPage({ which }: { which: "terms" | "privacy" }) {
  const t = await getTranslations("legal");
  const legal = await getLegal();
  const doc = legal?.[which];
  return (
    <PageShell nav={<PublicNav />}>
      <Card className="mx-auto max-w-3xl space-y-4">
        {doc && legal ? (
          <>
            <h1 className="text-2xl font-bold">{doc.title}</h1>
            <p className="text-sm text-ink-muted">
              {t("version")}: <bdi dir="ltr">{legal.terms_version}</bdi>
              {legal.draft && ` · ${t("draft")}`}
            </p>
            <LegalText doc={doc} />
          </>
        ) : (
          <Alert tone="warn">{t("unavailable")}</Alert>
        )}
      </Card>
    </PageShell>
  );
}
