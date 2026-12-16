import { describe, expect, it } from "vitest";
import { rank, score } from "./search";

describe("score", () => {
  it("matches letters in order only", () => {
    expect(score("fb", "Fireball")).not.toBeNull();
    expect(score("bf", "Fireball")).toBeNull();
  });

  it("ignores case", () => {
    expect(score("FIRE", "fireball")).not.toBeNull();
    expect(score("fire", "FIREBALL")).toBe(score("FIRE", "fireball"));
  });

  it("matches everything when the query is empty", () => {
    expect(score("", "anything")).not.toBeNull();
  });

  it("needs every letter, repeated ones included", () => {
    expect(score("ll", "Fireball")).not.toBeNull();
    expect(score("fff", "Fireball")).toBeNull();
  });

  it("scores a match at the start above one in the middle", () => {
    expect(score("fi", "Fire")!).toBeGreaterThan(score("fi", "Wolf is")!);
  });

  it("scores word starts above letters inside a word", () => {
    expect(score("ob", "Open ball")!).toBeGreaterThan(score("ob", "Zombie")!);
  });

  it("scores consecutive letters above scattered ones", () => {
    expect(score("fir", "Xfire")!).toBeGreaterThan(score("fir", "Xfaiar")!);
  });

  it("finds the best way to place the letters", () => {
    // The first "a" would leave the "b" far away; the second one is next to it.
    expect(score("ab", "xaxab")!).toBeGreaterThan(score("ab", "xaxxb")!);
  });
});

describe("rank", () => {
  it("prefers starts of words and consecutive letters", () => {
    const items = ["Burning mark", "Open skill Fireball", "Fire"];
    expect(rank("fire", items, (s) => s)).toEqual([
      "Fire",
      "Open skill Fireball",
    ]);
  });

  it("keeps the given order for ties", () => {
    const items = ["b-one", "a-one", "c-one"];
    expect(rank("one", items, (s) => s)).toEqual(items);
    expect(rank("", items, (s) => s)).toEqual(items);
  });

  it("reads the text through the accessor", () => {
    const items = [{ label: "Reproduce" }, { label: "Show problems" }];
    expect(rank("pro", items, (i) => i.label)).toEqual([
      { label: "Show problems" },
      { label: "Reproduce" },
    ]);
  });
});
