<script lang="ts">
  import X from "@lucide/svelte/icons/x";
  import type { Snippet } from "svelte";
  import IconButton from "./IconButton.svelte";

  interface Props {
    open: boolean;
    title: string;
    /** Buttons at the bottom of the dialog. */
    actions?: Snippet;
    children: Snippet;
  }

  let { open = $bindable(), title, actions, children }: Props = $props();

  const uid = $props.id();
  let dialog: HTMLDialogElement | undefined = $state();
  let opener: HTMLElement | null = null;

  // Keep the native dialog in step with `open`. showModal() makes the rest of
  // the page inert, traps focus and moves it into the dialog (to the first
  // control, or to the element marked `autofocus`); closing returns it to the
  // control that opened the dialog.
  $effect(() => {
    if (!dialog) return;
    if (open && !dialog.open) {
      opener = document.activeElement as HTMLElement | null;
      dialog.showModal();
    } else if (!open && dialog.open) {
      dialog.close();
    }
  });

  function onclose() {
    open = false;
    opener?.focus();
    opener = null;
  }

  // A click on the dialog element itself, not on its content, hit the backdrop.
  function onclick(event: MouseEvent) {
    if (event.target === dialog) dialog?.close();
  }
</script>

<!-- The native dialog already handles Escape; the click is a mouse convenience. -->
<dialog bind:this={dialog} aria-labelledby="{uid}-title" {onclose} {onclick}>
  <div class="content">
    <header>
      <h2 id="{uid}-title">{title}</h2>
      <IconButton icon={X} label="Close" onclick={() => dialog?.close()} />
    </header>
    <div class="body">{@render children()}</div>
    {#if actions}
      <footer>{@render actions()}</footer>
    {/if}
  </div>
</dialog>

<style>
  dialog {
    width: min(32rem, calc(100vw - 2 * var(--space-4)));
    padding: 0;
    color: var(--ink);
    background: var(--paper);
    border: var(--rule-width) solid var(--border);
    border-radius: var(--radius-md);
  }
  dialog::backdrop {
    background: rgb(20 17 14 / 0.5);
  }
  .content {
    padding: var(--space-4);
  }
  header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-bottom: var(--space-3);
  }
  h2 {
    margin: 0;
  }
  footer {
    display: flex;
    justify-content: flex-end;
    gap: var(--space-2);
    margin-top: var(--space-4);
  }
</style>
