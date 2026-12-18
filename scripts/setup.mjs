// One-time setup: Python venv (uv), Python deps, JS deps, migrations, generated types.
import { spawnSync } from "node:child_process";
import { existsSync, copyFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");
const api = join(root, "apps", "api");
const sh = (cmd, args, cwd = root) => {
  console.log(`\n> ${cmd} ${args.join(" ")}`);
  const r = spawnSync(cmd, args, { cwd, stdio: "inherit", shell: process.platform === "win32" });
  if (r.status !== 0) process.exit(r.status ?? 1);
};
if (!existsSync(join(root, ".env"))) copyFileSync(join(root, ".env.example"), join(root, ".env"));
if (!existsSync(join(api, ".venv"))) sh("uv", ["venv", "--python", "3.12", ".venv"], api);
sh("uv", ["pip", "install", "--python", ".venv", "-e", ".[dev]"], api);
sh("pnpm", ["install"]);
sh("node", ["scripts/py.mjs", "-m", "app.migrate"]);
sh("pnpm", ["gen:types"]);
console.log("\nSetup complete. Run `pnpm dev` (or `pnpm demo` to seed 6 demo sites first).");
