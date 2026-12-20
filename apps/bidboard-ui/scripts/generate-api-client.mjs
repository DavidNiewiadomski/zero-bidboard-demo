#!/usr/bin/env node
import { execSync } from "node:child_process";
import { existsSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const root = path.dirname(fileURLToPath(import.meta.url));
const uiRoot = path.resolve(root, "..");
const openApi = path.resolve(
  uiRoot,
  "../../services/bidding/openapi/bidding.openapi.json",
);
const out = path.resolve(uiRoot, "src/api/openapi.d.ts");

if (!existsSync(openApi)) {
  console.error(`OpenAPI file missing: ${openApi}`);
  process.exit(1);
}

execSync(`npx openapi-typescript "${openApi}" -o "${out}"`, {
  cwd: uiRoot,
  stdio: "inherit",
});
console.log(`Wrote ${out}`);