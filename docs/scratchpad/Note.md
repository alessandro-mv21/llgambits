# Note e decisioni correnti

Aggiornate il 16 dicembre 2026. Il piano a fasi è nella
[roadmap](../roadmap.md); [indice delle guide](../README.md).

## Decisioni da mantenere

- Il simulatore è uno strumento di game design, non il gioco. Il gioco vero
  sarà riscritto da zero, per ora in Godot. Dal simulatore escono conoscenza
  (motore, gambit, LLM) e un piccolo game engine per iniziare il design.
- **Ruoli** (dal 9 dicembre): implementa l'assistente (motore, frontend, test,
  documentazione) su un branch dedicato. L'utente rivede, decide il design e
  prova. In precedenza il motore lo scriveva l'utente come progetto di
  apprendimento Python; non è più un obiettivo.
- Niente retrocompatibilità né codice vecchio da preservare, formati dei file
  compresi. Si butta e si rifà quando serve.
- Il motore valida i comandi, applica gli effetti e produce eventi. Le
  interfacce mostrano dati e raccolgono comandi; i controller scelgono i
  comandi. Gli eventi sono il contratto verso qualsiasi frontend.
- Stesso seed e stessi comandi danno la stessa battaglia.
- Il motore e la sua CLI si usano con il solo Python. Per **sviluppare** lo
  studio (il frontend web) serve invece Node: il frontend ha la sua toolchain
  e la sua build, e il server Python serve la build. Il vecchio frontend, che
  non la richiedeva, è stato eliminato.
- L'LLM, quando arriverà, genera dati (la struttura dei gambit) fuori dalla
  battaglia; non decide turno per turno.
- Le regole del motore sono nella specifica, [docs/engine/](../engine/coverage.md),
  decisa area per area e rivista il 10 dicembre. Le decisioni della revisione
  (skill libere, azioni in carica annullabili, probabilità sugli effetti,
  colpo concluso, diagonali, immunità, dialogo come effetto, pareggio, fuori
  perimetro) sono nella
  [revisione completa](../engine/review/2026-12-10-revisione-completa.md#6-decisioni-accettate-il-10-dicembre).
- The new engine is in `src/engine/` (see the [code map](../engine/code-map.md)),
  written following the
  [engine plan](../superpowers/plans/2026-12-10-motore.md). The old engine, its
  interface and its content in format 1 were removed (16 December); the
  converted content is the example project `examples/sampler/`, and the old
  guides are in `docs/archive/`.
- (15 December) The engine will not be ported to Godot bit for bit: adapting it
  later is not a problem, and fidelity of a port alone is no reason to add
  machinery or tests.
- (16 dicembre) I punti di design che il motore lasciava aperti sono stati
  decisi il 16 dicembre 2026: sono nelle
  [decisioni di design](../engine/code-map.md#design-decisions) del code map.

Le vecchie note dettagliate sono [conservate qui](../archive/Note.md).
