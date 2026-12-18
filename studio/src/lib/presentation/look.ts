/**
 * How things look on the board, resolved from `presentation.json`.
 *
 * Nothing here is stored: a look is the file's entry over a default derived
 * from the id and the name, so a project with an empty presentation still
 * draws every token, badge and zone, and each one the same way every time.
 */
import type {
  BadgeLook,
  PresentationFile,
  TokenLook,
  ZoneLook,
} from "../content/types";
import { contrastRatio, DARK_INK, LIGHT_INK, TOKEN_COLOURS } from "../palette";
import icons from "./icons.json";

/** The shapes of a token, in the order the defaults go through them. */
const SHAPES = ["circle", "square", "diamond", "hexagon", "triangle"] as const;

/** A unit model, as far as its default look goes. */
export interface TokenModel {
  id: string;
  name: string;
}

/** A token's look with every field decided; `icon` and `sprite` may be none. */
export type ResolvedToken = Required<TokenLook> & {
  shape: (typeof SHAPES)[number];
  colour: string;
  initials: string;
};

/** A badge's look with every field decided; `icon` may be none. */
export type ResolvedBadge = Required<BadgeLook> & {
  colour: string;
  label: string;
};

/** A badge on a token: a status of the unit, with the charges it has left. */
export interface TokenBadge {
  look: ResolvedBadge;
  /** Charges left; null for a status without charges. */
  count: number | null;
  /** What it is, for the tooltip: the name of the status. */
  label: string;
}

/** Hit points to draw on a token. */
export interface TokenHp {
  value: number;
  max: number;
}

/** A resource of a unit to draw on its token: what is left and the most it holds. */
export interface TokenResource {
  value: number;
  max: number;
}

/** A zone's look with every field decided; `icon` may be none. */
export type ResolvedZone = Required<ZoneLook> & {
  colour: string;
  pattern: NonNullable<ZoneLook["pattern"]>;
};

/**
 * FNV-1a, a small hash that gives the same number for the same text
 * everywhere, with its high half folded onto the low one (`h ^ h >> 16`): the
 * low bits alone take only the low bits of each character, so that "a" and
 * "i" would always pick the same colour.
 */
function hash(text: string): number {
  let h = 0x811c9dc5;
  for (let i = 0; i < text.length; i++) {
    h = Math.imul(h ^ text.charCodeAt(i), 0x01000193);
  }
  return (h ^ (h >>> 16)) >>> 0;
}

function colourFor(id: string): string {
  return TOKEN_COLOURS[hash(id) % TOKEN_COLOURS.length];
}

/** The icon name when the set has it; an unknown name counts as no icon. */
function knownIcon(name: string | null | undefined): string | null {
  return name && Object.hasOwn(icons, name) ? name : null;
}

/**
 * The initials a name gives, upper case: the first letter of each of the
 * first two words, or the first two letters of a name of one word. Words are
 * split at spaces, underscores and hyphens; the id stands in for a name that
 * has no word.
 */
function initialsOf(name: string, id: string): string {
  const words = (text: string) => text.split(/[\s_-]+/).filter(Boolean);
  const source = words(name).length > 0 ? words(name) : words(id);
  const letters =
    source.length === 1
      ? source[0].slice(0, 2)
      : source
          .slice(0, 2)
          .map((word) => word[0])
          .join("");
  return letters.toUpperCase();
}

/**
 * The look of a model that the file says nothing about.
 *
 * Args:
 *   model: Its id and name.
 *   index: Its position among the models; it picks the shape, so that
 *     neighbours differ.
 */
export function defaultToken(model: TokenModel, index: number): ResolvedToken {
  return {
    shape: SHAPES[index % SHAPES.length],
    colour: colourFor(model.id),
    icon: null,
    initials: initialsOf(model.name, model.id),
    sprite: null,
  };
}

/**
 * The look of a unit on the board. Shape and colour merge field by field:
 * the scenario unit's entry over its model's entry over the default. The
 * centre (sprite, icon, initials) does not merge: it comes whole from the
 * first of those two entries that sets any of the three, so a scenario unit
 * that sets an icon also drops the model's sprite. Inside that entry the
 * sprite comes first, then the icon, a sprite or icon that is not in the
 * project's images or the studio's set counting as unset. Initials the entry
 * leaves out are the default ones of the unit's own name, so that two units
 * of one model are told apart. No entry sets a centre: no sprite, no icon,
 * and the default initials.
 *
 * Args:
 *   file: The presentation.
 *   scenario: Id of the scenario on the board; null outside one.
 *   unit: The unit, with the name people read (its own, else its model's);
 *     one without a model looks like a model of its own name.
 *   models: Every unit model in library order; a model's position is the
 *     index of its default.
 *   images: Names of the project's images.
 */
export function tokenFor(
  file: PresentationFile,
  scenario: string | null,
  unit: { id: string; model: string | null; name: string },
  models: readonly TokenModel[],
  images: readonly string[],
): ResolvedToken {
  const index = models.findIndex((model) => model.id === unit.model);
  const base =
    index >= 0
      ? defaultToken(models[index], index)
      : defaultToken({ id: unit.id, name: unit.name }, 0);
  const own = scenario === null ? undefined : file.scenario_units?.[scenario];
  const layers = [own?.[unit.id], unit.model ? file.units?.[unit.model] : null];
  const pick = <K extends keyof TokenLook>(key: K): TokenLook[K] =>
    layers.map((layer) => layer?.[key]).find((value) => value != null);
  const centre = layers.find(
    (layer) =>
      layer?.sprite != null || layer?.icon != null || layer?.initials != null,
  );
  const sprite = centre?.sprite;
  return {
    shape: pick("shape") ?? base.shape,
    colour: pick("colour") ?? base.colour,
    icon: knownIcon(centre?.icon),
    initials: centre?.initials ?? initialsOf(unit.name, unit.id),
    sprite: sprite != null && images.includes(sprite) ? sprite : null,
  };
}

/**
 * The look of a status or an element: the file's entry over a default.
 * The default label is the first three letters of the name, upper case, and
 * the colour comes from the id.
 */
export function badgeFor(
  kind: "statuses" | "elements",
  id: string,
  name: string,
  file: PresentationFile,
): ResolvedBadge {
  const own = file[kind]?.[id];
  return {
    colour: own?.colour ?? colourFor(id),
    label: own?.label ?? (name.trim() || id).slice(0, 3).toUpperCase(),
    icon: knownIcon(own?.icon),
  };
}

/**
 * The look of a zone: the file's entry over a default, a plain overlay in a
 * colour from the id.
 */
export function zoneFor(id: string, file: PresentationFile): ResolvedZone {
  const own = file.zones?.[id];
  return {
    colour: own?.colour ?? colourFor(id),
    pattern: own?.pattern ?? "plain",
    icon: knownIcon(own?.icon),
  };
}

/**
 * The text colour to write on a fill: the light ink or the dark ink of the
 * palette, whichever contrasts more. It reaches 4.5:1 except on the few
 * mid-tone colours (relative luminance near 0.2) where neither does.
 *
 * Args:
 *   colour: The fill as `#rrggbb`.
 */
export function inkOn(colour: string): string {
  return contrastRatio(LIGHT_INK, colour) >= contrastRatio(DARK_INK, colour)
    ? LIGHT_INK
    : DARK_INK;
}
