<script lang="ts">
  import Plus from "@lucide/svelte/icons/plus";
  import Trash2 from "@lucide/svelte/icons/trash-2";
  import Button from "../../ui/Button.svelte";
  import IconButton from "../../ui/IconButton.svelte";
  import { useForm } from "../context";
  import Node from "../Node.svelte";
  import { remove, set } from "../paths";
  import { blank } from "../schema";
  import OptionSelect from "./OptionSelect.svelte";
  import type { ControlProps } from "./types";

  let {
    shape,
    value,
    onchange,
    path,
    label,
    id,
    describedby,
  }: ControlProps<"map"> = $props();

  const form = useForm();
  const entries = $derived(
    typeof value === "object" && value !== null ? Object.entries(value) : [],
  );
  const choices = $derived(
    shape.refersTo === undefined ? [] : form.choices(shape.refersTo),
  );
  const unused = $derived(
    choices.filter((choice) => !entries.some(([key]) => key === choice.id)),
  );
  const object = $derived(Object.fromEntries(entries));

  // The keys of a map that refers to something are shown by name.
  function nameOf(key: string): string {
    if (shape.refersTo === undefined) return key;
    return (
      choices.find((choice) => choice.id === key)?.label ?? `${key} (unknown)`
    );
  }

  let typed = $state("");
  const taken = $derived(typed in object);

  function add(key: string): void {
    onchange(set(object, [key], blank(shape.value)));
  }
</script>

<div class="map">
  {#each entries as [key, item] (key)}
    <div class="entry">
      <Node
        node={shape.value}
        value={item}
        onchange={(next) => {
          if (next !== undefined) onchange(set(object, [key], next));
        }}
        path={[...path, key]}
        label={nameOf(key)}
      >
        {#snippet actions()}
          <IconButton
            icon={Trash2}
            label="Remove {nameOf(key)} from {label}"
            onclick={() => onchange(remove(object, [key]))}
          />
        {/snippet}
      </Node>
    </div>
  {/each}
  {#if shape.refersTo !== undefined}
    <OptionSelect
      {id}
      value={undefined}
      options={unused.map((choice) => ({
        value: choice.id,
        label: choice.label,
      }))}
      placeholder={unused.length > 0 ? "Add…" : "Nothing left to add"}
      label="Add to {label}"
      {describedby}
      onchange={add}
    />
  {:else}
    <div class="new">
      <input
        {id}
        type="text"
        bind:value={typed}
        aria-label="Name to add to {label}"
        aria-describedby={describedby}
        onkeydown={(event) => {
          if (event.key === "Enter" && typed !== "" && !taken) {
            event.preventDefault();
            add(typed);
            typed = "";
          }
        }}
      />
      <Button
        variant="quiet"
        aria-label="Add to {label}"
        disabled={typed === "" || taken}
        disabledReason={typed === ""
          ? "Type a name first."
          : "That name is already there."}
        onclick={() => {
          add(typed);
          typed = "";
        }}
      >
        <Plus size={16} aria-hidden="true" />Add
      </Button>
    </div>
  {/if}
</div>

<style>
  .map {
    display: flex;
    flex-direction: column;
    gap: var(--space-2);
  }
  .entry {
    padding-left: var(--space-3);
    border-left: var(--rule-width) solid var(--border);
  }
  .new {
    display: flex;
    align-items: center;
    gap: var(--space-1);
  }
</style>
