"use client";
import { useEffect, useRef, useState } from "react";

const MAX_SECONDS = 90;

/** Records up to 90s with MediaRecorder; returns the audio blob. Falls back to typing when the mic is unavailable. */
export function VoiceRecorder({ onRecorded, disabled, compact }: { onRecorded: (blob: Blob) => void; disabled?: boolean; compact?: boolean }) {
  const [state, setState] = useState<"idle" | "recording" | "denied">("idle");
  const [seconds, setSeconds] = useState(0);
  const rec = useRef<MediaRecorder | null>(null);
  const chunks = useRef<Blob[]>([]);
  const timer = useRef<ReturnType<typeof setInterval> | null>(null);

  useEffect(() => () => stopTracks(), []);

  function stopTracks() {
    if (timer.current) clearInterval(timer.current);
    rec.current?.stream.getTracks().forEach((t) => t.stop());
  }

  async function start() {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const mime = MediaRecorder.isTypeSupported("audio/webm") ? "audio/webm" : "";
      const r = new MediaRecorder(stream, mime ? { mimeType: mime } : undefined);
      chunks.current = [];
      r.ondataavailable = (e) => e.data.size && chunks.current.push(e.data);
      r.onstop = () => {
        stopTracks();
        setState("idle");
        onRecorded(new Blob(chunks.current, { type: r.mimeType || "audio/webm" }));
      };
      rec.current = r;
      r.start();
      setSeconds(0);
      setState("recording");
      timer.current = setInterval(() => {
        setSeconds((s) => {
          if (s + 1 >= MAX_SECONDS) r.state === "recording" && r.stop();
          return s + 1;
        });
      }, 1000);
    } catch {
      setState("denied");
    }
  }

  if (compact) {
    return (
      <button
        type="button"
        disabled={disabled || state === "denied"}
        onClick={() => (state === "recording" ? rec.current?.stop() : start())}
        aria-label={state === "recording" ? `Stop recording (${seconds}s)` : state === "denied" ? "Microphone not available" : "Record a voice note"}
        title={state === "denied" ? "Microphone not available — type instead" : undefined}
        className={`tap flex h-11 min-w-11 items-center justify-center rounded-full px-3 text-lg text-white ${state === "recording" ? "animate-pulse bg-red-600" : state === "denied" ? "bg-stone-300" : "bg-brand"}`}
      >
        {state === "recording" ? `■ ${seconds}s` : "🎙️"}
      </button>
    );
  }

  if (state === "denied")
    return <p className="rounded-xl bg-amber-50 p-3 text-sm text-amber-900">We can't use your microphone. You can type your answer below instead.</p>;

  return (
    <div className="flex flex-col items-center gap-2">
      <button
        type="button"
        disabled={disabled}
        onClick={() => (state === "recording" ? rec.current?.stop() : start())}
        aria-label={state === "recording" ? "Stop recording" : "Record a voice note"}
        className={`flex h-24 w-24 items-center justify-center rounded-full text-4xl text-white shadow-lg transition ${state === "recording" ? "animate-pulse bg-red-600" : "bg-brand"}`}
      >
        {state === "recording" ? "■" : "🎙️"}
      </button>
      <p className="text-sm text-stone-600" aria-live="polite">
        {state === "recording" ? `Recording… ${seconds}s / ${MAX_SECONDS}s — tap to stop` : "Tap to record (up to 90 seconds)"}
      </p>
    </div>
  );
}
