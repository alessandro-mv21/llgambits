<script lang="ts" module>
  /** What a press on the board does: select and move units, or paint cells. */
  export type Tool = "select" | "elevation" | "obstacle" | "zone";

  /** The highest elevation the tools paint; the keys 0 to 9 choose a value. */
  const MAX_ELEVATION = 9;

  /** The tools, in the order they are shown. */
  const TOOLS: { tool: Tool; label: string }[] = [
    { tool: "select", label: "Select" },
    { tool: "elevation", label: "Elevation" },
    { tool: "obstacle", label: "Obstacle" },
    { tool: "zone", label: "Zone" },
  ];
</script>

<script lang="ts">
  import ToggleButton from "../forms/widgets/ToggleButton.svelte";
  import Select from "../ui/Select.svelte";
  import TextField from "../ui/TextField.svelte";

  interface Props {
    /** The tool that is on; Escape on the board goes back to Select. */
    tool: Tool;
    /** The elevation the Elevation tool paints, from 0 to 9. */
    elevation: number;
    /** The id of the zone the Zone tool places; empty when the project has none. */
    zone: string;
    /** How many turns the placed zone lasts; null for one that stays. */
    turns: number | null;
    /** The zones of the project. */
    zones: { id: string; name: string }[];
    /** Size of the board in cells. */
    width: number;
    height: number;
    /** What the last resize dropped, in words; empty for nothing to say. */
    note?: string;
    /** The size fields were changed to a valid size. */
    onresize: (width: number, height: number) => void;
  }

  let {
    tool = $bindable(),
    elevation = $bindable(),
    zone = $bindable(),
    turns = $bindable(),
    zones,
    width,
    height,
    note = "",
    onresize,
  }: Props = $props();

  /** The whole number a field holds, or null when it holds anything else. */
  function whole(text: string, least: number): number | null {
    const value = Number(text);
    return text.trim() !== "" && Number.isInteger(value) && value >= least
      ? value
      : null;
  }

  function resized(event: Event, field: "width" | "height") {
    const input = event.currentTarget as HTMLInputElement;
    const value = whole(input.value, 1);
    if (value === null)
      input.value = String(field === "width" ? width : height);
    else
      onresize(
        field === "width" ? value : width,
        field === "height" ? value : height,
      );
  }

  function elevated(event: Event) {
    const input = event.currentTarget as HTMLInputElement;
    const value = whole(input.value, 0);
    if (value !== null && value <= MAX_ELEVATION) elevation = value;
    else input.value = String(elevation);
  }

  function lasted(event: Event) {
    const input = event.currentTarget as HTMLInputElement;
    const value = whole(input.value, 1);
    if (input.value.trim() === "" || value !== null) turns = value;
    else input.value = turns === null ? "" : String(turns);
  }
</script>

<div class="tools">
  <div class="row" role="group" aria-label="Tools">
    {#each TOOLS as item (item.tool)}
      <ToggleButton
        pressed={tool === item.tool}
        onclick={() => (tool = item.tool)}
      >
        {item.label}
      </ToggleButton>
    {/each}
  </div>

  <div class="row options">
    {#if tool === "elevation"}
      <TextField
        label="Elevation"
        type="number"
        min={0}
        max={MAX_ELEVATION}
        hint="Keys 0 to 9"
        value={String(elevation)}
        onchange={elevated}
      />
    {:else if tool === "zone"}
      {#if zones.length === 0}
        <p class="quiet">The project has no zones. Add one in the library.</p>
      {:else}
        <Select
          label="Zone"
          bind:value={zone}
          options={zones.map(({ id, name }) => ({ value: id, label: name }))}
        />
        <TextField
          label="Turns"
          type="number"
          min={1}
          hint="Empty: the zone stays"
          value={turns === null ? "" : String(turns)}
          onchange={lasted}
        />
      {/if}
    {/if}
    <div class="row size">
      <TextField
        label="Width"
        type="number"
        min={1}
        value={String(width)}
        onchange={(event) => resized(event, "width")}
      />
      <TextField
        label="Height"
        type="number"
        min={1}
        value={String(height)}
        onchange={(event) => resized(event, "height")}
      />
    </div>
  </div>
  {#if note}<p class="note" role="status">{note}</p>{/if}
</div>

<style>
  .tools {
    display: flex;
    flex-direction: column;
    gap: var(--space-2);
  }
  .row {
    display: flex;
    flex-wrap: wrap;
    align-items: flex-end;
    gap: var(--space-2) var(--space-3);
  }
  .options {
    justify-content: space-between;
  }
  .size {
    margin-left: auto;
  }
  .size :global(input) {
    width: 5rem;
  }
  p {
    margin: 0;
    font-size: var(--text-sm);
  }
  .quiet {
    color: var(--ink-muted);
  }
  .note {
    color: var(--ink-muted);
  }
</style>
