"use client";

import { useTranslations } from "next-intl";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState, type FormEvent } from "react";
import { Alert, Button, Card, SelectField, TextField } from "@/components/ui";
import { api, ApiError } from "@/lib/client";
import { useApi } from "@/lib/hooks/useApi";
import { safeNext } from "@/lib/nav";
import type { Patient } from "@/lib/types";

type Form = { full_name: string; date_of_birth: string; sex: string; relationship?: string };

function PersonFields({
  form,
  setForm,
  withRelationship,
}: {
  form: Form;
  setForm: (f: Form) => void;
  withRelationship?: boolean;
}) {
  const t = useTranslations("profile");
  return (
    <div className="grid gap-3 sm:grid-cols-2">
      <TextField
        label={t("fullName")}
        value={form.full_name}
        onChange={(e) => setForm({ ...form, full_name: e.target.value })}
        required
      />
      <TextField
        label={t("dob")}
        type="date"
        value={form.date_of_birth}
        onChange={(e) => setForm({ ...form, date_of_birth: e.target.value })}
        required
      />
      <SelectField
        label={t("sex")}
        value={form.sex}
        onChange={(e) => setForm({ ...form, sex: e.target.value })}
      >
        <option value="male">{t("male")}</option>
        <option value="female">{t("female")}</option>
      </SelectField>
      {withRelationship && (
        <TextField
          label={t("relationship")}
          hint={t("relationshipHint")}
          value={form.relationship ?? ""}
          onChange={(e) => setForm({ ...form, relationship: e.target.value })}
        />
      )}
    </div>
  );
}

function ProfileForms() {
  const t = useTranslations("profile");
  const tc = useTranslations("common");
  const router = useRouter();
  const next = safeNext(useSearchParams().get("next"));
  const { data: me, setData: setMe } = useApi<Patient>("me/patient");
  const { data: family, reload: reloadFamily } = useApi<Patient[]>("me/dependents");
  const [mine, setMine] = useState<Form | null>(null);
  const [member, setMember] = useState<Form>({
    full_name: "",
    date_of_birth: "",
    sex: "male",
    relationship: "",
  });
  const [message, setMessage] = useState<{ tone: "info" | "error"; text: string } | null>(null);
  const [busy, setBusy] = useState(false);

  const current: Form = mine ?? {
    full_name: me?.full_name ?? "",
    date_of_birth: me?.date_of_birth ?? "",
    sex: me?.sex ?? "male",
  };

  async function run(fn: () => Promise<void>) {
    setBusy(true);
    setMessage(null);
    try {
      await fn();
    } catch (e) {
      setMessage({ tone: "error", text: (e instanceof ApiError && e.firstMessage) || tc("error") });
    } finally {
      setBusy(false);
    }
  }

  const saveMine = (event: FormEvent) => {
    event.preventDefault();
    return run(async () => {
      const saved = await api<Patient>("me/patient", { method: "PUT", json: current });
      setMe(saved);
      setMine(null);
      setMessage({ tone: "info", text: t("saved") });
      if (next) router.push(next);
    });
  };

  const addMember = (event: FormEvent) => {
    event.preventDefault();
    return run(async () => {
      await api("me/dependents", { method: "POST", json: member });
      setMember({ full_name: "", date_of_birth: "", sex: "male", relationship: "" });
      await reloadFamily();
    });
  };

  return (
    <div className="space-y-5">
      <h1 className="text-2xl font-bold">{t("title")}</h1>
      {message && <Alert tone={message.tone}>{message.text}</Alert>}
      <Card>
        <form onSubmit={saveMine} className="space-y-3" data-testid="my-profile">
          <h2 className="text-lg font-bold">{t("mine")}</h2>
          <PersonFields form={current} setForm={setMine} />
          <Button type="submit" disabled={busy}>
            {tc("save")}
          </Button>
        </form>
      </Card>
      <Card className="space-y-3">
        <h2 className="text-lg font-bold">{t("family")}</h2>
        <p className="text-ink-muted">{t("familyHint")}</p>
        {family?.length === 0 && <p>{t("noFamily")}</p>}
        <ul className="divide-y divide-line">
          {family?.map((p) => (
            <li key={p.id} className="flex justify-between gap-2 py-2">
              <span>{p.full_name}</span>
              <span className="text-ink-muted">{p.relationship}</span>
            </li>
          ))}
        </ul>
        <form onSubmit={addMember} className="space-y-3">
          <PersonFields form={member} setForm={setMember} withRelationship />
          <Button type="submit" variant="secondary" disabled={busy}>
            {t("addMember")}
          </Button>
        </form>
      </Card>
    </div>
  );
}

export default function ProfilePage() {
  return (
    <Suspense>
      <ProfileForms />
    </Suspense>
  );
}
