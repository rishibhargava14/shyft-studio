"use client";
import { useRef } from "react";

export function PhotoPicker({ onFiles, label, hint, multiple = true }: { onFiles: (f: File[]) => void; label: string; hint?: string; multiple?: boolean }) {
  const ref = useRef<HTMLInputElement>(null);
  return (
    <>
      <button
        type="button"
        onClick={() => ref.current?.click()}
        className="tap flex w-full flex-col items-center justify-center rounded-2xl border-2 border-dashed border-brand/40 bg-orange-50/50 px-4 py-6 text-center"
      >
        <span className="text-3xl" aria-hidden>📸</span>
        <span className="mt-1 text-lg font-semibold text-brand-dark">{label}</span>
        {hint && <span className="mt-1 text-sm text-stone-600">{hint}</span>}
      </button>
      <input
        ref={ref}
        type="file"
        accept="image/jpeg,image/png,image/webp"
        multiple={multiple}
        hidden
        data-testid="photo-input"
        onChange={(e) => {
          const files = Array.from(e.target.files ?? []);
          if (files.length) onFiles(files);
          e.target.value = "";
        }}
      />
    </>
  );
}
