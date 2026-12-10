# La regia della battaglia

Parte della specifica del motore ([indice della revisione](coverage.md)).
**Decisa il 10 dicembre 2026**; non ancora implementata.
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

**Regia.**

- *R1:* skill Complimenta usata su Froggit → dialogo: «Froggit non ha capito
  cosa hai detto, ma è lusingato comunque.»
- *R2:* skill Risparmia usata su Froggit, se l'umore di Froggit è 0 → dialogo:
  «Froggit non sembra intenzionato ad andarsene.»
- *R3:* inizia il turno di Frisk, se l'umore di Froggit è almeno 1 → dialogo:
  «Froggit sembra restio a combattere.»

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
tre reazioni e due obiettivi. R1 e R2 possono stare anche in una passiva del
modello di Froggit (trigger: skill usata, io tra i destinatari; chi parla: il
narratore): con due Froggit nello stesso scenario, ognuno risponde per sé.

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

## Bozza del formato

Lo scenario guadagna quattro campi. `result` vale `victory`, `defeat` o
`draw`. Esempio ridotto per Froggit:

```json
{
  "variables": {},
  "reserve": [],
  "objectives": [
    {"result": "victory", "text": "Win the encounter",
     "condition": {"compare": {"quantity": "count", "team": "opponent", "state": "on_field"}, "op": "=", "value": 0}},
    {"result": "defeat", "text": "Frisk must not fall",
     "condition": {"unit_state": "ko", "of": "frisk"}}
  ],
  "direction": [
    {"trigger": {"event": "skill_used", "skill": "compliment", "target": "froggit"},
     "effects": [{"type": "dialogue", "id": "froggit_compliment", "lines": [
       {"speaker": "Narrator",
        "text": "Froggit didn't understand what you said, but was flattered anyway."}]}]}
  ]
}
```

## Per il porting

L'effetto *dialogo* è il punto in cui, nel gioco vero, si chiama lo strumento
di dialogo (Dialogue Manager, Dialogic, Ink, Yarn): ogni dialogo della regia
diventa una risorsa di quello strumento, ritrovata con il suo `id`
facoltativo. Variabili e obiettivi sono stato e
condizioni del combattimento: restano nel motore.
