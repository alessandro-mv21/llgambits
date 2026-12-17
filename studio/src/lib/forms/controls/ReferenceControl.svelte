<script lang="ts">
  import { useForm } from "../context";
  import OptionSelect from "./OptionSelect.svelte";
  import type { ControlProps } from "./types";

  let {
    shape,
    value,
    onchange,
    id,
    describedby,
    invalid,
  }: ControlProps<"reference"> = $props();

  const form = useForm();
  const choices = $derived(form.choices(shape.refersTo));
</script>

<OptionSelect
  {id}
  value={typeof value === "string" ? value : undefined}
  options={choices.map((choice) => ({ value: choice.id, label: choice.label }))}
  placeholder={choices.length > 0 ? "Choose…" : "Nothing to choose from"}
  {onchange}
  {describedby}
  {invalid}
/>
