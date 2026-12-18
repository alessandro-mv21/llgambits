import { describe, expect, it } from "vitest";
import type { PresentationFile } from "../content/types";
import { contrastRatio, DARK_INK, LIGHT_INK, TOKEN_COLOURS } from "../palette";
import icons from "./icons.json";
import {
  badgeFor,
  defaultToken,
  inkOn,
  tokenFor,
  zoneFor,
  type TokenModel,
} from "./look";

const SHAPES = ["circle", "square", "diamond", "hexagon", "triangle"];
const icon = Object.keys(icons)[0];
const other = Object.keys(icons)[1];

const models: TokenModel[] = [
  { id: "knight", name: "Iron Knight" },
  { id: "mage", name: "Mage" },
];
const file = (rest: Partial<PresentationFile> = {}): PresentationFile => ({
  format: 1,
  ...rest,
});

describe("defaultToken", () => {
  it("is the same every time", () => {
    expect(defaultToken(models[0], 0)).toEqual(defaultToken(models[0], 0));
  });

  it("goes through the five shapes by index, and round again", () => {
    const shapes = [0, 1, 2, 3, 4, 5].map(
      (i) => defaultToken(models[0], i).shape,
    );
    expect(shapes.slice(0, 5)).toEqual(SHAPES);
    expect(shapes[5]).toBe(shapes[0]);
  });

  it("differs between neighbours", () => {
    for (let i = 0; i < 10; i++) {
      expect(defaultToken(models[0], i).shape).not.toBe(
        defaultToken(models[0], i + 1).shape,
      );
    }
  });

  it("takes the colour from the id, among the token colours", () => {
    const ids = ["knight", "mage", "archer", "rogue", "cleric", "bard"];
    const colours = ids.map((id) => defaultToken({ id, name: id }, 0).colour);
    for (const colour of colours) expect(TOKEN_COLOURS).toContain(colour);
    expect(new Set(colours).size).toBeGreaterThan(2);
  });

  it("tells apart ids that differ only in the low bits of a letter", () => {
    // Taken straight from a hash of the low bits alone, these collide.
    const pairs = [
      ["knight", "snight"],
      ["a", "i"],
      ["mage", "uage"],
    ];
    const differing = pairs.filter(
      ([x, y]) =>
        defaultToken({ id: x, name: x }, 0).colour !==
        defaultToken({ id: y, name: y }, 0).colour,
    );
    expect(differing.length).toBeGreaterThan(0);
    const colours = new Set(
      "abcdefghijklmnopqrstuvwxyz"
        .split("")
        .map((id) => defaultToken({ id, name: id }, 0).colour),
    );
    expect(colours.size).toBe(TOKEN_COLOURS.length);
  });

  it("writes the first letters of two words, or two letters of one word", () => {
    expect(defaultToken({ id: "a", name: "iron knight" }, 0).initials).toBe(
      "IK",
    );
    expect(defaultToken({ id: "a", name: "Mage" }, 0).initials).toBe("MA");
    expect(defaultToken({ id: "a", name: "x" }, 0).initials).toBe("X");
    expect(defaultToken({ id: "a", name: "Old Iron Knight" }, 0).initials).toBe(
      "OI",
    );
  });

  it("falls back on the id when the name has no letters", () => {
    expect(defaultToken({ id: "dark_elf", name: "  " }, 0).initials).toBe("DE");
  });

  it("has no icon and no sprite", () => {
    const look = defaultToken(models[0], 0);
    expect(look.icon).toBeNull();
    expect(look.sprite).toBeNull();
  });
});

describe("tokenFor", () => {
  const unit = { id: "k1", model: "knight", name: "Sir Kay" };

  it("is the model's default, with the initials of the unit's name", () => {
    expect(tokenFor(file(), null, unit, models, [])).toEqual({
      ...defaultToken(models[0], 0),
      initials: "SK",
    });
    // The index is the model's position among the models.
    expect(
      tokenFor(file(), null, { ...unit, model: "mage" }, models, []),
    ).toEqual({ ...defaultToken(models[1], 1), initials: "SK" });
  });

  it("tells two units of one model apart by their names", () => {
    const initials = ["Pippo", "Pluto", "Paper Ino"].map(
      (name) =>
        tokenFor(file(), null, { id: name, model: "knight", name }, models, [])
          .initials,
    );
    expect(initials).toEqual(["PI", "PL", "PI"]);
  });

  it("is the model's own default on the model's row", () => {
    const row = { id: "knight", model: "knight", name: "Iron Knight" };
    expect(tokenFor(file(), null, row, models, [])).toEqual(
      defaultToken(models[0], 0),
    );
  });

  it("puts the scenario unit over the model over the default, field by field", () => {
    const presentation = file({
      units: { knight: { colour: "#112233", shape: "square", initials: "KN" } },
      scenario_units: { duel: { k1: { colour: "#445566", icon } } },
    });
    const look = tokenFor(presentation, "duel", unit, models, []);
    expect(look.colour).toBe("#445566"); // the scenario unit
    expect(look.shape).toBe("square"); // the model
    expect(look.icon).toBe(icon); // the scenario unit, which sets the centre
    expect(look.initials).toBe("SK"); // the default, the centre being its own
    expect(look.sprite).toBeNull(); // the default
  });

  it("ignores the scenario units of another scenario, and a null field", () => {
    const presentation = file({
      units: { knight: { colour: "#112233" } },
      scenario_units: { duel: { k1: { colour: null } } },
    });
    expect(tokenFor(presentation, "duel", unit, models, []).colour).toBe(
      "#112233",
    );
    expect(
      tokenFor(
        file({ scenario_units: { duel: { k1: { colour: "#445566" } } } }),
        "other",
        unit,
        models,
        [],
      ).colour,
    ).toBe(defaultToken(models[0], 0).colour);
    expect(
      tokenFor(
        file({ scenario_units: { duel: { k1: { colour: "#445566" } } } }),
        null,
        unit,
        models,
        [],
      ).colour,
    ).toBe(defaultToken(models[0], 0).colour);
  });

  it("looks like its name when the unit has no model", () => {
    const loose = { id: "ghost", model: null, name: "Pale Ghost" };
    const look = tokenFor(file(), null, loose, models, []);
    expect(look).toEqual(defaultToken({ id: "ghost", name: "Pale Ghost" }, 0));
  });

  it("a missing sprite falls back to the icon, then to the initials", () => {
    const presentation = file({
      units: { knight: { sprite: "knight.png", icon } },
    });
    const present = tokenFor(presentation, null, unit, models, ["knight.png"]);
    expect(present.sprite).toBe("knight.png");
    const missing = tokenFor(presentation, null, unit, models, ["mage.png"]);
    expect(missing.sprite).toBeNull();
    expect(missing.icon).toBe(icon);
    const bare = tokenFor(
      file({ units: { knight: { sprite: "knight.png" } } }),
      null,
      unit,
      models,
      [],
    );
    expect(bare.sprite).toBeNull();
    expect(bare.icon).toBeNull();
    expect(bare.initials).toBe("SK");
  });

  it("scenario icon beats model sprite", () => {
    const presentation = file({
      units: { knight: { sprite: "knight.png" } },
      scenario_units: { duel: { k1: { icon } } },
    });
    const look = tokenFor(presentation, "duel", unit, models, ["knight.png"]);
    expect(look.sprite).toBeNull();
    expect(look.icon).toBe(icon);
  });

  it("scenario initials beat model icon", () => {
    const presentation = file({
      units: { knight: { icon } },
      scenario_units: { duel: { k1: { initials: "XY" } } },
    });
    const look = tokenFor(presentation, "duel", unit, models, []);
    expect(look.icon).toBeNull();
    expect(look.initials).toBe("XY");
  });

  it("model centre kept when the scenario sets only colour", () => {
    const presentation = file({
      units: { knight: { sprite: "knight.png", initials: "KN" } },
      scenario_units: { duel: { k1: { colour: "#445566" } } },
    });
    const look = tokenFor(presentation, "duel", unit, models, ["knight.png"]);
    expect(look.sprite).toBe("knight.png");
    expect(look.initials).toBe("KN");
    expect(look.colour).toBe("#445566");
  });

  it("unknown scenario sprite does not fall back to the model", () => {
    const presentation = file({
      units: { knight: { icon } },
      scenario_units: { duel: { k1: { sprite: "missing.png" } } },
    });
    const look = tokenFor(presentation, "duel", unit, models, []);
    expect(look.sprite).toBeNull();
    expect(look.icon).toBeNull();
    expect(look.initials).toBe("SK");
  });

  it("treats an icon that is not in the set as no icon", () => {
    const presentation = file({ units: { knight: { icon: "no-such-icon" } } });
    expect(tokenFor(presentation, null, unit, models, []).icon).toBeNull();
  });
});

describe("badgeFor", () => {
  it("is a colour from the id and a label from the name", () => {
    const look = badgeFor("statuses", "burn", "Burning", file());
    expect(TOKEN_COLOURS).toContain(look.colour);
    expect(look.label).toBe("BUR");
    expect(look.icon).toBeNull();
    expect(badgeFor("statuses", "burn", "Burning", file())).toEqual(look);
  });

  it("takes each field from the file, in the section of its kind", () => {
    const presentation = file({
      statuses: { burn: { colour: "#112233", label: "FI" } },
      elements: { burn: { icon, label: "EL" } },
    });
    const status = badgeFor("statuses", "burn", "Burning", presentation);
    expect(status.colour).toBe("#112233");
    expect(status.label).toBe("FI");
    const element = badgeFor("elements", "burn", "Burning", presentation);
    expect(element.icon).toBe(icon);
    expect(element.label).toBe("EL");
    expect(element.colour).toBe(
      badgeFor("elements", "burn", "Burning", file()).colour,
    );
  });

  it("drops an icon that is not in the set", () => {
    const presentation = file({ statuses: { burn: { icon: "nope" } } });
    expect(
      badgeFor("statuses", "burn", "Burning", presentation).icon,
    ).toBeNull();
  });
});

describe("zoneFor", () => {
  it("is a plain overlay in a colour from the id", () => {
    const look = zoneFor("camp", file());
    expect(TOKEN_COLOURS).toContain(look.colour);
    expect(look.pattern).toBe("plain");
    expect(look.icon).toBeNull();
  });

  it("takes each field from the file", () => {
    const look = zoneFor(
      "camp",
      file({
        zones: { camp: { colour: "#112233", pattern: "dots", icon: other } },
      }),
    );
    expect(look).toEqual({ colour: "#112233", pattern: "dots", icon: other });
  });
});

describe("inkOn", () => {
  it.each(TOKEN_COLOURS)("reaches 4.5:1 on the token colour %s", (colour) => {
    expect(contrastRatio(inkOn(colour), colour)).toBeGreaterThanOrEqual(4.5);
  });

  it("is dark on a light colour and light on a dark one", () => {
    expect(inkOn("#f6f2ea")).toBe(DARK_INK);
    expect(inkOn("#1b1814")).toBe(LIGHT_INK);
  });
});
