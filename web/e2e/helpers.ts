import { expect, type Page } from "@playwright/test";
import { createHmac } from "node:crypto";
import { execFileSync } from "node:child_process";
import { readFileSync, existsSync } from "node:fs";
import path from "node:path";
import ar from "../messages/ar.json";

export const SMS_OUTBOX = process.env.SMS_OUTBOX_FILE ?? "/tmp/sehati-sms-outbox.jsonl";
export const BACKEND_DIR = process.env.E2E_BACKEND_DIR;

/** Latest 6-digit code sent to a phone (E.164), read from the dev SMS outbox file. */
export function lastSmsCode(phone: string): string | null {
  if (!existsSync(SMS_OUTBOX)) return null;
  const lines = readFileSync(SMS_OUTBOX, "utf8").trim().split("\n").reverse();
  for (const line of lines) {
    if (!line) continue;
    const entry = JSON.parse(line) as { phone: string; message: string };
    if (entry.phone === phone) return entry.message.match(/\d{6}/)?.[0] ?? null;
  }
  return null;
}

function base32Decode(input: string): Buffer {
  const alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567";
  let bits = "";
  for (const char of input.replace(/=+$/, "").toUpperCase()) {
    bits += alphabet.indexOf(char).toString(2).padStart(5, "0");
  }
  const bytes = [];
  for (let i = 0; i + 8 <= bits.length; i += 8) bytes.push(parseInt(bits.slice(i, i + 8), 2));
  return Buffer.from(bytes);
}

/** RFC 6238 TOTP (SHA-1, 6 digits, 30 s), as authenticator apps compute it. */
export function totp(secret: string, now = Date.now()): string {
  const counter = Buffer.alloc(8);
  counter.writeBigUInt64BE(BigInt(Math.floor(now / 1000 / 30)));
  const hmac = createHmac("sha1", base32Decode(secret)).update(counter).digest();
  const offset = hmac[hmac.length - 1]! & 0xf;
  const code = (hmac.readUInt32BE(offset) & 0x7fffffff) % 1_000_000;
  return code.toString().padStart(6, "0");
}

/** Run a Django management command in the backend (used to create the platform admin). */
export function manage(...args: string[]): string {
  if (!BACKEND_DIR) throw new Error("E2E_BACKEND_DIR is not set");
  const python = process.env.E2E_PYTHON ?? path.join(BACKEND_DIR, ".venv/bin/python");
  return execFileSync(python, ["manage.py", ...args], { cwd: BACKEND_DIR, encoding: "utf8" });
}

/** A unique fake Yemeni mobile number per test run: 77 + 7 digits. */
export function uniquePhone(): { local: string; e164: string } {
  const digits = String(Date.now() + Math.floor(Math.random() * 1000)).slice(-7);
  const local = `77${digits}`;
  return { local, e164: `+967${local}` };
}

/** Write a small .xlsx file with the backend's openpyxl (no spreadsheet library in the web app). */
export function makeXlsx(file: string, rows: (string | null)[][]): void {
  if (!BACKEND_DIR) throw new Error("E2E_BACKEND_DIR is not set");
  const python = process.env.E2E_PYTHON ?? path.join(BACKEND_DIR, ".venv/bin/python");
  const script = [
    "import json, sys",
    "from openpyxl import Workbook",
    "book = Workbook()",
    "for row in json.loads(sys.argv[2]):",
    "    book.active.append(row)",
    "book.save(sys.argv[1])",
  ].join("\n");
  execFileSync(python, ["-c", script, path.resolve(file), JSON.stringify(rows)]);
}

/** Open the patient's record; the first visit shows the record-sharing explainer once. */
export async function openRecord(page: Page): Promise<void> {
  await page.goto("/record");
  const consent = page.getByTestId("record-consent");
  const tabs = page.getByRole("tablist").first();
  await expect(consent.or(tabs).first()).toBeVisible();
  if (await consent.isVisible()) {
    await consent.getByRole("button", { name: ar.legal.consentAccept }).click();
    await expect(tabs).toBeVisible();
  }
}
