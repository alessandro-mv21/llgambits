<script lang="ts">
  import { asApiError, type ApiError } from "../api/client";
  import { project } from "../state/project.svelte";
  import Button from "../ui/Button.svelte";
  import ErrorNotice from "../workspace/ErrorNotice.svelte";
  import DeleteReplayDialog from "./DeleteReplayDialog.svelte";
  import {
    checkAllReplays,
    checkReplay,
    checkText,
    deleteReplay,
    listReplays,
    openReplay,
    type Check,
    type ChangesSource,
    type ReplayChecks,
    type ReplayInfo,
  } from "./replays";

  interface Props {
    /** The user asks for replay with changes on a replay. */
    onchanges: (source: ChangesSource) => void;
    /** A replay was opened as the battle of Play. */
    onplay?: () => void;
  }

  let { onchanges, onplay }: Props = $props();

  /** The replays, by name; null until the first answer. */
  let replays: ReplayInfo[] | null = $state(null);
  let checks: Record<string, ReplayChecks> = $state({});
  let listError: ApiError | null = $state(null);
  let error: ApiError | null = $state(null);
  /** Whether checks are running. */
  let checking = $state(false);
  let deleting: string | null = $state(null);
  let call = 0;
  /** Counts the states of the contents that checks were asked for. */
  let epoch = 0;

  async function load() {
    const mine = ++call;
    try {
      const found = await listReplays();
      if (mine !== call) return;
      replays = found;
      listError = null;
    } catch (failure) {
      if (mine === call) listError = asApiError(failure);
    }
  }

  // The checks answer for one state of the contents: an edit makes them old.
  $effect(() => {
    void project.summary?.revision;
    epoch++;
    checks = {};
    checking = false;
    void load();
  });

  /** Runs an action; a failure of it is shown. */
  async function attempt(action: () => Promise<void>) {
    error = null;
    try {
      await action();
    } catch (failure) {
      error = asApiError(failure);
    }
  }

  async function check(name: string) {
    const mine = epoch;
    checking = true;
    await attempt(async () => {
      const got = await checkReplay(name);
      if (mine === epoch) checks[name] = got;
    });
    if (mine === epoch) checking = false;
  }

  async function checkAll() {
    const mine = epoch;
    checking = true;
    await attempt(async () => {
      const all = await checkAllReplays();
      if (mine === epoch) {
        checks = Object.fromEntries(all.map((one) => [one.name, one]));
      }
    });
    if (mine === epoch) checking = false;
  }

  async function open(name: string) {
    await attempt(async () => {
      await openReplay(name);
      onplay?.();
    });
  }

  async function remove(name: string) {
    await attempt(async () => {
      await deleteReplay(name);
      delete checks[name];
      await load();
    });
  }

  const resultOf = (info: ReplayInfo) =>
    info.outcome === null
      ? "Not ended"
      : info.outcome.result.charAt(0).toUpperCase() +
        info.outcome.result.slice(1);
</script>

{#snippet result(name: string, got: Check | undefined, current: boolean)}
  {#if got}
    {checkText(got)}
    {#if current && got.status === "diverges"}
      <Button variant="quiet" onclick={() => onchanges({ replay: name })}>
        Replay with changes
      </Button>
    {/if}
  {/if}
{/snippet}

{#if listError}
  <ErrorNotice error={listError} onretry={() => void load()} />
{/if}
{#if error}
  <ErrorNotice {error} ondismiss={() => (error = null)} />
{/if}
{#if replays !== null && replays.length === 0}
  <p class="none">No replays yet. Save one from a battle in Play.</p>
{:else if replays !== null}
  <div class="bar">
    <Button disabled={checking} onclick={() => void checkAll()}>
      Check all
    </Button>
  </div>
  <table>
    <thead>
      <tr>
        <th>Name</th>
        <th>Scenario</th>
        <th>Seed</th>
        <th>Commands</th>
        <th>Outcome</th>
        <th>Own content</th>
        <th>Current content</th>
        <th></th>
      </tr>
    </thead>
    <tbody>
      {#each replays as info (info.name)}
        <tr>
          <td><code>{info.name}</code></td>
          {#if info.problem !== null}
            <td colspan="6" class="problem">{info.problem}</td>
          {:else}
            <td>{info.scenario_name ?? info.scenario}</td>
            <td>{info.seed}</td>
            <td>{info.commands}</td>
            <td>{resultOf(info)}</td>
            <td>{@render result(info.name, checks[info.name]?.own, false)}</td>
            <td>
              {@render result(info.name, checks[info.name]?.current, true)}
            </td>
          {/if}
          <td class="actions">
            {#if info.problem === null}
              <Button
                variant="quiet"
                aria-label="Open {info.name}"
                onclick={() => void open(info.name)}
              >
                Open
              </Button>
              <Button
                variant="quiet"
                aria-label="Check {info.name}"
                disabled={checking}
                onclick={() => void check(info.name)}
              >
                Check
              </Button>
            {/if}
            <Button
              variant="quiet"
              aria-label="Delete {info.name}"
              onclick={() => (deleting = info.name)}
            >
              Delete
            </Button>
          </td>
        </tr>
      {/each}
    </tbody>
  </table>
{/if}

{#if deleting !== null}
  {@const name = deleting}
  <DeleteReplayDialog
    {name}
    onconfirm={() => void remove(name)}
    onclose={() => (deleting = null)}
  />
{/if}

<style>
  .bar {
    margin-bottom: var(--space-2);
  }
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
    vertical-align: middle;
    border-bottom: var(--rule-width) solid var(--rule);
  }
  .problem {
    color: var(--danger);
  }
  .actions {
    text-align: right;
    white-space: nowrap;
  }
  .none {
    margin: 0;
    font-size: var(--text-sm);
    color: var(--ink-muted);
  }
</style>
