"use client";

import { useTranslations } from "next-intl";
import { useRef, useState } from "react";
import { FacilityStatusBadge } from "@/components/FacilityStatusBadge";
import { Alert, Button, Card, Icon } from "@/components/ui";
import { api, ApiError } from "@/lib/client";
import { formatDate } from "@/lib/format";
import { useApi } from "@/lib/hooks/useApi";
import type { Facility, License } from "@/lib/types";

export function ProfileTab({
  facility,
  isOwner,
  onChange,
}: {
  facility: Facility;
  isOwner: boolean;
  onChange: () => void;
}) {
  const t = useTranslations("facility");
  const tk = useTranslations("kinds");
  const tc = useTranslations("common");
  const licenses = useApi<License[]>(isOwner ? `facilities/${facility.id}/licenses` : null);
  const fileInput = useRef<HTMLInputElement>(null);
  const [message, setMessage] = useState<{ tone: "info" | "error"; text: string } | null>(null);
  const [busy, setBusy] = useState(false);

  async function upload(file: File) {
    const form = new FormData();
    form.append("file", file);
    setBusy(true);
    try {
      await api(`facilities/${facility.id}/licenses`, { method: "POST", form });
      setMessage({ tone: "info", text: t("uploaded") });
      await licenses.reload();
    } catch (e) {
      setMessage({
        tone: "error",
        text: e instanceof ApiError ? (e.firstMessage ?? tc("error")) : tc("error"),
      });
    } finally {
      setBusy(false);
      if (fileInput.current) fileInput.current.value = "";
    }
  }

  async function resubmit() {
    setBusy(true);
    try {
      await api(`facilities/${facility.id}/resubmit`, { method: "POST" });
      onChange();
    } catch (e) {
      setMessage({
        tone: "error",
        text: e instanceof ApiError ? (e.firstMessage ?? tc("error")) : tc("error"),
      });
    } finally {
      setBusy(false);
    }
  }

  const canUpload = isOwner && !["rejected", "suspended"].includes(facility.status);

  return (
    <div className="space-y-4">
      <Card className="space-y-2">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-xl font-bold">{facility.name}</h2>
          <FacilityStatusBadge status={facility.status} />
        </div>
        <p className="text-ink-muted">
          {tk(facility.kind)} · {facility.district_name} · {facility.address}
        </p>
        <p dir="ltr" className="text-end text-ink-muted">
          {facility.phone}
        </p>
        {facility.status === "pending" && <Alert>{t("pendingNote")}</Alert>}
        {facility.status === "approved" && <Alert>{t("approvedNote")}</Alert>}
        {facility.latest_review?.message && facility.status !== "approved" && (
          <Alert tone="warn">
            <strong>{t("reviewMessage")}:</strong> {facility.latest_review.message}
          </Alert>
        )}
        {isOwner && facility.status === "needs_info" && (
          <Button onClick={resubmit} disabled={busy}>
            {t("resubmit")}
          </Button>
        )}
      </Card>

      {isOwner && (
        <Card className="space-y-3">
          <h3 className="text-lg font-bold">{t("licenses")}</h3>
          <p className="text-sm text-ink-muted">{t("licensesHint")}</p>
          {message && <Alert tone={message.tone}>{message.text}</Alert>}
          <ul className="divide-y divide-line">
            {licenses.data?.map((l) => (
              <li key={l.id} className="flex items-center justify-between gap-2 py-2">
                <span className="truncate">{l.original_name}</span>
                <span className="flex items-center gap-3 text-sm text-ink-muted">
                  {formatDate(l.uploaded_at)}
                  <a
                    className="text-brand-700 underline"
                    href={`/api/backend/facilities/${facility.id}/licenses/${l.id}`}
                  >
                    {tc("download")}
                  </a>
                </span>
              </li>
            ))}
          </ul>
          {canUpload && (
            <label className="inline-flex min-h-12 cursor-pointer items-center gap-2 rounded-xl border border-line px-4 hover:bg-brand-50">
              <Icon name="upload" size={20} />
              {t("upload")}
              <input
                ref={fileInput}
                type="file"
                accept="application/pdf,image/jpeg,image/png"
                className="sr-only"
                disabled={busy}
                data-testid="license-input"
                onChange={(e) => {
                  const file = e.target.files?.[0];
                  if (file) void upload(file);
                }}
              />
            </label>
          )}
        </Card>
      )}
    </div>
  );
}
