"use client";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { Button, ErrorState, Field, TopBar, inputCls } from "@/components/ui";
import { api, setToken } from "@/lib/api";
import { useI18n } from "@/lib/i18n";

function LoginInner() {
  const { t } = useI18n();
  const router = useRouter();
  const params = useSearchParams();
  const [phone, setPhone] = useState("");
  const [code, setCode] = useState("");
  const [step, setStep] = useState<"phone" | "code">("phone");
  const [mockCode, setMockCode] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function send(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const r = await api<{ mock_code: string | null }>("/auth/otp/request", { method: "POST", json: { phone } });
      setMockCode(r.mock_code);
      setStep("code");
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function verify(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const r = await api<{ token: string; owner: { businesses: { id: string }[] } }>("/auth/otp/verify", {
        method: "POST",
        json: { phone, code },
      });
      setToken(r.token);
      const next = params.get("next");
      router.replace(next && next.startsWith("/") ? next : r.owner.businesses.length ? "/dashboard" : "/start");
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <TopBar back="/" />
      <main className="mx-auto max-w-md p-6">
        <h1 className="text-2xl font-bold">{t("login_title")}</h1>
        {step === "phone" ? (
          <form onSubmit={send} className="mt-6 space-y-4">
            <Field label={t("phone")}>
              <input
                className={inputCls}
                inputMode="tel"
                autoComplete="tel"
                placeholder="98765 43210"
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
                required
                minLength={8}
                name="phone"
              />
            </Field>
            <Button type="submit" block loading={busy}>
              {t("send_code")}
            </Button>
          </form>
        ) : (
          <form onSubmit={verify} className="mt-6 space-y-4">
            <Field label={t("enter_code")}>
              <input
                className={`${inputCls} text-center text-2xl tracking-[0.5em]`}
                inputMode="numeric"
                autoComplete="one-time-code"
                maxLength={6}
                value={code}
                onChange={(e) => setCode(e.target.value.replace(/\D/g, ""))}
                required
                name="code"
              />
            </Field>
            {mockCode && <p className="text-sm text-stone-500">Demo mode: your code is {mockCode}</p>}
            <Button type="submit" block loading={busy}>
              {t("verify")}
            </Button>
            <button type="button" className="w-full text-sm text-stone-500 underline" onClick={() => setStep("phone")}>
              Change number
            </button>
          </form>
        )}
        {error && <div className="mt-4"><ErrorState message={error} /></div>}
      </main>
    </>
  );
}

export default function LoginPage() {
  return (
    <Suspense>
      <LoginInner />
    </Suspense>
  );
}
