"use client";

import { useTranslations } from "next-intl";
import { useState, type FormEvent } from "react";
import { Alert, Button, Card, TextField } from "@/components/ui";
import { api, ApiError } from "@/lib/client";
import { formatYER } from "@/lib/format";
import { useApi } from "@/lib/hooks/useApi";
import type { Facility, Service } from "@/lib/types";

export function ServicesTab({ facility, isOwner }: { facility: Facility; isOwner: boolean }) {
  const t = useTranslations("services");
  const tc = useTranslations("common");
  const services = useApi<Service[]>(`facilities/${facility.id}/services`);
  const [form, setForm] = useState({ name: "", price_yer: "", duration_minutes: "15" });
  const [error, setError] = useState<string | null>(null);

  async function add(event: FormEvent) {
    event.preventDefault();
    setError(null);
    try {
      await api(`facilities/${facility.id}/services`, {
        method: "POST",
        json: {
          name: form.name,
          price_yer: Number(form.price_yer),
          duration_minutes: Number(form.duration_minutes),
        },
      });
      setForm({ name: "", price_yer: "", duration_minutes: "15" });
      await services.reload();
    } catch (e) {
      setError(e instanceof ApiError ? (e.firstMessage ?? tc("error")) : tc("error"));
    }
  }

  async function deactivate(service: Service) {
    await api(`facilities/${facility.id}/services/${service.id}`, { method: "DELETE" });
    await services.reload();
  }

  return (
    <div className="space-y-4">
      <Card>
        <ul className="divide-y divide-line" data-testid="services-list">
          {services.data?.length === 0 && <li className="py-2 text-ink-muted">{t("empty")}</li>}
          {services.data?.map((s) => (
            <li key={s.id} className="flex items-center justify-between gap-2 py-2">
              <div>
                <p className="font-medium">
                  {s.name}{" "}
                  {!s.is_active && <span className="text-sm text-danger">({t("inactive")})</span>}
                </p>
                <p className="text-sm text-ink-muted">
                  {formatYER(s.price_yer)} {tc("yer")} · {s.duration_minutes} {tc("minutes")}
                </p>
              </div>
              {isOwner && s.is_active && (
                <Button variant="secondary" onClick={() => deactivate(s)}>
                  {t("deactivate")}
                </Button>
              )}
            </li>
          ))}
        </ul>
      </Card>
      {isOwner && (
        <Card>
          <form onSubmit={add} className="space-y-3">
            <h3 className="text-lg font-bold">{t("add")}</h3>
            {error && <Alert tone="error">{error}</Alert>}
            <TextField
              label={t("name")}
              value={form.name}
              required
              onChange={(e) => setForm({ ...form, name: e.target.value })}
            />
            <TextField
              label={t("price")}
              type="number"
              inputMode="numeric"
              min={0}
              dir="ltr"
              required
              value={form.price_yer}
              onChange={(e) => setForm({ ...form, price_yer: e.target.value })}
            />
            <TextField
              label={t("duration")}
              type="number"
              inputMode="numeric"
              min={5}
              max={480}
              dir="ltr"
              value={form.duration_minutes}
              onChange={(e) => setForm({ ...form, duration_minutes: e.target.value })}
            />
            <Button type="submit">{tc("add")}</Button>
          </form>
        </Card>
      )}
    </div>
  );
}
