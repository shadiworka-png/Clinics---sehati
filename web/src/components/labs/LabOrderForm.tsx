"use client";

import { useTranslations } from "next-intl";
import { useState, type FormEvent } from "react";
import { Alert, Button, SelectField, TextField } from "@/components/ui";
import { api, ApiError } from "@/lib/client";
import type { LabOrder, LabTest } from "@/lib/types";
import { LabTestPicker } from "./LabTestPicker";

/** The doctor picks tests from the catalog and sends the order; the patient gets the code. */
export function LabOrderForm({ base, onSent }: { base: string; onSent: () => void }) {
  const t = useTranslations("labs");
  const tc = useTranslations("common");
  const [tests, setTests] = useState<LabTest[]>([]);
  const [note, setNote] = useState("");
  const [priority, setPriority] = useState<"routine" | "urgent">("routine");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<{ tone: "info" | "error"; text: string } | null>(null);

  async function send(e: FormEvent) {
    e.preventDefault();
    if (tests.length === 0) return;
    setBusy(true);
    try {
      const order = await api<LabOrder>(`${base}/lab-orders`, {
        method: "POST",
        json: { tests: tests.map((x) => x.id), note, priority },
      });
      setTests([]);
      setNote("");
      setPriority("routine");
      setMessage({ tone: "info", text: t("sent", { code: order.code }) });
      onSent();
    } catch (err) {
      setMessage({
        tone: "error",
        text: (err instanceof ApiError && err.firstMessage) || tc("error"),
      });
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={send} className="space-y-3" data-testid="lab-order-form">
      <h2 className="text-xl font-bold">{t("orderTitle")}</h2>
      <LabTestPicker
        exclude={tests.map((x) => x.id)}
        onPick={(test) => setTests((list) => [...list, test])}
      />
      {tests.length > 0 && (
        <ul className="space-y-1" data-testid="picked-tests">
          {tests.map((test) => (
            <li key={test.id} className="flex items-center justify-between gap-2">
              <span>
                {test.name_ar}{" "}
                <span className="text-sm text-ink-muted" dir="ltr">
                  {test.code}
                </span>
              </span>
              <button
                type="button"
                className="min-h-11 px-2 text-danger"
                onClick={() => setTests((list) => list.filter((x) => x.id !== test.id))}
              >
                {t("remove")}
              </button>
            </li>
          ))}
        </ul>
      )}
      <TextField label={t("note")} value={note} onChange={(e) => setNote(e.target.value)} />
      <SelectField
        label={t("priority")}
        value={priority}
        onChange={(e) => setPriority(e.target.value as "routine" | "urgent")}
      >
        <option value="routine">{t("priorities.routine")}</option>
        <option value="urgent">{t("priorities.urgent")}</option>
      </SelectField>
      <Button type="submit" disabled={busy || tests.length === 0} data-testid="send-lab-order">
        {t("send")}
      </Button>
      {message && (
        <Alert tone={message.tone}>
          <span data-testid="lab-order-message">{message.text}</span>
          {message.tone === "info" && <span className="block text-sm">{t("sentHint")}</span>}
        </Alert>
      )}
    </form>
  );
}
