"use client";

import { useTranslations } from "next-intl";
import { useState } from "react";
import { Button, Card, TextField } from "@/components/ui";
import { api } from "@/lib/client";
import { useApi } from "@/lib/hooks/useApi";
import type { Page } from "@/lib/types";

type AdminUser = {
  id: number;
  phone: string;
  full_name: string;
  is_active: boolean;
  is_platform_admin: boolean;
};

export default function AdminUsersPage() {
  const t = useTranslations("admin");
  const [query, setQuery] = useState("");
  const [submitted, setSubmitted] = useState("");
  const { data, reload } = useApi<Page<AdminUser>>(
    `admin/users${submitted ? `?q=${encodeURIComponent(submitted)}` : ""}`,
  );

  async function toggle(user: AdminUser) {
    await api(`admin/users/${user.id}`, { method: "PATCH", json: { is_active: !user.is_active } });
    await reload();
  }

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-bold">{t("usersTitle")}</h1>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          setSubmitted(query);
        }}
      >
        <TextField
          label={t("searchUsers")}
          type="search"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
        />
      </form>
      <Card>
        <ul className="divide-y divide-line">
          {data?.results.map((u) => (
            <li key={u.id} className="flex items-center justify-between gap-2 py-2">
              <div>
                <p className="font-medium">
                  {u.full_name || "—"}{" "}
                  {!u.is_active && <span className="text-sm text-danger">({t("inactive")})</span>}
                </p>
                <p dir="ltr" className="text-end text-sm text-ink-muted">
                  {u.phone}
                </p>
              </div>
              {!u.is_platform_admin && (
                <Button variant="secondary" onClick={() => toggle(u)}>
                  {u.is_active ? t("deactivate") : t("activate")}
                </Button>
              )}
            </li>
          ))}
        </ul>
      </Card>
    </div>
  );
}
