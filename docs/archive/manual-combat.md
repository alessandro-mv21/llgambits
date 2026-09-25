# Storico — Round 1 manual combat lab

> Archiviato il 25 settembre 2026. Regole v2 e frontend di un altro prototipo;
> non sono le regole correnti. Vedi la [documentazione corrente](../README.md).

Scope: manual control of **both** teams. No AI, gambits, LLM, automatic turns,
terrain, critical hits, stackable statuses or deployment service in this round.

Planned extensions, not yet implemented: [positioning and combo roadmap](mechanics-roadmap.md).
The roadmap does not change the v2 rules described below.

## Rules (v2: initiative and typed ability assets)

- Demo: 6×6, three units per side, asymmetric roles but mirrored teams.
- Each activation permits one move and one combat action, in either order.
  Neither ends the activation automatically: use **Fine turno**.
- The initial due time and recovery are `ceil(1000 / effective_speed)`, minimum 1.
  Pick the earliest due time, then higher speed, then lexicographic unit ID.
  Fast units act more often; there are no fixed rounds. Preview includes status
  expiry and assumes everyone ends their turn without new actions or KO.
- Movement uses orthogonal BFS and cannot cross living units. KO units remain
  in the unit registry for analysis but vacate their cell and the timeline.
- Damage is deterministic. Attack range uses Manhattan distance. No line of sight
  in v2: ranged attacks can pass over other units. No movement penalties.
- One mana regenerates at the start of each subsequent activation, up to max.
- Everyone has the skills below. Roles currently differ through stats only.

| Action | Effect | Range | Mana | Cooldown |
|---|---|---|---|---|
| Attack | ATK damage | Unit's attack range | 0 | 0 |
| Power strike | 2 × ATK damage | 1 | 2 | 2 |
| Firebolt | ATK damage | 3 | 2 | 1 |
| Heal | 2 × ATK healing, capped at max HP; living ally or self | 2 | 3 | 2 |
| Guard | Half incoming damage, floor, minimum 1; until next own activation | Self | 0 | 0 |
| Haste | ×2 effective speed, next 2 target arrivals | Ally/self, 3 | 2 | 2 |
| Slow | ×½ effective speed, next 2 target arrivals | Enemy, 3 | 2 | 2 |
| Disrupt | Add 40 ticks to target's next activation | Enemy, 3 | 2 | 1 |

Tempo modifiers replace/refresh each other, never stack. They expire at the
second affected arrival, before the target acts. Changing speed preserves
elapsed waiting progress; a ready unit stays ready. Disrupt can postpone even
a ready unit. The active actor is pinned until explicit end turn.

Cooldown N means unavailable for the next N **caster activations**. Internally
store N+1 on cast and decrement at activation start. UI displays the remaining
activation boundaries until ready. Guard protects against every hit, not only
the first. Healing does not revive. Eliminating the last opponent ends combat
immediately; every further action, including end turn, is rejected.

## Architecture

See [architecture.md](architecture.md) for the learning guide, source references,
design tradeoffs, module map and worked timing examples.

The Python action → effect pipeline remains the reference engine. `manual.py`
exposes JSON commands and snapshots. Events carry sequence index, activation,
simulation time and discriminated JSON payloads, including damage/healing and KO.
Validation happens before mutation; illegal input changes nothing.

`web/engine.js` is a deliberately small **browser adapter**, not an alternative
game design. It enables offline play in a chat or a standalone HTML without a
Python server. `scripts/build_web.py` embeds the same demo JSON and Python skill
definitions into `web/index.html`. Browser code has no dependencies or network
calls. Do not hand-edit generated `web/index.html`.

Changing a rule requires updating both engines and passing parity tests.
The parity test compares every snapshot **and full event stream** over eight
seeded command sequences plus one battle through victory. It checks replay,
undo and atomic rejection. Random command generation exists only in tests;
the production UI never chooses or submits inputs for units automatically.

## Play, inspect and reproduce

Open `web/index.html` in a browser, including offline. Or serve the repo with
`python -m http.server 8000` and open `/web/` (local testing only).
The in-chat preview uses the exact same built UI and browser engine. It is not
a public deployment of this private repository.

Choose an action, tap a highlighted cell/unit, review the damage preview and
confirm. Use end turn to hand control to the next unit, even on the other team.
Inspect stats, timeline, paginated events and the full JSON snapshot.

The debug panel can undo one accepted input, reset (with confirmation), or
export/import `{version:2, scenario:"manual-demo-v2", commands:[...]}`. Replay
rebuilds from the initial scenario and swaps state only if every input is valid.
It cannot partially corrupt a live battle. Undo works after victory too.

Local storage is best-effort; some embedded chat sandboxes block it. Copy the
replay JSON before leaving to preserve a playtest. No server/cloud game save.
Replay is deterministic under these version-2 rules; v1 imports are rejected.
Old local v1 saves are not deleted. Bump the version/scenario
when changing rules or starting data. Limit imports to 10,000 commands.

## Checks

```sh
uv run pytest
uv run python -m scripts.build_web
node tests/ui_smoke.cjs
# Dependency-free engine tests (Node needed for parity):
python -m unittest discover -s tests -p 'test_*.py' -v
```

`tests/ui_smoke.cjs` checks event handlers with a minimal DOM substitute; it is
not a real-browser layout test. Manual phone/desktop layout QA is still needed
where a browser is available. The implementation environment ran Python 3.12
and Node 24; Python 3.14/uv and the full pytest/ruff suite require the project's
development environment.
