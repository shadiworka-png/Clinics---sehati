"use client";

import { useTranslations } from "next-intl";
import { useState, type FormEvent } from "react";
import { Alert, Button, Card, TextField } from "@/components/ui";
import { api, ApiError } from "@/lib/client";
import { formatDate } from "@/lib/format";
import type { AttachmentRow } from "@/lib/types";

/**
 * Files of a record. `listPath` is the API path; downloads go through the same-site proxy.
 * `uploadPath` is omitted when the reader may not upload.
 */
export function AttachmentList({
  rows,
  downloadBase,
  uploadPath,
  extraFields,
  onUploaded,
}: {
  rows: AttachmentRow[];
  downloadBase: string;
  uploadPath?: string;
  extraFields?: Record<string, string>;
  onUploaded?: () => void;
}) {
  const t = useTranslations("record");
  const tc = useTranslations("common");
  const [title, setTitle] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [message, setMessage] = useState<{ tone: "info" | "error"; text: string } | null>(null);
  const [busy, setBusy] = useState(false);

  async function upload(e: FormEvent) {
    e.preventDefault();
    if (!uploadPath || !file) return;
    setBusy(true);
    const form = new FormData();
    form.append("title", title);
    form.append("file", file);
    for (const [k, v] of Object.entries(extraFields ?? {})) form.append(k, v);
    try {
      await api(uploadPath, { method: "POST", form });
      setTitle("");
      setFile(null);
      (e.target as HTMLFormElement).reset();
      setMessage({ tone: "info", text: t("uploaded") });
      onUploaded?.();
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
    <div className="space-y-3">
      {rows.length === 0 && <p className="text-ink-muted">{t("noFiles")}</p>}
      <ul className="space-y-2">
        {rows.map((a) => (
          <li key={a.id}>
            <Card
              className="flex flex-wrap items-center justify-between gap-2"
              data-testid="attachment"
            >
              <div>
                <p className="font-medium">{a.title}</p>
                <p className="text-sm text-ink-muted">
                  {formatDate(a.created_at)} · {a.facility?.name ?? a.uploaded_by}
                  {a.by_patient ? ` · ${t("byPatient")}` : null} · {Math.ceil(a.size / 1024)} KB
                </p>
              </div>
              <a className="text-brand-700 underline" href={`${downloadBase}/${a.id}`}>
                {tc("download")}
              </a>
            </Card>
          </li>
        ))}
      </ul>
      {uploadPath && (
        <form onSubmit={upload} className="space-y-2" data-testid="upload-form">
          <TextField
            label={t("uploadTitle")}
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            required
            maxLength={200}
          />
          <TextField
            label={t("uploadFile")}
            type="file"
            accept="application/pdf,image/jpeg,image/png"
            onChange={(e) => setFile(e.target.files?.[0] ?? null)}
            required
          />
          <Button type="submit" disabled={busy || !file}>
            {t("upload")}
          </Button>
          {message && <Alert tone={message.tone}>{message.text}</Alert>}
        </form>
      )}
    </div>
  );
}
