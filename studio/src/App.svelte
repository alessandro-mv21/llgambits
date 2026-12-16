<script lang="ts">
  import Monitor from "@lucide/svelte/icons/monitor";
  import Moon from "@lucide/svelte/icons/moon";
  import Sun from "@lucide/svelte/icons/sun";
  import { api, unwrap } from "./lib/api/client";
  import {
    browserStorage,
    loadThemeChoice,
    saveThemeChoice,
    watchTheme,
  } from "./lib/theme";
  import type { ThemeChoice } from "./lib/theme";
  import Badge from "./lib/ui/Badge.svelte";
  import Button from "./lib/ui/Button.svelte";
  import Dialog from "./lib/ui/Dialog.svelte";
  import IconButton from "./lib/ui/IconButton.svelte";
  import Kbd from "./lib/ui/Kbd.svelte";
  import Notice from "./lib/ui/Notice.svelte";
  import Panel from "./lib/ui/Panel.svelte";
  import Select from "./lib/ui/Select.svelte";
  import Tabs from "./lib/ui/Tabs.svelte";
  import TextField from "./lib/ui/TextField.svelte";

  let choice: ThemeChoice = $state(loadThemeChoice(browserStorage()));
  $effect(() => {
    saveThemeChoice(browserStorage(), choice);
    return watchTheme(choice);
  });

  let name = $state("");
  let color = $state("amber");
  let tab = $state("one");
  let dialogOpen = $state(false);

  // A call that fails rejects with an ApiError; {:catch} below shows it.
  const health = unwrap(api.GET("/api/health"));
</script>

<main>
  <header>
    <h1>llgambits studio</h1>
    <div class="theme" role="group" aria-label="Theme">
      <IconButton
        icon={Monitor}
        label="Follow the system theme"
        onclick={() => (choice = "system")}
        aria-pressed={choice === "system"}
      />
      <IconButton
        icon={Sun}
        label="Light theme"
        onclick={() => (choice = "light")}
        aria-pressed={choice === "light"}
      />
      <IconButton
        icon={Moon}
        label="Dark theme"
        onclick={() => (choice = "dark")}
        aria-pressed={choice === "dark"}
      />
    </div>
  </header>

  <p>
    A placeholder page: the base components on the Notebook design system. Press <Kbd>
      Tab
    </Kbd> to see the focus rings.
  </p>

  <div class="grid">
    <Panel label="Buttons">
      <div class="row">
        <Button variant="primary">Primary</Button>
        <Button>Secondary</Button>
        <Button variant="quiet">Quiet</Button>
        <Button disabled disabledReason="Nothing to save yet.">Disabled</Button>
      </div>
      <div class="row">
        <Badge>neutral</Badge>
        <Badge tone="accent">accent</Badge>
        <Badge tone="info">info</Badge>
        <Badge tone="danger">danger</Badge>
        <Badge tone="positive">positive</Badge>
      </div>
    </Panel>

    <Panel label="Fields">
      <div class="column">
        <TextField
          label="Name"
          bind:value={name}
          hint="Shown in the project list."
        />
        <TextField
          label="Folder"
          value="projects/"
          error="The folder already exists."
        />
        <Select
          label="Colour"
          bind:value={color}
          options={[
            { value: "amber", label: "Amber" },
            { value: "blue", label: "Blue" },
          ]}
        />
      </div>
    </Panel>

    <Panel label="Tabs">
      <Tabs
        label="Sample tabs"
        bind:selected={tab}
        tabs={[
          { id: "one", label: "First" },
          { id: "two", label: "Second" },
          { id: "three", label: "Third" },
        ]}
      >
        {#snippet panel(id)}
          <p>
            Content of the {id} tab. Use the arrow keys to move between tabs.
          </p>
        {/snippet}
      </Tabs>
    </Panel>

    <Panel label="Messages">
      {#snippet actions()}
        <Button variant="quiet" onclick={() => (dialogOpen = true)}>
          Open dialog
        </Button>
      {/snippet}
      <div class="column">
        {#await health}
          <Notice>Asking the server...</Notice>
        {:then data}
          <Notice tone="positive">
            Server answered: {JSON.stringify(data)}
          </Notice>
        {:catch error}
          <Notice tone="danger">{error.message}</Notice>
        {/await}
        <Notice>Informational message.</Notice>
        <Notice tone="danger">Something went wrong.</Notice>
      </div>
    </Panel>
  </div>

  <Dialog bind:open={dialogOpen} title="Sample dialog">
    <p>Escape or the close button dismisses it; focus returns to the opener.</p>
    {#snippet actions()}
      <Button variant="primary" onclick={() => (dialogOpen = false)}>
        Done
      </Button>
    {/snippet}
  </Dialog>
</main>

<style>
  main {
    max-width: 64rem;
    margin: 0 auto;
    padding: var(--space-5) var(--space-4);
  }
  header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-bottom: var(--space-4);
  }
  header h1 {
    margin: 0;
  }
  .theme {
    display: flex;
    gap: var(--space-1);
  }
  .theme :global([aria-pressed="true"]) {
    background: var(--sunken);
    border-color: var(--border);
  }
  .grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(20rem, 1fr));
    gap: var(--space-4);
  }
  .row {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-2);
    margin-bottom: var(--space-3);
  }
  .column {
    display: flex;
    flex-direction: column;
    gap: var(--space-3);
  }
</style>
