// Fails when src/lib/api/schema.d.ts is not what openapi-typescript generates
// from the committed src/lib/api/openapi.json (stale API types).
import { execFileSync } from "node:child_process";
import { mkdtempSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

const committed = "src/lib/api/schema.d.ts";
const dir = mkdtempSync(join(tmpdir(), "studio-schema-"));
const generated = join(dir, "schema.d.ts");
try {
  execFileSync(
    "npx",
    ["openapi-typescript", "src/lib/api/openapi.json", "-o", generated],
    { stdio: "ignore" },
  );
  if (readFileSync(generated, "utf8") !== readFileSync(committed, "utf8")) {
    console.error(`${committed} is stale: run "npm run gen:api".`);
    process.exitCode = 1;
  }
} finally {
  rmSync(dir, { recursive: true, force: true });
}
