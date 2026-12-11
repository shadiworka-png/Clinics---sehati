"use client";

import { useTranslations } from "next-intl";
import { Card } from "@/components/ui";
import { useLivePosition } from "@/lib/live";

/** The big "where am I in the line" card, updated live. */
export function LivePosition({ appointmentId }: { appointmentId: number }) {
  const t = useTranslations("live");
  const tc = useTranslations("common");
  const { position: p, mode } = useLivePosition(appointmentId);

  if (!p) return <p className="text-ink-muted">{tc("loading")}</p>;

  let headline: string;
  if (p.status === "called") headline = t("yourTurn");
  else if (p.status === "in_consultation") headline = t("withDoctor");
  else if (p.status === "done") headline = t("finished");
  else if (p.status === "cancelled") headline = t("cancelled");
  else if (p.status === "no_show") headline = t("noShow");
  else if (p.ahead === null) headline = t("notInLine");
  else if (p.ahead === 0) headline = t("next");
  else headline = t("ahead", { count: p.ahead });

  const highlight = p.status === "called";
  return (
    <Card
      className={`space-y-4 text-center ${highlight ? "border-brand-600 bg-brand-50" : ""}`}
      aria-live="polite"
      data-testid="live-position"
    >
      <h1 className="text-sm text-ink-muted">{t("title")}</h1>
      <div className="flex justify-center gap-8">
        <div>
          <p className="text-sm text-ink-muted">{t("yourNumber")}</p>
          <p className="text-5xl font-bold text-brand-700" data-testid="my-number">
            {p.queue_number ?? "–"}
          </p>
        </div>
        <div>
          <p className="text-sm text-ink-muted">{t("serving")}</p>
          <p className="text-5xl font-bold" data-testid="serving-number">
            {p.serving_number ?? "–"}
          </p>
        </div>
      </div>
      <p className="text-xl font-bold" data-testid="live-headline">
        {headline}
      </p>
      {p.wait_min !== null && p.wait_max !== null && p.wait_max > 0 && (
        <p>
          {t("wait", { min: p.wait_min, max: p.wait_max })}
          <span className="block text-sm text-ink-muted">{t("estimateNote")}</span>
        </p>
      )}
      {p.queue_status === "paused" && <p className="text-warn">{t("paused")}</p>}
      {p.queue_status === "closed" && <p className="text-ink-muted">{t("closed")}</p>}
      <p className="text-xs text-ink-muted" data-testid="live-mode">
        {mode === "live" ? t("live") : t("polling")}
      </p>
    </Card>
  );
}
