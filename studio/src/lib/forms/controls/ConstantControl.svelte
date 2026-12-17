<script lang="ts">
  import type { ControlProps } from "./types";

  let { shape, id, describedby }: ControlProps<"constant"> = $props();
</script>

<span {id} class="constant" aria-describedby={describedby}>
  {String(shape.value)}
</span>

<style>
  .constant {
    font-family: var(--font-mono);
    font-size: var(--text-sm);
    color: var(--ink-muted);
  }
</style>
