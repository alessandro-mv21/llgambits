<script lang="ts">
  import { referenceChoices, type Choices } from "./choices";
  import ObjectControl from "./controls/ObjectControl.svelte";
  import { provideForm } from "./context";
  import Node from "./Node.svelte";
  import { formatPath } from "./paths";
  import { describe, link, type JsonSchema } from "./schema";

  interface Props {
    /**
     * What to edit: the schema of a kind of content as `schemas.json` has it,
     * or any node of a linked schema (see `link`), to edit a part of a
     * definition.
     */
    schema: JsonSchema;
    /** The definition, or the part of it that `schema` describes. */
    value: unknown;
    /** Called with the whole definition, changed, whenever a field changes. */
    onchange: (value: unknown) => void;
    /**
     * What the engine found wrong, in words, by the path of the field
     * (`effects[0].effect.power`) relative to `value`; the empty path is
     * `value` as a whole.
     */
    problems?: Readonly<Record<string, readonly string[]>>;
    /** What a reference can point to; see `Choices`. */
    choices?: Choices;
    /** Names of the properties of an object `schema` not to show. */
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
  {#if shape.kind === "object"}
    {#if whole.length > 0}
      <ul class="problems">
        {#each whole as problem, i (i)}
          <li><span class="visually-hidden">Problem: </span>{problem}</li>
        {/each}
      </ul>
    {/if}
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
    <Node
      node={root}
      {value}
      {onchange}
      path={[]}
      label={root.title ?? "Value"}
    />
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
