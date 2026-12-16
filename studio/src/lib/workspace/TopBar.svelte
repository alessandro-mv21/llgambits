<script lang="ts">
  import Search from "@lucide/svelte/icons/search";
  import Monitor from "@lucide/svelte/icons/monitor";
  import Moon from "@lucide/svelte/icons/moon";
  import Sun from "@lucide/svelte/icons/sun";
  import { theme } from "../state/theme.svelte";
  import Button from "../ui/Button.svelte";
  import IconButton from "../ui/IconButton.svelte";
  import Kbd from "../ui/Kbd.svelte";

  interface Props {
    projectName: string;
    onpalette: () => void;
    onclose: () => void;
  }

  let { projectName, onpalette, onclose }: Props = $props();

  const mac =
    typeof navigator !== "undefined" && /Mac/i.test(navigator.platform);
</script>

<header>
  <h1>{projectName}</h1>
  <div class="mode" role="group" aria-label="Mode">
    <Button variant="quiet" aria-pressed="true">Design</Button>
    <Button
      variant="quiet"
      disabled
      disabledReason="Play mode comes in a later version"
      aria-pressed="false"
    >
      Play
    </Button>
  </div>
  <div class="spacer"></div>
  <Button variant="quiet" onclick={onpalette}>
    <Search size={16} aria-hidden="true" />
    Commands
    <Kbd>{mac ? "Cmd+K" : "Ctrl+K"}</Kbd>
  </Button>
  <div class="theme" role="group" aria-label="Theme">
    <IconButton
      icon={Monitor}
      label="Follow the system theme"
      onclick={() => theme.set("system")}
      aria-pressed={theme.choice === "system"}
    />
    <IconButton
      icon={Sun}
      label="Light theme"
      onclick={() => theme.set("light")}
      aria-pressed={theme.choice === "light"}
    />
    <IconButton
      icon={Moon}
      label="Dark theme"
      onclick={() => theme.set("dark")}
      aria-pressed={theme.choice === "dark"}
    />
  </div>
  <Button variant="quiet" onclick={onclose}>Close project</Button>
</header>

<style>
  header {
    display: flex;
    align-items: center;
    gap: var(--space-3);
    padding: var(--space-1) var(--space-3);
    border-bottom: var(--rule-width) solid var(--rule);
  }
  h1 {
    margin: 0;
    font-size: var(--text-lg);
  }
  .mode,
  .theme {
    display: flex;
    gap: var(--space-1);
  }
  .spacer {
    flex: 1;
  }
  .mode :global([aria-pressed="true"]),
  .theme :global([aria-pressed="true"]) {
    background: var(--sunken);
    border-color: var(--border);
  }
</style>
