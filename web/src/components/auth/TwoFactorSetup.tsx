"use client";

import { useTranslations } from "next-intl";
import QRCode from "qrcode";
import { useEffect, useState, type FormEvent } from "react";
import { Alert, Button, TextField } from "@/components/ui";
import { ApiError, session } from "@/lib/client";

type SetupResponse = { otpauth_uri: string; secret: string };
type VerifyResponse = { recovery_codes?: string[] };

/** Enroll an authenticator app. `mfaToken` during login; omitted for a signed-in step-up. */
export function TwoFactorSetup({ mfaToken, onDone }: { mfaToken?: string; onDone: () => void }) {
  const t = useTranslations("twofa");
  const tc = useTranslations("common");
  const [setup, setSetup] = useState<SetupResponse | null>(null);
  const [qr, setQr] = useState<string>("");
  const [code, setCode] = useState("");
  const [codes, setCodes] = useState<string[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    session<SetupResponse>("2fa-setup", mfaToken ? { mfa_token: mfaToken } : {})
      .then(async (data) => {
        setSetup(data);
        setQr(await QRCode.toDataURL(data.otpauth_uri, { margin: 1, width: 200 }));
      })
      .catch((e: unknown) =>
        setError(e instanceof ApiError ? (e.firstMessage ?? tc("error")) : tc("error")),
      );
  }, [mfaToken, tc]);

  async function confirm(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const data = await session<VerifyResponse>("2fa-verify", {
        code,
        ...(mfaToken ? { mfa_token: mfaToken } : {}),
      });
      setCodes(data.recovery_codes ?? []);
    } catch (e) {
      setError(e instanceof ApiError ? (e.firstMessage ?? tc("error")) : tc("error"));
    } finally {
      setBusy(false);
    }
  }

  if (codes) {
    return (
      <div className="space-y-4">
        <h2 className="text-xl font-bold">{t("recoveryTitle")}</h2>
        <Alert tone="warn">{t("recoveryIntro")}</Alert>
        <ul
          dir="ltr"
          className="grid grid-cols-2 gap-2 rounded-xl bg-canvas p-3 font-mono text-lg"
          data-testid="recovery-codes"
        >
          {codes.map((c) => (
            <li key={c}>{c}</li>
          ))}
        </ul>
        <Button onClick={onDone} className="w-full">
          {t("recoveryDone")}
        </Button>
      </div>
    );
  }

  return (
    <form onSubmit={confirm} className="space-y-4">
      <h2 className="text-xl font-bold">{t("setupTitle")}</h2>
      <p className="text-ink-muted">{t("setupIntro")}</p>
      {error && <Alert tone="error">{error}</Alert>}
      {setup && (
        <div className="flex flex-col items-center gap-2">
          {qr && (
            // eslint-disable-next-line @next/next/no-img-element
            <img
              src={qr}
              alt=""
              width={200}
              height={200}
              className="rounded-lg border border-line"
            />
          )}
          <p className="text-sm text-ink-muted">{t("manualKey")}</p>
          <code dir="ltr" className="break-all text-sm" data-testid="totp-secret">
            {setup.secret}
          </code>
        </div>
      )}
      <TextField
        label={t("confirmLabel")}
        inputMode="numeric"
        autoComplete="one-time-code"
        maxLength={6}
        dir="ltr"
        value={code}
        onChange={(e) => setCode(e.target.value.replace(/\D/g, ""))}
        required
      />
      <Button type="submit" className="w-full" disabled={busy || code.length !== 6}>
        {t("enable")}
      </Button>
    </form>
  );
}
