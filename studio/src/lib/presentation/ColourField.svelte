<script lang="ts">
  import { contrastRatio, palette } from "../palette";

  interface Props {
    /** What the colour is for, as the field's name: "Player colour". */
    label: string;
    /** The colour as `#rrggbb`. */
    value: string;
    /** The designer chose a colour; it is `#rrggbb` in lower case. */
    onchange: (colour: string) => void;
  }

  let { label, value, onchange }: Props = $props();

  const uid = $props.id();

  /** The text of the hex field, which is not a colour while it is being typed. */
  let draft = $derived(value);
  let invalid = $state(false);

  /** The least contrast that tells a fill from the board it is drawn on. */
  const MINIMUM = 3;

  const light = $derived(contrastRatio(value, palette.light.board));
  const dark = $derived(contrastRatio(value, palette.dark.board));
  const faint = $derived(
    [light < MINIMUM ? "light" : null, dark < MINIMUM ? "dark" : null].filter(
      (theme) => theme !== null,
    ),
  );

  /** A ratio as one decimal, rounded down so that 2.96 does not read as 3.0. */
  const ratio = (value: number) =>
    `${(Math.floor(value * 10) / 10).toFixed(1)}:1`;

  function commit(text: string) {
    const colour = `#${text.trim().replace(/^#/, "").toLowerCase()}`;
    invalid = !/^#[0-9a-f]{6}$/.test(colour);
    if (invalid) return;
    draft = colour;
    if (colour !== value) onchange(colour);
  }
</script>

<div class="colour">
  <span class="label" id="{uid}-label">{label}</span>
  <div class="inputs">
    <input
      type="color"
      aria-labelledby="{uid}-label"
      {value}
      onchange={(event) => commit(event.currentTarget.value)}
    />
    <input
      type="text"
      class="hex"
      aria-label="{label}, as hex"
      aria-invalid={invalid ? true : undefined}
      aria-describedby="{uid}-note"
      spellcheck="false"
      autocomplete="off"
      bind:value={draft}
      onchange={() => commit(draft)}
      onkeydown={(event) => {
        // Enter settles the colour here and does not submit a form around the
        // field, which would go on with the colour as it was.
        if (event.key !== "Enter") return;
        event.preventDefault();
        commit(draft);
      }}
    />
  </div>
  <p id="{uid}-note" class="note" class:error={invalid}>
    {#if invalid}
      Use six hex digits, such as #2f7fd0.
    {:else}
      On the board: {ratio(light)} light, {ratio(dark)} dark.
    {/if}
  </p>
  {#if faint.length > 0}
    <p class="note warning" role="status">
      Under 3:1 on the {faint.join(" and ")} board: hard to see.
    </p>
  {/if}
</div>

<style>
  .colour {
    display: flex;
    flex-direction: column;
    gap: var(--space-1);
  }
  .label {
    font-size: var(--text-xs);
    font-weight: 600;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--ink-muted);
  }
  .inputs {
    display: flex;
    gap: var(--space-2);
  }
  input[type="color"] {
    width: 40px;
    min-height: 32px;
    padding: 2px;
    background: var(--surface);
    border: var(--rule-width) solid var(--border);
    border-radius: var(--radius-md);
  }
  .hex {
    width: 8rem;
    min-height: 32px;
    padding: var(--space-1) var(--space-2);
    font-family: var(--font-mono);
    font-size: var(--text-sm);
    color: var(--ink);
    background: var(--surface);
    border: var(--rule-width) solid var(--border);
    border-radius: var(--radius-md);
  }
  .hex[aria-invalid="true"] {
    border-color: var(--danger);
  }
  .note {
    margin: 0;
    font-size: var(--text-xs);
    color: var(--ink-muted);
  }
  .error,
  .warning {
    color: var(--danger);
  }
</style>
