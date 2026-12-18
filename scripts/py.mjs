// Runs the API's virtualenv Python from apps/api, forwarding args. Usage: node scripts/py.mjs -m pytest
import { spawnSync } from "node:child_process";
import { existsSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");
const api = join(root, "apps", "api");
const win = process.platform === "win32";
const py = join(api, ".venv", win ? "Scripts" : "bin", win ? "python.exe" : "python");
if (!existsSync(py)) {
  console.error("API virtualenv missing. Run: pnpm run setup");
  process.exit(1);
}
const env = { ...process.env, PYTHONPATH: [api, root].join(win ? ";" : ":"), PYTHONUTF8: "1" };
const r = spawnSync(py, process.argv.slice(2), { cwd: api, stdio: "inherit", env });
process.exit(r.status ?? 1);
