"use client";

import { useTranslations } from "next-intl";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { safeNext } from "@/lib/nav";
import { useState, type FormEvent } from "react";
import { Alert, Button, Card, TextField } from "@/components/ui";
import { ApiError, session } from "@/lib/client";
import { TwoFactorSetup } from "./TwoFactorSetup";

type Step = "phone" | "code" | "totp" | "setup";
type VerifyResult = { mfa_required?: boolean; mfa_setup_required?: boolean; mfa_token?: string };

export function LoginFlow() {
  const t = useTranslations("login");
  const tc = useTranslations("common");
  const router = useRouter();
  const [step, setStep] = useState<Step>("phone");
  const [phone, setPhone] = useState("");
  const [code, setCode] = useState("");
  const [fullName, setFullName] = useState("");
  const [mfaToken, setMfaToken] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  function fail(e: unknown) {
    if (e instanceof ApiError) {
      setError(e.firstMessage ?? tc("error"));
    } else {
      setError(navigator.onLine ? tc("error") : tc("offline"));
    }
  }

  async function run(fn: () => Promise<void>) {
    setBusy(true);
    setError(null);
    try {
      await fn();
    } catch (e) {
      fail(e);
    } finally {
      setBusy(false);
    }
  }

  const next = safeNext(useSearchParams().get("next"));
  const finish = () => router.replace(next ?? "/dashboard");

  const sendCode = (event?: FormEvent) => {
    event?.preventDefault();
    return run(async () => {
      await session("otp-request", { phone });
      setStep("code");
    });
  };

  const verifyCode = (event: FormEvent) => {
    event.preventDefault();
    return run(async () => {
      const result = await session<VerifyResult>("otp-verify", {
        phone,
        code,
        full_name: fullName,
        accept_terms: true, // the form states that continuing accepts the terms
      });
      if (result.mfa_required && result.mfa_token) {
        setMfaToken(result.mfa_token);
        setCode("");
        setStep("totp");
      } else if (result.mfa_setup_required && result.mfa_token) {
        setMfaToken(result.mfa_token);
        setStep("setup");
      } else {
        finish();
      }
    });
  };

  const verifyTotp = (event: FormEvent) => {
    event.preventDefault();
    return run(async () => {
      await session("2fa-verify", { mfa_token: mfaToken, code });
      finish();
    });
  };

  return (
    <Card className="mx-auto w-full max-w-md space-y-4">
      <h1 className="text-2xl font-bold">{t("title")}</h1>
      {error && <Alert tone="error">{error}</Alert>}

      {step === "phone" && (
        <form onSubmit={sendCode} className="space-y-4">
          <TextField
            label={t("phoneLabel")}
            hint={t("phoneHint")}
            type="tel"
            inputMode="tel"
            autoComplete="tel"
            dir="ltr"
            value={phone}
            onChange={(e) => setPhone(e.target.value)}
            required
          />
          <Button type="submit" className="w-full" disabled={busy || phone.length < 9}>
            {t("sendCode")}
          </Button>
        </form>
      )}

      {step === "code" && (
        <form onSubmit={verifyCode} className="space-y-4">
          <p className="text-ink-muted">{t("codeHint", { phone })}</p>
          <TextField
            label={t("codeLabel")}
            inputMode="numeric"
            autoComplete="one-time-code"
            maxLength={6}
            dir="ltr"
            value={code}
            onChange={(e) => setCode(e.target.value.replace(/\D/g, ""))}
            required
          />
          <TextField
            label={t("nameLabel")}
            autoComplete="name"
            value={fullName}
            onChange={(e) => setFullName(e.target.value)}
          />
          <p className="text-sm text-ink-muted" data-testid="login-agree">
            {t.rich("agree", {
              terms: (chunks) => (
                <Link href="/terms" target="_blank" className="text-brand-700 underline">
                  {chunks}
                </Link>
              ),
              privacy: (chunks) => (
                <Link href="/privacy" target="_blank" className="text-brand-700 underline">
                  {chunks}
                </Link>
              ),
            })}
          </p>
          <Button type="submit" className="w-full" disabled={busy || code.length !== 6}>
            {t("verify")}
          </Button>
          <div className="flex justify-between text-sm">
            <button
              type="button"
              className="text-brand-700 underline"
              onClick={() => setStep("phone")}
            >
              {t("changePhone")}
            </button>
            <button
              type="button"
              className="text-brand-700 underline"
              onClick={() => sendCode()}
              disabled={busy}
            >
              {t("resend")}
            </button>
          </div>
        </form>
      )}

      {step === "totp" && (
        <form onSubmit={verifyTotp} className="space-y-4">
          <h2 className="text-xl font-bold">{t("totpTitle")}</h2>
          <p className="text-ink-muted">{t("totpHint")}</p>
          <TextField
            label={t("totpLabel")}
            autoComplete="one-time-code"
            dir="ltr"
            value={code}
            onChange={(e) => setCode(e.target.value.trim())}
            required
          />
          <Button type="submit" className="w-full" disabled={busy || code.length < 6}>
            {t("verify")}
          </Button>
        </form>
      )}

      {step === "setup" && <TwoFactorSetup mfaToken={mfaToken} onDone={finish} />}
    </Card>
  );
}
