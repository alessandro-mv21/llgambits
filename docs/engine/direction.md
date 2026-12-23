# La regia della battaglia

Parte della specifica del motore ([indice della revisione](coverage.md)).
**Decisa il 10 dicembre 2026**.

Implemented in `src/engine/`: see the [code map](code-map.md#the-direction-of-the-battle).
Si appoggia su [Eventi e reazioni](events-and-reactions.md).

## In una frase

La regia è la battaglia stessa come portatore di reazioni: con le sue
variabili, i suoi obiettivi e le sue unità in riserva, racconta la battaglia e
la cambia mentre succede.

## Cosa serve

Dal [banco di prova](coverage.md):

- **FF Tactics:** dialoghi a metà battaglia, rinforzi, obiettivi come
  "proteggi X" o "sconfiggi il capo";
- **Undertale:** azioni che cambiano lo stato del nemico senza danno,
  vittoria senza KO (risparmiare), dialoghi che dipendono da cosa è successo;
- **Lampmaster:** fasi del boss (sotto una soglia di HP cambia).

Tutto vive nello **scenario**: ogni battaglia ha la sua regia.

## Le parti

### 1. Variabili

Numeri interi con un nome, della battaglia, con un valore iniziale nello
scenario ("fase del boss", "dialoghi già visti"). Un sì/no è una variabile che
vale 0 o 1. Si cambiano con un effetto (imposta, aggiungi) e si leggono con
una condizione (confronto con un numero).

I contatori che appartengono a un'unità (lo "stato d'animo" di un nemico di
Undertale, uno per nemico) non sono variabili della regia, ma **risorse**
dell'unità (vedi l'area delle risorse).

### 2. Reazioni della regia

Sono reazioni come le altre ([Eventi e reazioni](events-and-reactions.md)),
con la regia come portatore e nessuna fonte:

- **trigger:** un tipo di evento, o qualsiasi evento, con filtri facoltativi
  sugli attori e sui dati (un'unità precisa, una squadra, una skill, un
  motivo): "una skill qualsiasi usata su Froggit", "un'unità della squadra del
  giocatore va KO" ([i trigger](events-and-reactions.md#i-trigger));
- **condizione:** sullo stato della battaglia, con soggetti indicati per nome
  o per squadra (vedi *Cosa serve dalle altre aree*);
- **effetti:** quelli della regia (sotto) e quelli normali, diretti a
  un'unità per nome o alle unità dell'evento (la causa, il soggetto);
- **limiti:** una volta per battaglia è il caso più comune.

La regia reagisce per ultima (regola 2). Il danno che infligge è indiretto e
senza fonte, come quello delle zone dello scenario.

### 3. Effetti della regia

| Effetto | Cosa fa |
|---|---|
| Dialogo | Righe in ordine, ognuna con chi parla (un'unità per id o per ruolo, o un nome libero) e il testo; un `id` facoltativo; emette un evento *dialogo* |
| Rinforzo | Fa entrare un'unità della riserva in una cella, con una prontezza |
| Uscita | Fa uscire un'unità dalla battaglia senza KO, con un motivo (risparmiata, fuggita) |
| Obiettivo | Attiva o disattiva un obiettivo |
| Variabile | Imposta o aggiunge un valore |
| Skill | Dà o toglie una skill a un'unità (nuove mosse nella fase 2 del boss) |

L'uscita e il dialogo sono effetti normali, usabili ovunque. L'uscita serve
alle skill (Risparmia di Undertale); il dialogo anche alle passive e agli
stati: le risposte di un nemico alle ACT stanno nel suo modello di unità, e
due Froggit nello stesso scenario rispondono ognuno per sé, senza regole
doppie nella regia. Il dialogo è un evento e basta: il motore non si ferma. È
l'interfaccia a mostrarlo, nell'ordine del registro.

### 4. Obiettivi

Condizioni sullo stato della battaglia, viste dal **giocatore**, ognuna con un
testo da mostrare ("Sconfiggi Wiegraf", "Ramza non deve cadere"):

- **vittoria:** se vale, il giocatore vince;
- **sconfitta:** se vale, il giocatore perde;
- **pareggio:** se vale, la battaglia finisce senza vincitori (una fuga, una
  tregua).

Si controllano ogni volta che la coda degli effetti si svuota
([Contenuti](content.md#fine-della-battaglia)). Se nello stesso controllo
valgono obiettivi con esiti diversi, è pareggio. Uno scenario senza obiettivi
ha quelli di oggi: vince chi resta con unità in campo (o con i boss, se ci
sono). Con unità in riserva gli obiettivi vanno scritti, altrimenti lo
scenario non si carica: quelli predefiniti chiuderebbero la battaglia prima
dei rinforzi. Gli obiettivi attivi si vedono nell'interfaccia; la regia può
cambiarli (evento *obiettivo cambiato*).

| Esempio | Obiettivo |
|---|---|
| Sconfiggi il capo | vittoria: Wiegraf è KO |
| Proteggi | sconfitta: Rafa è KO |
| Sopravvivi | vittoria: Ramza ha iniziato 10 turni |
| Raggiungi | vittoria: un'unità del giocatore è sulla cella (5, 0) |
| Risparmia o sconfiggi | vittoria: nessun nemico è in campo |

"Sopravvivi" conta i turni di un'unità. I turni della battaglia contano quelli
di tutte le unità: "è iniziato il turno 10", con sei unità, arriva prima del
secondo giro.

### 5. Unità in campo, KO, uscite, in riserva

Un'unità è in uno di quattro stati:

- **in campo:** sulla board e nella timeline;
- **KO:** resta sulla board e occupa la cella, come oggi;
- **uscita:** lascia la board e la timeline, perde gli stati, le sue cariche
  si annullano e le sue reazioni smettono di ascoltare; per gli obiettivi non
  è in campo;
- **in riserva:** definita nello scenario, ma non ancora entrata.

**Reviving.** The effect `revive` (`amount` or `max_hp_percent`, as for `heal`)
is the way back from KO: it brings a KO unit back on the field, on its own
cell, with no statuses (KO took them) and its facing and resources as they
were. It joins the timeline with readiness 0, as a reinforcement does, so it
waits for its turn like one. Example: b has 60 maximum HP and falls; `revive`
with `max_hp_percent` 25 gives it 15 HP (25% of 60), readiness 0, and emits
`revived` with `amount` 15 and `hp` 15 (cause: the source of the effect, if
any). Edge cases:

- Any recipient that is not KO (fighting, exited, in the reserve) is left
  untouched and the log says `effect_skipped` with `why` `not_ko`. A unit at 0
  HP whose KO is not applied yet is not KO either, so `revive` on it is
  skipped with `not_ko`; only a reaction to `knocked_out` can save it.
- The hit points are at least 1 and at most the effective maximum: `amount` 100
  on a unit with 60 gives 60; 1% of 60 rounds down to 0 and gives 1; with a
  passive that takes 20 off the maximum, `amount` 100 gives 40.
- The passives of the unit hear `revived` (they never stopped existing; `born`
  is not reset). The statuses that came off in the KO do not come back.
- An extra turn the unit was waiting for stays in the queue and is played when
  its turn comes, since the unit fights again; one that comes before the
  revival is lost, as for any unit that does not fight.
- In a skill, `revive` needs `to` `units` and `alive` false: only a KO unit
  can be revived, and the load fails with `revive needs to=units with
  alive=false: it only acts on knocked out units` otherwise.

### 6. Exact rules of objectives and effects

**Objectives.** Every objective has an `id`, unique in the scenario, so that
`set_objective` can name it; the list of the ones that hold goes into
`battle_ended`. A scenario with no objectives has two, with fixed ids:
`opponents_out` (victory) and `players_out` (defeat). A team is out when it has
no boss on the field, or, if it has no boss at all, no unit on the field. If the
objectives that hold have different results, the battle is a draw. The check
is made after the whole chain, so a boss that is revived in the chain of its own
knock out (see [Reraise](events-and-reactions.md#2-valutazione-e-ordine)) never
leaves its team without a boss, and the battle goes on.

**Dialogue.** In the event each line has `speaker` (the name of the unit, or the
free text written in the file) and `unit` (the id of the unit, or null), so that
the interface can tell a character from a narrator. A `speaker` written as
`bearer`, `other`, `cause`, `subject` or a unit id is resolved from the event the
reaction answers; a word that stands for nobody stays as written. The `if` of a
dialogue effect is different: the effect has no recipient, so there `other` is
nobody.

**Entering.** Only a unit in reserve can enter. It takes the cell asked for or
the nearest free one (distance, then y, then x); with no free cell it stays in
reserve and the log says `entry_failed`. It hears none of the events of the
effect that brought it in. On a grid it is turned as the reserve wrote it, or
else toward the nearest fighting enemy, or else down, and `unit_turned` (reason
`entered`) is emitted even if nothing changes. In the order of the units, the
reserve comes after the units of the scenario, in the order it is listed.

**Exiting.** A unit on the field or KO can exit: it frees its cell, loses its
statuses (reason `exited`) and its charges; the zones it created stay. If it was
the unit in turn, the turn ends with no `turn_closing`. A unit with 0 HP that
exits before its KO is applied is never knocked out.

**Skills and variables.** `give_skill` adds at the end of the list, without
duplicates; `take_skill` removes; neither emits an event, and only the list of
available commands changes (a charge already started still resolves).
`set_variable`, `add_variable` and `set_objective` emit an event only if
something changes.

## Eventi nuovi

- **Skill usata** (annuncio): chi, quale skill, quale cella, quali
  destinatari. Arriva dopo i costi; le reazioni si risolvono prima degli
  effetti della skill (regola 1), quindi un dialogo arriva prima di ciò che la
  skill fa ([L'uso di una skill](events-and-reactions.md#luso-di-una-skill)).
- **Dialogo**, **variabile cambiata**, **unità entrata**, **unità uscita**,
  **obiettivo cambiato**, **battaglia finita**.

Chi li causa, chi li subisce e quali dati portano è nella
[tabella degli eventi](events-and-reactions.md#il-vocabolario-degli-eventi).

## Cosa serve dalle altre aree

- **Condizioni** (area dei modificatori e delle condizioni): soggetti per nome
  e per squadra, conteggi ("nessun nemico in campo"), variabili, numero del
  turno, posizione; "e", "o", "non".
- **Condizioni sugli effetti delle skill** (stessa area): "Risparmia fa uscire
  il bersaglio *se* il suo stato d'animo è almeno 1".
- **Risorse sulle unità** (area delle risorse), anche sui nemici.

## Esempio 1: Undertale, Froggit

**Scenario.** Frisk (giocatore) contro Froggit (avversario). Froggit ha la
risorsa *umore* a 0. Skill di Frisk: *Attacco*; *Complimenta* (umore +1 al
bersaglio, nessun danno); *Risparmia* (se l'umore del bersaglio è almeno 1, il
bersaglio esce, risparmiato).

**Reazioni.** R1 e R2 stanno in una passiva del modello di Froggit, R3 nella
regia dello scenario.

- *R1* (passiva di Froggit): skill Complimenta usata su di lui → dialogo:
  «Froggit non ha capito cosa hai detto, ma è lusingato comunque.»
- *R2* (passiva di Froggit): skill Risparmia usata su di lui, se il suo umore è
  0 → dialogo: «Froggit non sembra intenzionato ad andarsene.»
- *R3* (regia): inizia il turno di Frisk, se l'umore di Froggit è almeno 1 →
  dialogo: «Froggit sembra restio a combattere.»

**Obiettivi.** Vittoria: nessun nemico in campo. Sconfitta: Frisk è KO.

| Comando | Effetti ed eventi, in ordine |
|---|---|
| Frisk: Risparmia su Froggit | Skill usata → R2 (umore 0): dialogo. L'effetto condizionato non fa nulla |
| Frisk: fine turno; Froggit attacca e finisce il turno | … |
| *(inizio turno di Frisk)* | R3 no (umore 0) |
| Frisk: Complimenta su Froggit | Skill usata → R1: dialogo. Poi umore +1 (risorsa cambiata) |
| Frisk: fine turno; Froggit attacca e finisce il turno | … |
| *(inizio turno di Frisk)* | R3 sì: dialogo |
| Frisk: Risparmia su Froggit | Skill usata → R2 no (umore 1). Froggit esce (unità uscita, risparmiata). Fine catena: obiettivo "nessun nemico in campo" → vittoria |

Nessuna riga di codice specifica di Undertale: sono una risorsa, tre skill,
tre reazioni e due obiettivi. R1 e R2 stanno in una passiva del modello di
Froggit, con il trigger `skill_used` e il filtro `recipient` con
`relation: ["self"]` («io tra i destinatari»): ogni Froggit risponde per sé,
senza scrivere il suo id, quindi due Froggit nello stesso scenario
risponderebbero ognuno solo alle skill usate su di lui. R3 guarda l'inizio del
turno di Frisk e l'umore di un'unità precisa, perciò sta nella regia. La
condizione di R2 legge l'umore del portatore (`of: bearer`), non di un id.
Un Risparmia che non fa nulla (l'uscita condizionata saltata) non ha un evento
a cui reagire: R2 si aggancia alla skill usata, che arriva prima degli effetti
e quindi vede ancora l'umore di prima.

## Esempio 2: FF Tactics, schema di una battaglia di storia

- **Obiettivi:** vittoria se Wiegraf è KO; sconfitta se Ramza o Rafa sono KO.
- **Rinforzi:** al turno 4 della battaglia (una volta) dialogo, poi due
  cavalieri della riserva entrano sul bordo destro.
- **Fase del boss:** Wiegraf sotto il 50% (una volta) → dialogo; stato
  permanente *Furia* (attacco +30%); gli viene data la skill *Spada sacra*.

## Casi limite

- **Rinforzo su una cella occupata:** entra nella cella libera più vicina
  (distanza, poi y, poi x); se non ce n'è, non entra e il registro lo dice.
- **Uscita di chi ha creato zone:** le zone restano, con la loro fonte, come
  quando chi le ha create va KO.
- **Uscita durante la propria azione:** come il KO dell'attore, il turno
  finisce.
- **Reazioni alla fine della battaglia:** l'esito si fissa prima dell'evento
  *battaglia finita*; le sue reazioni scattano (un dialogo di vittoria) e i
  loro effetti si applicano, ma l'esito non cambia e nessun turno inizia.
- **Variabile o unità non definite** nello scenario: errore al caricamento.

## Format

A scenario has four fields for the direction: `variables`, `reserve`,
`objectives` and `direction`. An objective has an `id`, a `result` (`victory`,
`defeat` or `draw`), a `text` for the player, a `condition` and, optionally,
`active` (default true). A reaction of the direction has a `trigger`, an
optional `condition` and `limit`, and `effects`; each entry wraps the effect in
`effect` and names its recipient in `to` (the effects with no recipient, such as
`dialogue`, `enter` or `set_variable`, have no `to`), with an optional `if` and
`chance`. These are the fields of the Froggit example (the reactions to the
skills used on Froggit are not here: they are a passive of its model, shown
below):

```json
{
  "variables": {},
  "reserve": [],
  "objectives": [
    {"id": "no_enemies", "result": "victory", "text": "Win the encounter",
     "condition": {"compare": {"quantity": "count", "team": "opponent", "state": "on_field"}, "op": "=", "value": 0}},
    {"id": "frisk_down", "result": "defeat", "text": "Frisk must not fall",
     "condition": {"unit_state": "ko", "of": "frisk"}}
  ],
  "direction": [
    {"trigger": {"event": "turn_started", "subject": {"unit": "frisk"}},
     "condition": {"compare": {"quantity": "resource", "resource": "mood", "of": "froggit"}, "op": ">=", "value": 1},
     "effects": [
       {"effect": {"type": "dialogue", "id": "froggit_reluctant", "lines": [
         {"speaker": "Narrator", "text": "Froggit seems reluctant to fight you."}]}}
     ]}
  ]
}
```

A passive has `reactions` written the same way. This is the first reaction of
Froggit's passive: the trigger asks that the bearer itself is among the
recipients of Compliment (`recipient` is an actor filter, like `cause` and
`subject`, and holds if at least one recipient matches it), so it answers for
whoever carries the passive:

```json
{"trigger": {"event": "skill_used", "skill": "compliment", "recipient": {"relation": ["self"]}},
 "effects": [
   {"effect": {"type": "dialogue", "id": "froggit_compliment", "lines": [
     {"speaker": "Narrator",
      "text": "Froggit didn't understand what you said, but was flattered anyway."}]}}
 ]}
```

## Per il porting

L'effetto *dialogo* è il punto in cui, nel gioco vero, si chiama lo strumento
di dialogo (Dialogue Manager, Dialogic, Ink, Yarn): ogni dialogo della regia
diventa una risorsa di quello strumento, ritrovata con il suo `id`
facoltativo. Variabili e obiettivi sono stato e
condizioni del combattimento: restano nel motore.
