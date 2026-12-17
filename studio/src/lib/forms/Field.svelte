<script lang="ts">
  import X from "@lucide/svelte/icons/x";
  import type { Snippet } from "svelte";
  import IconButton from "../ui/IconButton.svelte";

  interface Props {
    /** The id of the control; the help and the problems are `{id}-help` and `{id}-problems`. */
    id: string;
    label: string;
    /** Where the field is in the definition, as the engine writes a path. */
    path: string;
    /** Whether the label is of a single control, which has the `id`. */
    labelled: boolean;
    help?: string;
    problems: readonly string[];
    /** Empties the field; given for a field that can be null. */
    onclear?: () => void;
    actions?: Snippet;
    children: Snippet;
  }

  let {
    id,
    label,
    path,
    labelled,
    help,
    problems,
    onclear,
    actions,
    children,
  }: Props = $props();
</script>

<div
  class="field"
  data-path={path}
  role={labelled ? undefined : "group"}
  aria-labelledby={labelled ? undefined : `${id}-label`}
>
  <div class="head">
    {#if labelled}
      <label for={id}>{label}</label>
    {:else}
      <span id="{id}-label" class="label">{label}</span>
    {/if}
    <span class="tools">
      {#if onclear}
        <IconButton icon={X} label="Clear {label}" onclick={onclear} />
      {/if}
      {@render actions?.()}
    </span>
  </div>
  {#if help}<p id="{id}-help" class="help">{help}</p>{/if}
  <div class="control">{@render children()}</div>
  {#if problems.length > 0}
    <ul id="{id}-problems" class="problems">
      {#each problems as problem, i (i)}
        <li><span class="visually-hidden">Problem: </span>{problem}</li>
      {/each}
    </ul>
  {/if}
</div>

<style>
  .field {
    display: flex;
    flex-direction: column;
    gap: var(--space-1);
  }
  .head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: var(--space-2);
    min-height: 32px;
  }
  label,
  .label {
    font-size: var(--text-xs);
    font-weight: 600;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--ink-muted);
  }
  .tools {
    display: flex;
    gap: var(--space-1);
  }
  .help {
    margin: 0;
    font-size: var(--text-xs);
    color: var(--ink-muted);
  }
  .problems {
    margin: 0;
    padding: 0;
    list-style: none;
    font-size: var(--text-xs);
    color: var(--danger);
  }
</style>
