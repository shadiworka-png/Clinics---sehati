"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api, ApiError } from "@/lib/client";
import { idbDelete, idbGet, idbSet } from "@/lib/idb";
import { wsOrigin } from "@/lib/live";
import { apply, newId, remapTemp, type DoctorQueue, type Op, type Snapshot } from "./model";

type SyncResult = {
  op_id: string;
  action: string;
  status: "applied" | "duplicate" | "already" | "rejected";
  appointment?: number;
  temp_id?: string;
  message?: string;
  conflict?: string;
};

const BATCH = 500;
const POLL_MS = 20_000;

function deviceId(): string {
  const key = "sehati-device-id";
  let id = localStorage.getItem(key);
  if (!id) {
    id = `web-${newId()}`;
    localStorage.setItem(key, id);
  }
  return id;
}

function queueFor(queues: DoctorQueue[], op: Op): number {
  if (op.action === "walk_in") return queues.findIndex((q) => q.queue.doctor === op.doctor);
  return queues.findIndex((q) => q.entries.some((e) => String(e.id) === op.appointment));
}

/** Server snapshot + operations not yet confirmed = what the desk sees. */
export function project(
  snapshot: Snapshot | null,
  ops: Op[],
  graceMinutes: number,
): Snapshot | null {
  if (!snapshot) return null;
  const queues = [...snapshot.queues];
  for (const op of ops) {
    const index = queueFor(queues, op);
    if (index >= 0) {
      queues[index] = apply(queues[index]!, op, {
        date: snapshot.date,
        graceMinutes,
        now: new Date(op.at),
      });
    }
  }
  return { ...snapshot, queues };
}

export function useDesk(facilityId: number) {
  const snapKey = `desk:${facilityId}:snapshot`;
  const opsKey = `desk:${facilityId}:ops`;
  const [snapshot, setSnapshot] = useState<Snapshot | null>(null);
  const [ops, setOps] = useState<Op[]>([]);
  const [online, setOnline] = useState(true);
  const [syncing, setSyncing] = useState(false);
  const [grace, setGrace] = useState(15);
  const [rejected, setRejected] = useState<SyncResult[]>([]);
  const [highlight, setHighlight] = useState<Set<number>>(new Set());
  const [live, setLive] = useState(false);
  const [denied, setDenied] = useState(false);
  const opsRef = useRef<Op[]>([]);
  const offlineSince = useRef<string | null>(null);
  const flushing = useRef(false);
  const loaded = useRef(false);

  const saveOps = useCallback(
    async (next: Op[]) => {
      opsRef.current = next;
      setOps(next);
      await idbSet(opsKey, next);
    },
    [opsKey],
  );

  const goOffline = useCallback(() => {
    setOnline(false);
    offlineSince.current ??= new Date().toISOString();
  }, []);

  const refresh = useCallback(async () => {
    try {
      const fresh = await api<Snapshot>(`facilities/${facilityId}/queues`);
      if (offlineSince.current) {
        const since = offlineSince.current;
        const added = fresh.queues
          .flatMap((q) => q.entries)
          .filter((e) => ["app", "web"].includes(e.source) && e.created_at > since)
          .map((e) => Number(e.id));
        setHighlight(new Set(added));
        offlineSince.current = null;
      }
      setSnapshot(fresh);
      setOnline(true);
      await idbSet(snapKey, fresh);
    } catch (e) {
      if (!(e instanceof ApiError)) goOffline();
      else if (e.status === 403 || e.status === 404) {
        // Access to this facility is gone: forget its patients on this device.
        setDenied(true);
        setSnapshot(null);
        await idbDelete(snapKey, opsKey).catch(() => undefined);
      }
    }
  }, [facilityId, goOffline, snapKey, opsKey]);

  const flush = useCallback(async () => {
    if (flushing.current || opsRef.current.length === 0) return;
    flushing.current = true;
    setSyncing(true);
    try {
      const batch = opsRef.current.slice(0, BATCH);
      const response = await api<{ results: SyncResult[] }>(`facilities/${facilityId}/sync`, {
        method: "POST",
        json: { device_id: deviceId(), ops: batch },
      });
      const done = new Set(response.results.map((r) => r.op_id));
      const temp: Record<string, number> = {};
      for (const r of response.results) {
        if (r.temp_id && r.appointment) temp[r.temp_id] = r.appointment;
      }
      const bad = response.results.filter((r) => r.status === "rejected");
      if (bad.length) setRejected((old) => [...old, ...bad]);
      await saveOps(
        remapTemp(
          opsRef.current.filter((op) => !done.has(op.op_id)),
          temp,
        ),
      );
      setOnline(true);
      await refresh();
    } catch (e) {
      if (!(e instanceof ApiError)) goOffline();
    } finally {
      flushing.current = false;
      setSyncing(false);
    }
  }, [facilityId, goOffline, refresh, saveOps]);

  const dispatch = useCallback(
    async (newOps: Op[]) => {
      if (newOps.length === 0) return;
      await saveOps([...opsRef.current, ...newOps]);
      void flush();
    },
    [flush, saveOps],
  );

  // Load what the device kept, then talk to the server.
  useEffect(() => {
    if (loaded.current) return;
    loaded.current = true;
    void (async () => {
      const [savedSnap, savedOps] = await Promise.all([
        idbGet<Snapshot>(snapKey),
        idbGet<Op[]>(opsKey),
      ]);
      if (savedSnap) setSnapshot(savedSnap);
      opsRef.current = savedOps ?? [];
      setOps(opsRef.current);
      try {
        const policy = await api<{ no_show_grace_minutes: number }>(
          `facilities/${facilityId}/policy`,
        );
        setGrace(policy.no_show_grace_minutes);
      } catch {
        // offline: keep the default grace period
      }
      if (opsRef.current.length) await flush();
      else await refresh();
    })();
  }, [facilityId, flush, opsKey, refresh, snapKey]);

  // Connection changes, retries and polling.
  useEffect(() => {
    const up = () => void flush().then(refresh);
    const down = () => goOffline();
    window.addEventListener("online", up);
    window.addEventListener("offline", down);
    const timer = setInterval(() => {
      if (!navigator.onLine) return goOffline();
      if (opsRef.current.length) void flush();
      else if (!live) void refresh();
    }, POLL_MS);
    return () => {
      window.removeEventListener("online", up);
      window.removeEventListener("offline", down);
      clearInterval(timer);
    };
  }, [flush, goOffline, live, refresh]);

  // Live signal from the server: refetch when another screen or a patient changes a queue.
  useEffect(() => {
    const origin = wsOrigin();
    if (!origin || !online) return;
    let socket: WebSocket | null = null;
    let closed = false;
    void api<{ ticket: string }>("ws-ticket", { method: "POST" })
      .then(({ ticket }) => {
        if (closed) return;
        socket = new WebSocket(`${origin}/ws/facilities/${facilityId}/queues/?ticket=${ticket}`);
        socket.onopen = () => setLive(true);
        socket.onmessage = () => {
          if (opsRef.current.length === 0) void refresh();
        };
        socket.onclose = () => setLive(false);
      })
      .catch(() => setLive(false));
    return () => {
      closed = true;
      socket?.close();
    };
  }, [facilityId, online, refresh]);

  const view = useMemo(() => project(snapshot, ops, grace), [snapshot, ops, grace]);

  return {
    view,
    denied,
    pending: ops.length,
    online,
    syncing,
    live,
    rejected,
    clearRejected: () => setRejected([]),
    highlight,
    dispatch,
    retry: flush,
  };
}
