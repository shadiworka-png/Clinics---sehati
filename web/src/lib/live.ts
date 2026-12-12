"use client";

import { useEffect, useRef, useState } from "react";
import { api } from "@/lib/client";
import type { Position } from "@/lib/types";

const POLL_MS = 15_000;

/** WebSocket origin of the API (wss in production), or "" when live sockets are not configured. */
export function wsOrigin(): string {
  const explicit = process.env.NEXT_PUBLIC_WS_URL;
  if (explicit) return explicit.replace(/\/+$/, "");
  const apiUrl = process.env.NEXT_PUBLIC_API_URL ?? "";
  // https -> wss in production; plain ws only for a local http API.
  return apiUrl.replace(/^http/, "ws").replace(/\/+$/, "");
}

/** Small polling request that costs a 304 when nothing changed. */
async function poll(
  path: string,
  etag: string | null,
): Promise<{ etag: string | null; data?: Position }> {
  const headers: Record<string, string> = { "x-sehati-csrf": "1" };
  if (etag) headers["If-None-Match"] = etag;
  const response = await fetch(`/api/backend/${path}`, { headers, credentials: "same-origin" });
  if (response.status === 304) return { etag };
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  return { etag: response.headers.get("etag"), data: (await response.json()) as Position };
}

/**
 * Live queue position for one appointment: a WebSocket when it can connect, otherwise polling
 * (weak networks, blocked sockets). Either way the latest position is returned.
 */
export function useLivePosition(appointmentId: number) {
  const [position, setPosition] = useState<Position | null>(null);
  const [mode, setMode] = useState<"live" | "polling">("polling");
  const etag = useRef<string | null>(null);

  useEffect(() => {
    let stopped = false;
    let socket: WebSocket | null = null;
    let timer: ReturnType<typeof setTimeout> | null = null;
    const path = `appointments/${appointmentId}/live`;

    const startPolling = () => {
      if (stopped || timer) return;
      setMode("polling");
      const tick = async () => {
        try {
          const result = await poll(path, etag.current);
          etag.current = result.etag;
          if (result.data && !stopped) setPosition(result.data);
        } catch {
          // Keep trying quietly; the page shows the last known position.
        }
        if (!stopped) timer = setTimeout(tick, POLL_MS);
      };
      void tick();
    };

    const stopPolling = () => {
      if (timer) clearTimeout(timer);
      timer = null;
    };

    const connect = async () => {
      const origin = wsOrigin();
      if (!origin || typeof WebSocket === "undefined") return startPolling();
      try {
        const { ticket } = await api<{ ticket: string }>("ws-ticket", { method: "POST" });
        if (stopped) return;
        socket = new WebSocket(`${origin}/ws/appointments/${appointmentId}/?ticket=${ticket}`);
        socket.onopen = () => {
          stopPolling();
          setMode("live");
        };
        socket.onmessage = (event) => {
          const message = JSON.parse(String(event.data)) as Position & { type: string };
          if (message.type === "position") setPosition(message);
        };
        socket.onclose = () => {
          socket = null;
          if (stopped) return;
          startPolling();
          // Try the socket again later; polling covers the gap.
          setTimeout(() => {
            if (!stopped && !socket) {
              stopPolling();
              void connect();
            }
          }, 30_000);
        };
      } catch {
        startPolling();
      }
    };

    startPolling();
    void connect();
    return () => {
      stopped = true;
      stopPolling();
      socket?.close();
    };
  }, [appointmentId]);

  return { position, mode };
}
