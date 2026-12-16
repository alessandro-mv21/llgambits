# Il modello dei dati

Parte della specifica del motore ([indice della revisione](coverage.md)).
**Sintesi del 10 dicembre 2026** delle aree decise, **confermata** lo stesso
giorno con la [revisione completa](review/2026-12-10-revisione-completa.md).
Le regole stanno nei documenti delle singole aree:
qui ci sono solo le strutture e i loro legami.

Implemented in `src/engine/`: the structures are in `state.py`, `events.py` and
`defs/` (see the [code map](code-map.md)).

## In una frase

Il motore ha tre strati: i **vocabolari**, scritti nel codice (tipi di
effetto, eventi, condizioni); le **definizioni**, scritte come dati da chi
progetta (skill, stati, scenari); lo **stato della battaglia**, che nasce da
uno scenario e cambia **solo** applicando effetti.

## I tre strati

| Strato | Cosa contiene | Chi lo cambia | Quando |
|---|---|---|---|
| Vocabolari | tipi di effetto, eventi, trigger, condizioni, quantità, statistiche, comandi, formule | chi scrive il motore | tra una versione e l'altra |
| Definizioni | elementi, risorse, stati, passive, skill, zone, modelli di unità, scenari | chi progetta: file, editor, LLM nella fase 4 | prima della battaglia; mai durante |
| Stato | unità, celle, timeline, colpi in corso, variabili, obiettivi, dadi, registro | solo gli effetti | durante la battaglia |

Un'istanza **punta** alla sua definizione, non la copia: dieci Goblin
condividono la stessa skill *Attacco*. Per questo copiare lo stato (anteprima,
simulazione) costa poco: si copiano le istanze, non le definizioni.

## Definizioni

### Mattoni comuni

Non sono file a sé: compaiono dentro gli altri contenuti.

- **Modificatore:** statistica, operazione (*somma* o *moltiplica*), valore,
  `per` (una quantità, solo per le somme), condizione.
- **Condizione:** un albero di *tutte*, *almeno una*, *non* e condizioni
  semplici (confronto di una quantità, ha lo stato, è nello stato,
  relazione, il colpo) ([Modificatori e condizioni](conditions.md)).
- **Effetto:** un tipo del vocabolario, i suoi parametri, il destinatario,
  una condizione facoltativa (`if`), una probabilità facoltativa (`chance`).
- **Reazione:** trigger (evento, ruolo del portatore, filtri), condizione,
  effetti, limiti (una volta per turno, una volta per battaglia)
  ([Eventi e reazioni](events-and-reactions.md#i-trigger)).

### I contenuti

| Contenuto | Campi |
|---|---|
| Elemento | id, nome |
| Risorsa | id, nome, descrizione, `max`, `start`, `per_turn`, `all_units` |
| Stato | id, nome, descrizione, modificatori, reazioni, `charges` (massimo), `group`, `skips_turn` |
| Passiva | id, nome, descrizione, modificatori, reazioni |
| Skill | id, nome, descrizione, costi (risorsa, quantità), `free`, portata, `vertical_range`, area (forma, raggio, `vertical`), effetti, velocità di carica |
| Zona | id, nome, costo di movimento, reazioni |
| Modello di unità | id, nome, statistiche, skill, passive, risorse |
| Scenario | id, nome, griglia (facoltativa), unità, riserva, variabili, obiettivi, regia, `turn_limit` |

Durate di stati e zone e cariche iniziali non sono nella definizione: le
sceglie l'effetto che li applica.

**Statistiche:** `max_hp`, `attack`, `defence`, `speed` (obbligatorie);
`movement_range` (obbligatoria con la griglia); `jump` (2), `dodge_chance`
(0), `crit_chance` (10), `outgoing_damage` e `incoming_damage` (100), una
resistenza per elemento (0). Minimi e massimi sono in
[Modificatori e condizioni](conditions.md#statistiche).

**Area:** punto, palla, croce o *tutti*; raggio; dislivello massimo.

**Destinatari di un effetto:** in una skill, le unità dell'area con il
filtro dei lati (e se devono essere vive), le celle dell'area, chi usa la
skill. In una reazione: il portatore, la causa, il soggetto o l'altra unità
dell'evento, un'unità per id (regia).

**Mira:** una cella, un'unità (senza griglia) o nessuna (area *tutti*); la
stessa nei comandi, nelle cariche e in "usa una skill"
([Lo spazio](space.md#senza-griglia)).

### Lo scenario nel dettaglio

- **Griglia:** larghezza, altezza, ostacoli, `elevation`, zone iniziali.
  Assente: scenario senza griglia ([Lo spazio](space.md#senza-griglia)).
- **Unità:** id, modello (facoltativo), squadra, posizione, orientamento,
  boss, HP iniziali, prontezza iniziale, risorse, e qualunque campo del
  modello da sovrascrivere.
- **Riserva:** unità come sopra, senza posizione: la riceve quando entra.
- **Variabili:** nome e valore iniziale (intero).
- **Objectives:** `id` (unique in the scenario), result (victory, defeat or
  draw), text, condition, whether it is active at the start. With none written
  there are two defaults, `opponents_out` and `players_out`
  ([direction](direction.md#6-exact-rules-of-objectives-and-effects)).
- **Regia:** reazioni senza portatore ([La regia](direction.md)).

## Stato della battaglia

### La battaglia

| Campo | Cosa |
|---|---|
| Cataloghi | le definizioni usate, per id |
| Griglia | quella dello scenario, se c'è |
| Unità | tutte, nell'ordine dello scenario, poi la riserva |
| Zone | per cella: definizione, fonte, turni rimasti |
| Timeline | readiness of the turn of each unit (by id); the charges; the queue of extra turns |
| Turn in play | number, unit, extra, moved, acted, skipped, commands given; there is no “closed” flag, a finished turn is removed |
| Colpi in corso | per id, dal tiro difensivo alla conclusione (una reazione può aprirne un altro prima che il primo si concluda) |
| Variabili | nome → valore |
| Obiettivi | quali sono attivi |
| Limiti delle reazioni | per istanza: scattata in questo turno, in questa battaglia |
| Counters | turns started in the battle; effects applied so far; **one** counter that numbers statuses, zones, hits and charges, so that numbers never repeat and give the order of creation |
| Dadi | il generatore PCG32, creato dal seed ([Contenuti](content.md#per-il-porting)) |
| Esito | nessuno, oppure risultato e motivo |
| Registro | gli eventi, in ordine |
| Overflows | names of the calculations of the current effect that went beyond 64 bits, turned into events ([content](content.md#64-bit-checked-and-unchecked-sites)) |

### Le istanze

| Istanza | Campi |
|---|---|
| Unità | id, squadra, boss, statistiche base, skill (lista che la regia può cambiare), passive, stato (in campo, KO, uscita, in riserva), posizione, orientamento, HP, risorse, stati, turni iniziati |
| Risorsa di un'unità | valore, massimo, recupero |
| Stato su un'unità | definizione, fonte (l'ultima che l'ha applicato), turni rimasti (o permanente), cariche; l'ordine di applicazione, che una riapplicazione non cambia |
| Charge (timeline entry) | number (order of creation), caster, skill, aim cell or target unit or neither, fixed speed, readiness, `from_reaction` (a reaction started it, so its hits keep the tag). A turn needs no entry: the readiness is kept by unit id and the speed is read live |
| Colpo in corso | id, fonte, bersaglio, skill, il danno da fare (potenza o percentuale degli HP massimi, elemento), etichette, direzione, i tre tiri, le probabilità di critico e di schivata lette (vuote finché non lette), riduzioni, annullato |
| Queued effect | type, parameters, source, **lineage** (the reaction instances it descends from: the *origine* of rule 3) and **reaction** (the index in the log of the report of the nearest of them, or none) |
| Event | `kind`, `cause`, `subject`, `data` (keys as in the [vocabulary](events-and-reactions.md#il-vocabolario-degli-eventi)), `hit` (copy of the hit, or none), `reaction` (index in the log of the `reaction_fired` report of the nearest reaction it descends from, or none; set when the event is logged). A single event type serves every kind |

Units, statuses and zones also remember in which effect they were created, so
that they do not hear its events. A dialogue line in an event keeps the name of
the speaker (`speaker`) and, if it is a unit, its id (`unit`).

Le statistiche effettive **non si salvano**: si calcolano a ogni lettura
dalla base e dai modificatori di passive e stati.

## Le regole che tengono insieme tutto

1. **Solo gli effetti cambiano lo stato.** I comandi validano e producono
   effetti; gli eventi raccontano; le reazioni producono altri effetti.
   Interfaccia, controller e gambit leggono e basta. Tre eccezioni, per
   costruzione: il registro cresce a ogni evento, i dadi avanzano quando un
   effetto tira, i limiti delle reazioni si segnano quando una reazione
   scatta. Anche la meccanica interna (inizio e fine del turno, durate,
   recupero, KO, esito) è fatta di effetti, scritti nel codice.
2. **Le definizioni non cambiano durante la battaglia.** Ciò che cambia
   (le skill di un'unità date dalla regia, i turni rimasti di uno stato) sta
   nell'istanza.
3. **Ogni ordine è definito** ([Contenuti](content.md#determinismo)).
4. **Tutto è intero.**

## I vocabolari

L'elenco chiuso di ciò che il codice sa fare; i dettagli sono nelle aree.

| Vocabolario | Voci | Dove |
|---|---|---|
| Effetti dei contenuti | danno di un colpo (potenza, o percentuale degli HP massimi), danno indiretto, perdi HP, cura; applica e rimuovi stato, togli cariche; crea zona; guadagna, perdi, imposta risorsa; ritarda e anticipa il turno, turno extra, annulla le azioni in carica; esci, dialogo; usa una skill (reazioni); riduci e annulla il colpo (reazioni all'annuncio del colpo); rinforzo, obiettivo, variabile, dai e togli skill (regia) | aree di ciascuno |
| Effetti interni | passo, girati, paga i costi, spendi mossa e azione, inizio e fine del turno, durate, recupero, fasi del colpo, KO, carica, fine della battaglia | [La timeline](timeline.md#il-turno-passo-per-passo), [Il colpo](hits.md#le-fasi), [L'uso di una skill](events-and-reactions.md#luso-di-una-skill) |
| Eventi e trigger | la tabella normativa, con causa, soggetto e dati | [Eventi e reazioni](events-and-reactions.md#il-vocabolario-degli-eventi) |
| Condizioni e quantità | tutte, almeno una, non; confronto di una quantità (HP, risorsa, cariche di uno stato, azioni in carica, variabile, turni iniziati, conteggio, dislivello), ha lo stato, è nello stato, relazione, il colpo | [Modificatori e condizioni](conditions.md) |
| Statistiche | con i loro limiti | [Modificatori e condizioni](conditions.md#statistiche) |
| Comandi | muovi, usa skill, fine turno | [Comandi e legalità](commands.md) |

## Cosa è dato e cosa è codice

| Dato (si progetta) | Codice (si programma) |
|---|---|
| *Fuoco*: palla di raggio 1, danno di fuoco potenza 120 | il tipo di effetto *danno* e la sua formula |
| *Burning Mark*: al colpo dato, se l'altro ha Marchio, Bruciatura | il trigger "colpo dato", la condizione "ha lo stato" |
| *Stordito*: salta il turno | cosa vuol dire saltare un turno |
| Wiegraf, 300 HP, velocità 90 | come la velocità diventa prontezza |
| "Ramza non deve cadere" | quando si controllano gli obiettivi |

Restano **costanti del codice**: soglia della timeline 1000; roll da 95 a
105; critico ×250%; tetto di 1000 effetti per comando; tetto di 100 comandi
per turno; limite predefinito di 1000 turni; il generatore dei dadi, PCG32. Se servirà cambiarle da una battaglia all'altra, diventeranno un
contenuto *regole*.

## Per il porting

- **Definizioni:** risorse di Godot (`Resource`) o gli stessi file JSON letti
  al caricamento, con lo schema generato ([Contenuti](content.md#il-formato-come-ponte)).
- **Stato:** classi semplici (`RefCounted`), non nodi della scena: lo stato
  deve potersi copiare per anteprime e simulazioni, e i nodi no. `RefCounted`
  non ha una copia profonda: ogni classe dello stato ha il suo metodo di
  copia, che copia le istanze e condivide le definizioni. Se le definizioni
  sono `Resource`, non si copiano mai (`duplicate_deep()` esiste da Godot 4.5,
  ma qui non serve).
- **Vocabolari:** un tipo per effetto, evento e condizione, con un metodo
  "applica" o "vale".
- **Events:** one type with `kind` and a `data` dictionary, not one class for
  each kind: triggers filter on keys, serialization is immediate and in Godot it
  maps to a `Dictionary`.
- **Segnali:** comodi per far sapere all'interfaccia che è successo
  qualcosa, ma un gestore di segnale non deve mai cambiare lo stato. I segnali
  di Godot sono chiamate sincrone (differite solo con `CONNECT_DEFERRED`): un
  gestore che cambiasse lo stato lo farebbe a metà di un effetto. Deve
  mettere effetti in coda, altrimenti si perdono le regole 1–3 di
  [Eventi e reazioni](events-and-reactions.md).
- **Numeri:** divisione per difetto, limite dei 64 bit e dadi portabili sono
  in [Contenuti](content.md#per-il-porting).
- La scena (sprite, animazioni) **legge il registro** e lo racconta, con i
  suoi tempi: il motore ha già finito la catena quando la prima animazione
  parte.
