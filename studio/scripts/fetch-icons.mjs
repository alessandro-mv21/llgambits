// Builds src/lib/presentation/icons.json from scripts/icons.list: downloads each
// listed icon of game-icons.net (CC BY 3.0) from its GitHub repository at one
// pinned commit and keeps only the path data. Run by hand with
// `npm run fetch:icons`; the output is committed.
//
// A downloaded SVG is untrusted text: icon-svg.mjs checks that it has exactly
// the expected shape and keeps only the path data (see there for what is
// guaranteed). Anything else fails the run; nothing is skipped silently.
import { readFileSync, writeFileSync } from "node:fs";
import { iconPath } from "./icon-svg.mjs";

/** The commit of https://github.com/game-icons/icons the icons come from. */
const COMMIT = "82d948812bfe3f269ef8f731dcdb07b08160edc4";
const BASE = `https://raw.githubusercontent.com/game-icons/icons/${COMMIT}`;
const LIST = new URL("./icons.list", import.meta.url);
const OUTPUT = new URL("../src/lib/presentation/icons.json", import.meta.url);

const AUTHOR_NAME = /^[a-z0-9-]+\/[a-z0-9-]+$/;

/** The `author/name` lines of the list, without comments and blank lines. */
function readList() {
  return readFileSync(LIST, "utf8")
    .split("\n")
    .map((line) => line.trim())
    .filter((line) => line !== "" && !line.startsWith("#"));
}

const icons = {};
for (const entry of readList()) {
  if (!AUTHOR_NAME.test(entry)) {
    throw new Error(`icons.list: "${entry}" is not author/name`);
  }
  const [author, name] = entry.split("/");
  if (name in icons) {
    throw new Error(`icons.list: the name "${name}" is used twice`);
  }
  const url = `${BASE}/${entry}.svg`;
  const response = await fetch(url, {
    headers: { "User-Agent": "fetch-icons" },
  });
  if (!response.ok) throw new Error(`${entry}: ${response.status} for ${url}`);
  icons[name] = { path: iconPath(await response.text(), entry), author };
}

const sorted = Object.fromEntries(
  Object.entries(icons).sort(([a], [b]) => (a < b ? -1 : a > b ? 1 : 0)),
);
writeFileSync(OUTPUT, `${JSON.stringify(sorted, null, 2)}\n`);
console.log(`${Object.keys(sorted).length} icons written.`);
