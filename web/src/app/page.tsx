import { getTranslations } from "next-intl/server";
import Link from "next/link";
import { PageShell } from "@/components/PageShell";
import { SystemStatus } from "@/components/SystemStatus";
import { Card, IconLabel, type IconName } from "@/components/ui";

// Render on each request so the status card is always current.
export const dynamic = "force-dynamic";

const features: { key: string; icon: IconName; href?: string }[] = [
  { key: "booking", icon: "calendar", href: "/search" },
  { key: "queue", icon: "queue", href: "/appointments" },
  { key: "record", icon: "record" },
  { key: "pharmacy", icon: "pill" },
];

export default async function HomePage() {
  const t = await getTranslations("home");
  return (
    <PageShell>
      <section className="space-y-3">
        <h1 className="text-2xl font-bold sm:text-3xl">{t("title")}</h1>
        <p className="max-w-2xl text-ink-muted">{t("intro")}</p>
        <p className="inline-block rounded-full bg-brand-100 px-3 py-1 text-sm font-medium text-brand-700">
          {t("pilot")}
        </p>
        <div className="flex flex-wrap gap-2">
          <Link
            href="/search"
            className="inline-flex min-h-12 items-center rounded-xl bg-brand-600 px-5 font-medium text-white hover:bg-brand-700"
          >
            {t("searchCta")}
          </Link>
          <Link
            href="/login"
            className="inline-flex min-h-12 items-center rounded-xl border border-line bg-surface px-5 font-medium hover:bg-brand-50"
          >
            {t("login")}
          </Link>
        </div>
      </section>

      <section className="mt-6 grid gap-3 sm:grid-cols-2" aria-label={t("title")}>
        {features.map(({ key, icon, href }) =>
          href ? (
            <Link key={key} href={href} className="block">
              <Card className="flex items-center justify-between gap-3 hover:border-brand-500">
                <IconLabel icon={icon}>{t(`features.${key}`)}</IconLabel>
              </Card>
            </Link>
          ) : (
            <Card key={key} className="flex items-center justify-between gap-3">
              <IconLabel icon={icon}>{t(`features.${key}`)}</IconLabel>
              <span className="text-sm text-ink-muted">{t("comingSoon")}</span>
            </Card>
          ),
        )}
      </section>

      <section className="mt-6">
        <SystemStatus />
      </section>
    </PageShell>
  );
}
