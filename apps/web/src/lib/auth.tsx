"use client";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { api, getToken } from "./api";

export type Me = {
  id: string;
  phone: string;
  name: string | null;
  is_admin: boolean;
  businesses: { id: string; name: string; category: string }[];
};

/** Redirects to /login when there is no session; returns the current owner once loaded. */
export function useMe() {
  const router = useRouter();
  const [me, setMe] = useState<Me | null>(null);
  useEffect(() => {
    if (!getToken()) {
      router.replace(`/login?next=${encodeURIComponent(window.location.pathname)}`);
      return;
    }
    api<Me>("/auth/me").then(setMe).catch(() => {});
  }, [router]);
  return me;
}
