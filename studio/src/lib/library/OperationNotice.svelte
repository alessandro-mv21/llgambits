<script lang="ts">
  import Button from "../ui/Button.svelte";
  import Notice from "../ui/Notice.svelte";
  import type { OperationMessage } from "./operations.svelte";

  interface Props {
    /** What the last library operation tells; null shows nothing. */
    message: OperationMessage | null;
    /** The message was dismissed, or went away on its own. */
    ondismiss: () => void;
  }

  let { message, ondismiss }: Props = $props();

  // A confirmation goes away on its own; what asks for an answer (Undo) and
  // what went wrong stay until dismissed.
  $effect(() => {
    if (!message || message.tone === "danger" || message.action) return;
    const timer = setTimeout(ondismiss, 8000);
    return () => clearTimeout(timer);
  });
</script>

{#if message}
  <div class="operation">
    <Notice tone={message.tone}>
      <div class="row">
        <span>{message.text}</span>
        {#if message.action}
          <Button
            variant="quiet"
            onclick={() => {
              const { run } = message.action!;
              ondismiss();
              run();
            }}
          >
            {message.action.label}
          </Button>
        {/if}
        <Button variant="quiet" onclick={ondismiss}>Dismiss</Button>
      </div>
    </Notice>
  </div>
{/if}

<style>
  .operation {
    position: fixed;
    left: var(--space-4);
    bottom: var(--space-4);
    z-index: 10;
    max-width: 28rem;
  }
  .row {
    display: flex;
    align-items: center;
    gap: var(--space-2);
  }
  span {
    flex: 1;
    overflow-wrap: anywhere;
  }
</style>
