<script lang="ts">
  import type { ControlProps } from "./types";

  let {
    node,
    value,
    onchange,
    id,
    describedby,
    invalid,
  }: ControlProps<"text"> = $props();
</script>

<input
  {id}
  type="text"
  value={typeof value === "string" ? value : ""}
  placeholder={typeof node.default === "string" ? node.default : undefined}
  aria-describedby={describedby}
  aria-invalid={invalid ? true : undefined}
  oninput={(event) => onchange(event.currentTarget.value)}
/>
