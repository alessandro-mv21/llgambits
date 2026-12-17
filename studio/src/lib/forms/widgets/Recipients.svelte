<script lang="ts">
  import { useForm } from "../context";
  import Field from "../Field.svelte";
  import OptionSelect from "../controls/OptionSelect.svelte";
  import { formatPath, remove, set } from "../paths";
  import { describe, humanize } from "../schema";
  import type { GroupProps } from "./registry";
  import Note from "./Note.svelte";
  import ToggleButton from "./ToggleButton.svelte";

  /**
   * Edits who an effect of a skill acts on: `to`, and for the units of the
   * area, `sides` (what they are to the user) and `alive`.
   */
  let { shape, value, onchange, path }: GroupProps = $props();

  const form = useForm();
  const uid = $props.id();
  const id = `recipients-${uid}`;

  const WORDS: Record<string, string> = {
    units: "Units in the area",
    cells: "Cells of the area",
    user: "The user",
  };

  const toNode = $derived(shape.properties.to);
  const options = $derived.by(() => {
    const choice = describe(toNode);
    return choice.kind === "choice" ? choice.options : [];
  });
  const sideOptions = $derived.by(() => {
    const list = describe(shape.properties.sides);
    const side = list.kind === "list" ? describe(list.item) : undefined;
    return side?.kind === "choice" ? side.options : [];
  });
  const to = $derived(
    typeof value.to === "string" ? value.to : String(toNode.default ?? ""),
  );
  const sides = $derived(Array.isArray(value.sides) ? value.sides : []);
  const alive = $derived(
    typeof value.alive === "boolean"
      ? value.alive
      : shape.properties.alive.default !== false,
  );
  let dropped = $state("");

  function choose(next: string): void {
    if (next === "units") {
      dropped = "";
      onchange(set(value, ["to"], next));
      return;
    }
    const had = [
      sides.length > 0 ? "Sides" : "",
      value.alive !== undefined ? "Alive" : "",
    ].filter(Boolean);
    dropped =
      had.length > 0 ? `${had.join(" and ")} are only for units: removed.` : "";
    onchange(remove(remove(set(value, ["to"], next), ["sides"]), ["alive"]));
  }

  function flip(side: string): void {
    dropped = "";
    const next = sideOptions.filter((o) => (o === side) !== sides.includes(o));
    onchange(set(value, ["sides"], next));
  }

  function problems(name: string): readonly string[] {
    return form.errors([...path, name]);
  }
</script>

<div class="recipients">
  <Field
    id="{id}-to"
    label={toNode.title ?? "To"}
    path={formatPath([...path, "to"])}
    labelled={true}
    help={toNode.description}
    problems={problems("to")}
  >
    <OptionSelect
      id="{id}-to"
      value={to}
      options={options.map((o) => ({
        value: o,
        label: WORDS[o] ?? humanize(o),
      }))}
      placeholder="Choose…"
      onchange={choose}
      invalid={problems("to").length > 0}
    />
  </Field>
  <Note text={dropped} />
  {#if to === "units"}
    <Field
      id="{id}-sides"
      label={shape.properties.sides.title ?? "Sides"}
      path={formatPath([...path, "sides"])}
      labelled={false}
      help={shape.properties.sides.description}
      problems={problems("sides")}
    >
      <div class="toggles">
        {#each sideOptions as side (side)}
          <ToggleButton
            pressed={sides.includes(side)}
            onclick={() => flip(side)}
          >
            {humanize(side)}
          </ToggleButton>
        {/each}
      </div>
    </Field>
    <Field
      id="{id}-alive"
      label={shape.properties.alive.title ?? "Alive"}
      path={formatPath([...path, "alive"])}
      labelled={false}
      help={shape.properties.alive.description}
      problems={problems("alive")}
    >
      <div class="toggles">
        <ToggleButton
          pressed={alive}
          onclick={() => onchange(set(value, ["alive"], true))}
        >
          Alive only
        </ToggleButton>
        <ToggleButton
          pressed={!alive}
          onclick={() => onchange(set(value, ["alive"], false))}
        >
          Alive or KO
        </ToggleButton>
      </div>
    </Field>
  {/if}
</div>

<style>
  .recipients {
    display: flex;
    flex-direction: column;
    gap: var(--space-3);
  }
  .toggles {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-2);
  }
</style>
