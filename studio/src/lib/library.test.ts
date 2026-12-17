import { describe, expect, it } from "vitest";
import { findFieldLine, groupLibrary, parseUnplayableReason } from "./library";
import type { Kind } from "./kinds";
import type { LibraryEntry } from "./state/project.svelte";

function entry(
  kind: Kind,
  id: string,
  extra: Partial<LibraryEntry> = {},
): LibraryEntry {
  return {
    kind,
    id,
    path: `content/${kind}/${id}.json`,
    name: null,
    problems: 0,
    playable: null,
    unplayable_reason: null,
    ...extra,
  };
}

const KINDS = [
  "elements",
  "resources",
  "statuses",
  "passives",
  "skills",
  "zones",
  "units",
  "scenarios",
];

describe("groupLibrary", () => {
  it("has the eight kinds, in the engine's order, even with no entries", () => {
    const groups = groupLibrary([], "", false);
    expect(groups.map((g) => g.kind)).toEqual(KINDS);
    expect(groups.map((g) => g.label)).toEqual([
      "Elements",
      "Resources",
      "Statuses",
      "Passives",
      "Skills",
      "Zones",
      "Unit models",
      "Scenarios",
    ]);
    expect(groups.every((g) => g.entries.length === 0)).toBe(true);
  });

  it("sorts by display name, then by id", () => {
    const groups = groupLibrary(
      [
        entry("skills", "b_id", { name: "Alpha" }),
        entry("skills", "a_id", { name: "Alpha" }),
        entry("skills", "attack"),
        entry("skills", "zed", { name: "Beta" }),
      ],
      "",
      false,
    );
    const skills = groups.find((g) => g.kind === "skills")!;
    expect(skills.entries.map((e) => e.id)).toEqual([
      "a_id",
      "b_id",
      "attack",
      "zed",
    ]);
  });

  it("matches the query on the name or the id, ignoring case", () => {
    const entries = [
      entry("skills", "fireball", { name: "Big Bang" }),
      entry("skills", "attack", { name: "Strike" }),
      entry("statuses", "burn", { name: "Burning" }),
    ];
    const ids = (query: string) =>
      groupLibrary(entries, query, false).flatMap((g) =>
        g.entries.map((e) => e.id),
      );
    expect(ids("FIREB")).toEqual(["fireball"]);
    expect(ids("bang")).toEqual(["fireball"]);
    expect(ids("  ")).toEqual(["burn", "fireball", "attack"]);
    expect(ids("zzz")).toEqual([]);
  });

  it("keeps only the entries with problems when asked", () => {
    const groups = groupLibrary(
      [
        entry("skills", "ok"),
        entry("skills", "bad", { problems: 2 }),
        entry("units", "worse", { problems: 1 }),
      ],
      "",
      true,
    );
    expect(groups.flatMap((g) => g.entries.map((e) => e.id))).toEqual([
      "bad",
      "worse",
    ]);
    expect(groups).toHaveLength(8);
  });

  it("combines the query and the problems filter", () => {
    const groups = groupLibrary(
      [
        entry("skills", "bad", { problems: 2 }),
        entry("skills", "badge"),
        entry("skills", "other", { problems: 1 }),
      ],
      "bad",
      true,
    );
    expect(groups.flatMap((g) => g.entries.map((e) => e.id))).toEqual(["bad"]);
  });
});

describe("findFieldLine", () => {
  const text = [
    "{",
    '  "id": "fireball",',
    '  "effects": [',
    '    {"effect": {"type": "damage", "power": 10}},',
    '    {"effect": {"type": "heal"}}',
    "  ],",
    '  "power": 3',
    "}",
  ].join("\n");

  it("finds the line of the last segment of the field", () => {
    expect(findFieldLine(text, "id")).toBe(2);
    expect(findFieldLine(text, "effects[0].effect.type")).toBe(4);
  });

  it("looks for each segment after the previous one", () => {
    // `power` occurs on line 4 and on line 7; the path goes through `effects`.
    expect(findFieldLine(text, "effects[0].effect.power")).toBe(4);
    expect(findFieldLine(text, "power")).toBe(4);
  });

  it("strips the indices", () => {
    expect(findFieldLine(text, "effects[1]")).toBe(3);
  });

  it("falls back to the last segment alone", () => {
    expect(findFieldLine(text, "missing.power")).toBe(4);
  });

  it("gives null for a whole-file problem or a key that is not there", () => {
    expect(findFieldLine(text, "")).toBeNull();
    expect(findFieldLine(text, "nope")).toBeNull();
  });

  it("is not fooled by regular expression characters", () => {
    expect(findFieldLine('{"a.b": 1}', "a.b")).toBeNull();
    expect(findFieldLine('{"a": {"b": 1}}', "a.b")).toBe(1);
  });
});

describe("parseUnplayableReason", () => {
  const entries = [
    {
      kind: "skills" as const,
      id: "fireball",
      path: "content/skills/fireball.json",
    },
    { kind: "units" as const, id: "mage", path: "content/units/mage.json" },
  ];

  it("splits the file from the field and message", () => {
    expect(
      parseUnplayableReason(
        "content/skills/fireball.json: effects[0].power: Not a number",
        entries,
      ),
    ).toEqual({
      path: "content/skills/fireball.json",
      ref: { kind: "skills", id: "fireball" },
      rest: "effects[0].power: Not a number",
    });
  });

  it("takes a reason without a field the same way", () => {
    const parsed = parseUnplayableReason(
      "content/units/mage.json: Unknown skill",
      entries,
    );
    expect(parsed.ref).toEqual({ kind: "units", id: "mage" });
    expect(parsed.rest).toBe("Unknown skill");
  });

  it("leaves a reason that names no file of the library whole", () => {
    expect(parseUnplayableReason("project.json: bad", entries)).toEqual({
      path: null,
      ref: null,
      rest: "project.json: bad",
    });
    expect(parseUnplayableReason("it has problems", entries).ref).toBeNull();
  });
});
