# Documentazione

Updated on 23 December 2026. The simulator is a game design tool: purpose and
phases are in the [roadmap](roadmap.md). **Phase 1 is in progress:** the engine
of the [first plan](superpowers/plans/2026-12-10-motore.md) is written and the
old simulator is gone; the studio, a web interface on top of the engine, exists
and is described in the [studio guide](studio/README.md). The example project,
`examples/sampler/`, holds content in the current format, four reference
battles with replays included ([the examples](studio/examples.md)). To understand or rewrite the
engine, start from the [code map](engine/code-map.md) and the documents under
`engine/`.

## Percorso di lettura

| Documento | Contenuto | Stato |
|---|---|---|
| [Roadmap](roadmap.md) | Scopo, fasi, punti aperti della fase 1, aree della revisione | Piano corrente |
| [Note e decisioni](scratchpad/Note.md) | Decisioni da mantenere | Decisioni |
| [Copertura del banco di prova](engine/coverage.md) | Perimetro dei combattimenti di riferimento, fuori perimetro, cosa il motore deve cambiare | Revisione chiusa il 10 dicembre |
| [Revisione completa](engine/review/2026-12-10-revisione-completa.md) | Analisi della specifica con verifiche online; correzioni, scelte tecniche, decisioni del 10 dicembre | Definitiva |
| [Piano del motore](superpowers/plans/2026-12-10-motore.md) | Implementazione del motore nuovo, compito per compito, con i test | Carried out; to be reviewed |
| [Code map](engine/code-map.md) | Where each rule of the specification lives in `src/engine/`, how to run it, what depends on Python, design decisions (decided on 16 December 2026) | Current |
| [Eventi e reazioni](engine/events-and-reactions.md) | Come gli eventi fanno scattare le reazioni: ciclo, ordine, arresto | Implemented |
| [Il colpo](engine/hits.md) | Fasi del colpo, schivata, scudi, contrattacchi | Implemented |
| [La timeline](engine/timeline.md) | Prontezza, ritardi, turni extra e saltati, cariche | Implemented |
| [La regia](engine/direction.md) | Variabili, obiettivi, dialoghi, rinforzi, uscite dalla battaglia | Implemented |
| [Risorse e stati](engine/resources-and-statuses.md) | Risorse con nome (AP compresi), cariche, gruppi, turno saltato | Implemented |
| [Lo spazio](engine/space.md) | Altezza delle celle, orientamento, direzione del colpo; scenari senza griglia | Implemented |
| [Modificatori e condizioni](engine/conditions.md) | Calcolo delle statistiche, elementi, condizioni con e/o/non, quantità, condizioni sugli effetti | Implemented |
| [Comandi e legalità](engine/commands.md) | Struttura del turno, comandi, mosse legali, simulazione, controller automatico minimo | Implemented |
| [Contenuti, replay e fine della battaglia](engine/content.md) | Tipi di contenuto, modelli di unità, validazione, determinismo, replay, esiti e limiti | Implemented |
| [Il modello dei dati](engine/data-model.md) | Sintesi: vocabolari, definizioni, stato della battaglia, cosa è dato e cosa è codice | Implemented |
| [Studio guide](studio/README.md) | The web interface on top of the engine: getting started, the workspace, editing content (editors, autosave, undo, library operations), the scenario board and the values units inherit, presentation (looks, team colours, icon credits), problems, playing a battle (commands, preview, log, time travel, controllers), replays and their checks, batch simulation, the example project, keyboard shortcuts, troubleshooting | Current |
| [Riferimenti](references.md) | Giochi e idee utili, con fonti | Ispirazioni |

Il codice descrive il comportamento effettivo. Nessun documento è un vincolo
di retrocompatibilità: regole e formati cambiano quando serve.

## Storico

In [archive/](archive/) ci sono:

- le guide del simulatore vecchio, eliminato il 16 dicembre 2026 (formato dei
  file 1; `src/sim`, interfaccia web): [architettura](archive/architecture.md),
  [meccaniche](archive/mechanics-roadmap.md), [skill](archive/skills.md),
  [scenari](archive/scenarios.md), [stati](archive/statuses.md),
  [passive](archive/passives.md), [zone](archive/zones.md),
  [combattimento manuale](archive/manual-combat.md),
  [laboratorio](archive/combat-lab.md), [arena](archive/arena.md): non usarle
  per dedurre le regole attuali;
- la [roadmap dei traguardi 1–2](archive/roadmap-traguardo-2.md), con le
  decisioni prese fino al 13 ottobre 2026: quelle marcate ✓ descrivono ancora
  il motore;
- `Note.md`, appunti di un prototipo precedente (abilità v2, motore browser
  duplicato).

Gli appunti in `scratchpad/` sono materiale di ricerca;
`scratchpad/Note.md` raccoglie le decisioni correnti.
