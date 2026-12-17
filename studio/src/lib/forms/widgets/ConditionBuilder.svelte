<script lang="ts">
  import Plus from "@lucide/svelte/icons/plus";
  import Trash2 from "@lucide/svelte/icons/trash-2";
  import Button from "../../ui/Button.svelte";
  import IconButton from "../../ui/IconButton.svelte";
  import Control from "../Control.svelte";
  import OptionSelect from "../controls/OptionSelect.svelte";
  import type { ControlProps } from "../controls/types";
  import { formatPath, remove, set } from "../paths";
  import {
    blank,
    describe,
    variantLabel,
    variantOf,
    type JsonSchema,
  } from "../schema";

  /**
   * Edits a condition as rows. A group row (`all`, `any`, `not`) holds rows of
   * its own, shown one level in under a rule; any other row is a test (a
   * quantity compared with a number, a status, the state of a unit, a
   * relation, a hit), edited through its fields. A row can change kind, and a
   * row of a group can be removed.
   */
  let {
    node,
    shape,
    value,
    onchange,
    path,
    label,
    id,
    describedby,
    invalid,
  }: ControlProps<"union"> = $props();

  /** The keys of the rows that hold other rows. */
  const GROUPS = ["all", "any", "not"];

  function groupOf(member: JsonSchema | undefined): string | undefined {
    return GROUPS.find((name) => name in (member?.properties ?? {}));
  }

  const index = $derived(variantOf(node, value));
  const member = $derived(index === null ? undefined : shape.members[index]);
  const group = $derived(groupOf(member));
  const held = $derived.by(() => {
    if (group !== "all" && group !== "any") return undefined;
    const list = describe(member?.properties?.[group] ?? {});
    return list.kind === "list" ? list.item : undefined;
  });
  const record = $derived(
    typeof value === "object" && value !== null
      ? (value as Record<string, unknown>)
      : {},
  );
  const rows = $derived(
    group !== undefined && Array.isArray(record[group])
      ? (record[group] as unknown[])
      : [],
  );
  const test = $derived(shape.members.find((m) => groupOf(m) === undefined));

  function groupBlank(name: string): unknown {
    return blank(shape.members.find((m) => groupOf(m) === name) ?? {});
  }

  function becomes(chosen: string): void {
    const next = shape.members[Number(chosen)];
    const name = groupOf(next);
    // Turning an all into an any, or the other way, keeps its rows.
    const keeps = held !== undefined && (name === "all" || name === "any");
    onchange(keeps ? { [name]: rows } : blank(next));
  }

  function add(row: unknown): void {
    if (group !== undefined) onchange(set(record, [group, rows.length], row));
  }
</script>

<div class="condition">
  <OptionSelect
    {id}
    value={index === null ? undefined : String(index)}
    options={shape.members.map((_, i) => ({
      value: String(i),
      label: variantLabel(node, i),
    }))}
    placeholder="Choose a type…"
    label="{label} type"
    {describedby}
    {invalid}
    onchange={becomes}
  />
  {#if member !== undefined && held !== undefined && group !== undefined}
    <div class="nested">
      {#each rows as row, i (i)}
        <div class="row" data-path={formatPath([...path, group, i])}>
          <div class="body">
            <Control
              node={held}
              value={row}
              onchange={(next) => {
                if (next !== undefined) onchange(set(record, [group, i], next));
              }}
              path={[...path, group, i]}
              label="{label} {i + 1}"
              id="{id}-{i}"
            />
          </div>
          <IconButton
            icon={Trash2}
            label="Remove {label} {i + 1}"
            onclick={() => onchange(remove(record, [group, i]))}
          />
        </div>
      {/each}
      {#if rows.length === 0}
        <p class="empty">
          No conditions: it {group === "all" ? "always" : "never"} holds.
        </p>
      {/if}
      <div class="add">
        <Button
          variant="quiet"
          aria-label="Add condition to {label}"
          onclick={() => add(blank(test ?? {}))}
        >
          <Plus size={16} aria-hidden="true" />Condition
        </Button>
        <Button
          variant="quiet"
          aria-label="Add all group to {label}"
          onclick={() => add(groupBlank("all"))}
        >
          <Plus size={16} aria-hidden="true" />All group
        </Button>
        <Button
          variant="quiet"
          aria-label="Add any group to {label}"
          onclick={() => add(groupBlank("any"))}
        >
          <Plus size={16} aria-hidden="true" />Any group
        </Button>
      </div>
    </div>
  {:else if member !== undefined && group === "not"}
    <div class="nested" data-path={formatPath([...path, "not"])}>
      <Control
        node={member.properties?.not ?? {}}
        value={record.not}
        onchange={(next) => {
          if (next !== undefined) onchange(set(record, ["not"], next));
        }}
        path={[...path, "not"]}
        label="{label} negated"
        id="{id}-not"
      />
    </div>
  {:else if member !== undefined}
    <Control
      node={member}
      {value}
      {onchange}
      {path}
      {label}
      id="{id}-variant"
    />
  {/if}
</div>

<style>
  .condition {
    display: flex;
    flex-direction: column;
    gap: var(--space-3);
  }
  .nested {
    display: flex;
    flex-direction: column;
    gap: var(--space-2);
    padding-left: var(--space-3);
    border-left: var(--rule-width) solid var(--border);
  }
  .row {
    display: flex;
    align-items: flex-start;
    gap: var(--space-2);
  }
  .body {
    flex: 1;
    min-width: 0;
  }
  .empty {
    margin: 0;
    font-size: var(--text-sm);
    color: var(--ink-muted);
  }
  .add {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-1);
  }
</style>
