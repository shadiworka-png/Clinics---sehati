"use client";

import { useTranslations } from "next-intl";
import { useState, type FormEvent } from "react";
import { Alert, Button, Card, TextField } from "@/components/ui";
import { api, ApiError } from "@/lib/client";
import { formatYER } from "@/lib/format";
import { useApi } from "@/lib/hooks/useApi";
import type { LabOffer, LabTest } from "@/lib/types";
import { LabTestPicker } from "./LabTestPicker";

/** The tests this lab performs and their prices (YER). Owner and lab staff. */
export function LabPrices({ labId }: { labId: number }) {
  const t = useTranslations("labs");
  const tc = useTranslations("common");
  const base = `facilities/${labId}/lab-offers`;
  const offers = useApi<LabOffer[]>(base);
  const [test, setTest] = useState<LabTest | null>(null);
  const [price, setPrice] = useState("");
  const [hours, setHours] = useState("24");
  const [error, setError] = useState<string | null>(null);

  async function run(fn: () => Promise<unknown>) {
    try {
      await fn();
      setError(null);
      await offers.reload();
    } catch (e) {
      setError((e instanceof ApiError && e.firstMessage) || tc("error"));
    }
  }

  async function add(e: FormEvent) {
    e.preventDefault();
    if (!test) return;
    await run(() =>
      api(base, {
        method: "POST",
        json: { test_id: test.id, price: Number(price), turnaround_hours: Number(hours) },
      }),
    );
    setTest(null);
    setPrice("");
  }

  return (
    <div className="space-y-4">
      <Card className="space-y-3">
        <h2 className="text-lg font-bold">{t("addTest")}</h2>
        <LabTestPicker exclude={(offers.data ?? []).map((o) => o.test.id)} onPick={setTest} />
        {test && (
          <form onSubmit={add} className="flex flex-wrap items-end gap-2" data-testid="offer-form">
            <p className="w-full font-medium">{test.name_ar}</p>
            <TextField
              label={t("priceField")}
              type="number"
              min={0}
              required
              value={price}
              onChange={(e) => setPrice(e.target.value)}
            />
            <TextField
              label={t("turnaround")}
              type="number"
              min={1}
              value={hours}
              onChange={(e) => setHours(e.target.value)}
            />
            <Button type="submit">{t("add")}</Button>
          </form>
        )}
      </Card>
      {error && <Alert tone="error">{error}</Alert>}
      <ul className="space-y-2">
        {offers.data?.map((offer) => (
          <li key={offer.id}>
            <Card className="flex flex-wrap items-center justify-between gap-2" data-testid="offer">
              <div>
                <p className="font-medium">{offer.test.name_ar}</p>
                <p className="text-sm text-ink-muted">
                  {t("price", { amount: formatYER(Number(offer.price)) })} ·{" "}
                  {t("hours", { hours: offer.turnaround_hours })} ·{" "}
                  {offer.is_available ? t("available") : t("unavailable")}
                </p>
              </div>
              <div className="flex gap-2">
                <Button
                  variant="secondary"
                  onClick={() =>
                    void run(() =>
                      api(`${base}/${offer.id}`, {
                        method: "PATCH",
                        json: { is_available: !offer.is_available },
                      }),
                    )
                  }
                >
                  {offer.is_available ? t("unavailable") : t("available")}
                </Button>
                <Button
                  variant="secondary"
                  className="text-danger"
                  onClick={() => void run(() => api(`${base}/${offer.id}`, { method: "DELETE" }))}
                >
                  {t("delete")}
                </Button>
              </div>
            </Card>
          </li>
        ))}
      </ul>
    </div>
  );
}
