import { getTranslations } from "next-intl/server";
import Link from "next/link";
import { readTokens } from "@/lib/server/session";
import { Icon } from "./ui";

/** Navigation on public pages: search for everyone, account links once signed in. */
export async function PublicNav() {
  const t = await getTranslations("nav");
  const th = await getTranslations("home");
  const { access, refresh } = await readTokens();
  const signedIn = Boolean(access || refresh);
  const link = "inline-flex min-h-11 items-center gap-1.5 rounded-lg px-3 hover:bg-brand-50";
  return (
    <nav className="border-b border-line bg-surface" aria-label={t("search")}>
      <div className="mx-auto flex max-w-5xl flex-wrap items-center gap-1 px-2 py-1 text-sm">
        <Link href="/search" className={link}>
          <Icon name="search" size={18} />
          {t("search")}
        </Link>
        {signedIn ? (
          <>
            <Link href="/appointments" className={link}>
              <Icon name="calendar" size={18} />
              {t("appointments")}
            </Link>
            <Link href="/dashboard" className={`${link} ms-auto`}>
              <Icon name="building" size={18} />
              {t("dashboard")}
            </Link>
          </>
        ) : (
          <Link href="/login" className={`${link} ms-auto`}>
            {th("login")}
          </Link>
        )}
      </div>
    </nav>
  );
}
