// TypeScript types of the content files, generated from the committed
// src/lib/content/schemas.json. Run as a script, it writes
// src/lib/content/types.d.ts ("npm run gen:content"); scripts/check-content-types.mjs
// imports `contentTypes` to tell whether that file is stale.
import { readFileSync, writeFileSync } from "node:fs";
import { compile } from "json-schema-to-typescript";

export const schemasFile = "src/lib/content/schemas.json";
export const typesFile = "src/lib/content/types.d.ts";

/**
 * Prepares a schema for the generator: the titles of properties would each
 * become a type of its own (`Id2`), so only the definitions keep one, and a
 * tuple (`prefixItems`) is written the way the generator reads it (`items`).
 */
function tidy(node, title) {
  if (Array.isArray(node)) return node.map((item) => tidy(item));
  if (node === null || typeof node !== "object") return node;
  const copy = {};
  for (const [key, value] of Object.entries(node)) {
    if (key === "title") continue;
    if (key === "prefixItems") {
      copy.items = tidy(value);
      copy.additionalItems = false;
    } else if (key === "properties" || key === "patternProperties") {
      copy[key] = Object.fromEntries(
        Object.entries(value).map(([name, child]) => [name, tidy(child)]),
      );
    } else {
      copy[key] = tidy(value);
    }
  }
  return title === undefined ? copy : { ...copy, title };
}

/** Generates the text of types.d.ts from schemas.json. */
export async function contentTypes() {
  const { kinds, presentation } = JSON.parse(readFileSync(schemasFile, "utf8"));
  // The kinds share most of their definitions, which are the same in each
  // schema: move them into one place and describe the library as an object
  // with one property per kind.
  const defs = {};
  const properties = {};
  for (const [kind, { $defs = {}, ...schema }] of Object.entries(kinds)) {
    for (const [name, raw] of Object.entries($defs)) {
      const def = tidy(raw, name);
      if (JSON.stringify(defs[name] ?? def) !== JSON.stringify(def)) {
        throw new Error(`${name} is not the same in every kind`);
      }
      defs[name] = def;
    }
    properties[kind] = tidy(schema, schema.title);
  }
  const { $defs: looks = {}, ...file } = presentation;
  const contents = await compile(
    {
      title: "Contents",
      description: "A definition of each kind of content, by kind.",
      type: "object",
      properties,
      required: Object.keys(properties),
      additionalProperties: false,
      $defs: defs,
    },
    "Contents",
    { additionalProperties: false, strictIndexSignatures: true },
  );
  // presentation.json is not a content: its type follows the contents' types.
  const presentationFile = await compile(
    { ...tidy(file, file.title), $defs: tidy(looks) },
    file.title,
    {
      additionalProperties: false,
      strictIndexSignatures: true,
      bannerComment: "",
    },
  );
  return contents + presentationFile;
}

if (process.argv[1] === new URL(import.meta.url).pathname) {
  writeFileSync(typesFile, await contentTypes());
}
