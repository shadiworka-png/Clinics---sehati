"use client";

import { useTranslations } from "next-intl";
import { useRouter } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";
import { Alert, Button, Card, SelectField, TextField } from "@/components/ui";
import { api, ApiError } from "@/lib/client";
import { useApi } from "@/lib/hooks/useApi";
import type { Facility, Named } from "@/lib/types";

export default function NewFacilityPage() {
  const t = useTranslations("facility");
  const tk = useTranslations("kinds");
  const tc = useTranslations("common");
  const router = useRouter();
  const { data: districts } = useApi<Named[]>("districts");
  const [form, setForm] = useState({
    kind: "clinic",
    name: "",
    district: "",
    address: "",
    phone: "",
    description: "",
  });
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  // Registering a facility makes you an owner, which needs 2FA first.
  const { data: me } = useApi<{ has_totp: boolean }>("me");
  useEffect(() => {
    if (me && !me.has_totp) router.replace("/security?next=/facilities/new");
  }, [me, router]);

  const set = (key: keyof typeof form) => (e: { target: { value: string } }) =>
    setForm({ ...form, [key]: e.target.value });

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const facility = await api<Facility>("facilities", {
        method: "POST",
        json: { ...form, district: Number(form.district) },
      });
      router.replace(`/facilities/${facility.id}`);
    } catch (e) {
      if (e instanceof ApiError && e.data.code === "mfa_required") {
        router.replace("/security?next=/facilities/new");
        return;
      }
      setError(e instanceof ApiError ? (e.firstMessage ?? tc("error")) : tc("error"));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card className="mx-auto max-w-xl">
      <form onSubmit={submit} className="space-y-4">
        <h1 className="text-2xl font-bold">{t("registerTitle")}</h1>
        {error && <Alert tone="error">{error}</Alert>}
        <SelectField label={t("kind")} value={form.kind} onChange={set("kind")}>
          {(["clinic", "lab", "pharmacy"] as const).map((k) => (
            <option key={k} value={k}>
              {tk(k)}
            </option>
          ))}
        </SelectField>
        <TextField
          label={t("name")}
          value={form.name}
          onChange={set("name")}
          required
          maxLength={150}
        />
        <SelectField
          label={t("district")}
          value={form.district}
          onChange={set("district")}
          required
        >
          <option value="">{t("chooseDistrict")}</option>
          {districts?.map((d) => (
            <option key={d.id} value={d.id}>
              {d.name}
            </option>
          ))}
        </SelectField>
        <TextField label={t("address")} value={form.address} onChange={set("address")} required />
        <TextField
          label={t("phone")}
          type="tel"
          dir="ltr"
          value={form.phone}
          onChange={set("phone")}
          required
        />
        <TextField
          label={t("description")}
          value={form.description}
          onChange={set("description")}
        />
        <Button type="submit" className="w-full" disabled={busy}>
          {t("register")}
        </Button>
      </form>
    </Card>
  );
}
