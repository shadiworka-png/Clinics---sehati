"use client";

import { useTranslations } from "next-intl";
import Link from "next/link";
import { useState, type FormEvent } from "react";
import { Alert, Button, Card, TextField } from "@/components/ui";
import { api, ApiError } from "@/lib/client";
import { formatDate } from "@/lib/format";
import { useApi } from "@/lib/hooks/useApi";
import type { LabOrder, LabStatus, Page } from "@/lib/types";
import { LabStatusBadge, reference } from "./LabOrderCard";

const GROUPS: LabStatus[] = ["ordered", "received", "sample_taken", "in_progress", "ready"];
type Message = { tone: "info" | "error"; text: string } | null;

function errorText(e: unknown, fallback: string): string {
  return (e instanceof ApiError && e.firstMessage) || fallback;
}

function ReceiveForm({ labId, onReceived }: { labId: number; onReceived: (o: LabOrder) => void }) {
  const t = useTranslations("labs");
  const tc = useTranslations("common");
  const [code, setCode] = useState("");
  const [last4, setLast4] = useState("");
  const [found, setFound] = useState<LabOrder | null>(null);
  const [error, setError] = useState<string | null>(null);
  const body = { code, phone_last4: last4 };

  async function find(e: FormEvent) {
    e.preventDefault();
    try {
      setFound(
        await api<LabOrder>(`facilities/${labId}/lab-orders/lookup`, {
          method: "POST",
          json: body,
        }),
      );
      setError(null);
    } catch (err) {
      setFound(null);
      setError(errorText(err, tc("error")));
    }
  }

  async function receive() {
    try {
      const order = await api<LabOrder>(`facilities/${labId}/lab-orders/receive`, {
        method: "POST",
        json: body,
      });
      setFound(null);
      setCode("");
      setLast4("");
      onReceived(order);
    } catch (err) {
      setError(errorText(err, tc("error")));
    }
  }

  return (
    <Card className="space-y-3">
      <h2 className="text-lg font-bold">{t("receiveTitle")}</h2>
      <p className="text-sm text-ink-muted">{t("receiveHint")}</p>
      <form onSubmit={find} className="flex flex-wrap items-end gap-2">
        <TextField
          label={t("code")}
          dir="ltr"
          required
          maxLength={8}
          value={code}
          onChange={(e) => setCode(e.target.value.toUpperCase())}
          data-testid="lab-code-input"
        />
        <TextField
          label={t("phoneLast4")}
          dir="ltr"
          inputMode="numeric"
          required
          maxLength={4}
          value={last4}
          onChange={(e) => setLast4(e.target.value)}
          data-testid="lab-last4-input"
        />
        <Button type="submit" variant="secondary" data-testid="lab-find">
          {t("find")}
        </Button>
      </form>
      {found && (
        <div className="space-y-2 rounded-xl border border-line p-3" data-testid="lab-found">
          <p className="font-medium">
            {t("patientLine", {
              name: found.patient.full_name,
              sex: t(`sex.${found.patient.sex}`),
              age: found.patient.age,
            })}
          </p>
          <p className="text-sm">{found.items.map((i) => i.test.name_ar).join("، ")}</p>
          <Button onClick={() => void receive()} data-testid="lab-receive">
            {t("receive")}
          </Button>
        </div>
      )}
      {error && <Alert tone="error">{error}</Alert>}
    </Card>
  );
}

function OrderPanel({
  labId,
  order,
  onChange,
  onMessage,
}: {
  labId: number;
  order: LabOrder;
  onChange: () => void;
  onMessage: (m: Message) => void;
}) {
  const t = useTranslations("labs");
  const tc = useTranslations("common");
  const tb = useTranslations("billing");
  const base = `facilities/${labId}/lab-orders/${order.id}`;
  const [values, setValues] = useState<Record<number, string>>(() =>
    Object.fromEntries(order.items.map((i) => [i.id, i.value ?? ""])),
  );
  const [reason, setReason] = useState("");
  const ready = order.status === "ready";
  const canEnter = order.status === "sample_taken" || order.status === "in_progress" || ready;

  async function post(path: string, done: string, json: unknown = {}) {
    try {
      await api(`${base}/${path}`, { method: "POST", json });
      onMessage({ tone: "info", text: done });
      onChange();
    } catch (e) {
      onMessage({ tone: "error", text: errorText(e, tc("error")) });
    }
  }

  async function saveResults(e: FormEvent) {
    e.preventDefault();
    const results = order.items
      .filter((i) => (values[i.id] ?? "") !== (i.value ?? ""))
      .map((i) => ({ item: i.id, value: values[i.id] ?? "" }));
    await post("results", t("saved"), { results, reason });
    setReason("");
  }

  async function upload(file: File) {
    const form = new FormData();
    form.append("file", file);
    try {
      await api(`${base}/report`, { method: "POST", form });
      onMessage({ tone: "info", text: t("uploaded") });
      onChange();
    } catch (e) {
      onMessage({ tone: "error", text: errorText(e, tc("error")) });
    }
  }

  return (
    <Card className="space-y-3" data-testid="lab-order-panel">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <p className="text-lg font-bold">
            {t("patientLine", {
              name: order.patient.full_name,
              sex: t(`sex.${order.patient.sex}`),
              age: order.patient.age,
            })}
          </p>
          <p className="text-sm text-ink-muted">
            {t("orderedBy", { doctor: order.doctor.full_name, facility: order.facility.name })} ·{" "}
            <span dir="ltr">{order.code}</span>
            {order.priority === "urgent" && <span className="ms-2 text-danger">{t("urgent")}</span>}
          </p>
        </div>
        <LabStatusBadge order={order} />
      </div>
      {order.note && (
        <p>
          <span className="font-medium">{t("doctorNote")}: </span>
          {order.note}
        </p>
      )}
      <div className="flex flex-wrap gap-2">
        {order.status === "ordered" && (
          <Button
            onClick={() => void post("receive", t("received"))}
            data-testid="lab-receive-chosen"
          >
            {t("receive")}
          </Button>
        )}
        {order.status === "received" && (
          <Button
            onClick={() => void post("sample-taken", t("sampleTaken"))}
            data-testid="lab-sample"
          >
            {t("sampleTaken")}
          </Button>
        )}
        {order.status === "sample_taken" && (
          <Button variant="secondary" onClick={() => void post("start", t("start"))}>
            {t("start")}
          </Button>
        )}
        {order.status !== "ordered" && (
          <Link
            href={`/billing/${labId}?lab_order=${order.id}`}
            className="inline-flex min-h-12 items-center rounded-xl border border-line px-5 font-medium hover:bg-brand-50"
            data-testid="lab-bill"
          >
            {tb("bill")}
          </Link>
        )}
      </div>
      {canEnter && (
        <form onSubmit={saveResults} className="space-y-2" data-testid="lab-results-form">
          {order.items.map((item) => (
            <TextField
              key={item.id}
              label={`${item.test.name_ar} ${item.test.unit ? `(${item.test.unit})` : ""}`}
              hint={reference(item) ? `${t("reference")}: ${reference(item)}` : undefined}
              dir="auto"
              inputMode={item.test.result_kind === "number" ? "decimal" : undefined}
              value={values[item.id] ?? ""}
              onChange={(e) => setValues((v) => ({ ...v, [item.id]: e.target.value }))}
              data-testid={`result-${item.test.code}`}
            />
          ))}
          {ready && (
            <TextField
              label={t("correctReason")}
              required
              value={reason}
              onChange={(e) => setReason(e.target.value)}
            />
          )}
          <div className="flex flex-wrap gap-2">
            <Button type="submit" variant="secondary" data-testid="lab-save-results">
              {ready ? t("correct") : t("saveResults")}
            </Button>
            {!ready && (
              <Button onClick={() => void post("release", t("released"))} data-testid="lab-release">
                {t("release")}
              </Button>
            )}
          </div>
          <label className="block">
            <span className="font-medium">{t("uploadReport")}</span>
            <input
              type="file"
              accept="application/pdf,image/png,image/jpeg"
              className="mt-1 block min-h-12"
              onChange={(e) => {
                const file = e.target.files?.[0];
                if (file) void upload(file);
              }}
            />
          </label>
          {order.report && (
            <a
              href={`/api/backend/${base}/report/`}
              className="inline-flex min-h-11 items-center text-brand-700 underline"
            >
              {t("report")}
            </a>
          )}
        </form>
      )}
    </Card>
  );
}

/** The lab's work list: receive by code, then move each order through its steps. */
export function LabWork({ labId }: { labId: number }) {
  const t = useTranslations("labs");
  const tc = useTranslations("common");
  const list = useApi<Page<LabOrder>>(`facilities/${labId}/lab-orders`);
  const [openId, setOpenId] = useState<number | null>(null);
  const [message, setMessage] = useState<Message>(null);
  const rows = list.data?.results ?? [];
  const open = rows.find((o) => o.id === openId) ?? null;

  return (
    <div className="space-y-4">
      <ReceiveForm
        labId={labId}
        onReceived={(order) => {
          setMessage({ tone: "info", text: t("received") });
          setOpenId(order.id);
          void list.reload();
        }}
      />
      {message && <Alert tone={message.tone}>{message.text}</Alert>}
      {open && (
        <OrderPanel
          key={`${open.id}-${open.status}-${open.corrected_at ?? ""}-${open.report ?? ""}`}
          labId={labId}
          order={open}
          onChange={() => void list.reload()}
          onMessage={setMessage}
        />
      )}
      {list.loading && <p className="text-ink-muted">{tc("loading")}</p>}
      {list.data && rows.length === 0 && <p className="text-ink-muted">{t("empty")}</p>}
      {GROUPS.map((status) => {
        const group = rows.filter((o) => o.status === status);
        if (group.length === 0) return null;
        return (
          <section key={status} className="space-y-2">
            <h2 className="text-lg font-bold">{t(`groups.${status}`)}</h2>
            <ul className="space-y-2">
              {group.map((order) => (
                <li key={order.id}>
                  <button
                    type="button"
                    className="block w-full text-start"
                    onClick={() => setOpenId(openId === order.id ? null : order.id)}
                    data-testid="lab-work-row"
                  >
                    <Card className="flex items-center justify-between gap-2 hover:border-brand-500">
                      <div>
                        <p className="font-medium">{order.patient.full_name}</p>
                        <p className="text-sm text-ink-muted">
                          {formatDate(order.created_at)} ·{" "}
                          {order.items.map((i) => i.test.name_ar).join("، ")}
                        </p>
                      </div>
                      <span className="text-brand-700 underline">
                        {openId === order.id ? t("close") : t("open")}
                      </span>
                    </Card>
                  </button>
                </li>
              ))}
            </ul>
          </section>
        );
      })}
    </div>
  );
}
