"use client";

import { useTranslations } from "next-intl";
import { useState, type FormEvent } from "react";
import { Alert, Button, SelectField, TextField } from "@/components/ui";
import { api, ApiError } from "@/lib/client";
import { useApi } from "@/lib/hooks/useApi";
import type { Drug, Prescription, RxItemInput, RxTemplate } from "@/lib/types";
import { DrugPicker, drugLabel } from "./DrugPicker";

type Row = Omit<RxItemInput, "drug"> & { drug: Drug };
type Message = { tone: "info" | "error"; text: string; sent?: boolean } | null;

function blank(drug: Drug): Row {
  return { drug, dose: "", frequency: "", duration: "", quantity: 1, instructions: "" };
}

function toInput(rows: Row[]): RxItemInput[] {
  return rows.map((r) => ({ ...r, drug: r.drug.id, quantity: Number(r.quantity) }));
}

/** The doctor writes a prescription (from scratch or a saved template); the patient gets the code. */
export function PrescriptionForm({ base, onSent }: { base: string; onSent: () => void }) {
  const t = useTranslations("rx");
  const tc = useTranslations("common");
  const templates = useApi<RxTemplate[]>("me/prescription-templates");
  const [rows, setRows] = useState<Row[]>([]);
  const [note, setNote] = useState("");
  const [templateName, setTemplateName] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<Message>(null);

  function fail(err: unknown) {
    setMessage({
      tone: "error",
      text: (err instanceof ApiError && err.firstMessage) || tc("error"),
    });
  }

  function update(index: number, patch: Partial<Row>) {
    setRows((list) => list.map((r, i) => (i === index ? { ...r, ...patch } : r)));
  }

  function applyTemplate(id: string) {
    const template = templates.data?.find((x) => x.id === Number(id));
    if (!template) return;
    const drugs = new Map(template.drugs.map((d) => [d.id, d]));
    setRows(
      template.items.flatMap((item) => {
        const drug = drugs.get(item.drug);
        return drug ? [{ ...item, drug }] : [];
      }),
    );
  }

  async function saveTemplate() {
    if (!templateName.trim() || rows.length === 0) return;
    try {
      await api("me/prescription-templates", {
        method: "POST",
        json: { name: templateName, items: toInput(rows) },
      });
      setTemplateName("");
      setMessage({ tone: "info", text: t("templateSaved") });
      await templates.reload();
    } catch (err) {
      fail(err);
    }
  }

  async function send(e: FormEvent) {
    e.preventDefault();
    if (rows.length === 0) return;
    setBusy(true);
    try {
      const rx = await api<Prescription>(`${base}/prescriptions`, {
        method: "POST",
        json: { items: toInput(rows), note },
      });
      setRows([]);
      setNote("");
      setMessage({ tone: "info", text: t("sent", { code: rx.code }), sent: true });
      onSent();
    } catch (err) {
      fail(err);
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={send} className="space-y-3" data-testid="rx-form">
      <h2 className="text-xl font-bold">{t("formTitle")}</h2>
      {(templates.data?.length ?? 0) > 0 && (
        <SelectField
          label={t("useTemplate")}
          value=""
          onChange={(e) => applyTemplate(e.target.value)}
          data-testid="rx-template-select"
        >
          <option value="">{t("chooseTemplate")}</option>
          {templates.data?.map((x) => (
            <option key={x.id} value={x.id}>
              {x.name}
            </option>
          ))}
        </SelectField>
      )}
      <DrugPicker
        exclude={rows.map((r) => r.drug.id)}
        onPick={(drug) => setRows((list) => [...list, blank(drug)])}
      />
      {rows.map((row, index) => (
        <fieldset
          key={row.drug.id}
          className="space-y-2 rounded-xl border border-line p-3"
          data-testid="rx-row"
        >
          <div className="flex items-center justify-between gap-2">
            <legend className="font-medium">{drugLabel(row.drug)}</legend>
            <button
              type="button"
              className="min-h-11 px-2 text-danger"
              onClick={() => setRows((list) => list.filter((_, i) => i !== index))}
            >
              {t("remove")}
            </button>
          </div>
          <div className="grid gap-2 sm:grid-cols-2">
            <TextField
              label={t("dose")}
              required
              maxLength={60}
              value={row.dose}
              onChange={(e) => update(index, { dose: e.target.value })}
              data-testid="rx-dose"
            />
            <TextField
              label={t("frequency")}
              required
              maxLength={60}
              value={row.frequency}
              onChange={(e) => update(index, { frequency: e.target.value })}
              data-testid="rx-frequency"
            />
            <TextField
              label={t("duration")}
              maxLength={60}
              value={row.duration}
              onChange={(e) => update(index, { duration: e.target.value })}
            />
            <TextField
              label={t("quantity")}
              type="number"
              min={1}
              max={99}
              required
              value={row.quantity}
              onChange={(e) => update(index, { quantity: Number(e.target.value) })}
              data-testid="rx-quantity"
            />
          </div>
          <TextField
            label={t("instructions")}
            maxLength={500}
            value={row.instructions}
            onChange={(e) => update(index, { instructions: e.target.value })}
          />
        </fieldset>
      ))}
      <TextField label={t("note")} value={note} onChange={(e) => setNote(e.target.value)} />
      <div className="flex flex-wrap items-end gap-2">
        <Button type="submit" disabled={busy || rows.length === 0} data-testid="send-rx">
          {t("send")}
        </Button>
        {rows.length > 0 && (
          <>
            <TextField
              label={t("templateName")}
              value={templateName}
              onChange={(e) => setTemplateName(e.target.value)}
              data-testid="rx-template-name"
            />
            <Button
              type="button"
              variant="secondary"
              disabled={!templateName.trim()}
              onClick={() => void saveTemplate()}
              data-testid="rx-save-template"
            >
              {t("saveTemplate")}
            </Button>
          </>
        )}
      </div>
      {message && (
        <Alert tone={message.tone}>
          <span data-testid="rx-message">{message.text}</span>
          {message.sent && <span className="block text-sm">{t("sentHint")}</span>}
        </Alert>
      )}
    </form>
  );
}
