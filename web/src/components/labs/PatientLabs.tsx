"use client";

import { useTranslations } from "next-intl";
import { useState } from "react";
import { Alert, Button } from "@/components/ui";
import { api, ApiError } from "@/lib/client";
import { formatYER } from "@/lib/format";
import { useApi } from "@/lib/hooks/useApi";
import type { LabChoice, LabOrder, Page } from "@/lib/types";
import { LabOrderCard } from "./LabOrderCard";

function LabChooser({ order, onChosen }: { order: LabOrder; onChosen: (lab: string) => void }) {
  const t = useTranslations("labs");
  const tc = useTranslations("common");
  const labs = useApi<LabChoice[]>(`me/lab-orders/${order.id}/labs`);
  const [error, setError] = useState<string | null>(null);

  async function choose(lab: LabChoice) {
    try {
      await api(`me/lab-orders/${order.id}/choose-lab`, { method: "POST", json: { lab: lab.id } });
      onChosen(lab.name);
    } catch (e) {
      setError((e instanceof ApiError && e.firstMessage) || tc("error"));
    }
  }

  return (
    <div className="space-y-2" data-testid="lab-chooser">
      <p className="text-sm text-ink-muted">{t("chooseHint")}</p>
      {labs.data?.length === 0 && <p>{t("noLabs")}</p>}
      <ul className="space-y-2">
        {labs.data?.map((lab) => (
          <li
            key={lab.id}
            className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-line p-3"
            data-testid="lab-choice"
          >
            <div>
              <p className="font-medium">{lab.name}</p>
              <p className="text-sm text-ink-muted">
                {lab.district} · {lab.address} · <span dir="ltr">{lab.phone}</span>
              </p>
              <p className="text-sm">
                {t("price", { amount: formatYER(lab.total) })} ·{" "}
                {t("hours", { hours: lab.turnaround_hours })}
              </p>
            </div>
            <Button variant="secondary" onClick={() => void choose(lab)}>
              {t("choose")}
            </Button>
          </li>
        ))}
      </ul>
      {error && <Alert tone="error">{error}</Alert>}
    </div>
  );
}

/** The patient's lab orders: code to show at the lab, choosing a lab, results. */
export function PatientLabs({ query }: { query: string }) {
  const t = useTranslations("labs");
  const tc = useTranslations("common");
  const orders = useApi<Page<LabOrder>>(`me/lab-orders${query}`);
  const [choosing, setChoosing] = useState<number | null>(null);
  const [message, setMessage] = useState<{ tone: "info" | "error"; text: string } | null>(null);

  async function cancel(order: LabOrder) {
    try {
      await api(`me/lab-orders/${order.id}/cancel`, { method: "POST", json: {} });
      setMessage({ tone: "info", text: t("cancelled") });
      await orders.reload();
    } catch (e) {
      setMessage({ tone: "error", text: (e instanceof ApiError && e.firstMessage) || tc("error") });
    }
  }

  if (orders.loading) return <p className="text-ink-muted">{tc("loading")}</p>;
  const rows = (orders.data?.results ?? []).filter((o) => o.status !== "expired");
  return (
    <div className="space-y-3">
      {message && <Alert tone={message.tone}>{message.text}</Alert>}
      {rows.length === 0 && <p className="text-ink-muted">{t("noneYet")}</p>}
      {rows.map((order) => (
        <LabOrderCard
          key={order.id}
          order={order}
          reportHref={
            order.report ? `/api/backend/me/record/attachments/${order.report}/` : undefined
          }
          actions={
            order.status === "ordered" || order.status === "received" ? (
              <div className="space-y-2">
                <div className="flex flex-wrap gap-2">
                  {order.status === "ordered" && (
                    <Button
                      onClick={() => setChoosing(choosing === order.id ? null : order.id)}
                      data-testid="choose-lab"
                    >
                      {t("chooseLab")}
                    </Button>
                  )}
                  <Button
                    variant="secondary"
                    className="text-danger"
                    onClick={() => void cancel(order)}
                  >
                    {t("cancel")}
                  </Button>
                </div>
                {choosing === order.id && (
                  <LabChooser
                    order={order}
                    onChosen={(lab) => {
                      setChoosing(null);
                      setMessage({ tone: "info", text: t("chosen", { lab }) });
                      void orders.reload();
                    }}
                  />
                )}
              </div>
            ) : undefined
          }
        />
      ))}
    </div>
  );
}
