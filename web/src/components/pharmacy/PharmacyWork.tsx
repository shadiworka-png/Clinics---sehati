"use client";

import { useTranslations } from "next-intl";
import { useState, type FormEvent } from "react";
import { Alert, Button, Card, TextField } from "@/components/ui";
import { api, ApiError } from "@/lib/client";
import { useApi } from "@/lib/hooks/useApi";
import type { Page, Prescription } from "@/lib/types";
import { PrescriptionCard, RxItemLine, RxStatusBadge, isOpen } from "./PrescriptionCard";

type Message = { tone: "info" | "error"; text: string } | null;

function errorText(e: unknown, fallback: string): string {
  return (e instanceof ApiError && e.firstMessage) || fallback;
}

function DispensePanel({
  pharmacyId,
  rx,
  onDone,
}: {
  pharmacyId: number;
  rx: Prescription;
  onDone: (rx: Prescription) => void;
}) {
  const t = useTranslations("rx");
  const tc = useTranslations("common");
  const [qty, setQty] = useState<Record<number, number>>(() =>
    Object.fromEntries(rx.items.map((i) => [i.id, i.due])),
  );
  const [note, setNote] = useState("");
  const [idChecked, setIdChecked] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const open = isOpen(rx);
  const needsId = rx.items.some((i) => i.drug.controlled && Number(qty[i.id] ?? 0) > 0);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    try {
      const lines = rx.items
        .map((i) => ({ item: i.id, quantity: Number(qty[i.id] ?? 0) }))
        .filter((l) => l.quantity > 0);
      const done = await api<Prescription>(
        `facilities/${pharmacyId}/prescriptions/${rx.id}/dispense`,
        { method: "POST", json: { lines, note, id_checked: idChecked } },
      );
      setError(null);
      onDone(done);
    } catch (err) {
      setError(errorText(err, tc("error")));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card className="space-y-3" data-testid="rx-dispense-panel">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-lg font-bold">
          {t("patientLine", {
            name: rx.patient.full_name,
            sex: t(`sex.${rx.patient.sex}`),
            age: rx.patient.age,
          })}
        </p>
        <RxStatusBadge rx={rx} />
      </div>
      <p className="text-sm text-ink-muted">
        {t("prescribedBy", { doctor: rx.doctor.full_name, facility: rx.facility.name })} ·{" "}
        <span dir="ltr">{rx.code}</span>
      </p>
      {rx.note && (
        <p>
          <span className="font-medium">{t("doctorNote")}: </span>
          {rx.note}
        </p>
      )}
      <form onSubmit={submit} className="space-y-3">
        <ul className="space-y-2">
          {rx.items.map((item) => (
            <RxItemLine key={item.id} item={item}>
              {open && item.due > 0 && (
                <TextField
                  label={`${t("dispenseQty")} (${t("dueNow", { due: item.due })})`}
                  type="number"
                  min={0}
                  max={item.due}
                  // Controlled medicines: all or nothing.
                  step={item.drug.controlled ? item.due : 1}
                  value={qty[item.id] ?? 0}
                  onChange={(e) => setQty((q) => ({ ...q, [item.id]: Number(e.target.value) }))}
                  data-testid={`dispense-${item.drug.code}`}
                />
              )}
            </RxItemLine>
          ))}
        </ul>
        {rx.status === "dispensed" && <Alert tone="info">{t("nothingDue")}</Alert>}
        {open && (
          <>
            <TextField
              label={t("dispenseNote")}
              value={note}
              onChange={(e) => setNote(e.target.value)}
            />
            {needsId && (
              <label className="flex min-h-11 items-center gap-2 font-medium">
                <input
                  type="checkbox"
                  checked={idChecked}
                  onChange={(e) => setIdChecked(e.target.checked)}
                  data-testid="rx-id-checked"
                />
                {t("idChecked")}
              </label>
            )}
            <Button
              type="submit"
              disabled={busy || (needsId && !idChecked)}
              data-testid="rx-dispense"
            >
              {t("dispense")}
            </Button>
          </>
        )}
      </form>
      {error && (
        <Alert tone="error">
          <span data-testid="rx-dispense-error">{error}</span>
        </Alert>
      )}
    </Card>
  );
}

/** Find a prescription by code and phone, then hand over all or part of it. */
export function PharmacyWork({ pharmacyId }: { pharmacyId: number }) {
  const t = useTranslations("rx");
  const tc = useTranslations("common");
  const [code, setCode] = useState("");
  const [last4, setLast4] = useState("");
  const [rx, setRx] = useState<Prescription | null>(null);
  const [message, setMessage] = useState<Message>(null);

  async function find(e: FormEvent) {
    e.preventDefault();
    try {
      setRx(
        await api<Prescription>(`facilities/${pharmacyId}/prescriptions/lookup`, {
          method: "POST",
          json: { code, phone_last4: last4 },
        }),
      );
      setMessage(null);
    } catch (err) {
      setRx(null);
      setMessage({ tone: "error", text: errorText(err, tc("error")) });
    }
  }

  return (
    <div className="space-y-4">
      <Card className="space-y-3">
        <h2 className="text-lg font-bold">{t("findTitle")}</h2>
        <p className="text-sm text-ink-muted">{t("findHint")}</p>
        <form onSubmit={find} className="flex flex-wrap items-end gap-2">
          <TextField
            label={t("code")}
            dir="ltr"
            required
            maxLength={8}
            value={code}
            onChange={(e) => setCode(e.target.value.toUpperCase())}
            data-testid="rx-code-input"
          />
          <TextField
            label={t("phoneLast4")}
            dir="ltr"
            inputMode="numeric"
            required
            maxLength={4}
            value={last4}
            onChange={(e) => setLast4(e.target.value)}
            data-testid="rx-last4-input"
          />
          <Button type="submit" variant="secondary" data-testid="rx-find">
            {t("find")}
          </Button>
        </form>
      </Card>
      {message && <Alert tone={message.tone}>{message.text}</Alert>}
      {rx && (
        <DispensePanel
          key={`${rx.id}-${rx.status}-${rx.dispenses.length}`}
          pharmacyId={pharmacyId}
          rx={rx}
          onDone={(done) => {
            setRx(done);
            setMessage({ tone: "info", text: t("dispensed") });
          }}
        />
      )}
    </div>
  );
}

/** Prescriptions this pharmacy handed over, newest first. */
export function PharmacyHistory({ pharmacyId }: { pharmacyId: number }) {
  const t = useTranslations("rx");
  const tc = useTranslations("common");
  const list = useApi<Page<Prescription>>(`facilities/${pharmacyId}/dispenses`);
  if (list.loading) return <p className="text-ink-muted">{tc("loading")}</p>;
  const rows = list.data?.results ?? [];
  return (
    <div className="space-y-3" data-testid="rx-history">
      {rows.length === 0 && <p className="text-ink-muted">{t("historyEmpty")}</p>}
      {rows.map((rx) => (
        <PrescriptionCard key={rx.id} rx={rx} showPatient />
      ))}
    </div>
  );
}
