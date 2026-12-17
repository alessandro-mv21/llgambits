<script lang="ts">
  import { project } from "../state/project.svelte";
  import Badge from "./Badge.svelte";
  import type { Resolved } from "./rows";
  import Token from "./Token.svelte";
  import ZoneSwatch from "./ZoneSwatch.svelte";

  interface Props {
    /** The look to draw. */
    resolved: Resolved;
    /** The accessible name, such as "Iron Knight". */
    label: string;
  }

  let { resolved, label }: Props = $props();

  // A project is open whenever a look is shown; the ink stands in while it closes.
  const teamColours = $derived(
    project.summary?.team_colours ?? {
      player: "var(--ink)",
      opponent: "var(--ink)",
    },
  );
</script>

{#if resolved.kind === "token"}
  <Token look={resolved.look} team="player" {teamColours} size={40} {label} />
{:else if resolved.kind === "badge"}
  <span role="img" aria-label={label}><Badge look={resolved.look} /></span>
{:else}
  <ZoneSwatch look={resolved.look} size={40} {label} />
{/if}
