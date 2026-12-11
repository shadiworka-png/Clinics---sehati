/**
 * The front-desk queue as the device sees it. Every action is applied here first (so the
 * screen works offline) and recorded as an operation for POST facilities/{id}/sync, which
 * applies the same rules on the server (backend apps/booking/queue.py and sync.py).
 */

export type EntryStatus =
  "booked" | "checked_in" | "called" | "in_consultation" | "done" | "cancelled" | "no_show";

export type Entry = {
  id: number | string; // string = temporary id of a walk-in registered offline
  kind: "scheduled" | "queue";
  status: EntryStatus;
  queue_number: number | null;
  slot_start: string | null;
  source: string;
  patient: { id: number | null; full_name: string; phone: string };
  checked_in_at: string | null;
  called_at: string | null;
  queue_key: string | null;
  created_at: string;
  provisional?: boolean; // number given on the device, final one comes from the server
};

export type DoctorQueue = {
  queue: {
    id: number;
    doctor: number;
    doctor_name: string;
    date: string;
    status: "open" | "paused" | "closed";
    current: number | string | null;
    last_number: number;
    version: number;
  };
  entries: Entry[];
};

export type Snapshot = { date: string; queues: DoctorQueue[] };

export type PatientInput = {
  full_name: string;
  phone?: string;
  date_of_birth?: string;
  sex?: "male" | "female";
};

export type Op = {
  op_id: string;
  action: "walk_in" | "check_in" | "call" | "start" | "done" | "no_show" | "cancel";
  at: string;
  appointment?: string;
  temp_id?: string;
  doctor?: number;
  source?: "desk" | "phone" | "whatsapp";
  patient?: PatientInput;
  reason?: string;
};

export const WAITING: EntryStatus[] = ["booked", "checked_in"];
export const WITH_DOCTOR: EntryStatus[] = ["called", "in_consultation"];

export function newId(): string {
  return crypto.randomUUID();
}

export function inLine(entries: Entry[]): Entry[] {
  return entries
    .filter((e) => WAITING.includes(e.status) && e.queue_key !== null)
    .sort((a, b) =>
      a.queue_key === b.queue_key
        ? String(a.id).localeCompare(String(b.id), "en", { numeric: true })
        : (a.queue_key ?? "") < (b.queue_key ?? "")
          ? -1
          : 1,
    );
}

/** Booked visits that have not arrived and are not in the line yet (scheduled, not checked in). */
export function expected(entries: Entry[]): Entry[] {
  return entries
    .filter((e) => e.status === "booked" && e.queue_key === null)
    .sort((a, b) => (a.slot_start ?? "").localeCompare(b.slot_start ?? ""));
}

function slotMoment(date: string, slot: string): Date {
  // Slots are Yemen local time (UTC+3, no daylight saving).
  return new Date(`${date}T${slot.length === 5 ? `${slot}:00` : slot}+03:00`);
}

type Ctx = { date: string; graceMinutes: number; now: Date };

function update(q: DoctorQueue, id: Entry["id"], change: (e: Entry) => Entry): DoctorQueue {
  return { ...q, entries: q.entries.map((e) => (e.id === id ? change(e) : e)) };
}

function nextNumber(q: DoctorQueue): number {
  const numbers = q.entries.map((e) => e.queue_number ?? 0);
  return Math.max(q.queue.last_number, ...numbers) + 1;
}

/** Applies one operation to the local copy of a doctor's queue. */
export function apply(q: DoctorQueue, op: Op, ctx: Ctx): DoctorQueue {
  const at = op.at;
  const target = op.appointment;
  const find = (ref?: string) => q.entries.find((e) => String(e.id) === ref);
  const entry = find(target);
  switch (op.action) {
    case "walk_in": {
      const temp: Entry = {
        id: op.temp_id!,
        kind: "queue",
        status: op.source === "desk" ? "checked_in" : "booked",
        queue_number: nextNumber(q),
        slot_start: null,
        source: op.source ?? "desk",
        patient: {
          id: null,
          full_name: op.patient?.full_name ?? "",
          phone: op.patient?.phone ?? "",
        },
        checked_in_at: op.source === "desk" ? at : null,
        called_at: null,
        queue_key: at,
        created_at: at,
        provisional: true,
      };
      return { ...q, entries: [...q.entries, temp] };
    }
    case "check_in": {
      if (!entry || entry.status !== "booked") return q;
      let key = entry.queue_key ?? at;
      if (entry.kind === "scheduled" && entry.slot_start) {
        const begins = slotMoment(ctx.date, entry.slot_start);
        const onTime = ctx.now.getTime() <= begins.getTime() + ctx.graceMinutes * 60_000;
        key = onTime ? begins.toISOString() : at;
      }
      const number = entry.queue_number ?? nextNumber(q);
      return update(q, entry.id, (e) => ({
        ...e,
        status: "checked_in",
        checked_in_at: at,
        queue_key: key,
        queue_number: number,
        provisional: e.provisional || e.queue_number === null,
      }));
    }
    case "call": {
      if (!entry || !WAITING.includes(entry.status) || entry.queue_key === null) return q;
      let next = finishCurrent(q);
      next = update(next, entry.id, (e) => ({
        ...e,
        status: "called",
        called_at: at,
        checked_in_at: e.checked_in_at ?? at,
      }));
      return { ...next, queue: { ...next.queue, current: entry.id } };
    }
    case "start":
      if (!entry || entry.status !== "called") return q;
      return update(q, entry.id, (e) => ({ ...e, status: "in_consultation" }));
    case "done": {
      if (!entry || !WITH_DOCTOR.includes(entry.status)) return q;
      const next = update(q, entry.id, (e) => ({ ...e, status: "done" }));
      return q.queue.current === entry.id
        ? { ...next, queue: { ...next.queue, current: null } }
        : next;
    }
    case "no_show": {
      if (!entry || !["booked", "called"].includes(entry.status)) return q;
      const next = update(q, entry.id, (e) => ({ ...e, status: "no_show" }));
      return q.queue.current === entry.id
        ? { ...next, queue: { ...next.queue, current: null } }
        : next;
    }
    case "cancel":
      if (!entry || !WAITING.includes(entry.status)) return q;
      return update(q, entry.id, (e) => ({ ...e, status: "cancelled" }));
  }
}

function finishCurrent(q: DoctorQueue): DoctorQueue {
  const current = q.entries.find((e) => e.id === q.queue.current);
  if (!current || !WITH_DOCTOR.includes(current.status)) return q;
  const next = update(q, current.id, (e) => ({ ...e, status: "done" }));
  return { ...next, queue: { ...next.queue, current: null } };
}

/** The "التالي" button as operations: finish whoever is with the doctor, call the first in line. */
export function nextOps(q: DoctorQueue, at: string): Op[] {
  const ops: Op[] = [];
  const current = q.entries.find((e) => e.id === q.queue.current);
  if (current && WITH_DOCTOR.includes(current.status)) {
    ops.push({ op_id: newId(), action: "done", at, appointment: String(current.id) });
  }
  const first = inLine(q.entries)[0];
  if (first) ops.push({ op_id: newId(), action: "call", at, appointment: String(first.id) });
  return ops;
}

/** After sync, operations still waiting must point at real ids instead of temporary ones. */
export function remapTemp(ops: Op[], temp: Record<string, number>): Op[] {
  return ops.map((op) =>
    op.appointment && temp[op.appointment] !== undefined
      ? { ...op, appointment: String(temp[op.appointment]) }
      : op,
  );
}
