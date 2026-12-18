// Starts the API (with in-process worker) and the Next.js app together.
import { spawn } from "node:child_process";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");
const procs = [
  spawn("node", ["scripts/py.mjs", "-m", "uvicorn", "app.main:app", "--port", "8000", "--reload", "--reload-dir", "app"], {
    cwd: root, stdio: "inherit", shell: process.platform === "win32",
  }),
  spawn("pnpm", ["--filter", "web", "dev"], { cwd: root, stdio: "inherit", shell: process.platform === "win32" }),
];
const stop = () => procs.forEach((p) => p.kill());
process.on("SIGINT", stop);
process.on("SIGTERM", stop);
procs.forEach((p) => p.on("exit", (code) => { if (code) { stop(); process.exit(code); } }));
