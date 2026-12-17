<script module lang="ts">
  /** What a look is about, which says which fields it has. */
  export type LookKind = "token" | "badge" | "zone";

  interface Field {
    name: string;
    label: string;
    control: "choice" | "colour" | "icon" | "image" | "text";
    /** The values of a choice. */
    options?: readonly string[];
    /** The most characters of a text. */
    max?: number;
  }

  const SHAPE: Field = {
    name: "shape",
    label: "Shape",
    control: "choice",
    options: ["circle", "square", "diamond", "hexagon", "triangle"],
  };
  const COLOUR: Field = { name: "colour", label: "Colour", control: "colour" };
  const ICON: Field = { name: "icon", label: "Icon", control: "icon" };

  const FIELDS: Record<LookKind, readonly Field[]> = {
    token: [
      SHAPE,
      COLOUR,
      ICON,
      { name: "initials", label: "Initials", control: "text", max: 3 },
      { name: "sprite", label: "Image", control: "image" },
    ],
    badge: [
      COLOUR,
      { name: "label", label: "Label", control: "text", max: 4 },
      ICON,
    ],
    zone: [
      COLOUR,
      {
        name: "pattern",
        label: "Pattern",
        control: "choice",
        options: ["plain", "hatch", "dots", "grid"],
      },
      ICON,
    ],
  };
</script>

<script lang="ts">
  import { tick } from "svelte";
  import Button from "../ui/Button.svelte";
  import ColourField from "./ColourField.svelte";
  import Icon from "./Icon.svelte";
  import icons from "./icons.json";
  import IconPicker from "./IconPicker.svelte";
  import ImagePicker from "./ImagePicker.svelte";

  interface Props {
    kind: LookKind;
    /** What the look sets: only the fields that are set. */
    look: Record<string, unknown> | undefined;
    /** What the look is drawn with, each field decided, for the fields it leaves out. */
    resolved: Readonly<Record<string, string | null | undefined>>;
    /** The names of the project's images. */
    images: readonly string[];
    /** A field was set, or sent back to the default (undefined). */
    onchange: (field: string, value: string | undefined) => void;
  }

  let { kind, look, resolved, images, onchange }: Props = $props();

  const uid = $props.id();
  /** The field whose picker is open, if any. */
  let choosing: string | null = $state(null);

  const own = (field: Field): string | undefined => {
    const value = look?.[field.name];
    return typeof value === "string" ? value : undefined;
  };

  let root: HTMLElement | undefined = $state();

  /** Puts the focus on a control of a field, once the page shows what changed. */
  async function focusIn(field: Field, selectors: string[]) {
    await tick();
    const within = selectors.map((s) => `[data-field="${field.name}"] ${s}`);
    root?.querySelector<HTMLElement>(within.join(", "))?.focus();
  }

  /** Closes the picker of a field; the focus goes back to the button that opened it. */
  function close(field: Field) {
    choosing = null;
    void focusIn(field, ["[data-chooser]"]);
  }

  function pick(field: Field, value: string) {
    onchange(field.name, value);
    close(field);
  }

  /** Sends a field back to the default; the focus goes to the field's first control, which stays. */
  function useDefault(field: Field) {
    onchange(field.name, undefined);
    void focusIn(field, ["select", "input", "[data-chooser]"]);
  }
</script>

<div class="controls" bind:this={root}>
  {#each FIELDS[kind] as field (field.name)}
    {@const value = own(field)}
    {@const id = `${uid}-${field.name}`}
    <div class="field" data-field={field.name}>
      {#if field.control === "colour"}
        <ColourField
          label={field.label}
          value={value ?? resolved[field.name] ?? "#000000"}
          onchange={(colour) => onchange(field.name, colour)}
        />
      {:else}
        <span class="label" id="{id}-label">{field.label}</span>
        {#if field.control === "choice"}
          <select
            aria-labelledby="{id}-label"
            value={value ?? resolved[field.name]}
            onchange={(event) =>
              onchange(field.name, event.currentTarget.value)}
          >
            {#each field.options ?? [] as option (option)}
              <option value={option}>{option}</option>
            {/each}
          </select>
        {:else if field.control === "text"}
          <input
            type="text"
            aria-labelledby="{id}-label"
            maxlength={field.max}
            placeholder={resolved[field.name] ?? undefined}
            autocomplete="off"
            spellcheck="false"
            value={value ?? ""}
            oninput={(event) =>
              onchange(field.name, event.currentTarget.value || undefined)}
          />
        {:else}
          <div class="chosen">
            {#if field.control === "icon"}
              {#if value === undefined}
                <span class="quiet">{resolved.icon ?? "None"}</span>
              {:else if Object.hasOwn(icons, value)}
                <Icon name={value} size={20} />
                <span>{value}</span>
              {:else}
                <span class="unknown">Unknown icon: {value}</span>
              {/if}
            {:else if value === undefined}
              <span class="quiet">{resolved.sprite ?? "None"}</span>
            {:else if images.includes(value)}
              <span>{value}</span>
            {:else}
              <span class="unknown">Unknown image: {value}</span>
            {/if}
            <Button
              data-chooser
              aria-expanded={choosing === field.name}
              aria-controls="{id}-picker"
              onclick={() =>
                (choosing = choosing === field.name ? null : field.name)}
            >
              {field.control === "icon" ? "Choose icon" : "Choose image"}
            </Button>
          </div>
          {#if choosing === field.name}
            <!-- Escape closes the picker from anywhere inside it. -->
            <!-- svelte-ignore a11y_no_static_element_interactions -->
            <div
              id="{id}-picker"
              onkeydown={(event) => {
                if (event.key !== "Escape") return;
                event.stopPropagation();
                close(field);
              }}
            >
              {#if field.control === "icon"}
                <IconPicker
                  label={field.label}
                  {value}
                  onpick={(name) => pick(field, name)}
                />
              {:else}
                <ImagePicker
                  label={field.label}
                  {images}
                  {value}
                  onpick={(name) => pick(field, name)}
                />
              {/if}
            </div>
          {/if}
        {/if}
      {/if}
      {#if value !== undefined}
        <Button
          variant="quiet"
          aria-label="Use the default {field.label.toLowerCase()}"
          onclick={() => useDefault(field)}
        >
          Use the default
        </Button>
      {:else}
        <span class="quiet">Default</span>
      {/if}
    </div>
  {/each}
</div>

<style>
  .controls {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-3) var(--space-5);
  }
  .field {
    display: flex;
    flex-direction: column;
    align-items: flex-start;
    gap: var(--space-1);
  }
  .label {
    font-size: var(--text-xs);
    font-weight: 600;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--ink-muted);
  }
  select,
  input[type="text"] {
    min-height: 32px;
    padding: var(--space-1) var(--space-2);
    font: inherit;
    font-size: var(--text-sm);
    color: var(--ink);
    background: var(--surface);
    border: var(--rule-width) solid var(--border);
    border-radius: var(--radius-md);
  }
  input[type="text"] {
    width: 6rem;
  }
  .chosen {
    display: flex;
    align-items: center;
    gap: var(--space-2);
    font-size: var(--text-sm);
  }
  .quiet {
    font-size: var(--text-xs);
    color: var(--ink-muted);
  }
  .unknown {
    color: var(--danger);
  }
</style>
