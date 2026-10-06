# Architettura del checkout attuale

Stato verificato il 25 settembre 2026. Per i nuovi contratti vedere
[abilità](skills.md) e [meccaniche](mechanics-roadmap.md), entrambe proposte.

## Percorso di un comando

```text
CLI / controller oppure click NiceGUI
  → Command
  → execute_command: validate → resolve
  → apply_effects: applica effetto → figli ed eventi
  → stato aggiornato + eventi per l'interfaccia
```

| Parte | Responsabilità attuale |
|---|---|
| `src/sim/board.py` | Geometria, distanza Manhattan, celle raggiungibili e percorso più corto |
| `src/sim/unit.py`, `state.py` | Statistiche, HP/posizioni, turno e tempi pianificati |
| `src/sim/skills.py` | Definizioni delle abilità (dati) |
| `src/sim/modifiers.py` | Statistiche modificabili e calcolo del valore effettivo (`apply_modifiers`) |
| `src/sim/statuses.py` | Definizioni degli stati (`StatusDef`) e loro istanze sulle unità (`Status`) |
| `src/sim/zones.py` | Definizioni delle zone (`ZoneDef`) e loro istanze sulle celle (`Zone`) |
| `src/sim/targeting.py` | Destinazioni e bersagli possibili, senza risorse del turno |
| `src/sim/commands.py` | Legalità dei comandi e costruzione degli effetti |
| `src/sim/damage.py` | Calcolo puro del danno, usato da `DamageEffect` |
| `src/sim/effects.py` | Mutazioni e conseguenze; `apply` restituisce `(effects, events)` |
| `src/sim/events.py` | Fatti osservabili: movimento, danno, KO, fine turno |
| `src/sim/battle.py` | Creazione stato, esecuzione azioni/coda, orchestrazione controller |
| `src/sim/timeline.py` | Ritardi, scelta del prossimo attore e anteprima |
| `src/sim/controller.py` | Scelta dell'azione; controller umano con input iniettato |
| `src/content/files.py` | Regole comuni dei file di contenuto: errori con campo, ID uguale al nome, catalogo su due cartelle |
| `src/content/skill_files.py` | Formato dei file delle abilità (`content/skills/`, `user/skills/`) e degli oggetti effetto |
| `src/content/status_files.py` | Formato dei file degli stati (`content/statuses/`, `user/statuses/`) |
| `src/content/zone_files.py` | Formato dei file delle zone (`content/zones/`, `user/zones/`) |
| `src/content/scenarios.py` | Modello degli scenari (`ScenarioDef`), loro regole e avvio della battaglia |
| `src/content/scenario_files.py` | Formato dei file degli scenari (`content/scenarios/`, `user/scenarios/`) |
| `src/sim/testing.py` | `create_test_unit` e una skill `ATTACK` per i test |
| `src/describe.py` | Descrizioni in inglese di eventi e skill generate dai dati, comuni a CLI e GUI |
| `src/cli/cli.py` | Input, introduzione generata dai dati (`render_intro`) e griglia ASCII (`render_state`) |
| `src/gui/session.py` | Sessione, storico, reset e protezione dai click obsoleti |
| `src/gui/view.py`, `widgets.py`, `presentation.py` | Pannelli, widget di base e descrizioni leggibili |
| `src/gui/draft_editor.py`, `effect_list.py`, `scenario_editor.py`, `skill_editor.py`, `status_editor.py` | Schede Scenarios, Skills e Statuses: base comune degli editor, liste di effetti e form specifici |

`Battle.run()` è un generatore sincrono che guida i controller e restituisce gli
eventi di un'azione alla volta. La GUI riceve invece i click nel proprio ciclo
e chiama `DebugSession.execute()`. Non aspetta input dal terminale.

## Contratti esistenti da preservare

- `Command.validate` non modifica lo stato; un input illegale solleva
  `IllegalCommandError`. `resolve` costruisce gli effetti.
- I figli di un effetto vengono applicati immediatamente dopo il genitore,
  prima dei suoi fratelli, nell'ordine restituito. Il limite è 1000 effetti
  per azione e serve a diagnosticare cicli.
- Un evento racconta un fatto; non è un comando da ripassare al motore per
  provocare altre mutazioni. Le conseguenze sono effetti figli.
- Spostamento e consumo del movimento sono effetti distinti. Lo stesso vale
  per danno e consumo dell'azione. Un movimento è un `MoveEffect` per ogni
  cella del percorso, seguito da un solo `SpendMoveEffect`: un'unità KO a metà
  strada non si muove più e si ferma lì.
- Controller e widget non appartengono a `BattleState`.

## Limiti attuali rilevanti per le estensioni

`execute_command` non è una transazione con rollback: un errore durante gli
effetti può lasciare mutazioni parziali. Il limite della coda non annulla quanto
applicato. Validazione anticipata dei comandi e delle definizioni sarà essenziale;
gli errori del motore non vanno trattati come normali input illegali.

La GUI blocca comandi dopo la fine della battaglia; `Battle.run` verifica la
sconfitta tra azioni. `execute_command` da solo non impone questo controllo.
La gestione uniforme dell'esito, del KO dell'attore e dell'eventuale doppio KO
va definita prima degli effetti periodici e delle reazioni.

`reachable_destinations` e `UseSkillCommand.targets_in_range` calcolano opzioni geometriche/bersagli;
non esprimono da sole tutta la legalità del comando, incluse risorse del turno
e fine battaglia. Le nuove query per le abilità dovranno avere un contratto chiaro.

La timeline usa `BASE_DELAY // speed`, con pareggi per speed decrescente e ID.
`preview_turns` simula i tempi su una copia del dizionario: non simula effetti
futuri o stati temporanei. Quando questi esisteranno, la GUI dovrà esplicitare
cosa prevede, oppure usare una simulazione adeguata.

## Struttura futura, da introdurre quando serve

Definizioni di abilità e stati tipizzate nel dominio; istanze mutabili nello
stato di battaglia; contenuti salvati come dati; lettura/scrittura fuori dalle
regole; form e selezione bersagli nella GUI. Non servono subito nuove cartelle
per ogni concetto: i confini precedono l'organizzazione dei file.

Per Godot conserveremo regole, esempi, casi limite e sequenze con risultati
attesi. Il porting potrà scegliere classi e risorse proprie. Nessun motore
JavaScript duplicato, API di rete obbligatoria o struttura Godot imposta a Python.
