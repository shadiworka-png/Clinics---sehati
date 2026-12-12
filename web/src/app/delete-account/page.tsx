import type { Metadata } from "next";
import Link from "next/link";
import { getTranslations } from "next-intl/server";
import { PageShell } from "@/components/PageShell";
import { PublicNav } from "@/components/PublicNav";
import { Card } from "@/components/ui";

export const metadata: Metadata = { title: "حذف الحساب" };

/** Public page the app stores link to: how a patient deletes their account. */
export default async function DeleteAccountPage() {
  const t = await getTranslations("deleteAccount");
  return (
    <PageShell nav={<PublicNav />}>
      <Card className="mx-auto max-w-3xl space-y-4">
        <h1 className="text-2xl font-bold">{t("title")}</h1>
        <p>{t("intro")}</p>
        <ul className="list-disc space-y-2 ps-6">
          <li>{t("fromApp")}</li>
          <li>{t("noApp")}</li>
        </ul>
        <h2 className="text-lg font-bold">{t("whatHappens")}</h2>
        <ul className="list-disc space-y-2 ps-6">
          <li>{t("stop")}</li>
          <li>{t("within")}</li>
          <li>{t("kept")}</li>
        </ul>
        <Link href="/privacy" className="text-brand-700 underline">
          {t("privacy")}
        </Link>
      </Card>
    </PageShell>
  );
}
