<script lang="ts">
  import Button from "../ui/Button.svelte";
  import Notice from "../ui/Notice.svelte";

  interface Props {
    /** What the server forgot: the studio's sessions are kept in its memory. */
    what: "battle" | "batch";
    /** Go back to the Design mode. */
    ondesign?: () => void;
    /** Start the battle again, same scenario, seed and controllers. */
    onagain?: () => void;
  }

  let { what, ondesign, onagain }: Props = $props();
</script>

<Notice>
  {#if what === "battle"}
    <p>
      This battle is no longer on the server (it restarts empty). Start it again
      from its scenario.
    </p>
  {:else}
    <p>This batch is no longer on the server.</p>
  {/if}
  {#if ondesign}<Button onclick={ondesign}>Back to Design</Button>{/if}
  {#if what === "battle" && onagain}
    <Button variant="primary" onclick={onagain}>Start again</Button>
  {/if}
</Notice>
