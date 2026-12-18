import { existsSync, readFileSync } from "node:fs";
import { join, resolve } from "node:path";

/** site-kit's stylesheet and runtime, inlined into every rendered site document (server only). */
const CANDIDATES = [resolve(process.cwd(), "../../packages/site-kit/src"), resolve(process.cwd(), "packages/site-kit/src")];
let cache: { css: string; runtime: string } | null = null;

export function siteKitAssets(): { css: string; runtime: string } {
  if (cache && process.env.NODE_ENV === "production") return cache;
  const dir = CANDIDATES.find((d) => existsSync(join(d, "site-kit.css")));
  if (!dir) throw new Error("site-kit sources not found");
  const css = readFileSync(join(dir, "site-kit.css"), "utf8").replace(/\/\*[\s\S]*?\*\//g, "").replace(/\s*\n\s*/g, "\n");
  cache = { css, runtime: readFileSync(join(dir, "runtime.js"), "utf8") };
  return cache;
}
