// JSON Schema (from Pydantic) -> TypeScript types. Run via `pnpm gen:types` at the repo root.
import { compileFromFile } from "json-schema-to-typescript";
import { readdirSync, writeFileSync, mkdirSync } from "node:fs";
import { join, dirname } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const out = join(here, "src", "generated");
mkdirSync(out, { recursive: true });
const names = [];
for (const file of readdirSync(join(here, "json")).filter((f) => f.endsWith(".json"))) {
  const name = file.replace(".json", "");
  const ts = await compileFromFile(join(here, "json", file), {
    bannerComment: "/* Generated from Pydantic models by packages/schemas/gen.mjs. Do not edit. */",
    additionalProperties: false,
    unreachableDefinitions: false,
    strictIndexSignatures: false,
  });
  writeFileSync(join(out, `${name}.ts`), ts);
  names.push(name);
}
writeFileSync(
  join(out, "index.ts"),
  names.map((n) => `export type { ${n} } from "./${n}";\nexport type * as ${n}Types from "./${n}";`).join("\n") + "\n",
);
console.log(`generated ${names.length} type files`);
