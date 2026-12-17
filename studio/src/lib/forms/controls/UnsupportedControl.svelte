<script lang="ts">
  import type { ControlProps } from "./types";

  let { label }: ControlProps<"unsupported"> = $props();
</script>

<p class="unsupported">
  {label} has a shape this form cannot edit. Use the JSON view.
</p>

<style>
  .unsupported {
    margin: 0;
    font-size: var(--text-sm);
    color: var(--danger);
  }
</style>
