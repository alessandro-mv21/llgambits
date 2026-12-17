<script lang="ts">
  import type { ControlProps } from "./types";

  let {
    node,
    value,
    onchange,
    id,
    describedby,
    invalid,
  }: ControlProps<"boolean"> = $props();
</script>

<input
  {id}
  type="checkbox"
  checked={typeof value === "boolean" ? value : node.default === true}
  aria-describedby={describedby}
  aria-invalid={invalid ? true : undefined}
  onchange={(event) => onchange(event.currentTarget.checked)}
/>
