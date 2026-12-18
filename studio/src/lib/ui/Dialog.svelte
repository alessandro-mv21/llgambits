<script lang="ts">
  import X from "@lucide/svelte/icons/x";
  import type { Snippet } from "svelte";
  import IconButton from "./IconButton.svelte";

  interface Props {
    open: boolean;
    title: string;
    /**
     * CSS selector of the control that takes the focus when the dialog
     * opens. By default it is the first text field, if there is one; with
     * none the browser picks the first control, which is Close.
     */
    autofocus?: string;
    /** A wider dialog, for content laid out in columns. */
    wide?: boolean;
    /** Called once the dialog has closed and the focus is back where it was. */
    onclose?: () => void;
    /** Buttons at the bottom of the dialog. */
    actions?: Snippet;
    children: Snippet;
  }

  let {
    open = $bindable(),
    title,
    autofocus = ".body input, .body textarea, .body select",
    wide = false,
    onclose: closed,
    actions,
    children,
  }: Props = $props();

  const uid = $props.id();
  let dialog: HTMLDialogElement | undefined = $state();
  let opener: HTMLElement | null = null;

  // Keep the native dialog in step with `open`. showModal() makes the rest of
  // the page inert and traps focus; the focus then goes to the `autofocus`
  // control, and closing returns it to the control that opened the dialog.
  // The content is in the page only while the dialog is open, so it starts
  // afresh every time.
  $effect(() => {
    if (!dialog) return;
    if (open && !dialog.open) {
      opener = document.activeElement as HTMLElement | null;
      dialog.showModal();
      const first = dialog.querySelector<HTMLElement>(autofocus);
      first?.focus();
      if (first instanceof HTMLInputElement) first.select();
    } else if (!open && dialog.open) {
      dialog.close();
    }
  });

  function onclose() {
    open = false;
    opener?.focus();
    opener = null;
    closed?.();
  }

  // A click on the dialog element itself, not on its content, hit the backdrop.
  // It closes the dialog only when the press began there too: selecting text
  // in a field and letting go outside must not lose what was typed.
  let pressedBackdrop = false;
  const onmousedown = (event: MouseEvent) => {
    pressedBackdrop = event.target === dialog;
  };
  function onclick(event: MouseEvent) {
    if (event.target === dialog && pressedBackdrop) dialog?.close();
    pressedBackdrop = false;
  }
</script>

<!-- The native dialog already handles Escape; the click is a mouse convenience. -->
<dialog
  bind:this={dialog}
  aria-labelledby="{uid}-title"
  class:wide
  {onclose}
  {onclick}
  {onmousedown}
>
  {#if open}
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
  {/if}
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
  dialog.wide {
    width: min(52rem, calc(100vw - 2 * var(--space-4)));
  }
  dialog::backdrop {
    background: var(--scrim);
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
