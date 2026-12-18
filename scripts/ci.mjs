// CI: lint + tests for backend and frontend. Exits non-zero on the first failure.
import { spawnSync } from "node:child_process";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");
const steps = [
  ["node", ["scripts/py.mjs", "-m", "ruff", "check", "app", "tests"]],
  ["node", ["scripts/py.mjs", "-m", "pytest", "-q"]],
  ["pnpm", ["gen:types"]],
  ["pnpm", ["-r", "--if-present", "typecheck"]],
  ["pnpm", ["-r", "--if-present", "test"]],
];
for (const [cmd, args] of steps) {
  console.log(`\n=== ${cmd} ${args.join(" ")}`);
  const r = spawnSync(cmd, args, { cwd: root, stdio: "inherit", shell: process.platform === "win32" });
  if (r.status !== 0) { console.error(`CI failed at: ${cmd} ${args.join(" ")}`); process.exit(r.status ?? 1); }
}
console.log("\nCI passed");
