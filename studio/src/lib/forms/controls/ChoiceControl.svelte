<script lang="ts">
  import { humanize } from "../schema";
  import OptionSelect from "./OptionSelect.svelte";
  import type { ControlProps } from "./types";

  let {
    node,
    shape,
    value,
    onchange,
    id,
    describedby,
    invalid,
  }: ControlProps<"choice"> = $props();

  // `on_field` reads as "On field"; `<=` stays as it is.
  const options = $derived(
    shape.options.map((option) => ({
      value: option,
      label: /^[a-z0-9_]+$/.test(option) ? humanize(option) : option,
    })),
  );
  const current = $derived(
    typeof value === "string" ? value : String(node.default ?? ""),
  );
</script>

<OptionSelect
  {id}
  value={current}
  {options}
  placeholder="Choose…"
  {onchange}
  {describedby}
  {invalid}
/>
