import { getTranslations } from "next-intl/server";
import Link from "next/link";
import type { ReactNode } from "react";
import { Icon } from "./ui";

export async function PageShell({ children, nav }: { children: ReactNode; nav?: ReactNode }) {
  const t = await getTranslations();
  return (
    <div className="flex min-h-dvh flex-col">
      <header className="border-b border-line bg-surface">
        <div className="mx-auto flex max-w-5xl items-center gap-3 px-4 py-3">
          <Icon name="heart" size={28} className="text-brand-600" />
          <div>
            <p className="text-xl font-bold leading-tight">{t("header.brand")}</p>
            <p className="text-sm text-ink-muted">{t("header.tagline")}</p>
          </div>
        </div>
      </header>
      {nav}
      <main className="mx-auto w-full max-w-5xl flex-1 px-4 py-6">{children}</main>
      <footer className="space-y-1 border-t border-line py-4 text-center text-sm text-ink-muted">
        <p>{t("footer.rights", { year: new Date().getFullYear() })}</p>
        <p className="flex justify-center gap-4">
          <Link href="/terms" className="underline">
            {t("footer.terms")}
          </Link>
          <Link href="/privacy" className="underline">
            {t("footer.privacy")}
          </Link>
        </p>
      </footer>
    </div>
  );
}
