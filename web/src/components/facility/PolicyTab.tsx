"use client";

import { useTranslations } from "next-intl";
import { useState, type FormEvent } from "react";
import { Alert, Button, Card, TextField } from "@/components/ui";
import { api, ApiError } from "@/lib/client";
import { useApi } from "@/lib/hooks/useApi";
import type { MyFacility } from "@/lib/types";

type Policy = {
  booking_window_days: number;
  cancel_cutoff_minutes: number;
  no_show_grace_minutes: number;
  max_no_shows: number;
  no_show_period_days: number;
  block_days: number;
  allow_remote_queue: boolean;
};

const NUMBERS = [
  "booking_window_days",
  "cancel_cutoff_minutes",
  "no_show_grace_minutes",
  "max_no_shows",
  "no_show_period_days",
  "block_days",
] as const;

export function PolicyTab({ facility }: { facility: MyFacility }) {
  const t = useTranslations("policy");
  const tc = useTranslations("common");
  const { data, setData } = useApi<Policy>(`facilities/${facility.id}/policy`);
  const [edit, setEdit] = useState<Policy | null>(null);
  const [message, setMessage] = useState<{ tone: "info" | "error"; text: string } | null>(null);
  const policy = edit ?? data;

  async function save(event: FormEvent) {
    event.preventDefault();
    if (!policy) return;
    try {
      const saved = await api<Policy>(`facilities/${facility.id}/policy`, {
        method: "PUT",
        json: policy,
      });
      setData(saved);
      setEdit(null);
      setMessage({ tone: "info", text: t("saved") });
    } catch (e) {
      setMessage({ tone: "error", text: (e instanceof ApiError && e.firstMessage) || tc("error") });
    }
  }

  if (!policy) return <p className="text-ink-muted">{tc("loading")}</p>;
  return (
    <Card>
      <form onSubmit={save} className="space-y-3" data-testid="policy-form">
        <h2 className="text-lg font-bold">{t("title")}</h2>
        {message && <Alert tone={message.tone}>{message.text}</Alert>}
        <div className="grid gap-3 sm:grid-cols-2">
          {NUMBERS.map((name) => (
            <TextField
              key={name}
              label={t(name)}
              type="number"
              min={0}
              value={policy[name]}
              onChange={(e) => setEdit({ ...policy, [name]: Number(e.target.value) })}
            />
          ))}
        </div>
        <label className="flex min-h-12 items-center gap-2">
          <input
            type="checkbox"
            className="size-5"
            checked={policy.allow_remote_queue}
            onChange={(e) => setEdit({ ...policy, allow_remote_queue: e.target.checked })}
          />
          {t("allow_remote_queue")}
        </label>
        <Button type="submit">{tc("save")}</Button>
      </form>
    </Card>
  );
}
