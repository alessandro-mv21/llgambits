// @vitest-environment jsdom
import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/svelte";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { project } from "../state/project.svelte";
import { presentation } from "./presentation.svelte";
import ImagePicker from "./ImagePicker.svelte";
import { imageName } from "./images";

const get = vi.hoisted(() => vi.fn());
const put = vi.hoisted(() => vi.fn());
vi.mock("../api/client", async (original) => ({
  ...(await original<typeof import("../api/client")>()),
  api: { GET: get, PUT: put },
}));

const ok = (data: unknown) => ({ data, response: new Response(null) });

beforeEach(() => {
  presentation.forget();
  project.close();
  project.summary = {
    name: "P",
    path: "/p",
    revision: 1,
    seed: 1,
    team_colours: { player: "#2f7fd0", opponent: "#d4552f" },
    counts: {},
    problems: 0,
  };
  get.mockReset();
  put.mockReset();
  get.mockImplementation(async () => ok([]));
});

afterEach(cleanup);

function setup(value: string | undefined = undefined) {
  const onpick = vi.fn();
  const { container } = render(ImagePicker, {
    label: "Image",
    images: ["knight.png", "goblin.webp"],
    value,
    onpick,
  });
  const input = container.querySelector<HTMLInputElement>("input[type=file]")!;
  return { onpick, input };
}

const upload = (input: HTMLInputElement, file: File) =>
  fireEvent.change(input, { target: { files: [file] } });

describe("the images of the project", () => {
  it("are thumbnails of the files, the chosen one marked, and picking one tells", async () => {
    const { onpick } = setup("goblin.webp");
    const thumbnails = screen.getAllByRole("button", { name: /\.(png|webp)$/ });
    expect(thumbnails.map((b) => b.getAttribute("aria-label"))).toEqual([
      "knight.png",
      "goblin.webp",
    ]);
    expect(thumbnails.map((b) => b.getAttribute("aria-pressed"))).toEqual([
      "false",
      "true",
    ]);
    expect(thumbnails[0].querySelector("img")?.getAttribute("src")).toBe(
      "/api/assets/knight.png",
    );
    await fireEvent.click(thumbnails[0]);
    expect(onpick).toHaveBeenCalledWith("knight.png");
  });
});

describe("Add image…", () => {
  it("sends the file as its own type under a name made from its name, and picks the image", async () => {
    put.mockResolvedValue(
      ok({ name: "iron-knight.png", size: 5, revision: 2 }),
    );
    const { onpick, input } = setup();
    const file = new File(["12345"], "Iron Knight!.PNG", { type: "image/png" });
    await upload(input, file);
    await waitFor(() => expect(onpick).toHaveBeenCalledWith("iron-knight.png"));
    const [url, init] = put.mock.calls[0];
    expect(url).toBe("/api/assets/{name}");
    expect(init.params).toEqual({
      path: { name: "iron-knight.png" },
      query: { project: "/p" },
    });
    expect(init.headers).toEqual({ "Content-Type": "image/png" });
    expect(init.body).toBe(file);
    // The project takes in the revision the image made.
    await waitFor(() => expect(project.summary?.revision).toBe(2));
  });

  it("shows the server's refusal in words and picks nothing", async () => {
    put.mockResolvedValue({
      error: { error: { message: "An image named knight.png exists" } },
      response: new Response(null, { status: 409 }),
    });
    const { onpick, input } = setup();
    await upload(input, new File(["x"], "knight.png", { type: "image/png" }));
    expect((await screen.findByRole("alert")).textContent).toContain(
      "An image named knight.png exists",
    );
    expect(onpick).not.toHaveBeenCalled();
    // The next try starts clean.
    put.mockResolvedValue(ok({ name: "other.png", size: 1, revision: 3 }));
    await upload(input, new File(["x"], "other.png", { type: "image/png" }));
    await waitFor(() => expect(onpick).toHaveBeenCalledWith("other.png"));
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("offers to replace an image that exists, and sends the same file over it", async () => {
    put.mockResolvedValueOnce({
      error: { error: { message: "An image named knight.png exists" } },
      response: new Response(null, { status: 409 }),
    });
    const { onpick, input } = setup();
    const file = new File(["x"], "Knight.png", { type: "image/png" });
    await upload(input, file);
    const replace = await screen.findByRole("button", {
      name: "Replace knight.png",
    });
    const before = Array.from(document.querySelectorAll("img")).map((img) =>
      img.getAttribute("src"),
    );
    expect(before).toEqual([
      "/api/assets/knight.png",
      "/api/assets/goblin.webp",
    ]);

    put.mockResolvedValueOnce(ok({ name: "knight.png", size: 1, revision: 4 }));
    await fireEvent.click(replace);
    await waitFor(() => expect(onpick).toHaveBeenCalledWith("knight.png"));
    const [, init] = put.mock.calls[1];
    expect(init.params).toEqual({
      path: { name: "knight.png" },
      query: { project: "/p", replace: true },
    });
    expect(init.body).toBe(file);
    expect(screen.queryByRole("alert")).toBeNull();
    expect(screen.queryByRole("button", { name: /^Replace/ })).toBeNull();
    // Every look fetches its image again.
    const after = Array.from(document.querySelectorAll("img")).map((img) =>
      img.getAttribute("src"),
    );
    expect(after.every((src) => src?.includes("?v="))).toBe(true);
  });

  it("offers no replacement for a refusal that is not about an existing image", async () => {
    put.mockResolvedValue({
      error: { error: { message: "Another project is open: Q" } },
      response: new Response(null, { status: 409 }),
    });
    const { input } = setup();
    await upload(input, new File(["x"], "knight.png", { type: "image/png" }));
    await screen.findByRole("alert");
    expect(screen.queryByRole("button", { name: /^Replace/ })).toBeNull();
  });

  it("says so when the project has no images", () => {
    render(ImagePicker, {
      label: "Image",
      images: [],
      value: undefined,
      onpick: vi.fn(),
    });
    expect(screen.getByText("The project has no images yet.")).toBeTruthy();
  });
});

describe("the name of an image", () => {
  it.each([
    ["Iron Knight!.PNG", "image/png", "iron-knight.png"],
    ["knight.jpeg", "image/jpeg", "knight.jpeg"],
    ["__a  b__.webp", "image/webp", "__a-b__.webp"],
    ["???.png", "image/png", "image.png"],
    ["photo", "image/jpeg", "photo.jpg"],
    ["scan.tiff", "image/png", "scan.png"],
    ["notes.txt", "text/plain", "notes.txt"],
    ["photo.", "image/png", "photo.png"],
    ["photo.", "", "photo"],
    [`${"a".repeat(80)}.png`, "image/png", `${"a".repeat(64)}.png`],
  ])("%s (%s) is %s", (name, type, expected) => {
    expect(imageName({ name, type })).toBe(expected);
  });
});
