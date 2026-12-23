<script lang="ts">
  import Dialog from "../ui/Dialog.svelte";
  import Kbd from "../ui/Kbd.svelte";
  import { SHORTCUT_GROUPS } from "./shortcuts";

  interface Props {
    open: boolean;
  }

  let { open = $bindable() }: Props = $props();
</script>

<Dialog bind:open title="Keyboard shortcuts" wide>
  <div class="groups">
    {#each SHORTCUT_GROUPS as group, i (group.title)}
      <section aria-labelledby="help-group-{i}">
        <h3 id="help-group-{i}">{group.title}</h3>
        {#if group.where}<p class="where">Where: {group.where}</p>{/if}
        <dl>
          {#each group.shortcuts as shortcut (shortcut.does)}
            <dt>
              {#each shortcut.keys as keys, i (keys)}
                {#if i > 0}<span class="or"> or </span>{/if}<Kbd>{keys}</Kbd>
              {/each}
            </dt>
            <dd>{shortcut.does}</dd>
          {/each}
        </dl>
      </section>
    {/each}
  </div>
</Dialog>

<style>
  .groups {
    max-height: 70vh;
    overflow: auto;
    column-gap: var(--space-5);
    columns: 2 20rem;
  }
  section {
    margin-bottom: var(--space-3);
    break-inside: avoid;
  }
  h3 {
    margin: 0;
    font-size: var(--text-md);
  }
  .where {
    margin: 0;
    font-size: var(--text-xs);
    color: var(--ink-muted);
  }
  dl {
    display: grid;
    grid-template-columns: max-content 1fr;
    gap: var(--space-1) var(--space-3);
    margin: var(--space-1) 0 0;
    font-size: var(--text-sm);
  }
  dt {
    text-align: right;
  }
  dd {
    margin: 0;
  }
  .or {
    font-size: var(--text-xs);
    color: var(--ink-muted);
  }
</style>
