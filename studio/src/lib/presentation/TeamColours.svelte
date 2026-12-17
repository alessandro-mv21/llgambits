<script lang="ts">
  import type { Team } from "../content/types";
  import ColourField from "./ColourField.svelte";

  interface Props {
    /** The colour of each team's ring on the board. */
    colours: Record<Team, string>;
    /** The designer chose a colour: the colours as they are now. */
    onchange: (colours: Record<Team, string>) => void;
  }

  let { colours, onchange }: Props = $props();
</script>

<div class="teams">
  <ColourField
    label="Player colour"
    value={colours.player}
    onchange={(player) => onchange({ ...colours, player })}
  />
  <ColourField
    label="Opponent colour"
    value={colours.opponent}
    onchange={(opponent) => onchange({ ...colours, opponent })}
  />
</div>

<style>
  .teams {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-4);
  }
</style>
