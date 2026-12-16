# Documentazione

Updated on 16 December 2026. The simulator is a game design tool: purpose and
phases are in the [roadmap](roadmap.md). **Phase 1 is in progress:** the engine
of the [first plan](superpowers/plans/2026-12-10-motore.md) is written; next
comes the laboratory interface on top of it. To understand or rewrite the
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
| [Combattimento manuale](manual-combat.md) | Cosa permette il motore | Da riassorbire nella specifica |
| [Architettura](architecture.md) | Responsabilità dei moduli e confini | Ferma al 25 settembre; sarà sostituita dalla specifica |
| [Meccaniche](mechanics-roadmap.md) | Vocabolario di azioni, effetti, eventi | Proposta superata; da riassorbire nella specifica |
| [Abilità](skills.md) | Comporre skill con le primitive del motore; formato dei file | Implementato |
| [Scenari](scenarios.md) | Formato e regole degli scenari su file, editor | Implementato |
| [Stati](statuses.md) | Stati sulle unità: regole, formato dei file, editor | Implementato |
| [Passive](passives.md) | Tratti permanenti delle unità, condizioni, reazioni | Implementato |
| [Zone](zones.md) | Effetti legati alle celle: regole, formato dei file, editor | Implementato |
| [Laboratorio ed editor](combat-lab.md) | Idee per il laboratorio | Proposta superata dalla nuova UI |
| [Arena e officina](arena.md) | Webapp attuale | Implementato; il frontend sarà rifatto |
| [Riferimenti](references.md) | Giochi e idee utili, con fonti | Ispirazioni |

The rows marked “Implementato” describe the **old** engine (`src/sim`, format 1),
which stays with the old interface until the second plan replaces it. For the
new engine use the documents under `engine/`.

Il codice descrive il comportamento effettivo. Nessun documento è un vincolo
di retrocompatibilità: regole e formati cambiano quando serve.

## Storico

In [archive/](archive/) ci sono:

- la [roadmap dei traguardi 1–2](archive/roadmap-traguardo-2.md), con le
  decisioni prese fino al 13 ottobre 2026: quelle marcate ✓ descrivono ancora
  il motore;
- guide di un prototipo precedente (abilità v2, motore browser duplicato):
  non usarle per dedurre regole attuali.

Gli appunti in `scratchpad/` sono materiale di ricerca;
`scratchpad/Note.md` raccoglie le decisioni correnti.
