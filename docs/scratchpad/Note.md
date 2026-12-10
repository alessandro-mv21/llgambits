# Note e decisioni correnti

Aggiornate il 10 dicembre 2026. Il piano a fasi è nella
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
- Frontend servito da Python, senza toolchain Node né build separata. Il
  frontend attuale si può buttare e rifare.
- L'LLM, quando arriverà, genera dati (la struttura dei gambit) fuori dalla
  battaglia; non decide turno per turno.
- Le regole del motore sono nella specifica, [docs/engine/](../engine/coverage.md),
  decisa area per area e rivista il 10 dicembre. Le decisioni della revisione
  (skill libere, azioni in carica annullabili, probabilità sugli effetti,
  colpo concluso, diagonali, immunità, dialogo come effetto, pareggio, fuori
  perimetro) sono nella
  [revisione completa](../engine/review/2026-12-10-revisione-completa.md#6-decisioni-accettate-il-10-dicembre).
- Il motore nuovo si scrive in `src/engine/`, accanto al vecchio, secondo il
  [piano del motore](../superpowers/plans/2026-12-10-motore.md); il vecchio
  codice si butta quando la nuova UI lo sostituisce.

Le vecchie note dettagliate sono [conservate qui](../archive/Note.md).
