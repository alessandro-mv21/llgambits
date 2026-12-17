// Fails when src/lib/content/types.d.ts is not what json-schema-to-typescript
// generates from the committed src/lib/content/schemas.json (stale types).
import { readFileSync } from "node:fs";
import { contentTypes, typesFile } from "./content-types.mjs";

if ((await contentTypes()) !== readFileSync(typesFile, "utf8")) {
  console.error(`${typesFile} is stale: run "npm run gen:content".`);
  process.exitCode = 1;
}
