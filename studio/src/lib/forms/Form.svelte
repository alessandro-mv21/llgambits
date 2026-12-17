<script lang="ts">
  import { referenceChoices, type Choices } from "./choices";
  import Control from "./Control.svelte";
  import ObjectControl from "./controls/ObjectControl.svelte";
  import { provideForm } from "./context";
  import { formatPath } from "./paths";
  import { describe, link, type JsonSchema } from "./schema";

  interface Props {
    /** The schema of a kind of content, as `schemas.json` has it. */
    schema: JsonSchema;
    /** The definition being edited. */
    value: unknown;
    /** Called with the whole definition, changed, whenever a field changes. */
    onchange: (value: unknown) => void;
    /**
     * What the engine found wrong, in words, by the path of the field
     * (`effects[0].effect.power`) relative to `value`; the empty path is the
     * definition as a whole.
     */
    problems?: Readonly<Record<string, readonly string[]>>;
    /** What a reference can point to; see `Choices`. */
    choices?: Choices;
    /** Names of the properties of the definition not to show. */
    hidden?: readonly string[];
  }

  let {
    schema,
    value,
    onchange,
    problems = {},
    choices = {},
    hidden = [],
  }: Props = $props();

  provideForm({
    errors: (path) => problems[formatPath(path)] ?? [],
    choices: (kind) => referenceChoices(kind, choices),
  });

  const root = $derived(link(schema));
  const shape = $derived(describe(root));
  const whole = $derived(problems[""] ?? []);
  const uid = $props.id();
  const id = `form-${uid}`;
</script>

<div class="form">
  {#if whole.length > 0}
    <ul class="problems">
      {#each whole as problem, i (i)}
        <li><span class="visually-hidden">Problem: </span>{problem}</li>
      {/each}
    </ul>
  {/if}
  {#if shape.kind === "object"}
    <ObjectControl
      node={root}
      {shape}
      {value}
      {onchange}
      path={[]}
      label=""
      {id}
      {hidden}
    />
  {:else}
    <Control node={root} {value} {onchange} path={[]} label="" {id} />
  {/if}
</div>

<style>
  .form {
    display: flex;
    flex-direction: column;
    gap: var(--space-3);
  }
  .problems {
    margin: 0;
    padding: 0;
    list-style: none;
    font-size: var(--text-sm);
    color: var(--danger);
  }
  .form :global(input[type="text"]),
  .form :global(select) {
    min-height: 32px;
    padding: var(--space-1) var(--space-2);
    font: inherit;
    font-size: var(--text-sm);
    color: var(--ink);
    background: var(--surface);
    border: var(--rule-width) solid var(--border);
    border-radius: var(--radius-md);
  }
  .form :global(input[aria-invalid="true"]),
  .form :global(select[aria-invalid="true"]) {
    border-color: var(--danger);
  }
</style>
