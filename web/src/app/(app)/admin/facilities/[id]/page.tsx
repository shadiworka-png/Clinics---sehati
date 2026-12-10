"use client";

import { useTranslations } from "next-intl";
import { use, useState } from "react";
import { FacilityStatusBadge } from "@/components/FacilityStatusBadge";
import { Alert, Button, Card, TextField } from "@/components/ui";
import { api, ApiError } from "@/lib/client";
import { formatDate } from "@/lib/format";
import { useApi } from "@/lib/hooks/useApi";
import type { AdminFacility } from "@/lib/types";

type Decision = "approve" | "reject" | "request-info";

export default function AdminFacilityPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const t = useTranslations("admin");
  const tf = useTranslations("facility");
  const tk = useTranslations("kinds");
  const tc = useTranslations("common");
  const { data: facility, reload, setData } = useApi<AdminFacility>(`admin/facilities/${id}`);
  const [message, setMessage] = useState("");
  const [feedback, setFeedback] = useState<{ tone: "info" | "error"; text: string } | null>(null);
  const [busy, setBusy] = useState(false);

  async function decide(decision: Decision) {
    setBusy(true);
    setFeedback(null);
    try {
      const updated = await api<AdminFacility>(`admin/facilities/${id}/${decision}`, {
        method: "POST",
        json: { message },
      });
      setData(updated);
      setMessage("");
      setFeedback({ tone: "info", text: t("decisionDone") });
    } catch (e) {
      setFeedback({
        tone: "error",
        text: e instanceof ApiError ? (e.firstMessage ?? tc("error")) : tc("error"),
      });
      await reload();
    } finally {
      setBusy(false);
    }
  }

  if (!facility) return <p className="text-ink-muted">{tc("loading")}</p>;
  const pending = facility.status === "pending";

  return (
    <div className="space-y-4">
      <Card className="space-y-2">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h1 className="text-2xl font-bold">{facility.name}</h1>
          <FacilityStatusBadge status={facility.status} />
        </div>
        <p className="text-ink-muted">
          {tk(facility.kind)} · {facility.district_name} · {facility.address}
        </p>
        <p>
          {t("owner")}: {facility.owner_name} (<span dir="ltr">{facility.owner_phone}</span>)
        </p>
        <p className="text-sm text-ink-muted">
          {t("submittedAt")}: {formatDate(facility.created_at)}
        </p>
      </Card>

      <Card className="space-y-2">
        <h2 className="text-lg font-bold">{tf("licenses")}</h2>
        {facility.licenses.length === 0 && <p className="text-ink-muted">{tc("none")}</p>}
        <ul className="divide-y divide-line">
          {facility.licenses.map((l) => (
            <li key={l.id} className="flex justify-between py-2">
              <span className="truncate">{l.original_name}</span>
              <a
                className="text-brand-700 underline"
                href={`/api/backend/admin/facilities/${facility.id}/licenses/${l.id}`}
              >
                {tc("download")}
              </a>
            </li>
          ))}
        </ul>
      </Card>

      {pending && (
        <Card className="space-y-3">
          {feedback && <Alert tone={feedback.tone}>{feedback.text}</Alert>}
          <TextField
            label={t("messageLabel")}
            value={message}
            onChange={(e) => setMessage(e.target.value)}
          />
          <div className="flex flex-wrap gap-2">
            <Button onClick={() => decide("approve")} disabled={busy}>
              {t("approve")}
            </Button>
            <Button variant="secondary" onClick={() => decide("request-info")} disabled={busy}>
              {t("requestInfo")}
            </Button>
            <Button
              variant="secondary"
              className="text-danger"
              onClick={() => decide("reject")}
              disabled={busy}
            >
              {t("reject")}
            </Button>
          </div>
        </Card>
      )}
      {!pending && feedback && <Alert tone={feedback.tone}>{feedback.text}</Alert>}

      {facility.reviews.length > 0 && (
        <Card>
          <h2 className="mb-2 text-lg font-bold">{t("history")}</h2>
          <ul className="space-y-1 text-sm">
            {facility.reviews.map((r) => (
              <li key={r.id}>
                {formatDate(r.created_at)}: {r.decision} {r.message && `— ${r.message}`}
              </li>
            ))}
          </ul>
        </Card>
      )}
    </div>
  );
}
