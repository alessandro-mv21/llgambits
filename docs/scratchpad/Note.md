# Note e decisioni correnti

Aggiornate il 25 settembre 2026. [Indice delle guide](../README.md).

## Percorso a lungo termine

1. **Traguardo 1, concluso:** battaglia manuale Python, CLI e GUI NiceGUI leggibile.
2. **Traguardo 2, prossimo:** motore di combattimento manuale più completo e
   laboratorio grafico per comporre abilità, tarare parametri e creare scenari.
   Prima definiamo le primitive e le regole, poi le usiamo nei contenuti;
   ogni incremento deve essere provabile nella GUI.
3. Gambit scritti a mano, che scelgono azioni attraverso le regole del motore.
4. Prove grafiche dei gambit e spiegazione delle loro scelte.
5. LLM che traduce strategie in gambit, con validazione e prove.
6. Riscrittura in Godot dei comportamenti verificati.
7. Ampliamento in Godot; Python resta un laboratorio vivo per nuove meccaniche.

Il secondo traguardo è stato ampliato su richiesta dell'utente: vogliamo una
partita manuale interessante e abbastanza contenuti da rendere sensate le
successive prove di gambit e LLM. Il random controller è facoltativo e secondario.
Il perimetro verificabile proposto è nella [roadmap](../roadmap.md).

## Decisioni da mantenere

- Python è anche un progetto di apprendimento. L'utente scrive il motore;
  l'assistente spiega e revisiona, implementando quanto richiesto esplicitamente.
  Per la GUI l'utente ha autorizzato un contributo maggiore dell'assistente.
- NiceGUI nel browser, ambiente Python/uv e avvio semplice. Il precedente
  frontend React/Vite con adattatore FastAPI è stato rimosso su richiesta:
  nessuna toolchain Node o build frontend separata da reintrodurre.
- Il motore valida azioni, applica effetti e produce eventi. CLI e GUI mostrano
  dati e raccolgono comandi; i controller scelgono azioni.
- Non occorre modellare già il codice Python come quello Godot. Servono regole
  esplicite, confini chiari e scenari riproducibili con risultati attesi.
- Una futura integrazione LLM può chiamare direttamente il motore Python.
  L'eventuale protocollo del provider LLM è una questione separata.

## Stato attuale

Movimento con BFS, attacco a danno fisso, KO, fine turno, timeline deterministica,
coda effetti con figli, eventi, controller umano e partita 2v2. La GUI permette
di giocare, ispezionare unità e stato, leggere eventi e riavviare lo scenario.
I corpi KO occupano ancora le celle. Abilità configurabili, stati temporanei,
editor e salvataggi non sono implementati.

## Prossima discussione

Definire un primo incremento con **attacco configurabile e cura**, bersagli
singoli e un'azione per turno. Concordare rappresentazione dell'abilità, formula
del danno, legalità della cura e conseguenze osservabili. È una proposta di
partenza, non una decisione già presa su formule o bilanciamento.

La GUI potrà combinare primitive supportate per creare nuove abilità e stati.
Una regola nuova, come il primo sistema di contrattacco, richiederà ancora codice
Python e relativo supporto nell'editor. Non progettiamo adesso un linguaggio
universale di scripting.

Le vecchie note dettagliate sono [conservate qui](../archive/Note.md).
