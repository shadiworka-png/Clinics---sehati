"use client";

import { useTranslations } from "next-intl";
import { useState, type FormEvent } from "react";
import { Alert, Button, Card, SelectField } from "@/components/ui";
import { api, ApiError } from "@/lib/client";
import { formatDate } from "@/lib/format";
import { useApi } from "@/lib/hooks/useApi";
import type { Drug, StockRow, StockStatus, StockUploadResult } from "@/lib/types";
import { DrugPicker, drugLabel } from "./DrugPicker";

const STATUSES: StockStatus[] = ["available", "limited", "unavailable"];
const tone: Record<StockStatus, string> = {
  available: "text-ok",
  limited: "text-warn",
  unavailable: "text-ink-muted",
};

/** What the pharmacy has: set one drug by hand, or download, fill and upload the Excel sheet. */
export function PharmacyStock({ pharmacyId }: { pharmacyId: number }) {
  const t = useTranslations("rx");
  const tc = useTranslations("common");
  const base = `facilities/${pharmacyId}/stock`;
  const rows = useApi<StockRow[]>(base);
  const [drug, setDrug] = useState<Drug | null>(null);
  const [status, setStatus] = useState<StockStatus>("available");
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<StockUploadResult | null>(null);

  async function run(fn: () => Promise<unknown>) {
    try {
      await fn();
      setError(null);
      await rows.reload();
    } catch (e) {
      setError((e instanceof ApiError && e.firstMessage) || tc("error"));
    }
  }

  async function add(e: FormEvent) {
    e.preventDefault();
    if (!drug) return;
    await run(() => api(base, { method: "POST", json: { drug: drug.id, status } }));
    setDrug(null);
  }

  async function upload(file: File) {
    const form = new FormData();
    form.append("file", file);
    setResult(null);
    await run(async () => {
      setResult(await api<StockUploadResult>(`${base}/upload`, { method: "POST", form }));
    });
  }

  return (
    <div className="space-y-4">
      <Card className="space-y-3">
        <h2 className="text-lg font-bold">{t("excelTitle")}</h2>
        <p className="text-sm text-ink-muted">{t("excelHint")}</p>
        <div className="flex flex-wrap items-center gap-3">
          <a
            href={`/api/backend/${base}/upload/`}
            className="inline-flex min-h-11 items-center text-brand-700 underline"
            data-testid="stock-download"
          >
            {t("download")}
          </a>
          <label className="block">
            <span className="font-medium">{t("upload")}</span>
            <input
              type="file"
              accept=".xlsx,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
              className="mt-1 block min-h-12"
              data-testid="stock-upload"
              onChange={(e) => {
                const file = e.target.files?.[0];
                if (file) void upload(file);
                e.target.value = "";
              }}
            />
          </label>
        </div>
        {result && (
          <Alert tone={result.errors.length ? "warn" : "info"}>
            <span data-testid="stock-upload-result">
              {t("uploaded", { count: result.updated })}
            </span>
            {result.errors.length > 0 && (
              <>
                <span className="mt-1 block">{t("uploadErrors")}</span>
                <ul className="list-inside list-disc text-sm" data-testid="stock-upload-errors">
                  {result.errors.slice(0, 20).map((err) => (
                    <li key={err.row}>{t("rowError", err)}</li>
                  ))}
                </ul>
              </>
            )}
          </Alert>
        )}
      </Card>
      <Card className="space-y-3">
        <h2 className="text-lg font-bold">{t("addDrug")}</h2>
        <DrugPicker exclude={[]} onPick={setDrug} />
        {drug && (
          <form onSubmit={add} className="flex flex-wrap items-end gap-2" data-testid="stock-form">
            <p className="w-full font-medium">{drugLabel(drug)}</p>
            <SelectField
              label={t("setStatus")}
              value={status}
              onChange={(e) => setStatus(e.target.value as StockStatus)}
            >
              {STATUSES.map((s) => (
                <option key={s} value={s}>
                  {t(`stockStatus.${s}`)}
                </option>
              ))}
            </SelectField>
            <Button type="submit" data-testid="stock-save">
              {t("save")}
            </Button>
          </form>
        )}
      </Card>
      {error && <Alert tone="error">{error}</Alert>}
      {rows.data?.length === 0 && <p className="text-ink-muted">{t("stockEmpty")}</p>}
      <ul className="space-y-2">
        {rows.data?.map((row) => (
          <li key={row.id}>
            <Card
              className="flex flex-wrap items-center justify-between gap-2"
              data-testid="stock-row"
            >
              <div>
                <p className="font-medium">{drugLabel(row.drug)}</p>
                <p className={`text-sm ${tone[row.status]}`}>
                  {t(`stockStatus.${row.status}`)} ·{" "}
                  <span className="text-ink-muted">
                    {t("updated", { date: formatDate(row.updated_at) })}
                  </span>
                </p>
              </div>
              <div className="flex flex-wrap gap-2">
                {STATUSES.filter((s) => s !== row.status).map((s) => (
                  <Button
                    key={s}
                    variant="secondary"
                    onClick={() =>
                      void run(() =>
                        api(base, { method: "POST", json: { drug: row.drug.id, status: s } }),
                      )
                    }
                  >
                    {t(`stockStatus.${s}`)}
                  </Button>
                ))}
              </div>
            </Card>
          </li>
        ))}
      </ul>
    </div>
  );
}
