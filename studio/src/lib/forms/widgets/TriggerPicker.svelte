<script lang="ts">
  import { eventFilters } from "../../content/schemas";
  import { useForm } from "../context";
  import type { ControlProps } from "../controls/types";
  import Field from "../Field.svelte";
  import Node from "../Node.svelte";
  import { formatPath, remove, set } from "../paths";
  import { describe, humanize } from "../schema";
  import { groupEvents } from "./events";
  import Note from "./Note.svelte";

  /**
   * Edits the trigger of a reaction: the event first, grouped as the engine
   * docs tell them, then only the filters the event can match
   * (`EVENT_FILTERS`).
   */
  let {
    shape,
    value,
    onchange,
    path,
    id,
    describedby,
    invalid,
  }: ControlProps<"object"> = $props();

  const form = useForm();
  const trigger = $derived(
    typeof value === "object" && value !== null
      ? (value as Record<string, unknown>)
      : {},
  );
  const eventNode = $derived(shape.properties.event);
  const events = $derived.by(() => {
    const choice = describe(eventNode);
    return choice.kind === "choice" ? choice.options : [];
  });
  const grouped = $derived(groupEvents(events));
  const event = $derived(
    typeof trigger.event === "string" ? trigger.event : undefined,
  );
  const filters = $derived(
    Object.keys(shape.properties).filter(
      (name) =>
        name !== "event" && (eventFilters[event ?? ""] ?? []).includes(name),
    ),
  );
  const unknown = $derived(event !== undefined && !events.includes(event));
  const eventPath = $derived([...path, "event"]);
  let dropped = $state("");

  function pick(next: string): void {
    const takes = eventFilters[next] ?? [];
    let result = set(trigger, ["event"], next);
    const gone: string[] = [];
    for (const [name, node] of Object.entries(shape.properties)) {
      if (name === "event" || takes.includes(name)) continue;
      const had = trigger[name];
      if (had === undefined) continue;
      result = remove(result, [name]);
      // A filter that said nothing (null, or its default) is not worth a word.
      if (had !== null && had !== node.default) {
        gone.push(node.title ?? humanize(name));
      }
    }
    dropped =
      gone.length > 0
        ? `Removed ${gone.join(", ")}: ${humanize(next)} does not take ${gone.length > 1 ? "them" : "it"}.`
        : "";
    onchange(result);
  }
</script>

<div class="trigger">
  <Field
    id="{id}-event"
    label={eventNode.title ?? "Event"}
    path={formatPath(eventPath)}
    labelled={true}
    help={eventNode.description}
    problems={form.errors(eventPath)}
  >
    <select
      id="{id}-event"
      value={event ?? ""}
      aria-describedby={describedby}
      aria-invalid={invalid || form.errors(eventPath).length > 0
        ? true
        : undefined}
      onchange={(e) => pick(e.currentTarget.value)}
    >
      {#if event === undefined}
        <option value="" disabled>Choose an event…</option>
      {/if}
      {#if unknown}<option value={event}>{event} (unknown)</option>{/if}
      {#if grouped.any}
        <option value={grouped.any.event}>{grouped.any.label}</option>
      {/if}
      {#each grouped.groups as group (group.label)}
        <optgroup label={group.label}>
          {#each group.options as option (option.event)}
            <option value={option.event}>{option.label}</option>
          {/each}
        </optgroup>
      {/each}
    </select>
  </Field>
  <Note text={dropped} />
  {#if event !== undefined}
    {#each filters as name (name)}
      <Node
        node={shape.properties[name]}
        value={trigger[name]}
        onchange={(next) => {
          dropped = "";
          onchange(set(trigger, [name], next));
        }}
        path={[...path, name]}
        label={humanize(name)}
      />
    {:else}
      <p class="none">This event takes no filters.</p>
    {/each}
  {/if}
</div>

<style>
  .trigger {
    display: flex;
    flex-direction: column;
    gap: var(--space-3);
  }
  .none {
    margin: 0;
    font-size: var(--text-sm);
    color: var(--ink-muted);
  }
</style>
