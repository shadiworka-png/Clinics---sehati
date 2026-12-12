"use client";

import { useTranslations } from "next-intl";
import Link from "next/link";
import { useEffect, useState, type FormEvent } from "react";
import { Alert, Button, Card, Icon, SelectField, Tabs, TextField } from "@/components/ui";
import {
  expected,
  inLine,
  newId,
  nextOps,
  type DoctorQueue,
  type Entry,
  type Op,
} from "@/lib/desk/model";
import { useDesk } from "@/lib/desk/useDesk";
import { formatTime } from "@/lib/format";

function EntryRow({
  entry,
  highlighted,
  children,
}: {
  entry: Entry;
  highlighted: boolean;
  children?: React.ReactNode;
}) {
  const t = useTranslations("desk");
  return (
    <li
      className={`flex flex-wrap items-center justify-between gap-2 py-2 ${highlighted ? "rounded-lg bg-amber-50 px-2" : ""}`}
      data-testid="desk-entry"
    >
      <div className="flex items-center gap-3">
        <span className="min-w-10 text-center text-2xl font-bold text-brand-700">
          {entry.queue_number ?? "–"}
        </span>
        <div>
          <p className="font-medium">{entry.patient.full_name}</p>
          <p className="text-sm text-ink-muted">
            {entry.slot_start ? t("slot", { time: formatTime(entry.slot_start) }) : null}
            {entry.status === "booked" && entry.queue_key ? ` ${t("remote")}` : null}
            {entry.provisional ? ` · ${t("provisional")}` : null}
            {highlighted ? ` · ${t("newOnline")}` : null}
          </p>
        </div>
      </div>
      <div className="flex flex-wrap gap-1">{children}</div>
    </li>
  );
}

const small = "inline-flex min-h-11 items-center rounded-lg border border-line px-3 text-sm";

function DoctorPanel({
  facilityId,
  q,
  act,
  highlight,
}: {
  facilityId: number;
  q: DoctorQueue;
  act: (ops: Op[]) => void;
  highlight: Set<number>;
}) {
  const t = useTranslations("desk");
  const tb = useTranslations("billing");
  const [cooldown, setCooldown] = useState(false);
  const now = () => new Date().toISOString();
  const op = (action: Op["action"], e: Entry): Op => ({
    op_id: newId(),
    action,
    at: now(),
    appointment: String(e.id),
  });
  const current = q.entries.find((e) => e.id === q.queue.current);
  const line = inLine(q.entries);
  const coming = expected(q.entries);
  const finished = q.entries.filter((e) => ["done", "no_show", "cancelled"].includes(e.status));
  const isNew = (e: Entry) => typeof e.id === "number" && highlight.has(e.id);

  function next() {
    // A short pause stops a double tap from moving the line twice.
    setCooldown(true);
    setTimeout(() => setCooldown(false), 1500);
    act(nextOps(q, now()));
  }

  return (
    <div className="space-y-4">
      {q.queue.status !== "open" && (
        <Alert tone="warn">
          {q.queue.status === "paused" ? t("queuePaused") : t("queueClosed")}
        </Alert>
      )}
      <Card className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <p className="text-sm text-ink-muted">{t("current")}</p>
          {current ? (
            <p className="text-3xl font-bold" data-testid="desk-current">
              {current.queue_number} · {current.patient.full_name}
            </p>
          ) : (
            <p className="text-xl text-ink-muted" data-testid="desk-current">
              {t("nobody")}
            </p>
          )}
        </div>
        <button
          type="button"
          onClick={next}
          disabled={cooldown || (!current && line.length === 0)}
          className="min-h-20 min-w-48 rounded-2xl bg-brand-600 px-8 text-3xl font-bold text-white shadow hover:bg-brand-700 disabled:bg-ink-muted"
          data-testid="desk-next"
        >
          {t("next")}
        </button>
      </Card>

      <Card>
        <h2 className="font-bold">
          {t("waiting")} ({line.length})
        </h2>
        {line.length === 0 && <p className="py-2 text-ink-muted">{t("emptyLine")}</p>}
        <ul className="divide-y divide-line">
          {line.map((e) => (
            <EntryRow key={e.id} entry={e} highlighted={isNew(e)}>
              {e.status === "booked" && (
                <button type="button" className={small} onClick={() => act([op("check_in", e)])}>
                  {t("checkIn")}
                </button>
              )}
              <button type="button" className={small} onClick={() => act([op("call", e)])}>
                {t("call")}
              </button>
              {e.status === "booked" && (
                <button type="button" className={small} onClick={() => act([op("no_show", e)])}>
                  {t("noShow")}
                </button>
              )}
              <button
                type="button"
                className={`${small} text-danger`}
                onClick={() => {
                  if (window.confirm(t("cancelConfirm", { name: e.patient.full_name }))) {
                    act([op("cancel", e)]);
                  }
                }}
              >
                {t("cancel")}
              </button>
            </EntryRow>
          ))}
        </ul>
      </Card>

      {coming.length > 0 && (
        <Card>
          <h2 className="font-bold">
            {t("expected")} ({coming.length})
          </h2>
          <ul className="divide-y divide-line">
            {coming.map((e) => (
              <EntryRow key={e.id} entry={e} highlighted={isNew(e)}>
                <button type="button" className={small} onClick={() => act([op("check_in", e)])}>
                  {t("checkIn")}
                </button>
                <button type="button" className={small} onClick={() => act([op("no_show", e)])}>
                  {t("noShow")}
                </button>
              </EntryRow>
            ))}
          </ul>
        </Card>
      )}

      <WalkInForm doctor={q.queue.doctor} act={act} />

      {finished.length > 0 && (
        <details className="rounded-xl border border-line bg-surface p-3">
          <summary className="cursor-pointer font-medium">
            {t("finished")} ({finished.length})
          </summary>
          <ul className="divide-y divide-line">
            {finished.map((e) => (
              <EntryRow key={e.id} entry={e} highlighted={false}>
                {e.status === "done" && typeof e.id === "number" && (
                  <Link
                    href={`/billing/${facilityId}?appointment=${e.id}`}
                    className={small}
                    data-testid="desk-bill"
                  >
                    {tb("bill")}
                  </Link>
                )}
              </EntryRow>
            ))}
          </ul>
        </details>
      )}
    </div>
  );
}

function WalkInForm({ doctor, act }: { doctor: number; act: (ops: Op[]) => void }) {
  const t = useTranslations("desk");
  const tp = useTranslations("profile");
  const empty = { full_name: "", phone: "", date_of_birth: "", sex: "male", source: "desk" };
  const [form, setForm] = useState(empty);

  function submit(event: FormEvent) {
    event.preventDefault();
    act([
      {
        op_id: newId(),
        action: "walk_in",
        at: new Date().toISOString(),
        temp_id: `tmp-${newId()}`,
        doctor,
        source: form.source as Op["source"],
        patient: {
          full_name: form.full_name.trim(),
          phone: form.phone.trim() || undefined,
          date_of_birth: form.date_of_birth || undefined,
          sex: form.sex as "male" | "female",
        },
      },
    ]);
    setForm(empty);
  }

  return (
    <Card>
      <form onSubmit={submit} className="space-y-3" data-testid="walk-in-form">
        <h2 className="flex items-center gap-1.5 font-bold">
          <Icon name="plus" size={18} />
          {t("walkIn")}
        </h2>
        <div className="grid gap-3 sm:grid-cols-2">
          <TextField
            label={t("name")}
            value={form.full_name}
            onChange={(e) => setForm({ ...form, full_name: e.target.value })}
            required
          />
          <TextField
            label={t("phone")}
            inputMode="tel"
            value={form.phone}
            onChange={(e) => setForm({ ...form, phone: e.target.value })}
          />
          <TextField
            label={t("dob")}
            type="date"
            value={form.date_of_birth}
            onChange={(e) => setForm({ ...form, date_of_birth: e.target.value })}
            required
          />
          <SelectField
            label={t("sex")}
            value={form.sex}
            onChange={(e) => setForm({ ...form, sex: e.target.value })}
          >
            <option value="male">{tp("male")}</option>
            <option value="female">{tp("female")}</option>
          </SelectField>
          <SelectField
            label={t("source")}
            value={form.source}
            onChange={(e) => setForm({ ...form, source: e.target.value })}
          >
            {(["desk", "phone", "whatsapp"] as const).map((s) => (
              <option key={s} value={s}>
                {t(`sources.${s}`)}
              </option>
            ))}
          </SelectField>
        </div>
        <Button type="submit">{t("add")}</Button>
      </form>
    </Card>
  );
}

const SW_CACHE = "sehati-desk-v1"; // same name as in public/sw.js

/** Install the service worker and store this page and the files it uses for offline restarts. */
async function keepAvailableOffline() {
  if (!("serviceWorker" in navigator) || !("caches" in window)) return;
  try {
    await navigator.serviceWorker.register("/sw.js");
    const assets = performance
      .getEntriesByType("resource")
      .map((entry) => entry.name)
      .filter((url) => new URL(url).origin === location.origin && url.includes("/_next/static/"));
    const cache = await caches.open(SW_CACHE);
    await cache.addAll([location.pathname, ...new Set(assets)]);
  } catch {
    // Offline restarts are a bonus; the screen itself works without them.
  }
}

export function DeskScreen({ facilityId }: { facilityId: number }) {
  const t = useTranslations("desk");
  const tc = useTranslations("common");
  const desk = useDesk(facilityId);
  const [doctor, setDoctor] = useState<string>("");

  useEffect(() => {
    void keepAvailableOffline();
  }, []);

  const queues = desk.view?.queues ?? [];
  const selected = queues.find((q) => String(q.queue.doctor) === doctor) ?? queues[0];

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h1 className="text-2xl font-bold">{t("title")}</h1>
        <p className="flex items-center gap-2 text-sm" data-testid="desk-sync-state">
          {desk.live && desk.online && (
            <span className="rounded-full bg-green-50 px-2 py-0.5 text-ok">{t("live")}</span>
          )}
          {desk.syncing
            ? t("syncing")
            : desk.pending
              ? t("pending", { count: desk.pending })
              : t("synced")}
        </p>
      </div>
      {!desk.online && (
        <Alert tone="warn">
          <span data-testid="desk-offline">{t("offline")}</span>{" "}
          {desk.pending > 0 && (
            <button type="button" className="underline" onClick={() => void desk.retry()}>
              {t("retry")}
            </button>
          )}
        </Alert>
      )}
      {desk.rejected.length > 0 && (
        <Alert tone="error">
          {t("rejected")}
          <ul className="list-inside list-disc">
            {desk.rejected.map((r) => (
              <li key={r.op_id}>{r.message}</li>
            ))}
          </ul>
          <button type="button" className="underline" onClick={desk.clearRejected}>
            {t("dismiss")}
          </button>
        </Alert>
      )}
      {desk.denied && <Alert tone="error">{t("denied")}</Alert>}
      {!desk.view && !desk.denied && <p className="text-ink-muted">{tc("loading")}</p>}
      {desk.view && queues.length === 0 && <p className="text-ink-muted">{t("noDoctors")}</p>}
      {queues.length > 1 && (
        <Tabs
          tabs={queues.map((q) => ({ id: String(q.queue.doctor), label: q.queue.doctor_name }))}
          active={String(selected?.queue.doctor ?? "")}
          onChange={setDoctor}
        />
      )}
      {selected && (
        <DoctorPanel
          facilityId={facilityId}
          q={selected}
          act={(ops) => void desk.dispatch(ops)}
          highlight={desk.highlight}
        />
      )}
    </div>
  );
}
