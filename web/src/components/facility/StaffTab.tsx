"use client";

import { useTranslations } from "next-intl";
import { useState, type FormEvent } from "react";
import { Alert, Button, Card, SelectField, TextField } from "@/components/ui";
import { api, ApiError } from "@/lib/client";
import { useApi } from "@/lib/hooks/useApi";
import type { Facility, FacilityKind, Named, Role, StaffMember } from "@/lib/types";

const ROLES_BY_KIND: Record<FacilityKind, Role[]> = {
  clinic: ["receptionist", "doctor"],
  lab: ["receptionist", "lab_staff"],
  pharmacy: ["pharmacist"],
};

export function StaffTab({ facility }: { facility: Facility }) {
  const t = useTranslations("staff");
  const tr = useTranslations("roles");
  const tc = useTranslations("common");
  const staff = useApi<StaffMember[]>(`facilities/${facility.id}/staff`);
  const { data: specialties } = useApi<Named[]>("specialties");
  const roles = ROLES_BY_KIND[facility.kind];
  const [form, setForm] = useState({
    phone: "",
    full_name: "",
    role: roles[0] as string,
    license_number: "",
    specialty: "",
  });
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function add(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await api(`facilities/${facility.id}/staff`, {
        method: "POST",
        json: {
          phone: form.phone,
          full_name: form.full_name,
          role: form.role,
          license_number: form.license_number,
          specialties: form.specialty ? [Number(form.specialty)] : [],
        },
      });
      setForm({ ...form, phone: "", full_name: "", license_number: "", specialty: "" });
      await staff.reload();
    } catch (e) {
      setError(e instanceof ApiError ? (e.firstMessage ?? tc("error")) : tc("error"));
    } finally {
      setBusy(false);
    }
  }

  async function remove(member: StaffMember) {
    if (!window.confirm(t("removeConfirm", { name: member.full_name || member.phone }))) return;
    await api(`facilities/${facility.id}/staff/${member.id}`, { method: "DELETE" });
    await staff.reload();
  }

  return (
    <div className="space-y-4">
      <Card>
        <ul className="divide-y divide-line" data-testid="staff-list">
          {staff.data?.length === 0 && <li className="py-2 text-ink-muted">{t("empty")}</li>}
          {staff.data?.map((m) => (
            <li key={m.id} className="flex items-center justify-between gap-2 py-2">
              <div>
                <p className="font-medium">{m.full_name || m.phone}</p>
                <p className="text-sm text-ink-muted">
                  {tr(m.role)} · <span dir="ltr">{m.phone}</span>
                </p>
              </div>
              {m.role !== "owner" && (
                <Button variant="secondary" onClick={() => remove(m)}>
                  {tc("remove")}
                </Button>
              )}
            </li>
          ))}
        </ul>
      </Card>

      <Card>
        <form onSubmit={add} className="space-y-3">
          <h3 className="text-lg font-bold">{t("add")}</h3>
          {error && <Alert tone="error">{error}</Alert>}
          <TextField
            label={t("phone")}
            type="tel"
            dir="ltr"
            value={form.phone}
            onChange={(e) => setForm({ ...form, phone: e.target.value })}
            required
          />
          <TextField
            label={t("name")}
            value={form.full_name}
            onChange={(e) => setForm({ ...form, full_name: e.target.value })}
            required
          />
          <SelectField
            label={t("role")}
            value={form.role}
            onChange={(e) => setForm({ ...form, role: e.target.value })}
          >
            {roles.map((r) => (
              <option key={r} value={r}>
                {tr(r)}
              </option>
            ))}
          </SelectField>
          {form.role === "doctor" && (
            <>
              <SelectField
                label={t("specialties")}
                value={form.specialty}
                onChange={(e) => setForm({ ...form, specialty: e.target.value })}
              >
                <option value="">—</option>
                {specialties?.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name}
                  </option>
                ))}
              </SelectField>
              <TextField
                label={t("license")}
                value={form.license_number}
                onChange={(e) => setForm({ ...form, license_number: e.target.value })}
              />
            </>
          )}
          <Button type="submit" disabled={busy}>
            {tc("add")}
          </Button>
        </form>
      </Card>
    </div>
  );
}
