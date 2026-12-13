# SDD ledger — plan: docs/superpowers/plans/2026-12-10-motore.md

Spec: docs/engine/ (indice: docs/engine/coverage.md), decisioni D1–D7 nella revisione completa.
Branch: engine (da dev @ 0698225; commit autorizzati dall'utente su questo branch; push autorizzato ogni tanto (R12), niente merge).
Ruling: branch `engine` nel checkout principale invece di un worktree separato — l'utente ha chiesto "crea il branch" e lavora sul checkout aperto nell'IDE — costo se sbagliato: nessuno, il branch si sposta in un worktree quando si vuole.
Ruling: intestazioni "Compito N" rinominate "Task N" — lo richiede scripts/task-brief — nessun costo.

## Pre-flight scan (10 dic)

Spec letta durante la stesura del piano; si riconsulta sui punti in dubbio.

### Compiti che condividono interfacce

| Coppia | Produce → consuma | Esito |
|---|---|---|
| 1→10,24 | Dice, BattleDice, NeutralDice → stato, simulate | ok |
| 2,3→4,5,6 | modelli e `tagged` → contenuti, caricamento, validazione | ok |
| 2,3,4→26 | modelli → dump del replay con exclude_defaults | CONFLITTO, vedi R1 |
| 3→9 | TRIGGER_EVENTS ↔ EventKind (test nel 9) | ok |
| 5→6,10,26,27 | Catalog, build_catalog, helpers → tutti i test | ok |
| 6→10,26 | resolve_unit, used_content | ok |
| 7→10,12,16,18,22 | Grid, percorsi, orientamento | ok |
| 8→14,20,25 | Racer, next_racer, forecast → racers, turn_order | ok |
| 9→10,13+ | Event, HitSnapshot, chiavi di data → tutti gli effetti e i test | ok |
| 10→11+ | BattleState e istanze (ordine dei campi usato posizionale nei test) | ok |
| 11→12,13,18 | holds, stat, Context | ok |
| 12→17,19,25 | skill_targets, in_reach, valid_aims | ok |
| 13→14..22 | drain, Do, Call, HANDLERS, reactions, helpers Emit/ScriptedDice | ok |
| 14→20 | NextEntry nomina ResolveCharge (nasce nel 20) | vedi R2 |
| 14→15 | KnockOut → drop_status | ok (il 15 lo modifica) |
| 15→18 | deal_damage → colpo | ok |
| 16→17,22,25 | validate, legal_commands, occupied → skill, rinforzi, controller | ok |
| 17→18,19,20 | UseSkill(unit, skill, aim, command, from_reaction) | ok |
| 20→22 | cancel_charges → uscite | ok |
| 25→26,28 | Runner, play_out → Recorder, CLI | ok |
| 27→28 | fixture JSON → test della CLI | ok (ordine corretto) |

### Ogni compito con se stesso (test contro regole)

| Task | Esito |
|---|---|
| 1–5 | ok |
| 6 | ok; CASES coerenti con la tabella delle regole |
| 7, 8, 9 | ok; vettori ricontrollati (Dijkstra, attese, impronte) |
| 10–12 | ok; numeri dei test ricalcolati |
| 13–15 | ok; ordini delle reazioni e valori ricalcolati |
| 16–19 | ok |
| 20–22 | ok; turni e prontezze ricalcolati |
| 23–26 | ok |
| 27 | ok; numeri uguali alla specifica |
| 28, 29 | ok |

### Rulings dal pre-flight

Ruling R1: i campi discriminatori dei contenuti (`type` degli effetti, `quantity` delle quantità, `format`, `id`) NON hanno un predefinito; solo i modelli dei comandi hanno `type` predefinito. `save_replay` scrive il Replay senza exclude_defaults (il `content` dentro è già un dict ridotto) — perché con un predefinito il dump con exclude_defaults del Task 26 perderebbe il discriminatore e il replay non si ricaricherebbe — costo se sbagliato: il test del Task 26 fallisce subito.
Ruling R2: il Task 14 implementa solo il ramo dei turni di NextEntry (le cariche non possono ancora esistere); il ramo cariche e `ResolveCharge` sono del Task 20. In KnockOut il Task 14 emette `charge_canceled` direttamente; il 20 lo sposta in cancel_charges — perché un import di un modulo non ancora scritto romperebbe il 14 — costo se sbagliato: nessuno.
Ruling R3: modelli dei subagent — implementatori e revisori per compito su sonnet (il piano descrive in prosa, non in codice completo); revisione finale sul modello più capace disponibile — dalla skill — costo se sbagliato: qualche giro di correzione in più.

## Esecuzione

Task 1: complete (commits 38f4390..c9a86f2, review clean)
Task 1: minor (deferred): Pcg32.below(n) con n > 2**32 gira all'infinito (manca il limite superiore)
Task 1: minor (deferred): nessun test del ramo di rigetto di below (serve un vettore con n grande, es. 2**31+1) — utile per il porting
Task 1: minor (deferred): BattleDice senza valori letterali attesi per un seme
Task 1: minor (deferred): exceeds_i64 senza test su un negativo oltre il limite e su 2**63

Ruling R4 (sostituisce la parte sui revisori di R3): dalle revisioni successive a quella del Task 1, revisori per compito, re-review e revisione finale su opus; implementatori su sonnet — l'utente: "le review può farle anche opus se vuoi (da dopo)" — costo: più token per revisione.
Task 2: complete (commits c9a86f2..2f9b7c6, review clean)
Task 2: minor (deferred): model_copy(deep=True, update=...) su una Def modifica l'originale (override di model_copy in Def lo toglierebbe)
Task 2: minor (deferred): contenitori list/dict nelle Def "congelate" restano mutabili e non hashabili
Task 2: minor (deferred): populate_by_name accetta nei file grafie extra (from_), non quelle attraverso l'unione (not_)
Task 2: minor (deferred): coercizione lasca ("80", true, 5.0 accettati come int); da decidere prima della fase 4 (contenuti generati da LLM)
Task 2: minor (deferred): test round-trip usa exclude_unset invece di exclude_defaults; alcuni frammenti d'errore deboli; qualche docstring mancante
Ruling R5: Def.__deepcopy__ resta come da piano; chi fonde modelli usa model_validate/model_copy(update=...) senza deep — nel Task 6 — costo se sbagliato: bug di definizioni mutate, visibile nei test dello scenario.
Ruling R6: le Def restano con list/dict (i test del piano confrontano liste); il codice non muta mai contenitori delle definizioni e lo stato ne fa copie — da portare al Task 10 — costo se sbagliato: una definizione condivisa modificata da una battaglia.
Ruling R7: populate_by_name resta (testo del piano) — costo: un file può usare `from_` invece di `from`; lo schema documenta solo l'alias.
Nota per il Task 29: la bozza del formato in fondo a docs/engine/direction.md scrive gli effetti delle reazioni senza l'involucro {"to", "effect"}: va corretta.
Task 3: complete (commits 2f9b7c6..0efeac0, review clean)
Task 3: minor (deferred): il divieto di `role` con hit_dealt/hit_taken dipende da model_fields_set: un model_dump() completo non si ricarica (replay ok con exclude_defaults; attenzione per l'editor del piano 2)
Task 3: minor (deferred): ordine delle chiavi nei dump diverso tra effetti; messaggio di lose_hp/heal senza il nome dell'effetto; sides/alive accettati e ignorati con to=cells/user, relation [] accettata; getattr(per, "percent"); mancano test di outcome accettato e once_per_turn
Ruling R8: SkillDef.max_distance resta obbligatorio (la tabella del piano non dà un predefinito; la specifica non ne dice) — i file JSON del Task 27 devono scriverlo.
Ruling R9: BoardDef rifiuta zone fuori dalla griglia o sulla stessa cella (il piano controllava solo gli ostacoli; lo stato tiene una zona per cella) — costo: nessuno.
Task 4: complete (commits 0efeac0..cc39959, review clean)
Task 4: minor (deferred): i controlli su liste di BoardDef (ostacoli, zone) e id obiettivi duplicati si fermano al primo errore e lo mettono sulla lista intera, non sull'elemento
Task 4: minor (deferred): un comando scaricato con exclude_defaults perde `type` (già coperto da R1: save_replay non usa exclude_defaults; da ricordare al Task 26)
Task 4: minor (deferred): UnitDef.skills predefinito [], ScenarioUnit.readiness senza minimo (legittimo: la prontezza può essere negativa); mancano test su start==max, max_distance==0, chiavi di variables, group non valido
Esecuzione sospesa dal limite orario tra il 10 e il 12 dic; ripresa senza perdite (repository e ledger intatti).
Task 5: complete (commits cc39959..1a8fd3c, review clean)
Task 5: minor (deferred): file illeggibili (permessi) etichettati "invalid JSON" con il percorso due volte; RecursionError su JSON troppo annidato; un duplicato non è segnalato se il primo file non valida; mappe del Catalog mutabili (MappingProxyType); mancano test su ordine dei file, cartelle *.json, __deepcopy__, file non UTF-8
Ruling R10: nel Task 6 `make_catalog` deve sollevare TypeError per tipi sconosciuti (un refuso come `skill=[...]` oggi dà un catalogo vuoto e i test passerebbero a vuoto) e per `scenario` insieme a `scenarios` — costo: nessuno.
Ruling R11: `helpers.say(text)` restituisce l'effetto nudo (dialogo del narratore), come assume il piano (`to(None, say(..))`, `{"to": "user", "effect": say(..)}`); i test del Task 6 tornano alla forma del brief — costo: nessuno.
Task 6: regole aggiunte oltre la tabella del brief (accettate): `other` negli obiettivi è errore; hit_dealt/hit_taken senza portatore è errore; riserva con posizione è errore; create_zone, enter.cell e use_skill/give_skill che richiedono la griglia sono errori in scenari senza griglia; i contenuti sono controllati per ogni scenario che li usa; gli stati applicati dalla direzione hanno una fonte (solo le zone no). refs.py 561 righe, validate.py 436: layout a tre file mantenuto.
Task 6: review 1 — Needs fixes (1 Important: le skill solo nominate in un filtro/condizione/take_skill contano come usate e il controllo create_zone senza griglia scatta anche nei contesti skill → contenuto valido rifiutato; è nel ciclo di correzione)
Task 6: minor (deferred): start>max causato da un modello di unità è segnalato su un percorso che non è nel file (units[i].resources.<id>), e accettato in silenzio se nessuno scenario usa il modello
Task 6: minor (deferred): `_ROLES` inutilizzato (validate.py); modello di unità sconosciuto segnalato due volte, unificato solo perché le stringhe coincidono; "Value error, " scritto a mano in units.py (c'è `_VALUE_ERROR` in loading.py); Context costruiti con booleani posizionali; OBJECTIVE usato come contesto neutro; se la fusione delle statistiche fallisce non si seguono skill e passive scritte; `_effect` usa getattr invece dell'unione EffectDef; insieme degli ostacoli ricostruito per ogni unità; mancano test su enter.unit/to sconosciuti, cancel_hit, give/take_skill fuori dalla direzione, id doppio tra units e reserve, passiva condivisa che nomina un'unità presente in uno solo di due scenari
Task 6: fix round 1/5 (1 addressed, 0 open; commits e5b7605..400b6c0)
Task 6: minor (deferred): nessun test fissa il ramo "create_zone senza griglia" nei contesti di reazione (passiva, direzione): cancellarlo non farebbe fallire la suite
Task 6: complete (commits 1a8fd3c..400b6c0, review 1 + re-review clean)
Ruling R12: l'utente ha chiesto (12 dic) di pushare `engine` ogni tanto: dopo il Task 6 e poi circa ogni dieci compiti. Prima di ogni push il registro si copia in docs/superpowers/ledger/2026-12-10-motore/ (tracciato) così il lavoro è riprendibile da un'altra postazione. Nessun merge senza richiesta.
Task 7: review 1 — Needs fixes (1 Important, plan-mandated: il test del tie-break non verifica nessun pareggio e la regola di blocco (ostacoli e `blocked`) non ha test: chiavi (cost, cell) al posto dell'ordine di inserimento, o senza controllo degli ostacoli, passano tutti i 24 test)
Ruling R13: il finding sul test del piano si corregge (la specifica è l'autorità: il tie-break esatto serve a chi reimplementa) — costo: un test in più.
Task 7: minor (deferred): mancano test su movimento zero e griglia larga 1; pareggi diagonali di facing_toward solo verso giù-destra; docstring di cheapest_paths "depend on nothing but the grid" impreciso; commento di test_space.py:123 poco chiaro; messaggio di path_problem per un passo sulla stessa cella ("not next to")
Nota per il Task 29: docs/engine/space.md:106 dà come esempio il percorso (1,0),(2,0),(2,1),(3,1) verso (3,1), che il motore non produce mai (produce (0,1),(1,1),(2,1),(3,1)): usare quello del motore come esempio lavorato del tie-break.
Task 7: fix round 1/5 (1 addressed, 1 open — il nuovo test non copre più il limite max_cost di cheapest_paths: eliminare `new_total > max_cost` lascia verdi tutti i test; commits 5aaf20e..7eda214)
Task 7: fix round 2/5 (1 addressed, 0 open; commits 7eda214..b05c2ae)
Task 7: complete (commits 400b6c0..b05c2ae, review 1 + re-review 2 clean)
Task 8: review 1 — Needs fixes (2 Important: mutanti sopravvissuti — (a) il filtro "pronto" in next_racer accetta prontezza appena sotto 1000 (`>= THRESHOLD-50`, e avanzare di Δ+1); (b) in forecast sottrarre 999 invece di 1000 non è rilevato)
Ruling R14: dove serve un arrotondamento per eccesso si scrive `(a + b - 1) // b` (con a, b positivi), non `-(-a // b)`: la seconda forma dipende dalla divisione intera "per difetto" di Python e in GDScript/C# (che troncano verso zero) darebbe un altro risultato; il motore serve da specifica per riscriverlo in Godot. Il Task 8 la applica ora; i compiti successivi la seguono (aggiunta ai vincoli) — costo: nessuno.
Task 8: minor (deferred): count negativo in forecast (extra[:count] tronca solo l'ultimo: clamp o precondizione); chiavi uniche come precondizione non dichiarata nei docstring di Racer/forecast; forme con walrus in comprehension difficili da leggere e portare (next_racer: due passi espliciti "avanza tutti", "tieni i pronti"); docstring "before." penzolante; `pending[index]` ripetuto; mancano asserzioni sull'aside di timeline.md:189 (Boss a 800 attende 3); il test del brief a test_timeline.py:213 non isola nessun livello
Task 8: fix round 1/5 (1 addressed, 1 open — il filtro "pronto" non è fissato a 999: il mutante `>= THRESHOLD - 1` sopravvive; R14 applicata e verificata equivalente; commits c75b491..74cb2e3)
Task 8: fix round 2/5 (1 addressed, 0 open; commits 74cb2e3..70bc96b)
Task 8: complete (commits b05c2ae..70bc96b, review 1 + re-review 2 clean)
Ruling R15: la tabella normativa del brief del Task 9 (e le scelte T14/T15 del piano) governa il codice; docs/engine/events-and-reactions.md (la specifica degli eventi, non "events.md") la descrive in modo diverso su extra_turn (before/after), reaction_blocked ("why"), i cinque eventi solo-registro, alcune chiavi (skill_used.target, charge_started.charge/target, battle_ended.objectives) e content.md mostra impronte a 6 cifre. Il Task 29 allinea la specifica al codice (ed eventualmente decide se extra_turn debba portare before/after: è una scelta di design da proporre all'utente, non una correzione tecnica). Il docstring di events.py è la definizione portabile del JSON canonico.
Nota per il Task 29: aggiungere al capitolo degli eventi la definizione del JSON canonico e dell'impronta (12 cifre) con i tre vettori; correggere content.md (impronte a 12 cifre).
Task 9: review 1 — Needs fixes (3 Important: I1 mutante sopravvissuto, `_plain` che scrive `value.name` per gli enum dentro `data` non è rilevato; I2 la definizione portabile del JSON canonico non dice come si escapano le stringhe (Go/C# di default escapano <, >, &, ' in modo diverso da Python) e manca un vettore con " \ newline '; I3 `Event` "congelato" non lo è: `data` tiene il dizionario del chiamante per riferimento, e hash() solleva TypeError)
Ruling R16: per I3 `Event.__post_init__` copia `data` in un `MappingProxyType(dict(...))` (copia superficiale: i valori non si mutano mai, e il docstring lo dice); `Event` resta non hashable (non serve come chiave) e il docstring lo dichiara — costo: nessuno.
Task 9: minor (deferred): docstring del modulo dice che il colpo c'è "per il danno di un colpo" ma anche i quattro hit_* lo portano; "annuncio" mai definito e "causa/soggetto non citati = sempre null" non detto nel docstring di EventKind; ordine di EventKind diverso da quello della tabella; canonical_json accetta float e chiavi non stringa (contro "tutti i numeri sono interi" e "chiavi in ordine di punto di codice"): sollevare TypeError; l'ordine posizionale dei campi di Event non è fissato da nessun test
Task 9: out-of-scope (deferred): TRIGGER_EVENTS in defs/reactions.py ripete a mano i 33 tipi di trigger: si potrebbe derivare da EventKind − LOG_ONLY (il test del brief ne verifica la concordanza)
Task 9: fix round 1/5 (3 addressed, 1 open — nuovo: copy.deepcopy/pickle/asdict di un Event sollevano TypeError per il MappingProxyType, e il piano copia in profondità lo stato (log: list[Event]) a ogni simulate; commits 5091c5e..299ae5f)
Ruling R17: round 2 del Task 9: `Event.__deepcopy__` restituisce `self` (come le Def: gli eventi sono immutabili per contratto) + test; in più, perché completano I2, si correggono l'esempio non-ASCII del docstring ("Città", non "Città" due volte) e il vettore degli escape si estende a `<>&+`, U+000B, U+001F (e DEL, U+2028) — costo: nessuno.
Piano (Task 10): test_copies_share_definitions_and_nothing_else ora mette un evento nel log prima di copiare in profondità: la lezione del Task 9 (R16/R17), perché con il log vuoto il test non avrebbe mai rilevato un Event non copiabile.
Task 9: fix round 2/5 (1 addressed + 2 minor presi con R17, 0 open; commits 299ae5f..90383c8)
Task 9: complete (commits 70bc96b..90383c8, review 1 + re-review 2 clean)
Task 9: minor (deferred): le liste/dizionari annidati in `data` restano mutabili e ora gli eventi si condividono tra copie dello stato: il motore non li muta mai (regola per tutti i compiti che emettono eventi: costruire `data` nuovo, mai riusare/mutare un valore già emesso); nome di test "still" suona da diario
Task 10: review 1 — Needs fixes (2 Important, test-only: due mutanti non equivalenti sopravvissuti — (a) l'ordine di `fighting_units` (per id o per HP) non è fissato: ids alfabetici e HP uguali; (b) il massimo di una risorsa per unità (`ResourcePatch.max`) non è provato: ogni test usa AP max 10)
Task 10: ⚠️ data-model.md:102 elenca "è chiuso" tra i campi del turno in corso: `Turn` non lo ha (brief). Non forza rifacimenti: il Task 14 può aggiungere in coda `closed: bool = False` oppure chiudere il turno con `state.turn = None`; in ogni caso data-model.md va aggiornato (Task 29).
Task 10: ledger/nota per i Task 13 e 21: le zone in `dict[Cell, ZoneInstance]` conservano la posizione della chiave quando una zona ne sostituisce un'altra: l'ordine di ascolto della regola 2 (zone per y poi x) si calcola dalle celle, mai dall'ordine d'inserimento; Task 21 `enter`: la riserva porta già l'orientamento scritto, quindi `unit_turned (entered)` ha before == after e va emesso comunque.
Task 10: minor (deferred): docstring di _initial_facing non dice che senza nemici si guarda in giù; _new_unit con parametri scenario/grid solo per l'orientamento (passare l'orientamento); entries di setup.py:120-123 poco leggibile; commento italiano in test_setup.py:282-284; asserzione estranea in test_state.py:46; Outcome non congelata e Turn.moved=True non fissati da test; test di copia sovrapposti
Task 10: fix round 1/5 (2 addressed, 0 open; commits ebcb53a..7a62ac9)
Task 10: complete (commits c44632d..7a62ac9, review 1 + re-review 1 clean)
Task 11: implementer died on an API error (network) after committing edf0a57 and writing its report; I verified the tree is clean and re-ran ruff, pyright and pytest (961 passed, 1 skipped) before reviewing.
Task 11: review 1 - Needs fixes (1 Important, test-only: a non-equivalent mutant survives - an HP percentage read with a bearer may use the bearer's maximum instead of the named unit's; `of: other` with a bearer is untested)
Task 11: minor (deferred): the function-level import in conditions._effective_max_hp is the right way to break the real stat<->holds recursion (keep; optionally inline it in the HpQ branch); undocumented `Raises: KeyError` in amount/holds/stat docstrings; other_of relies on None == None for the no-"I" case (explicit guard would read as the rule); stats.py:106 drops `scale` (correct only because ModifierDef forbids a percentage `per`: add a comment); setup.py computes starting HP with `stat` on a half-built state (variables still empty, later units missing): safe only because max_hp has no `if`/`per`; better a second pass after the state is complete; next(...) nested in Amount for charges, duplicated status lookup, booleans summed in _count/ChargingQ; test duplicating tests/engine/defs/test_effects.py:259; stat tests could move to test_stats.py
Task 11: carry-forward for Task 13 (reactions): Context has both `event` and `hit` and only `hit` is read by hit conditions: build event contexts with a single constructor that sets me, other (via other_of) and hit=event.hit. Task 24 must split stats.py:107 into product and divisor to check numeric_overflow (plan 3605-3610).
Task 11: fix round 1/5 (1 addressed, 0 open; commits edf0a57..5af9169)
Task 11: complete (commits 939102d..5af9169, review 1 + re-review 1 clean)
Task 11: minor (deferred): the mirror mutant (the other unit's maximum whenever `other` is present) survives; one assertion `state.units["tank"].hp = 11; assert check(state, BELOW_10, context)` would close it; comment placement after ruff reflow at test_conditions.py:337-339
Task 12: review 1 - Needs fixes (2 Important, test-only: (a) the HP > 0 half of the `alive` filter is untested in `_recipients`: an ON_FIELD unit with 0 HP (reachable in the pre-KO window, events-and-reactions.md:93-96) must not be picked with the default `alive`; (b) the report's "equivalent" survivor is not: `sides` is accepted on `to: cells` entries (effects.py:581 only requires it for `to: units`), so a mutant filling `units` for `to: cells` is live)
Ruling R18: Task 12 fix round 1 pins both with tests (no content-model change now); rejecting `sides`/`alive` on non-`units` entries in the content model is deferred as an out-of-scope observation (final review decides).
Task 12: minor (deferred): skill_targets dispatches on the aim type instead of on `state.grid` (a mismatched aim gives plausible wrong output instead of an error; the line-984 test pins an off-contract branch); two docstrings omit the ON_FIELD-with-0-HP case; overlapping ball-order tests and a non-rule test (`test_targets_are_frozen`); KeyError for an unknown unit aim on a gridless battle undocumented
Task 12: carry-forward for Task 17: `skill_problem`/`aims_for` on a unit without a cell (reserve/exited) on a grid propagates targeting's ValueError, so the common reasons must screen such units first; and the distinct messages "outside the board" / "out of reach" / "this skill aims at its user" need their own checks before `in_reach`, which collapses them into False.
Task 12: carry-forward for Task 19: the `use_skill` aim from a reaction is "the recipient's cell (gridless: the unit)"; for an `all`-area skill `in_reach` only accepts the user's cell (or None gridless), so the brief must say how the aim is mapped (user's cell / None for `all`), or such a skill is always `out_of_reach`.
Task 12: out-of-scope (deferred): defs/effects.py:564-583 accepts `sides` and `alive` on `to: cells` and `to: user` entries, where they mean nothing ("a field that is not needed is removed").
Task 12: fix round 1/5 (2 addressed, 0 open; commits 8a97f14..fe7480c)
Task 12: complete (commits a9bbb51..fe7480c, review 1 + re-review 1 clean)
Task 12: note: if a later change rejects `sides` on `to: cells` entries in the content model, delete test_an_entry_on_cells_has_no_unit_recipients_even_with_sides (it relies on the model accepting it).
Task 13: review 1 - Needs fixes (2 Important, test-only + 1 docstring: I1 the log order of reaction reports is not pinned (a mutant that logs all of an effect's events first survives; the fingerprint depends on it); I2 a unit's role is not pinned to the bearer (mutant `named == listener.source` survives: a status applied by c on b must fire for damage to b, not to c))
Ruling R19: reaction_fired / reaction_blocked are logged right after the event they answer (each event is logged and immediately followed by the reports of the reactions that answer it). The spec's `svuota` pseudo-code (events-and-reactions.md:51-63) never says where the log-only reports go, so this is a reading, not a conflict; it reads better when one effect emits several events, and `reaction_fired.event` is a real log index either way. Because the fingerprint hashes the whole log, the order must be pinned by a test and documented; Task 29 rewrites the pseudo-code. Choice to list for the user's veto at hand-over.
Ruling R20: a board zone without a source may use `role: cause|subject` (the engine resolves a zone's role by the cell of the named unit, spec: zones listen by cell), so validate.py:241-242 is relaxed for zones; `relation`/`bearer` roles stay errors for a sourceless zone. Plan Task 21's own test uses a board zone with `role: subject` (plan:3266), so this is a plan defect that would block Task 21. Done in Task 13's fix round by the same implementer, with a Task 6 validation test.
Ruling R21: `reaction_effects(listener, event)` has no `state` parameter (nothing reads it); later briefs must not put it back. Task 14 `EndBattle` reuses `Outcome.to_event()`; `begin_chain()` is called by Task 14 `start` and Task 16 `execute`, AND by Task 16's command-cap branch before draining `[EndBattle()]` (plan:2482-2485 resets only in the else branch).
Task 13: minor (deferred): Outcome.to_event objectives untested; reactions.py:17 docstring says "only reads the state" but spend_limit writes the limits; the LOG_ONLY rule lives only in the `any` branch of _role_to_play and in validation (an early `if event.kind in LOG_ONLY: return []` in _answer would read as the brief); `handles` silently overwrites a registered type (assert; the test at test_cycle.py:1259 pre-seeds None); comment at test_cycle.py:992 says "Rule 3 ... T13" (born is the "Portatori nuovi" edge case); test_cycle.py is 1374 lines (split into test_cycle / test_reactions / test_do, builders to helpers); one-letter `l` variables, comments hanging off closing parentheses, `healed` fixture defined after first use; direction.py:19 dialogue docstring unclear
Task 13: notes for Task 29: dialogue speaker `other` means the event's other seen from the bearer, while the `if` of the same effect sees other = recipient = None: write both in direction.md (T20); fix the pseudo-code at events-and-reactions.md:55 (R19). Design question for the user (hand-over): when the cap drops the queue after the outcome is already set, the log shows nothing (no event kind for it today); a designer whose victory dialogue is cut short would not see why.
Task 13: fix round 1/5 (2 addressed + R20 verified, 0 open; commits cfd632a..a587c74)
Task 13: complete (commits 86f9159..a587c74, review 1 + re-review 1 clean)
Task 13: minor (deferred): validation still rejects `hit_dealt`/`hit_taken` on a zone with no source although the engine resolves them by the cell (the spec says "for a zone the role looks at the cell"; `damage` with role subject is accepted but the narrower `hit_taken` is not); the test test_a_zone_hears_hits_dealt_and_taken_by_the_cells_of_the_units builds a zone with source=None and hit_* triggers that validation refuses to load (give the ZoneInstance a source, or accept hit_* for sourceless zones; fix both together)
Task 13: DESIGN POINT for the user (hand-over, docs in Task 29): for a zone created by a unit, `hit_dealt` means "the unit standing on my cell deals a hit", not "my creator deals a hit", while the zone's "I" in conditions is its creator; a content author could expect the second. Also decide: should sourceless board zones accept hit_dealt/hit_taken?
Session killed by the OS for memory (probable cause: runaway mutants); Task 14 implementer had committed 9625fb9 before the kill; constraints now require ulimit -v 2000000 + timeout 60, one mutant at a time.
Task 14: complete (commits 61edc48..9625fb9, review 1 approved, no fix round)
Task 14: ruling (accepted choices): no `Turn.closed` (FinishTurn sets state.turn = None; Task 29 fixes data-model.md:102); extra turns count toward the turn limit, charges do not (matches timeline.md:72-75, 99-101); `NextEntry` raises NotImplementedError for a charge (R2; the test test_the_turn_limit_does_not_stop_a_charge_that_is_ready is the tripwire Task 20 must rewrite); `_end()` calls begin_chain(), `consequences` does not reset the count (content.md:160 "1000 effects per command").
Task 14: minor (deferred): timeline.py:163 docstring says charges are "ordered by their number" (the number is the tie-break `order`; the list follows state.timeline.charges); CheckSkip queues a TickStatuses child that does nothing when the unit no longer fights (return Applied() would read more directly; TickStatuses keeps its own guard); seen/downed docstring summaries span two lines; duplicated test helpers `duel` (test_turns / test_outcome) and `logged` (test_turn_steps / test_knock_out); `consequences` docstring should say the end-of-battle announcement starts a fresh chain.
Task 14: DESIGN POINTS for the user (hand-over): (a) a team with no units at all counts as "out" at once, so a scenario with only players and no written objectives ends in victory with turns=0 right after battle_started (spec silent; nothing in validation rejects it; either pin with a test or reject at load); (b) a battle where only fully automatic turns remain (everyone permanently stunned) costs ~6 effects per skipped turn and ends `interrupted/effect_cap` after ~166 turns instead of the `turn_limit` draw (consistent with "1000 effects per command", probably not the intent of the turn limit).
Task 14: carry-forward: Task 16 `execute` before `start()` meets state.turn is None (the message `"x" is not the unit in turn ("y")` needs a turn to name); Task 20 `turn_order` must leave out pending extra turns of units that no longer fight, as next_entry does (timeline.py:195-197); Task 29: add to the `consequences` pseudocode that the end-of-battle announcement starts a fresh chain.
Task 15: review 1 - Needs fixes (2 Important, test-only: (1) mutant at life.py:122 `indirect_damage(state, effect, unit.id, call.me)` instead of `call.source` survives: a power-based periodic damage from a status must read the SOURCE's attack, not the bearer's; helpers.do fixes me="a" equal to the default source, so add a test where me != source; (2) the position of the `not_fighting` skip in `Do.apply` is unpinned: moving it before the chance roll (the roll must always be drawn, so seeds stay comparable) or before the condition (why would change) survives)
Task 15: accepted choices: DamageResult.element (Task 18's hit_damage fills it from hit.effect.element); the not_fighting skip lives in Do for the 8 life/resource/status types while `damage` guards its own indirect branch (Task 18 must keep that guard on the indirect branch only); cap_hp after apply/remove/no_charges and after expiry (the maximum can only change when a status arrives or leaves); lose_hp reports the whole amount and emits nothing for 0 (heal reports what was given); initial charges capped at the status maximum; status_applied carries the resulting turns/charges; all divisions are // 100 with operands >= 0 (verified).
Task 15: minor (deferred): `_PERCENT` triplicated (stats.py, damage.py, life.py) and `_hp_amount` re-implements `_scaled` (one `percent_of` in numbers.py); turn.py:116 recovery cause None vs unit unpinned (Task 14 gap); test_life.py:431 snapshots share mutable objects; NEEDS_FIGHTING_RECIPIENT docstring describes Task 18 which does not exist yet; docstrings of deal_damage (caller guarantees a fighting target) and drop_status (does not cap HP; caller calls cap_hp once) incomplete; `PHYSICAL` constant duplicated as the literal in defs/effects.py, defs/content.py, content/refs.py; positional StatusInstance(...) in statuses.py:111-118; duplicated status fixtures in test_life/test_statuses; helpers.do docstring two lines.
Task 15: out-of-scope (deferred): content/units.py:220 checks `hp` against the base max_hp only (a passive lowering max_hp can start a unit above its effective maximum; the first TickStatuses emits hp_capped without a status change); validate.py:271-275 does not reject apply_status.charges above the status maximum (decide with the user whether to make it a load error instead of capping).
Task 15: fix round 1/5 (2 addressed, 0 open; commits 5180f94..a6d486a) - re-review Approved (5 mutants killed, no new findings)
Task 15: complete (head a6d486a; 1408 passed, 1 skipped)
