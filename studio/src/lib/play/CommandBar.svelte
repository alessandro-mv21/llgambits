<script lang="ts">
  import Kbd from "../ui/Kbd.svelte";
  import Button from "../ui/Button.svelte";
  import { dialogIsOpen, isEditable } from "../ui/keys";
  import type { BattleCommand, LegalCommands } from "./battle.svelte";
  import FacingPicker from "./FacingPicker.svelte";
  import { isAimless, type Choice } from "./targeting";

  interface Props {
    /** What the unit in turn can do, as the server lists it. */
    commands: LegalCommands;
    /** Id of the unit in turn, who carries out what is chosen. */
    unit: string;
    /** Whether the battle has a grid: only then a unit can move. */
    grid: boolean;
    /** What is chosen now; the bar shows it as pressed. */
    choice: Choice | null;
    /** The user chooses a command, or drops the choice (`null`). */
    onchoose: (choice: Choice | null) => void;
    /** A command is ready to be carried out. */
    oncommand: (command: BattleCommand) => void;
  }

  let { commands, unit, grid, choice, onchoose, oncommand }: Props = $props();

  /** The keys 1 to 9 reach the first nine skills. */
  const SKILL_KEYS = 9;

  const canMove = $derived(commands.moves.length > 0);
  const canEnd = $derived(commands.end_turn.length > 0);
  const chosenSkill = $derived(
    choice?.kind === "skill"
      ? commands.skills.find((skill) => skill.skill === choice.skill)
      : undefined,
  );
  const hint = $derived(
    choice?.kind === "move"
      ? "Choose a cell to move to"
      : chosenSkill
        ? isAimless(commands, choice)
          ? `${chosenSkill.name} has nothing to aim`
          : `Aim ${chosenSkill.name}`
        : choice?.kind === "facing"
          ? "Choose the facing to end the turn with"
          : null,
  );

  function chooseMove() {
    if (canMove) onchoose({ kind: "move" });
  }

  function chooseSkill(index: number) {
    const skill = commands.skills[index];
    if (skill && skill.problem === null) {
      onchoose({ kind: "skill", skill: skill.skill });
    }
  }

  function endTurn() {
    if (!canEnd) return;
    if (commands.end_turn.length > 1) {
      onchoose({ kind: "facing" });
    } else {
      oncommand({ type: "end_turn", unit, facing: commands.end_turn[0] });
    }
  }

  function onkeydown(event: KeyboardEvent) {
    if (
      event.defaultPrevented ||
      event.altKey ||
      event.ctrlKey ||
      event.metaKey ||
      dialogIsOpen() ||
      isEditable(event.target)
    )
      return;
    const key = event.key.toLowerCase();
    if (key === "escape") {
      if (choice === null) return;
      event.preventDefault();
      onchoose(null);
    } else if (key === "m" && grid) {
      chooseMove();
    } else if (key === "e") {
      endTurn();
    } else if (/^[1-9]$/.test(key)) {
      chooseSkill(Number(key) - 1);
    }
  }
</script>

<svelte:window {onkeydown} />

<div class="bar" role="toolbar" aria-label="Unit commands">
  {#if grid}
    <Button
      aria-pressed={choice?.kind === "move"}
      aria-keyshortcuts="M"
      disabled={!canMove}
      disabledReason="Nowhere to go"
      onclick={chooseMove}
    >
      Move <Kbd>M</Kbd>
    </Button>
  {/if}
  {#each commands.skills as skill, i (skill.skill)}
    <Button
      aria-pressed={choice?.kind === "skill" && choice.skill === skill.skill}
      aria-keyshortcuts={i < SKILL_KEYS ? String(i + 1) : undefined}
      disabled={skill.problem !== null}
      disabledReason={skill.problem ?? undefined}
      title={[skill.summary, skill.description].filter(Boolean).join(" ") ||
        undefined}
      onclick={() => chooseSkill(i)}
    >
      {skill.name}
      {#if i < SKILL_KEYS}<Kbd>{i + 1}</Kbd>{/if}
    </Button>
  {/each}
  <Button
    aria-pressed={choice?.kind === "facing"}
    aria-keyshortcuts="E"
    disabled={!canEnd}
    disabledReason="The turn cannot end now"
    onclick={endTurn}
  >
    End turn <Kbd>E</Kbd>
  </Button>
  {#if chosenSkill && isAimless(commands, choice)}
    <Button
      variant="primary"
      onclick={() =>
        oncommand({ type: "skill", unit, skill: chosenSkill.skill })}
    >
      Use {chosenSkill.name}
    </Button>
  {/if}
  {#if choice?.kind === "facing"}
    <FacingPicker
      facings={commands.end_turn.flatMap((facing) => (facing ? [facing] : []))}
      onpick={(facing) => oncommand({ type: "end_turn", unit, facing })}
    />
  {/if}
  {#if hint}
    <span class="hint">{hint} <Kbd>Esc</Kbd> to cancel</span>
  {/if}
</div>

<style>
  .bar {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: var(--space-2);
    padding: var(--space-2) var(--space-3);
  }
  .hint {
    font-size: var(--text-sm);
    color: var(--ink-muted);
  }
</style>
