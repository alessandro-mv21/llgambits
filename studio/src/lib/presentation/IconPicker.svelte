<script lang="ts">
  import Icon from "./Icon.svelte";
  import icons from "./icons.json";

  interface Props {
    /** What the field is for, as its group's name: "Icon". */
    label: string;
    /** The icon the look has; undefined for none. It may not be in the set. */
    value: string | undefined;
    /** The designer picked an icon: its name. */
    onpick: (name: string) => void;
  }

  let { label, value, onpick }: Props = $props();

  const names = Object.keys(icons);
  let query = $state("");
  const shown = $derived(
    names.filter((name) => name.includes(query.trim().toLowerCase())),
  );
</script>

<div class="picker" role="group" aria-label={label}>
  <input
    type="search"
    aria-label="Search {label.toLowerCase()}s"
    placeholder="Search icons"
    autocomplete="off"
    bind:value={query}
  />
  {#if shown.length > 0}
    <ul>
      {#each shown as name (name)}
        <li>
          <button
            type="button"
            aria-label={name}
            title={name}
            aria-pressed={name === value}
            onclick={() => onpick(name)}
          >
            <Icon {name} size={22} />
          </button>
        </li>
      {/each}
    </ul>
  {:else}
    <p class="none">No icon is called that.</p>
  {/if}
</div>

<style>
  .picker {
    display: flex;
    flex-direction: column;
    gap: var(--space-2);
  }
  input {
    min-height: 32px;
    padding: var(--space-1) var(--space-2);
    font: inherit;
    font-size: var(--text-sm);
    color: var(--ink);
    background: var(--surface);
    border: var(--rule-width) solid var(--border);
    border-radius: var(--radius-md);
  }
  ul {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-1);
    max-height: 9rem;
    margin: 0;
    padding: 0;
    overflow-y: auto;
    list-style: none;
  }
  button {
    display: flex;
    align-items: center;
    justify-content: center;
    width: 34px;
    height: 34px;
    padding: 0;
    color: var(--ink);
    cursor: pointer;
    background: var(--surface);
    border: var(--rule-width) solid var(--border);
    border-radius: var(--radius-sm);
  }
  button[aria-pressed="true"] {
    border: 2px solid var(--ink);
  }
  .none {
    margin: 0;
    font-size: var(--text-sm);
    color: var(--ink-muted);
  }
</style>
