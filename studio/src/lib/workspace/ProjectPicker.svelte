<script lang="ts">
  import { onMount } from "svelte";
  import { api, asApiError, unwrap, type ApiError } from "../api/client";
  import { project, type ProjectList } from "../state/project.svelte";
  import Button from "../ui/Button.svelte";
  import Notice from "../ui/Notice.svelte";
  import ErrorNotice from "./ErrorNotice.svelte";
  import ProjectAction from "./ProjectAction.svelte";

  let list: ProjectList | null = $state(null);
  let listError: ApiError | null = $state(null);
  // Which list a failed open came from, to show the error under it.
  let openError: { section: "recent" | "folder"; error: ApiError } | null =
    $state(null);
  let opening: string | null = $state(null);
  // Why reopening the forgotten project failed, shown under its notice.
  let reopenError: ApiError | null = $state(null);

  async function reopen(path: string) {
    reopenError = null;
    opening = path;
    try {
      await project.openFolder(path);
    } catch (error) {
      reopenError = asApiError(error);
    } finally {
      opening = null;
    }
  }

  async function load() {
    listError = null;
    try {
      list = await unwrap(api.GET("/api/projects"));
    } catch (error) {
      listError = asApiError(error);
    }
  }
  onMount(load);

  async function open(path: string, section: "recent" | "folder") {
    opening = path;
    openError = null;
    try {
      await project.openFolder(path);
    } catch (error) {
      openError = { section, error: asApiError(error) };
    } finally {
      opening = null;
    }
  }
</script>

{#snippet projects(
  title: string,
  section: "recent" | "folder",
  items: { name: string; path: string }[],
)}
  <section class="listing">
    <h2>{title}</h2>
    <ul>
      {#each items as item (item.path)}
        <li>
          <div class="who">
            <span class="name">{item.name}</span>
            <span class="path">{item.path}</span>
          </div>
          <Button
            disabled={opening !== null}
            onclick={() => open(item.path, section)}
            aria-label="Open {item.name}"
          >
            {opening === item.path ? "Opening..." : "Open"}
          </Button>
        </li>
      {/each}
    </ul>
    {#if openError?.section === section}
      <ErrorNotice error={openError.error} />
    {/if}
  </section>
{/snippet}

<main>
  <h1>llgambits studio</h1>
  {#if project.forgotten}
    {@const forgotten = project.forgotten}
    <div class="forgotten">
      <Notice tone="danger">
        <p>The server has no project open (it may have restarted).</p>
        <Button
          disabled={opening !== null}
          onclick={() => reopen(forgotten.path)}
        >
          {opening === forgotten.path
            ? "Opening..."
            : `Reopen ${forgotten.name}`}
        </Button>
      </Notice>
      {#if reopenError}
        <ErrorNotice error={reopenError} />
      {/if}
    </div>
  {/if}
  <p class="lead">Open a project, or start a new one.</p>

  {#if listError}
    <ErrorNotice error={listError} onretry={load} />
  {:else if list === null}
    <Notice>Looking for projects...</Notice>
  {:else}
    {#if list.recent.length > 0}
      {@render projects("Recent projects", "recent", list.recent)}
    {/if}
    {#if list.projects.length > 0}
      {@render projects("In the projects folder", "folder", list.projects)}
    {/if}
    {#if list.recent.length === 0 && list.projects.length === 0}
      <p class="empty">
        No projects yet. Start one below, or copy the example to look around.
      </p>
    {/if}
  {/if}

  <div class="actions">
    <ProjectAction
      title="New project"
      description="An empty project in the projects folder."
      label="Name"
      placeholder="My project"
      submit="Create"
      run={(name) => project.create(name)}
    />
    <ProjectAction
      title="Copy the example"
      description="A finished project to explore, copied so you can change it."
      label="Name"
      placeholder="My copy"
      submit="Copy"
      run={(name) => project.copyExample(name)}
    />
    <ProjectAction
      title="Open a folder"
      description="Any project folder on this computer."
      label="Folder path"
      placeholder="/home/you/projects/my-project"
      submit="Open"
      run={(path) => project.openFolder(path)}
    />
  </div>

  {#if list}
    <p class="where">Projects folder: <code>{list.projects_dir}</code></p>
  {/if}
</main>

<style>
  main {
    max-width: 56rem;
    margin: 0 auto;
    padding: var(--space-6) var(--space-4);
  }
  .forgotten {
    display: grid;
    gap: var(--space-2);
    margin-bottom: var(--space-4);
  }
  .forgotten p {
    margin: 0 0 var(--space-2);
  }
  .lead {
    color: var(--ink-muted);
  }
  .listing {
    margin-bottom: var(--space-5);
  }
  .listing h2 {
    font-size: var(--text-xs);
    font-family: var(--font-sans);
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--ink-muted);
  }
  ul {
    margin: 0 0 var(--space-3);
    padding: 0;
    list-style: none;
    border: var(--rule-width) solid var(--rule);
    border-radius: var(--radius-md);
    background: var(--surface);
  }
  li {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: var(--space-3);
    padding: var(--space-2) var(--space-3);
  }
  li + li {
    border-top: var(--rule-width) solid var(--rule);
  }
  .who {
    display: flex;
    flex-direction: column;
    min-width: 0;
  }
  .name {
    font-weight: 600;
  }
  .path {
    font-family: var(--font-mono);
    font-size: var(--text-xs);
    color: var(--ink-muted);
    overflow-wrap: anywhere;
  }
  .empty {
    color: var(--ink-muted);
  }
  .actions {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(16rem, 1fr));
    gap: var(--space-4);
    margin-top: var(--space-5);
  }
  .where {
    margin-top: var(--space-5);
    font-size: var(--text-xs);
    color: var(--ink-muted);
  }
</style>
