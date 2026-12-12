"use client";

import { useTranslations } from "next-intl";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { session } from "@/lib/client";
import { idbClear } from "@/lib/idb";
import { useApi } from "@/lib/hooks/useApi";
import type { Me } from "@/lib/types";
import { Icon } from "./ui";

export function AppNav() {
  const t = useTranslations("nav");
  const router = useRouter();
  const { data: me } = useApi<Me>("me");

  async function logout() {
    await session("logout");
    await idbClear().catch(() => undefined); // no patient names stay on a shared device
    router.replace("/login");
  }

  const link = "inline-flex min-h-11 items-center gap-1.5 rounded-lg px-3 hover:bg-brand-50";
  return (
    <nav className="border-b border-line bg-surface" aria-label={t("dashboard")}>
      <div className="mx-auto flex max-w-5xl flex-wrap items-center gap-1 px-2 py-1 text-sm">
        <Link href="/dashboard" className={link}>
          <Icon name="building" size={18} />
          {t("dashboard")}
        </Link>
        <Link href="/search" className={link}>
          <Icon name="search" size={18} />
          {t("search")}
        </Link>
        <Link href="/appointments" className={link}>
          <Icon name="calendar" size={18} />
          {t("appointments")}
        </Link>
        <Link href="/record" className={link}>
          <Icon name="heart" size={18} />
          {t("record")}
        </Link>
        <Link href="/invoices" className={link}>
          <Icon name="record" size={18} />
          {t("invoices")}
        </Link>
        <Link href="/profile" className={link}>
          <Icon name="users" size={18} />
          {t("profile")}
        </Link>
        {me?.is_platform_admin && (
          <>
            <Link href="/admin" className={link}>
              <Icon name="shield" size={18} />
              {t("admin")}
            </Link>
            <Link href="/admin/users" className={link}>
              <Icon name="users" size={18} />
              {t("users")}
            </Link>
            <Link href="/admin/emergency" className={link}>
              <Icon name="alert" size={18} />
              {t("emergency")}
            </Link>
            <Link href="/admin/billing" className={link}>
              <Icon name="building" size={18} />
              {t("billing")}
            </Link>
            <Link href="/admin/duplicates" className={link}>
              <Icon name="record" size={18} />
              {t("duplicates")}
            </Link>
          </>
        )}
        <Link href="/security" className={link}>
          <Icon name="shield" size={18} />
          {t("security")}
        </Link>
        <button type="button" onClick={logout} className={`${link} ms-auto text-danger`}>
          <Icon name="logout" size={18} />
          {t("logout")}
        </button>
      </div>
    </nav>
  );
}
