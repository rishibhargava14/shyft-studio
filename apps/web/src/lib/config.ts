export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
/** Server-side fetches may use a private URL (docker network). */
export const SERVER_API_URL = process.env.API_URL ?? API_URL;
