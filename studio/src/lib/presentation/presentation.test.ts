// @vitest-environment jsdom
import { beforeEach, describe, expect, it, vi } from "vitest";
import { presentation } from "./presentation.svelte";
import icons from "./icons.json";

const get = vi.hoisted(() => vi.fn());
vi.mock("../api/client", async (original) => ({
  ...(await original<typeof import("../api/client")>()),
  api: { GET: get },
}));

const ok = (data: unknown) => ({ data, response: new Response(null) });
const view = (data: object, revision = 1) => ({
  data: { format: 1, ...data },
  hash: `h${revision}`,
  problems: [],
  revision,
});
const icon = Object.keys(icons)[0];

/** Answers the two calls with what the test says the project holds. */
function serve(data: object, images: string[] = [], revision = 1) {
  get.mockImplementation(async (url: string) =>
    ok(
      url === "/api/presentation"
        ? view(data, revision)
        : images.map((name) => ({ name, size: 1 })),
    ),
  );
}

beforeEach(() => {
  get.mockReset();
  serve({});
  presentation.forget();
});

describe("presentation.follow", () => {
  it("loads the file and the image names", async () => {
    serve({ units: { knight: { colour: "#112233" } } }, ["knight.png"]);
    await presentation.follow("/p", 1);
    expect(presentation.file.units?.knight?.colour).toBe("#112233");
    expect(presentation.images).toEqual(["knight.png"]);
  });

  it("loads again when the revision or the project changes, not otherwise", async () => {
    await presentation.follow("/p", 1);
    expect(get).toHaveBeenCalledTimes(2);
    await presentation.follow("/p", 1);
    expect(get).toHaveBeenCalledTimes(2);
    serve({ units: { knight: { colour: "#445566" } } }, [], 2);
    await presentation.follow("/p", 2);
    expect(get).toHaveBeenCalledTimes(4);
    expect(presentation.file.units?.knight?.colour).toBe("#445566");
    await presentation.follow("/q", 2);
    expect(get).toHaveBeenCalledTimes(6);
  });

  it("forgets the file of another project at once", async () => {
    serve({ units: { knight: { colour: "#112233" } } });
    await presentation.follow("/p", 1);
    get.mockImplementation(() => new Promise(() => {}));
    void presentation.follow("/q", 1);
    expect(presentation.file).toEqual({ format: 1 });
  });

  it("drops an answer that arrives after a later one", async () => {
    let release: () => void = () => {};
    const slow = new Promise<void>((resolve) => (release = resolve));
    get.mockImplementation(async (url: string) => {
      await slow;
      return ok(
        url === "/api/presentation"
          ? view({ units: { knight: { colour: "#111111" } } }, 1)
          : [],
      );
    });
    const first = presentation.follow("/p", 1);
    serve({ units: { knight: { colour: "#222222" } } }, [], 2);
    await presentation.follow("/p", 2);
    release();
    await first;
    expect(presentation.file.units?.knight?.colour).toBe("#222222");
  });

  it("keeps what it had and says why when a load fails", async () => {
    serve({ units: { knight: { colour: "#112233" } } });
    await presentation.follow("/p", 1);
    get.mockImplementation(async () => ({
      error: { detail: "broken" },
      response: new Response(null, { status: 500 }),
    }));
    await presentation.follow("/p", 2);
    expect(presentation.error).not.toBeNull();
    expect(presentation.file.units?.knight?.colour).toBe("#112233");
  });

  it("tries a failed load again at the next follow of the same revision", async () => {
    get.mockImplementation(async () => ({
      error: { detail: "broken" },
      response: new Response(null, { status: 500 }),
    }));
    await presentation.follow("/p", 1);
    expect(presentation.error).not.toBeNull();
    serve({ units: { knight: { colour: "#445566" } } });
    await presentation.follow("/p", 1);
    expect(presentation.error).toBeNull();
    expect(presentation.file.units?.knight?.colour).toBe("#445566");
  });
});

describe("the resolved looks", () => {
  it("uses the images it loaded for sprites", async () => {
    serve({ units: { knight: { sprite: "knight.png", icon } } }, [
      "knight.png",
    ]);
    await presentation.follow("/p", 1);
    const models = [{ id: "knight", name: "Knight" }];
    const unit = { id: "k1", model: "knight", name: "Kay" };
    expect(presentation.tokenFor(null, unit, models).sprite).toBe("knight.png");
    serve({ units: { knight: { sprite: "knight.png", icon } } }, []);
    await presentation.follow("/p", 2);
    const look = presentation.tokenFor(null, unit, models);
    expect(look.sprite).toBeNull();
    expect(look.icon).toBe(icon);
  });

  it("resolves badges and zones from the file", async () => {
    serve({
      statuses: { burn: { label: "FIRE" } },
      zones: { camp: { pattern: "grid" } },
    });
    await presentation.follow("/p", 1);
    expect(presentation.badgeFor("statuses", "burn", "Burning").label).toBe(
      "FIRE",
    );
    expect(presentation.zoneFor("camp").pattern).toBe("grid");
  });
});
