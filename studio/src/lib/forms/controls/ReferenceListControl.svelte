<script lang="ts">
  import Trash2 from "@lucide/svelte/icons/trash-2";
  import IconButton from "../../ui/IconButton.svelte";
  import { useForm } from "../context";
  import { remove, set } from "../paths";
  import OptionSelect from "./OptionSelect.svelte";
  import type { ControlProps } from "./types";

  let {
    shape,
    value,
    onchange,
    label,
    id,
    describedby,
  }: ControlProps<"reference-list"> = $props();

  const form = useForm();
  const choices = $derived(form.choices(shape.refersTo));
  const ids = $derived(
    Array.isArray(value)
      ? value.filter((item): item is string => typeof item === "string")
      : [],
  );
  const options = (list: readonly { id: string; label: string }[]) =>
    list.map((choice) => ({ value: choice.id, label: choice.label }));
  const unused = $derived(choices.filter((choice) => !ids.includes(choice.id)));
</script>

<div class="rows">
  {#each ids as item, i (i)}
    <div class="row">
      <OptionSelect
        value={item}
        options={options(choices)}
        placeholder="Choose…"
        label="{label} {i + 1}"
        onchange={(next) => onchange(set(ids, [i], next))}
      />
      <IconButton
        icon={Trash2}
        label="Remove {label} {i + 1}"
        onclick={() => onchange(remove(ids, [i]))}
      />
    </div>
  {/each}
  <OptionSelect
    {id}
    value={undefined}
    options={options(unused)}
    placeholder={unused.length > 0 ? "Add…" : "Nothing left to add"}
    label="Add to {label}"
    {describedby}
    onchange={(next) => onchange([...ids, next])}
  />
</div>

<style>
  .rows {
    display: flex;
    flex-direction: column;
    gap: var(--space-1);
  }
  .row {
    display: flex;
    align-items: center;
    gap: var(--space-1);
  }
</style>
