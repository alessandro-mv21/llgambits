/** One shortcut of the studio. */
export interface Shortcut {
  /** The key combinations that do it, as written on a keyboard (alternatives, not a sequence). */
  keys: string[];
  /** What it does. */
  does: string;
}

/** The shortcuts of one part of the studio. */
export interface ShortcutGroup {
  title: string;
  /**
   * Where the keys work, when it is not everywhere: the end of a sentence that
   * starts "Where:", so a word that is not a name starts in lower case.
   */
  where?: string;
  shortcuts: Shortcut[];
}

/**
 * Every shortcut of the studio: the help overlay's list and the tables of
 * `docs/studio/shortcuts.md`, which `shortcuts-doc.test.ts` keeps in step with
 * this. A shortcut that works on the whole page is left alone by text fields:
 * what is typed there stays typed.
 */
export const SHORTCUT_GROUPS: ShortcutGroup[] = [
  {
    title: "Everywhere",
    shortcuts: [
      { keys: ["?"], does: "Show this list of shortcuts" },
      { keys: ["Ctrl+K", "Cmd+K"], does: "Open or close the command palette" },
      { keys: ["Esc"], does: "Close a dialog, the palette or this list" },
    ],
  },
  {
    title: "Playing a battle",
    where: "Play mode, outside text fields",
    shortcuts: [
      { keys: ["M"], does: "Choose Move, on a battle with a board" },
      { keys: ["1-9"], does: "Choose the skill of that number on the bar" },
      { keys: ["E"], does: "End the turn of the unit in turn" },
      { keys: ["Esc"], does: "Drop the choice made on the bar" },
      { keys: ["Arrows"], does: "Choose the facing, when the turn ends" },
      {
        keys: ["Enter"],
        does: "Keep the current facing; go on from a line of dialogue",
      },
      { keys: ["Space"], does: "Carry out the next command (Step)" },
      { keys: ["Z", "Backspace"], does: "Go back one command" },
      { keys: ["Any key", "Click"], does: "Cut short the animation going" },
    ],
  },
  {
    title: "Boards",
    where: "when a board has the focus",
    shortcuts: [
      { keys: ["Arrows"], does: "Move the cursor over the cells" },
      { keys: ["Enter", "Space"], does: "Click the cell under the cursor" },
      { keys: ["Esc"], does: "Give up a drag or a stroke" },
    ],
  },
  {
    title: "Scenario board",
    where: "Design mode, on a scenario",
    shortcuts: [
      { keys: ["Shift+Arrows"], does: "Turn the selected unit" },
      { keys: ["T"], does: "Switch the team of the selected unit" },
      { keys: ["0-9"], does: "Paint that elevation" },
      {
        keys: ["Esc"],
        does: "Put down what is picked up, or go back to Select",
      },
    ],
  },
  {
    title: "Editing",
    where: "Design mode",
    shortcuts: [
      { keys: ["Ctrl+Z", "Cmd+Z"], does: "Undo, in the editor" },
      {
        keys: ["Ctrl+Shift+Z", "Cmd+Shift+Z", "Ctrl+Y"],
        does: "Redo, in the editor",
      },
      { keys: ["Alt+W", "Option+W"], does: "Close the active tab" },
      {
        keys: ["Alt+Up", "Alt+Down"],
        does: "Move the focused entry of an editor up or down",
      },
    ],
  },
  {
    title: "Library",
    where: "Design mode, with the focus on the list",
    shortcuts: [
      { keys: ["Up", "Down"], does: "Move through the library" },
      {
        keys: ["Right", "Left"],
        does: "Open or close a group, or go in or out of it",
      },
      { keys: ["Home", "End"], does: "First or last entry" },
      { keys: ["Enter"], does: "Open the entry, or open or close the group" },
      { keys: ["Space"], does: "Select the entry without opening it" },
      { keys: ["F2"], does: "Rename the entry" },
      { keys: ["Delete"], does: "Delete the entry, after a confirmation" },
      { keys: ["Shift+F10", "Menu"], does: "Open the entry's menu" },
    ],
  },
  {
    title: "Tabs",
    where: "Design mode, with the focus on a tab",
    shortcuts: [
      { keys: ["Left", "Right", "Home", "End"], does: "Move between tabs" },
      { keys: ["Delete"], does: "Close the tab" },
    ],
  },
  {
    title: "Panels",
    where: "with the focus on a divider",
    shortcuts: [
      { keys: ["Arrows"], does: "Resize the panel" },
      { keys: ["Enter"], does: "Hide the panel, or show it again" },
    ],
  },
  {
    title: "Top bar",
    where: "with the focus on an accent square",
    shortcuts: [
      { keys: ["Arrows"], does: "Choose the previous or next accent" },
    ],
  },
  {
    title: "Command palette",
    where: "while it is open",
    shortcuts: [
      { keys: ["Up", "Down"], does: "Move through the results" },
      { keys: ["Enter"], does: "Run the chosen command" },
    ],
  },
];
