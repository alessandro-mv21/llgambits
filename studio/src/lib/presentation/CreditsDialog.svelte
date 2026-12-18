<script lang="ts">
  import Dialog from "../ui/Dialog.svelte";
  import icons from "./icons.json";

  interface Props {
    /** Called once the dialog has closed. */
    onclose: () => void;
  }

  let { onclose }: Props = $props();

  let open = $state(true);

  const set: Record<string, { author: string }> = icons;

  /** "crossed-swords" as "Crossed swords". */
  const title = (name: string) =>
    name.charAt(0).toUpperCase() + name.slice(1).replaceAll("-", " ");

  /** "carl-olsen" as "Carl Olsen": the name of an author, from the slug the set gives. */
  const authorName = (slug: string) =>
    slug
      .split("-")
      .map((word) => word.charAt(0).toUpperCase() + word.slice(1))
      .join(" ");

  // The authors in alphabetical order, each with the icons they made.
  const madeBy: Record<string, string[]> = {};
  for (const name of Object.keys(set)) {
    (madeBy[authorName(set[name].author)] ??= []).push(title(name));
  }
  const authors = Object.entries(madeBy).sort(([a], [b]) => a.localeCompare(b));
</script>

<Dialog bind:open title="Credits" {onclose}>
  <p>
    The icons come from <a href="https://game-icons.net">game-icons.net</a>,
    under the
    <a href="https://creativecommons.org/licenses/by/3.0/">CC BY 3.0</a>
    licence. They are drawn in the colour of the text around them. The authors:
  </p>
  <dl>
    {#each authors as [author, made] (author)}
      <dt>{author}</dt>
      <dd>
        {made.length}
        {made.length === 1 ? "icon" : "icons"}: {made.join(", ")}
      </dd>
    {/each}
  </dl>
</Dialog>

<style>
  p {
    margin: 0 0 var(--space-3);
    font-size: var(--text-sm);
  }
  dl {
    margin: 0;
    max-height: 50vh;
    overflow-y: auto;
    font-size: var(--text-sm);
  }
  dt {
    font-weight: 600;
  }
  dd {
    margin: 0 0 var(--space-2);
    color: var(--ink-muted);
  }
</style>
