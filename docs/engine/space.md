# Lo spazio

Parte della specifica del motore ([indice della revisione](coverage.md)).
**Decisa il 10 dicembre 2026**.

Implemented in `src/engine/`: see the [code map](code-map.md#space).

## In una frase

Ogni cella ha un'**altezza** fissa, che limita i passi di chi si muove e la
portata delle skill; ogni unità ha un **orientamento** (su, giù, sinistra,
destra), che cambia quando si muove, usa una skill o finisce il turno, e da
cui si calcola se un colpo arriva di **fronte**, di **lato** o alle
**spalle**.

## Cosa serve

Dal [banco di prova](coverage.md), solo FF Tactics:

| Meccanica | Con cosa si costruisce |
|---|---|
| Rilievi da scalare | altezza delle celle + statistica `jump` |
| Arcieri sulle torri, mischia che non arriva in cima | dislivello massimo della skill |
| Magie che non prendono chi sta troppo in alto o in basso | dislivello massimo dell'area |
| Vantaggio dell'altura | condizione sul dislivello + modificatore |
| Schivata dimezzata di lato e nulla alle spalle | direzione del colpo + condizione + modificatore |

## Cosa resta com'è

Griglia rettangolare, passi ortogonali, distanza di Manhattan, ostacoli fissi
che bloccano il movimento ma non le skill, costo di ingresso delle celle dato
dalle zone, aree a punto, palla e croce, percorso più economico con lo stesso
spareggio di oggi. L'altezza si **aggiunge** a questo: la distanza resta
quella in pianta, e salire non costa movimento.

## Altezza

### Definizione

Ogni cella ha un'altezza intera, 0 o più; senza indicazioni tutte valgono 0.
Le altezze non cambiano durante la battaglia, come gli ostacoli. Un'unità sta
all'altezza della sua cella. Il **dislivello** tra due celle è l'altezza
della seconda meno quella della prima.

Ostacolo e cella molto alta restano cose diverse: nell'ostacolo non entra
nessuno; sulla cella alta sale chi ha `jump` abbastanza.

### Movimento

Nuova statistica `jump`, modificabile come le altre. Un passo da una cella a
una vicina è possibile solo se il dislivello, in valore assoluto, è al
massimo `jump`: lo stesso limite vale in salita e in discesa. Salire non
costa movimento in più; il costo resta quello della zona della cella.

Il limite riguarda **i passi**, non le celle: un'unità messa dallo scenario o
da un rinforzo su una cella alta ci sta, ma per scendere deve rispettare
`jump`. Si legge `jump` effettivo al momento del movimento.

### Skill

Due nuovi limiti facoltativi; senza, l'altezza non conta.

- **Dislivello della mira** (`vertical_range`, sulla skill): il dislivello
  tra chi usa la skill e la cella mirata, in valore assoluto, non supera
  questo numero. Serve alla mischia: un Attacco con `vertical_range` 2 non
  arriva in cima a una torre.
- **Dislivello dell'area** (`vertical`, sull'area): l'area tiene solo le
  celle il cui dislivello dalla cella mirata, in valore assoluto, non supera
  questo numero. Serve alle magie di FF Tactics, che colpiscono un "piano"
  attorno al punto mirato.

Il dislivello dell'area si applica prima di tutto il resto: una cella tolta
non conta per trovare i destinatari, né per dire se la mira raggiunge
qualcosa. Per le cariche ([La timeline](timeline.md)) i destinatari si
calcolano alla risoluzione, con lo stesso filtro.

### Condizione

**Dislivello:** l'altezza del portatore meno quella dell'altra unità,
confrontata con un numero ("almeno 2" per chi sta sopra, "al massimo −2" per
chi sta sotto). Vuole un'altra unità (quella del colpo o dell'evento); senza,
è falsa.

Without a grid every difference in elevation is 0: with another unit in the
context "at least 2" is false, "0" is true, and with no other unit the
condition is false as always.

L'altezza **non** cambia il danno da sola: il vantaggio dell'altura, se si
vuole, è un modificatore con questa condizione. Così ogni regola sull'altezza
sta nei contenuti e si vede.

### Esempio: la torre dell'arciere

Griglia 5 × 3, x verso destra, y verso il basso; i numeri sono le altezze.

```
        x=0  x=1  x=2  x=3  x=4
y=0      0    1    2    5    5
y=1      0    1    2    4    4
y=2      0    0    0    0    0
```

**Arciere** in (3, 0), altezza 5. Skill *Arco*: portata 5, nessun limite di
dislivello. Passiva *Altura*: `outgoing_damage` ×125% se il dislivello verso
l'altra unità è almeno 2.
**Ramza** in (0, 0), altezza 0: `movement_range` 4, `jump` 2. Skill
*Attacco*: portata 1, `vertical_range` 2.
Una terza skill, *Fuoco*: area a palla di raggio 1, `vertical` 1.

| Domanda | Risposta |
|---|---|
| Ramza può arrivare in (3, 1)? | Sì, con costo 4: per esempio (1, 0), (2, 0), (2, 1), (3, 1). L'ultimo passo sale da 2 a 4: dislivello 2, uguale a `jump` |
| E con `jump` 1? | No: ogni via per (3, 1), (4, 1) e (4, 0) ha un passo di almeno 2, quindi la parte alta è irraggiungibile a qualunque distanza |
| Da (2, 0), accanto all'Arciere, Ramza può usare Attacco? | No: dislivello 5 − 2 = 3, oltre il `vertical_range` 2 |
| Da (3, 1)? | Sì: dislivello 5 − 4 = 1 |
| L'Arciere tira a Ramza in (0, 0): vale Altura? | Sì: dislivello 5 − 0 = 5, almeno 2 |
| E con Ramza in (3, 1)? | No: dislivello 5 − 4 = 1. Salire toglie il vantaggio |
| Fuoco mirato su (2, 1), alta 2: quali celle prende? | (2, 1), (2, 0) e (1, 1), alte 2, 2 e 1. Restano fuori (3, 1), alta 4, e (2, 2), alta 0 |

The path in the first row is one of the cheapest. The one the engine lists in
the legal commands is **(0, 1), (1, 1), (2, 1), (3, 1)**, and the reason is the
tie-break, which a rewrite has to reproduce exactly: Dijkstra's algorithm with a
frontier ordered by (cost, order of insertion), neighbours visited up, down,
left, right, and a cell's path replaced only by a **strictly** cheaper one. From
(0, 0) the neighbour below, (0, 1), is found before the one on the right,
(1, 0), so every tie between the two goes to the path through (0, 1).

## Orientamento

### Le quattro direzioni

Un'unità guarda **su** (y − 1), **giù** (y + 1), **sinistra** (x − 1) o
**destra** (x + 1), le stesse direzioni dei vicini della griglia.

**Verso una cella.** Per girare un'unità verso una cella si prende lo
spostamento d = cella − posizione e si sceglie l'asse più lungo: orizzontale
se |dx| > |dy|, verticale se |dy| > |dx|, nel verso del segno. Sulla
diagonale esatta (|dx| = |dy|) l'unità non si gira se guarda già uno dei due
versi possibili, altrimenti sceglie quello orizzontale. Se la cella è la sua,
non si gira.

**Verso il nemico più vicino.** Verso la cella del nemico in campo più
vicino; a parità di distanza, il primo nell'ordine dello scenario. Senza
nemici, giù.

### Quando cambia

| Momento | Nuovo orientamento |
|---|---|
| Inizio della battaglia, ingresso di un rinforzo | Quello scritto nello scenario o nella riserva; senza, verso il nemico più vicino |
| Ogni passo del movimento | La direzione del passo |
| Uso di una skill, anche da una reazione o all'inizio di una carica | Verso la cella mirata, prima dell'annuncio "skill usata" |
| Fine del turno | Quello scelto con il comando di fine turno; senza scelta, resta |

Il movimento gira l'unità **a ogni passo**, non solo alla fine: se qualcosa
la colpisce a metà strada, la trova girata come il passo appena fatto.
Quando una carica si risolve, chi l'ha lanciata non si gira di nuovo.

Evento nuovo: *unità girata* (unità, prima, dopo, motivo: passo, skill, fine
turno, ingresso). Solo se l'orientamento cambia davvero.

Two details matter for the log. A step emits `unit_turned` (if the facing
changes) and **then** `step`. A unit that enters the battle gets `unit_turned`
(reason `entered`) even if the facing does not change.

**A step onto a cell that has been occupied meanwhile** (a reaction can bring a
unit onto the path) does not happen: the log says `effect_skipped` with why
`occupied`, the movement ends there and the move counts as used. Occupancy, KO
units included, is the only thing checked again at each step: the cost and the
`jump` of the path were checked with the command.

Il controller automatico, senza indicazioni, finisce il turno guardando il
nemico più vicino.

### Direzione del colpo

Il colpo registra da dove arriva rispetto al bersaglio
([Il colpo](hits.md)): **fronte**, **lato** o **spalle**. Si calcola
all'inizio del colpo, nel tiro difensivo, con la posizione di chi colpisce e
l'orientamento del bersaglio in quel momento. Il danno indiretto non ha
direzione.

Le due diagonali che passano per il bersaglio dividono la griglia in quattro
spicchi: quello davanti è il fronte, quello dietro le spalle, i due ai lati
il lato. Sulle diagonali vince la direzione più avanti, come in FF Tactics: le
celle sulle diagonali davanti sono di fronte, quelle sulle diagonali dietro di
lato. In numeri:

- d = posizione di chi colpisce − posizione del bersaglio;
- v = orientamento del bersaglio come vettore: su (0, −1), giù (0, 1),
  sinistra (−1, 0), destra (1, 0);
- avanti = dx·vx + dy·vy; di lato = |dx·vy − dy·vx|;
- **fronte** se avanti ≥ di lato, **spalle** se −avanti > di lato,
  altrimenti **lato**.

Chi si colpisce da solo, o colpisce dalla cella del bersaglio, colpisce di
fronte: avanti e di lato valgono 0. Per un'area la direzione viene da chi usa
la skill, non dal centro dell'area.

**Condizione:** "il colpo arriva da" una o più direzioni. Vuole un colpo;
senza, è falsa. Vale sia per il bersaglio ("mi colpiscono alle spalle") sia
per chi colpisce ("colpisco alle spalle"), perché la direzione è del colpo.

### Esempio: alle spalle di Wiegraf

Griglia piana. **Wiegraf** in (2, 2), guarda giù, `dodge_chance` 20. Ogni
unità ha la passiva *Fianchi scoperti*, con due modificatori condizionali su
`dodge_chance`: ×50% se il colpo arriva di lato, ×0% se arriva alle spalle.
Una regola che vale per tutti, come questa, oggi va data a ogni unità; se
capiterà spesso, le passive potranno avere `all_units` come le risorse (area
dei contenuti).

In the example content of the repository
(`tests/engine/fixtures/content`, scenario `wiegraf`) only Wiegraf has the
passive: Ramza's `dodge_chance` is 0, so on him it could not be observed.

Direzione dei colpi su Wiegraf (v = (0, 1)) a seconda di dove sta chi colpisce:

| Chi colpisce da | avanti | di lato | Direzione | Schivata di Wiegraf |
|---|---|---|---|---|
| (2, 3) | 1 | 0 | fronte | 20 |
| (3, 3) | 1 | 1 | fronte (diagonale davanti) | 20 |
| (1, 2) | 0 | 1 | lato | 10 |
| (3, 1) | −1 | 1 | lato (diagonale dietro) | 10 |
| (4, 3) | 1 | 2 | lato | 10 |
| (2, 1) | −1 | 0 | spalle | 0 |
| (3, 0) | −2 | 1 | spalle | 0 |

Il turno di **Ramza**, in (3, 4), guarda su, `movement_range` 4:

| # | Cosa succede | Orientamento di Ramza |
|---|---|---|
| 1 | Passi in (3, 3), (3, 2), (3, 1) | su, su, su |
| 2 | Passo in (2, 1) | sinistra |
| 3 | Usa Attacco mirando (2, 2): si gira verso la cella | giù |
| 4 | Il colpo arriva a Wiegraf alle spalle: schivata 20 × 0% = 0 | giù |
| 5 | Fine del turno senza scelta | giù |

Se al punto 5 Ramza scegliesse *su*, il prossimo colpo di Wiegraf, da (2, 2),
gli arriverebbe alle spalle: d = (0, 1), v = (0, −1), avanti = −1.

## Casi limite

- **Cella di partenza più alta di `jump`:** l'unità ci sta; il limite vale
  solo per i passi.
- **`jump` cambiato a metà battaglia:** conta il valore effettivo quando
  l'unità si muove.
- **Mira su una cella vuota:** il dislivello della mira si misura con
  l'altezza della cella.
- **Skill su di sé:** dislivello 0, orientamento invariato.
- **Unità KO a metà percorso:** i passi successivi non avvengono, e nemmeno
  le loro rotazioni.
- **Contrattacco:** chi contrattacca usa una skill, quindi si gira verso la
  cella mirata; il colpo che aveva subito era già stato calcolato.
- **Colpo di una carica:** la direzione si calcola con la posizione di chi
  ha caricato al momento della risoluzione.
- **Unità uscita o in riserva:** non ha orientamento che conti; lo riceve
  quando entra.

## Senza griglia

*Decisa il 10 dicembre 2026.*

Uno scenario senza `board` si gioca senza griglia, come un gioco a turni
classico (E33, Undertale): due schieramenti, nessuno si muove, ogni skill
raggiunge chiunque. Timeline, colpo, reazioni, risorse, stati e regia non
guardano lo spazio, quindi non cambiano.

| Cosa | Con la griglia | Senza griglia |
|---|---|---|
| Movimento | passi, `movement_range`, `jump` | non esiste |
| Mira | una cella entro la portata | un'unità qualunque; portata e dislivelli non contano |
| Area a punto | la cella mirata | l'unità mirata |
| Area *tutti* (nuova) | le unità in campo che passano il filtro | uguale |
| Palla, croce, effetti sulle celle (zone) | sì | no: lo scenario non è valido se una sua unità ha skill così |
| Altezza e orientamento | come sopra | non esistono: dislivello 0, colpo sempre di fronte |
| Rinforzi | la cella indicata, o la libera più vicina | in coda al loro schieramento |
| Ordine dei destinatari | distanza dalla mira, poi y, poi x | ordine dello scenario |

L'area *tutti* serve anche con la griglia ("tutti i nemici"). Una skill con
area *tutti* non si mira: punta sempre la cella di chi la usa, e i
destinatari sono tutte le unità in campo che passano il filtro, dalla più
vicina a chi la usa.

La mira è quindi di tre tipi: una cella, un'unità (senza griglia) o nessuna
(area *tutti*). È la stessa nei comandi, nelle cariche e in "usa una skill"
delle reazioni.

Lo stesso modello di unità serve sulla griglia e senza (il gruppo di E33 passa
dal Lampmaster al combattimento avanzato). Senza griglia `movement_range`,
`jump`, `vertical_range`, `vertical` e l'orientamento si ignorano; lo scenario
non è valido solo se una sua unità ha, anche dalla regia, skill con palla,
croce o effetti sulle celle, o se una condizione guarda le celle.

Two consequences of the table as implemented. A KO unit can be aimed at in
both modes: with a grid its cell stays aimable, without one the unit is aimed
at while it is on the field or KO, and one that has exited or is in the
reserve cannot be (`"x" cannot be targeted`). Aiming is a different question
from reaching: the recipients of an entry are still filtered by `alive`, so a
skill with `alive: true` aimed at a KO unit is refused with `"x" reaches no
one`, while a revive written with `alive: false` can be aimed at it. Example:
Ivy is KO, Zed has exited; Mira's `raise` (`to: units`, `sides: [ally]`,
`alive: false`, revive 5) has one aim, Ivy, and her `strike` (`alive: true`)
has none: aimed at Ivy it says `"ivy" reaches no one`, at Zed `"zed" cannot be
targeted`. A reinforcement comes after all the units of the scenario in the
order of the units, which without a grid is also the order of the recipients.

## Fuori dal perimetro

Non servono al banco di prova; qui solo come si aggiungerebbero.

- **Linea di vista** e traiettorie bloccate dal terreno: un filtro in più
  sulle mire.
- **Spinta**: un effetto che sposta un'unità di una o più celle, rispettando
  ostacoli e `jump`.
- **Salto in orizzontale** sopra i vuoti, **danni da caduta**, **terreno che
  cambia**.
- **Portata che cresce con l'altezza** (gli archi di FF Tactics): oggi la
  portata non è una statistica.
- **Effetto "gira"** nei contenuti, per far girare un'unità da una skill o
  dalla regia.

## Bozza del formato

Le altezze si chiamano `elevation`, perché `height` nel tabellone è già il
numero di righe. Una riga per y, come la griglia disegnata sopra:

```json
"board": {
  "width": 5, "height": 3,
  "elevation": [[0, 1, 2, 5, 5], [0, 1, 2, 4, 4], [0, 0, 0, 0, 0]]
}
```

Nell'unità: `"facing": "up"` (facoltativo) e `"jump": 2` tra le statistiche
(predefinito 2). Nella skill: `"vertical_range": 2`; nell'area:
`{"shape": "ball", "radius": 1, "vertical": 1}`. Nel comando di fine turno:
`facing` facoltativo. Le condizioni seguono il formato di
[Modificatori e condizioni](conditions.md).
