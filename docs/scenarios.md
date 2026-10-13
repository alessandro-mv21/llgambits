# Scenari come contenuti

**Implementato il 25 settembre 2026 (schema 1)** in `src/content/scenarios.py`
(modello e regole) e `src/content/scenario_files.py` (file). Casi di prova in
`tests/content/test_scenario_files.py`. Stesse convenzioni delle
[abilità](skills.md): stessa struttura di cartelle, stesse regole di
compatibilità e stesso formato degli errori.

## Cosa contiene uno scenario

Board con eventuali ostacoli, unità con squadra, posizione, statistiche, HP
iniziali e abilità possedute. Le abilità sono **richiamate per ID**, come una `ExtResource` di Godot:
la loro definizione resta nel proprio file. Un'abilità assegnata in uno scenario
deve quindi esistere nel catalogo quando la battaglia parte.

Uno scenario è una definizione immutabile (`ScenarioDef`): ogni battaglia avviata
da `start_battle` riceve unità nuove. Rigiocare lo stesso scenario riparte sempre
dallo stesso stato iniziale.

## File

| Cartella | Contenuto | Versionata |
|---|---|---|
| `content/scenarios/` | Scenari curati del progetto | Sì |
| `user/scenarios/` | Scenari creati o modificati dall'editor | No |

`content/scenarios/two_vs_two.json`, ridotto a due unità:

```json
{
  "schema": 1,
  "id": "two_vs_two",
  "name": "Close quarters",
  "board": {"width": 5, "height": 4, "obstacles": [{"x": 3, "y": 0}]},
  "units": [
    {
      "id": "pippo", "team": "player", "position": {"x": 1, "y": 1},
      "stats": {"max_hp": 100, "movement_range": 2, "attack": 20, "defence": 5, "speed": 100},
      "current_hp": 100, "skills": ["attack", "fireball", "heal_half"]
    },
    {
      "id": "paperina", "team": "opponent", "position": {"x": 2, "y": 1},
      "stats": {"max_hp": 100, "movement_range": 2, "attack": 20, "defence": 5, "speed": 100},
      "current_hp": 100, "skills": ["attack", "fireball", "heal_half"]
    }
  ]
}
```

| Campo | Regola |
|---|---|
| `schema`, `id`, `name` | Come per le abilità: `schema` 1, `id` uguale al nome del file |
| `description` | Facoltativo, `""` se assente; testo libero, per esempio cosa mette alla prova lo scenario |
| `board.width`, `board.height` | Interi ≥ 1 |
| `board.obstacles` | Facoltativo, `[]` se assente. Celle dentro la board, senza ripetizioni e senza unità sopra. Non si attraversano e non ci si ferma; non bloccano le abilità |
| `units` | Almeno un'unità per ciascuna delle due squadre |
| `units[].id` | `a-z`, `0-9`, `_`; unico nello scenario |
| `units[].team` | `player` oppure `opponent`; unità con la stessa squadra sono alleate |
| `units[].boss` | Facoltativo, `false` se assente. Una squadra con boss perde quando sono KO tutti i suoi boss; una squadra senza boss quando sono KO tutte le sue unità |
| `units[].position` | Dentro la board; una sola unità per cella |
| `units[].stats` | I campi di `UnitStats`, con le sue regole (per esempio `speed` > 0). `max_ap` è facoltativo, `DEFAULT_MAX_AP` (10) se assente, ≥ 0; ogni unità inizia la battaglia con `max_ap` punti azione. `ap_per_turn` è facoltativo, `DEFAULT_AP_PER_TURN` (1) se assente, ≥ 0: AP recuperati a inizio turno, senza superare `max_ap`. `fire_resistance`, `ice_resistance`, `lightning_resistance`, `wind_resistance` sono facoltativi, `0` se assenti, tra −100 e 100; vedi [Elementi](skills.md#elementi). `crit_chance` è facoltativo, `DEFAULT_CRIT_CHANCE` se assente, tra 0 e 100: probabilità % che un colpo diretto sia critico |
| `units[].current_hp` | Tra 1 e `max_hp`; se assente vale `max_hp` |
| `units[].skills` | ID di abilità del catalogo, senza ripetizioni; predefinito `[]` |
| `units[].passives` | ID di [passive](passives.md) del catalogo, senza ripetizioni; predefinito `[]` |
| `zones` | Facoltativo, `[]` se assente. Oggetti `{"position": {"x", "y"}, "zone": ID, "turns": N}`; `turns` è facoltativo, ≥ 1, `null` o assente per una zona che dura tutta la battaglia: celle dentro la board, non ostacoli, una zona per cella (anche sotto un'unità); `zone` è l'ID di una [zona](zones.md) del catalogo, senza effetti che richiedono una fonte |

L'ordine di `units` è l'ordine di visualizzazione e, a parità di tempo e
velocità, non conta: la timeline decide per ID.

## Errori

Stesso formato delle abilità: file, campo, motivo. Le regole tra campi sono
controllate da `scenario_problems`, usata sia dalla lettura dei file sia
dall'editor, per esempio:

```text
user/scenarios/duel.json: units[1].position: same cell as units[0]
user/scenarios/duel.json: board.obstacles[1]: same cell as board.obstacles[0]
user/scenarios/duel.json: units[0].position: (3, 0) is an obstacle
user/scenarios/duel.json: units[0].current_hp: must be between 1 and max_hp (10), got 11
user/scenarios/duel.json: units[1].skills[0]: unknown skill 'meteor'
user/scenarios/duel.json: units: units of both teams are needed
user/scenarios/duel.json: zones[0].zone: unknown zone 'lava'
```

Le abilità e le zone sconosciute sono controllate quando il catalogo è noto: leggendo il
catalogo del laboratorio e all'avvio della battaglia (`start_battle` solleva
`ScenarioError`). Se un'abilità usata viene eliminata, lo scenario resta nel
catalogo come file valido ma non si avvia finché non viene corretto; la
battaglia in corso non viene toccata.

## Nel laboratorio

La scheda **Scenarios** elenca gli scenari, li modifica come bozze e mostra
un'anteprima della griglia; il selettore *Click places* sceglie se un clic
sull'anteprima aggiunge o toglie un ostacolo (celle vuote) o una zona
(qualunque cella). *Try in battle* gioca la bozza così com'è, anche
senza salvarla; *Save to user/scenarios* la scrive su file. *Restart scenario*
nella scheda Battle rigioca lo scenario in corso rileggendo le abilità.

## Non ancora coperto

Il passo 2.2 chiede anche di "ripetere la stessa sequenza": salvare i comandi di
una partita e rigiocarli. Non è implementato; riguarda il consolidamento (2.6).
Anche i colori delle unità non fanno parte del formato: la GUI ne ricava uno
dall'ID dell'unità. Le squadre sono sempre due, con i nomi fissi "Player" e
"Opponent".
