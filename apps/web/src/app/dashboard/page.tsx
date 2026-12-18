"use client";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { ErrorState, Loading } from "@/components/ui";
import { api, getToken } from "@/lib/api";

/** After login: straight to the owner's business (or to onboarding when there is none). */
export default function Dashboard() {
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    if (!getToken()) {
      router.replace("/login?next=/dashboard");
      return;
    }
    api<{ id: string }[]>("/businesses")
      .then((list) => router.replace(list.length ? `/b/${list[list.length - 1].id}` : "/start"))
      .catch((e) => setError(e.message));
  }, [router]);
  return <main className="mx-auto max-w-md p-6">{error ? <ErrorState message={error} /> : <Loading />}</main>;
}
