<script lang="ts">
  import type { ControlProps } from "./types";

  let {
    node,
    shape,
    value,
    onchange,
    id,
    describedby,
    invalid,
  }: ControlProps<"integer"> = $props();

  const UNITS = { percent: "%", turns: "turns", cells: "cells" };

  function show(number: unknown): string {
    return typeof number === "number" ? String(number) : "";
  }

  // What is typed, until the value changes by itself (an undo, for instance).
  let text = $derived(show(value));
  const malformed = $derived(text !== "" && !/^-?\d+$/.test(text));

  function type(event: Event & { currentTarget: HTMLInputElement }): void {
    text = event.currentTarget.value.trim();
    if (text === "") onchange(undefined);
    else if (/^-?\d+$/.test(text)) onchange(Number(text));
  }
</script>

<span class="integer">
  <input
    {id}
    type="text"
    inputmode="numeric"
    value={text}
    placeholder={show(node.default)}
    aria-describedby={describedby}
    aria-invalid={invalid || malformed ? true : undefined}
    oninput={type}
  />
  {#if shape.unit}<span class="unit">{UNITS[shape.unit]}</span>{/if}
</span>
{#if malformed}
  <span class="error" role="alert">Enter a whole number.</span>
{/if}

<style>
  .integer {
    display: inline-flex;
    align-items: center;
    gap: var(--space-2);
  }
  input {
    width: 10ch;
  }
  .unit {
    font-size: var(--text-sm);
    color: var(--ink-muted);
  }
  .error {
    display: block;
    font-size: var(--text-xs);
    color: var(--danger);
  }
</style>
