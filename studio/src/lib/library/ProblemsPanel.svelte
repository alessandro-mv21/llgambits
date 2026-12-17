<script lang="ts">
  import type { ApiError } from "../api/client";
  import type { Problem } from "../state/project.svelte";
  import { PRESENTATION_FILE } from "../state/tabs.svelte";
  import ErrorNotice from "../workspace/ErrorNotice.svelte";

  interface Props {
    problems: Problem[];
    /** Why the problems could not be loaded; shown with a Retry button. */
    error: ApiError | null;
    onretry: () => void;
    /** Opens the definition of a problem, at its field. */
    onopen: (problem: Problem) => void;
  }

  let { problems, error, onretry, onopen }: Props = $props();

  // A problem in a definition opens it, and one in the presentation opens its
  // tab; one in another file (`project.json`) has nowhere to go.
  const openable = (problem: Problem) =>
    (problem.kind !== null && problem.id !== null) ||
    problem.path === PRESENTATION_FILE;
</script>

{#if error}
  <ErrorNotice {error} {onretry} />
{/if}
{#if problems.length === 0 && !error}
  <p class="none">No problems.</p>
{:else if problems.length > 0}
  <table>
    <thead>
      <tr><th>File</th><th>Field</th><th>Problem</th></tr>
    </thead>
    <tbody>
      {#each problems as problem, i (i)}
        <!-- The button in the first cell is the keyboard way in; its click
             bubbles to the row, which does the work. -->
        <tr
          class:openable={openable(problem)}
          onclick={openable(problem) ? () => onopen(problem) : undefined}
        >
          <td class="file">
            {#if openable(problem)}
              <button type="button" class="link">{problem.path}</button>
            {:else}
              <code>{problem.path}</code>
            {/if}
          </td>
          <td>
            {#if problem.field}<code>{problem.field}</code>{/if}
          </td>
          <td>{problem.message}</td>
        </tr>
      {/each}
    </tbody>
  </table>
{/if}

<style>
  table {
    width: 100%;
    border-collapse: collapse;
    font-size: var(--text-sm);
  }
  th {
    text-align: left;
    font-size: var(--text-xs);
    font-weight: 600;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--ink-muted);
  }
  th,
  td {
    padding: var(--space-1) var(--space-3) var(--space-1) 0;
    vertical-align: top;
    border-bottom: var(--rule-width) solid var(--rule);
  }
  code {
    font-size: var(--text-xs);
    overflow-wrap: anywhere;
  }
  .openable {
    cursor: pointer;
  }
  .openable:hover {
    background: var(--sunken);
  }
  .link {
    padding: 0;
    font: inherit;
    font-family: var(--font-mono);
    font-size: var(--text-xs);
    text-align: left;
    color: var(--accent);
    background: none;
    border: 0;
    cursor: pointer;
    text-decoration: underline;
    overflow-wrap: anywhere;
  }
  .none {
    margin: 0;
    font-size: var(--text-sm);
    color: var(--ink-muted);
  }
</style>
