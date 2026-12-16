# Roadmap

Aggiornata il 9 dicembre 2026. Sostituisce il piano a traguardi, che è
[archiviato](archive/roadmap-traguardo-2.md) con le decisioni prese fino al
13 ottobre.

## A cosa serve il simulatore

È uno **strumento di game design**, non il gioco. Il gioco vero sarà un
progetto separato (per ora Godot, da confermare), riscritto da zero. Dal
simulatore devono uscire due cose:

1. **Conoscenza:** capire il motore e un sistema di combattimento a turni di
   questo tipo, gambit e integrazione LLM compresi, abbastanza da poterlo
   reimplementare in un game engine e in un gioco vero.
2. **Uno strumento:** un piccolo game engine funzionante e comodo con cui
   iniziare il game design del gioco vero.

Molte meccaniche e idee verranno scartate lungo la strada: è previsto.

## Visione del gioco vero

Un gioco principalmente **narrativo**, con l'LLM usato anche fuori dalle
battaglie. La curiosità di fondo è capire fin dove l'LLM può spingersi, anche
nel combattimento. Un esempio di lunghissimo termine, solo per dare l'idea: il
giocatore scrive la storia di un personaggio e il modello la trasforma in una
serie di gambit (con molti vincoli e scelte in mezzo).

Gran parte della complessità del combattimento del simulatore verrà
probabilmente buttata nel gioco vero, e va bene: conta che ne esca uno
strumento di game design molto valido.

## Regole di lavoro

- Implementa l'assistente, frontend compreso, su un branch dedicato.
  L'utente rivede, decide il design e prova.
- Niente retrocompatibilità né codice vecchio da preservare, formati dei file
  compresi; niente test che non verificano una regola. Si butta e si rifà
  quando serve.
- Il frontend serve allo strumento: semplice, veloce da usare, completo. Non è
  un obiettivo di apprendimento.
- La documentazione del motore è un risultato al pari del codice: regole
  scritte senza dipendere da Python, con un esempio numerico e i casi limite,
  abbastanza precise da poterle riscrivere da zero.

## Fasi

### Fase 1 — Motore e simulatore completi *(in corso)*

**Status, 16 December 2026.** The engine part of step 2 is done: the
specification, direction and dialogue included, is implemented in `src/engine/`
and documented in the [code map](engine/code-map.md). Next is the **second
plan**, the laboratory on the new engine (play, inspect and change a battle;
convert `content/` to format 2; remove the old code), then the **third**, the
four reference battles as scenarios with recorded replays.

1. **Revisione del motore, insieme** *(chiusa il 10 dicembre: la
   [specifica](engine/coverage.md) e la
   [revisione completa](engine/review/2026-12-10-revisione-completa.md))*.
   Verificare che logica e strutture dati
   reggano, siano essenzialmente complete e vadano bene come punto di partenza
   per il gioco vero (a cui verrà tolto quello che non serve). Area per area:
   come funziona, invarianti, cosa manca, cosa cambiare (vedi *Revisione del
   motore*). Output: la **specifica del motore**, che sostituirà
   [architettura](archive/architecture.md), [meccaniche](archive/mechanics-roadmap.md),
   [combattimento manuale](archive/manual-combat.md) e le decisioni archiviate.
2. **Completamento sul branch** (assistente; il motore segue il
   [piano del motore](superpowers/plans/2026-12-10-motore.md)): le lacune emerse dalla
   revisione; un sistema di **dialoghi e narrativa**, configurabile come il
   resto, per scenari con narrativa; una **nuova UI** semplice e completa
   (il frontend attuale si può buttare).
3. **Iterazione** finché il simulatore permette di scrivere essenzialmente
   tutti i tipi di combattimento decisi ed è utile per costruire game design.

### Fase 2 — Battaglie di esempio *(utente)*

L'utente crea battaglie di esempio nel simulatore. Niente di definitivo: il
design vero viene dopo.

### Fase 3 — Gambit

Gambit alla FF XII. Come per il motore: logica capita e documentata,
esportabile in un progetto vero, ogni pezzo testato e funzionante.
Probabilmente implementata tutta dall'assistente. Output: il simulatore
completo.

### Fase 4 — LLM e primo game design

L'LLM genera la struttura dati dei gambit. Parte il game design su un paio di
scenari.

### Fase 5 — Il gioco vero

Deciso cosa funziona e cosa buttare, si passa al progetto vero.

## Fase 1 — banco di prova e punti aperti

### Banco di prova *(deciso il 9 dicembre)*

La fase 1 è chiusa quando il simulatore può ricostruire, dall'UI, questi
combattimenti: è il metro della revisione. Non sono copie, ma adattamenti.
Lampmaster e FF Tactics sulla griglia; E33 avanzato e Undertale senza
griglia, come un gioco a turni classico. Le battaglie precise si scelgono all'inizio della
revisione e si specificano strada facendo. Probabilmente è già troppo: si
taglierà all'inizio della fase 2, prima dei gambit. Per ora si tiene tutto.

1. **Lampmaster** di Expedition 33, per le passive. Pictos scelti, tre per
   membro: *Cannone* = Glass Cannon, Immaculate, Augmented Attack; *Ultima
   spiaggia* = At Death's Door, Energising Pain, Defensive Mode;
   *Incendiario* = Burning Mark, Healing Fire, Energising Turn. Fatti tutti
   tranne Defensive Mode (modifica del colpo in arrivo, con un costo in AP);
   manca il boss. Resta sulla griglia.
2. **Un combattimento più avanzato di Expedition 33**, senza griglia.
3. **Una battaglia complessa di FF Tactics.**
4. **Un combattimento semplice di Undertale**, senza il minigioco ma con i
   dialoghi contestuali, senza griglia.

Le meccaniche da emulare per ciascuno, e quanto il motore le copre, sono in
[Copertura del banco di prova](engine/coverage.md): quello che non è elencato
lì non è fondamentale. La schivata (che in E33 comprende anche la parata) è
un esito del colpo estratto con una probabilità, senza decisioni fuori turno.

Gli esempi del vecchio catalogo (Marchio + Detonazione, fuoco sul percorso,
aree con fuoco amico) sono già componibili.

### Altri punti

- **Narrativa** *(decisa il 9 dicembre)*: **dentro la battaglia**: dialoghi
  su eventi, rinforzi, obiettivi che cambiano. Il motore decide *quando*
  (trigger: evento più condizione) e *cosa cambia nella battaglia*; le righe
  di dialogo restano semplici dati referenziati per ID. Nel gioco vero il
  dialogo vero e proprio verrà da uno strumento esistente (Dialogue Manager,
  Dialogic, Ink, Yarn Spinner), agganciato a questi trigger.
- **Condizioni di vittoria** oltre a "squadra KO" e "boss KO" (sopravvivere N
  turni, raggiungere una cella, proteggere un'unità): fanno parte dei tipi di
  combattimento e si legano ai trigger narrativi.
- **Nemici nella fase 2:** prima dei gambit entrambe le squadre si
  controllano a mano. Da valutare se serve già un comportamento nemico minimo.
- **Prerequisiti dei gambit** da garantire nel motore: elenco delle mosse
  legali, gioco automatico, limite di durata della battaglia, replay da seed e
  comandi.
- **Formato dei contenuti come ponte** *(proposta dell'assistente)*: anche se
  il codice verrà riscritto, un formato dati chiaro permetterebbe al gioco vero
  di leggere le battaglie progettate qui.

## Revisione del motore

Ordine proposto. Ogni area produce una sezione della specifica: modello,
regole, invarianti, esempio, cosa manca per il banco di prova, note per il
porting, verdetto (tenere, correggere, rifare).

| Area | Moduli oggi | Domande principali |
|---|---|---|
| Modello dei dati | `unit`, `state`, `skills`, `statuses`, `zones`, `passives` | Definizioni e istanze; cosa è dato e cosa è codice |
| Tempo e turni | `timeline`, effetti di inizio e fine turno | Timeline a speed, risorse del turno (movimento, azione, AP), durate |
| Comandi e legalità | `commands`, `targeting` | Validazione; mosse legali enumerabili per i gambit |
| Coda di effetti ed eventi | `battle`, `effects`, `events` | Ordine depth-first, conseguenze, esito, KO a catena |
| Colpo e danno | `damage`, `DamageEffect` | Pipeline, roll e critici, elementi, fasi del colpo, reazioni prima e dopo |
| Modificatori e condizioni | `modifiers`, `conditions`, `passives`, `statuses` | Calcolo delle statistiche, condizioni, reazioni |
| Spazio | `board`, `targeting`, `zones` | Percorsi, aree, zone; altezza, orientamento (spinta e linea di vista fuori perimetro) |
| Contenuti e scenari | `src/content`, `content/` | Formato, validazione, cataloghi, determinismo, replay |
| Narrativa e obiettivi | — | Da progettare |

## Stato di partenza (9 dicembre 2026)

Sul branch `dev`: comandi → effetti → eventi su una coda depth-first;
timeline a speed; movimento, azione e AP; skill composte da effetti, con mira,
area e destinatari; stati; passive con modificatori condizionali e reazioni;
zone e percorsi con costi; elementi, roll e critici da un seed; esito con
squadre e boss. Contenuti in JSON, officina e arena web, CLI. 515 test. Le
reazioni delle passive non sono ancora committate.

## Metodo per ogni meccanica

Prima di implementarla, scrivere:

1. la scelta tattica che rende possibile, con un esempio e un controesempio;
2. input e legalità: cosa si consuma e quando;
3. effetti in ordine, modifiche allo stato ed eventi osservabili;
4. interazioni con KO, durate e meccaniche esistenti;
5. parametri modificabili e loro vincoli;
6. uno scenario minimo con il risultato atteso e un caso limite.
