<script lang="ts">
  import { untrack } from "svelte";

  interface Props {
    /** The part being edited. */
    value: unknown;
    /** Called with what the text parses to, whenever it parses and is accepted. */
    onchange: (value: unknown) => void;
    /**
     * Why a value that parses cannot be used, in words, or null when it can;
     * a refused value is not passed on, and the reason is shown in place.
     */
    refuse?: (value: unknown) => string | null;
  }

  let { value, onchange, refuse }: Props = $props();

  const format = (data: unknown): string => JSON.stringify(data, null, 2) ?? "";

  /** The JSON of what a text says, compact; undefined if it does not parse. */
  function compact(text: string): string | undefined {
    try {
      return JSON.stringify(JSON.parse(text));
    } catch {
      return undefined;
    }
  }

  let text = $state(untrack(() => format(value)));
  let error: string | null = $state(null);

  // The text is rewritten when the value changes to something else than what
  // it says (an undo, another field), not when it only changed by being typed.
  $effect.pre(() => {
    const current = JSON.stringify(value);
    if (untrack(() => compact(text)) !== current) {
      text = format(value);
      error = null;
    }
  });

  function type(event: Event & { currentTarget: HTMLTextAreaElement }): void {
    text = event.currentTarget.value;
    let parsed: unknown;
    try {
      parsed = JSON.parse(text);
    } catch (problem) {
      const why = problem instanceof Error ? problem.message : String(problem);
      error = `Not valid JSON, so nothing was changed: ${why}`;
      return;
    }
    error = refuse?.(parsed) ?? null;
    if (error === null) onchange(parsed);
  }
</script>

<div class="json">
  <textarea
    aria-label="JSON"
    aria-invalid={error ? true : undefined}
    aria-describedby={error ? "json-error" : undefined}
    spellcheck="false"
    rows="12"
    value={text}
    oninput={type}
    onblur={() => {
      if (error === null) text = format(value);
    }}></textarea>
  {#if error}
    <p id="json-error" class="error" role="alert">{error}</p>
  {/if}
</div>

<style>
  .json {
    display: flex;
    flex-direction: column;
    gap: var(--space-1);
  }
  textarea {
    width: 100%;
    box-sizing: border-box;
    padding: var(--space-2);
    font-family: var(--font-mono);
    font-size: var(--text-sm);
    color: var(--ink);
    background: var(--surface);
    border: var(--rule-width) solid var(--border);
    border-radius: var(--radius-md);
    resize: vertical;
  }
  textarea[aria-invalid="true"] {
    border-color: var(--danger);
  }
  .error {
    margin: 0;
    font-size: var(--text-xs);
    color: var(--danger);
  }
</style>
