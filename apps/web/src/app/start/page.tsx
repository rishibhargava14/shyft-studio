"use client";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { PhotoPicker } from "@/components/PhotoPicker";
import { Button, ErrorState, Field, TopBar, inputCls } from "@/components/ui";
import { api, upload } from "@/lib/api";
import { useMe } from "@/lib/auth";
import { useI18n } from "@/lib/i18n";

export default function StartPage() {
  useMe();
  const { t } = useI18n();
  const router = useRouter();
  const [name, setName] = useState("");
  const [city, setCity] = useState("");
  const [link, setLink] = useState("");
  const [files, setFiles] = useState<File[]>([]);
  const [status, setStatus] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      setStatus("Looking you up…");
      const r = await api<{ business: { id: string }; notes: string[] }>("/businesses", {
        method: "POST",
        json: { name: name || null, city: city || null, link: link || null },
      });
      const id = r.business.id;
      for (const [i, f] of files.entries()) {
        setStatus(`Reading photo ${i + 1} of ${files.length}…`);
        try {
          await upload(`/businesses/${id}/assets`, f, f.name, { purpose: "discovery" });
        } catch (err) {
          setError(`${f.name}: ${(err as Error).message}`);
        }
      }
      const notes = r.notes.length ? `?notes=${encodeURIComponent(r.notes.join("|"))}` : "";
      router.push(`/b/${id}/discover${notes}`);
    } catch (err) {
      setError((err as Error).message);
      setStatus(null);
    }
  }

  return (
    <>
      <TopBar back="/dashboard" />
      <main className="mx-auto max-w-md p-5 pb-28">
        <h1 className="text-2xl font-bold">{t("start_title")}</h1>
        <form id="start" onSubmit={submit} className="mt-5 space-y-4">
          <Field label={t("biz_name")}>
            <input className={inputCls} value={name} onChange={(e) => setName(e.target.value)} placeholder="Sharma's Bakery" name="name" />
          </Field>
          <Field label={t("city")}>
            <input className={inputCls} value={city} onChange={(e) => setCity(e.target.value)} placeholder="Indore" name="city" />
          </Field>
          <Field label={t("or_link")}>
            <input className={inputCls} value={link} onChange={(e) => setLink(e.target.value)} inputMode="url" placeholder="https://maps.google.com/…" name="link" />
          </Field>
          <PhotoPicker label={t("upload_photos")} hint={t("upload_hint")} onFiles={(f) => setFiles((cur) => [...cur, ...f].slice(0, 12))} />
          {files.length > 0 && (
            <ul className="flex flex-wrap gap-2" aria-label="Photos to upload">
              {files.map((f, i) => (
                <li key={i} className="flex items-center gap-1 rounded-full bg-stone-100 px-3 py-1 text-sm">
                  {f.name}
                  <button type="button" aria-label={`Remove ${f.name}`} onClick={() => setFiles(files.filter((_, j) => j !== i))}>
                    ✕
                  </button>
                </li>
              ))}
            </ul>
          )}
          {error && <ErrorState message={error} />}
        </form>
      </main>
      <div className="fixed inset-x-0 bottom-0 border-t border-stone-200 bg-white p-4">
        <div className="mx-auto max-w-md">
          <Button form="start" type="submit" block loading={!!status} disabled={!name && !link}>
            {status ?? t("find")}
          </Button>
        </div>
      </div>
    </>
  );
}
