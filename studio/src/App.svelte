<script lang="ts">
  import { onMount } from "svelte";
  import { project } from "./lib/state/project.svelte";
  import { theme } from "./lib/state/theme.svelte";
  import { watchTheme } from "./lib/theme";
  import Notice from "./lib/ui/Notice.svelte";
  import ErrorNotice from "./lib/workspace/ErrorNotice.svelte";
  import ProjectPicker from "./lib/workspace/ProjectPicker.svelte";
  import Workspace from "./lib/workspace/Workspace.svelte";

  $effect(() => watchTheme(theme.choice));
  onMount(() => project.start());
</script>

{#if project.phase === "workspace" && project.summary}
  <!-- Another project gets a fresh workspace, with its own tabs and layout. -->
  {#key project.summary.path}
    <Workspace summary={project.summary} />
  {/key}
{:else if project.phase === "picker"}
  <ProjectPicker />
{:else}
  <main>
    <h1>llgambits studio</h1>
    {#if project.phase === "failed" && project.startError}
      <ErrorNotice error={project.startError} onretry={() => project.start()} />
    {:else}
      <Notice>Connecting to the studio server...</Notice>
    {/if}
  </main>
{/if}

<style>
  main {
    max-width: 40rem;
    margin: 0 auto;
    padding: var(--space-6) var(--space-4);
  }
</style>
