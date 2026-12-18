# Modificatori e condizioni

Parte della specifica del motore ([indice della revisione](coverage.md)).
**Decisa il 10 dicembre 2026**.

Implemented in `src/engine/`: see the [code map](code-map.md#modifiers-and-conditions).

## In una frase

Un **modificatore** cambia una statistica di un'unità finché la sua
condizione vale; una **condizione** è una domanda sì/no sullo stato della
battaglia, vista da qualcuno ("io", "l'altro") e combinabile con "e", "o",
"non". Le stesse condizioni servono a modificatori, reazioni, effetti, regia e
obiettivi.

## Cosa serve

Le altre aree hanno lasciato qui le loro richieste:

| Richiesta | Da | Come la copre questa area |
|---|---|---|
| "Il colpo non è da reazione" | [Il colpo](hits.md) | condizione sul colpo + *non* |
| "Il colpo arriva da", dislivello | [Lo spazio](space.md) | condizione sul colpo, quantità *dislivello* |
| Risorsa rispetto a un numero o al massimo, cariche | [Risorse e stati](resources-and-statuses.md) | quantità e confronti |
| Unità per nome o per squadra, conteggi, variabili, turno, posizione | [La regia](direction.md) | soggetti, quantità, conteggi |
| "Risparmia fa uscire il bersaglio *se*…" | [La regia](direction.md) | condizioni sugli effetti |
| Le stesse condizioni per modificatori e reazioni | [Eventi e reazioni](events-and-reactions.md) | un solo vocabolario |

## Modificatori

### Cosa resta com'è

Un modificatore è: statistica, operazione (*somma* o *moltiplica* per una
percentuale), valore, condizione facoltativa. Lo portano passive e stati.

Il valore effettivo di una statistica si calcola ogni volta che si legge:

1. base + tutte le somme;
2. × tutte le moltiplicazioni, in interi, arrotondando per difetto **una
   volta sola**, alla fine;
3. limitato tra il minimo e il massimo della statistica.

L'ordine dei modificatori non conta: somme e prodotti sono commutativi. Così
il risultato non dipende da chi ha applicato cosa per primo.

**Esempio.** Attacco base 20; *Furia* +5; *Augmented Attack* ×150%;
*Debolezza* ×80%. (20 + 5) × 150 × 80 / 100² = **30**. Arrotondando a ogni
passo verrebbe 25 × 1,5 = 37, poi 37 × 0,8 = 29: l'arrotondamento unico
evita che l'ordine cambi il risultato.

Le condizioni si valutano a ogni lettura, nel contesto del colpo se ce n'è
uno. Un modificatore può quindi accendersi a metà di una catena: se il primo
colpo di una skill porta gli HP sotto il 10%, il secondo colpo trova At
Death's Door attivo.

### Statistiche

Dopo le altre aree: `max_hp`, `attack`, `defence`, `speed`,
`movement_range`, `jump`, `dodge_chance`, `crit_chance`, `outgoing_damage`,
`incoming_damage` e una resistenza per elemento. `ap_per_turn` sparisce (ora
gli AP sono una [risorsa](resources-and-statuses.md)).

Il valore effettivo resta tra questi limiti (passo 3 del calcolo):

| Statistica | Minimo | Massimo |
|---|---|---|
| `max_hp` | 1 | — |
| `attack`, `defence`, `movement_range`, `jump` | 0 | — |
| `speed` | 0 (fermo, vedi [La timeline](timeline.md#casi-limite)) | — |
| `dodge_chance`, `crit_chance` | 0 | 100 |
| `outgoing_damage`, `incoming_damage` | 0 | — |
| `resistance.<id>` | −100 | 100 |

La velocità non ha più un massimo: con la prontezza una velocità alta non
porta mai a un'attesa zero.

**Elementi come contenuti.** Oggi gli elementi sono cinque, fissi nel codice.
Diventano contenuti, come le risorse (`id`, `name`): ognuno porta con sé una
resistenza, `resistance.<id>`. Il fisico resta l'unico elemento speciale,
ridotto dalla difesa e senza resistenza, come deciso nel [colpo](hits.md).
E33 ne ha otto, FF Tactics altri ancora: si aggiungono senza toccare il
motore.

### Breaking a statistic down

`stat_breakdown` (in `stats.py`) walks the modifiers once and gives back, with
the effective value, everything it is made of; `stat` is its `value`, so the
two cannot disagree. It is a read-only query: a game can use it to show *why*
a statistic is what it is.

- `base`: the value before any modifier (0 if the unit has none).
- `parts`: the modifiers of that statistic whose condition holds in this
  context, in the order they are applied (passives, then statuses in the order
  they were applied). Each part has its `source` (`passive:<id>` or
  `status:<id>`), its `op`, its `value` and the modifier itself. For an `add`
  the value is the one the modifier contributes: `value` times the quantity it
  reads (`per`), 0 if the quantity is missing. For a `mul` it is the percentage.
- `unlimited`: the result of the calculation before the limits of the
  statistic; `value` is `unlimited` kept between those limits.

Modifiers whose condition does not hold are not parts: they do not count. The
same unit can therefore have different parts for different `other` and `hit`.

Example: attack 20 (base), a passive `mul` 150, a status `add` 5 and a status
`mul` 80. The parts are `passive:<id> mul 150`, `status:<id> add 5` and
`status:<id> mul 80`; the calculation is (20 + 5) * 150 * 80 / 100^2, so
`unlimited` and `value` are 30. For `dodge_chance` 90 with an `add` 200 the
`unlimited` is 290 and the `value` 100.

### Valori a scalini

Un modificatore di tipo *somma* può avere un valore **per** una quantità
(sotto): il valore si moltiplica per la quantità letta in quel momento.
"+10% di danno per ogni grado" si scrive con un solo modificatore, invece di
uno per grado con la sua condizione. Solo per le somme: una moltiplicazione
"per carica" sarebbe una potenza, difficile da leggere.

## Condizioni

### Io e l'altro

Ogni condizione si valuta in un **contesto**, che dice chi sono "io" e
"l'altro" e quali dati ci sono:

| Dove | Io | L'altro | Dati |
|---|---|---|---|
| Modificatore | chi porta la passiva o lo stato | l'altra unità del colpo, se c'è | il colpo, se c'è |
| Condizione di una reazione | il portatore; per una zona chi l'ha creata; per la regia nessuno | l'altra unità dell'evento | l'evento, con la sua causa e il suo soggetto, e il suo colpo se ne ha uno |
| Condizione di un effetto | chi usa la skill, o il portatore della reazione | il destinatario dell'effetto | il colpo o l'evento da cui viene |
| Obiettivo | nessuno | nessuno | nessuno |

**L'altra unità di un evento:** se io l'ho causato, chi lo subisce; se io lo
subisco, chi l'ha causato; se non ci sono, chi lo subisce, oppure chi l'ha
causato se nessuno lo subisce.

**Causa e soggetto.** In una reazione, e nelle condizioni dei suoi effetti,
si nominano anche la **causa** e il **soggetto** dell'evento, come li fissa la
[tabella degli eventi](events-and-reactions.md#il-vocabolario-degli-eventi).
Servono dove "l'altro" non basta: chi crea una zona di cura e chiude il turno
sulla sua cella è il soggetto di un evento senza causa, quindi per lui l'altro
è nessuno; la zona cura il soggetto.

### Di chi si parla

Una condizione su un'unità dice di chi parla: **io**, **l'altro**, la
**causa** o il **soggetto** dell'evento (solo nelle reazioni), oppure
**un'unità per id** dello scenario (Froggit, Rafa). Gli id dello scenario non
possono essere `bearer`, `other`, `cause` né `subject`.

Un **gruppo** di unità, per i conteggi, si sceglie con:

- una **squadra** assoluta, giocatore o avversario, valida ovunque;
- oppure dei **lati** rispetto a me (io, alleati, nemici), come i filtri
  delle skill; solo dove c'è un "io";
- e lo **stato** delle unità (in campo, KO, uscita, in riserva), in campo se
  non indicato;
- e, facoltative, delle **celle** su cui devono stare (solo con la griglia).

### Quantità e confronti

Una **quantità** è un numero letto dallo stato; una condizione la confronta
con un numero: `<`, `<=`, `=`, `>=`, `>`.

| Quantità | Di chi | Note |
|---|---|---|
| HP | un'unità | anche in percentuale del massimo |
| Risorsa | un'unità | anche in percentuale del massimo; 0 se non ce l'ha |
| Cariche di uno stato | un'unità | 0 se non ha lo stato |
| Azioni in carica | un'unità | le cariche che ha lanciato e non sono ancora risolte ([La timeline](timeline.md#carica)) |
| Variabile | la battaglia | |
| Turni iniziati | la battaglia o un'unità | contano anche turni extra e saltati |
| Conteggio | un gruppo | quante unità ci sono |
| Dislivello | io rispetto all'altro | [Lo spazio](space.md) |

Without a grid `elevation_diff` reads 0. It still needs both units, “I” and “the
other”: with one of them missing the comparison is false, as on a grid.

**Percentuali esatte.** "HP sotto il 10%" vuol dire HP × 100 < 10 × HP
massimi: nessuna divisione, nessun arrotondamento. Con 80 HP massimi, 7 HP
(8,75%) sono sotto, 8 HP (10%) no. Una risorsa con massimo 0 è sempre al
100%.

### Altre condizioni

- **Ha lo stato** (un'unità, uno stato).
- **È nello stato** (un'unità: in campo, KO, uscita, in riserva).
- **Relazione** (l'altro è: io, alleato, nemico).
- **Il colpo**, se c'è: viene da una skill; ha un'etichetta (*da reazione*);
  arriva da una direzione; è critico; è di un elemento.

### E, o, non

- **tutte** (e): vale se valgono tutte; con nessuna vale.
- **almeno una** (o): vale se ne vale almeno una; con nessuna non vale.
- **non**: inverte.

Si annidano senza limiti. **Dati mancanti:** una condizione che chiede
qualcosa che non c'è (un colpo, l'altro, un "io") è falsa. Il *non* la
inverte, quindi "il colpo non è da reazione" è vera anche fuori da un colpo.
È la regola più semplice da prevedere; dove conta, si aggiunge "c'è un
colpo". Le reazioni ai colpi non ne hanno bisogno: il loro trigger vale solo
per i colpi ([i trigger](events-and-reactions.md#i-trigger)).

### Condizioni sugli effetti

Ogni effetto, in una skill, in una reazione o nella regia, può avere una
condizione. Si valuta **quando l'effetto si applica**, per ogni destinatario,
con l'effetto che vede lo stato lasciato dagli effetti prima di lui. Se è
falsa, l'effetto non fa nulla per quel destinatario e non emette eventi; il
registro del laboratorio lo segnala, come le reazioni bloccate.

Due momenti diversi, da non confondere:

- la condizione di una **reazione** decide se scatta, sulla fotografia
  dell'evento (regola 2 di [Eventi e reazioni](events-and-reactions.md));
- la condizione di un **effetto** decide se quell'effetto fa qualcosa, al
  momento in cui si applica.

**Probabilità.** Ogni effetto può avere anche una `chance`, un numero fisso da
0 a 100 ("40% di Veleno"). Il tiro, da 0 a 99, viene dai dadi della battaglia
e si fa **sempre**, per ogni destinatario, anche se la condizione è falsa o il
destinatario è KO: come i tre tiri del colpo, così cambiare una probabilità o
una condizione non sposta i tiri che seguono. L'effetto agisce se il tiro è
minore della probabilità e la condizione vale. Senza `chance`, nessun tiro.
Una probabilità che dipende da una statistica (il Brave di FF Tactics) è fuori
perimetro.

### Regole

- **Pure.** Le condizioni leggono lo stato e basta: non lo cambiano e non
  estraggono numeri casuali.
- **Nessun ciclo.** Le condizioni e le quantità non leggono statistiche,
  tranne gli HP massimi; i modificatori degli HP massimi non possono avere
  condizioni né valori a scalini. Così una statistica non dipende mai da se
  stessa.
- **Riferimenti controllati al caricamento:** unità, stati, risorse,
  variabili e skill nominati devono esistere; i lati e "io" non si usano dove
  non c'è un "io"; causa e soggetto solo nelle reazioni; le celle non si usano
  senza griglia.

## Esempi

### Il grado di Verso

Risorsa `grado`, massimo 4 (D = 0 … S = 4). Passiva *Grado*:
`outgoing_damage` +10 per grado. Picto *At Death's Door*: `outgoing_damage`
×150% se i miei HP sono sotto il 10%.

| Verso | Grado | At Death's Door | `outgoing_damage` |
|---|---|---|---|
| 40/80 HP, grado A | +30 | 40 × 100 < 10 × 80? No | 100 + 30 = 130 |
| 7/80 HP, grado A | +30 | 700 < 800: sì | 130 × 150 / 100 = 195 |
| 7/80 HP, grado S | +40 | sì | 140 × 150 / 100 = 210 |

### Contrattacco di FF Tactics

Ramza e Wiegraf hanno la passiva *Contrattacco*: reazione a *colpo concluso*
di cui il portatore è bersaglio, con qualunque esito, quindi anche sulla
schivata, come in FF Tactics; condizione *non* (il colpo è da reazione);
effetto: usa Attacco sull'altro.

| # | Cosa succede | Contrattacco |
|---|---|---|
| 1 | Ramza usa Attacco su Wiegraf: danno, poi il colpo si conclude | Di Wiegraf: il colpo non è da reazione → scatta |
| 2 | Wiegraf usa Attacco su Ramza, colpo *da reazione*: schivato, concluso | Di Ramza: il colpo è da reazione → no |

### Froggit e gli obiettivi

- *Risparmia* ([La regia](direction.md)): effetto *esci*, condizione
  "risorsa umore dell'altro >= 1". Io è Frisk, l'altro è Froggit, il
  destinatario.
- Vittoria "nessun nemico in campo": conteggio (squadra avversaria, in
  campo) = 0. Froggit uscito non è in campo, quindi vale.
- FF Tactics, "raggiungi (5, 0)": conteggio (squadra del giocatore, in
  campo, celle [(5, 0)]) >= 1.

## Casi limite

- **Unità per id uscita o in riserva:** esiste; HP, risorse e stati si
  leggono come sono rimasti. Per sapere se è in campo c'è *è nello stato*.
- **Lo stesso modificatore due volte** (due stati diversi con lo stesso
  effetto): valgono entrambi. Uno stato resta uno per tipo, quindi lo stesso
  stato non si somma con se stesso.
- **Valore a scalini con quantità 0:** il modificatore somma 0.
- **Condizione su un effetto ad area:** si valuta destinatario per
  destinatario; per alcuni l'effetto c'è, per altri no.
- **"Tutte" vuota:** vale; è il modo di scrivere "sempre".
- **Turni iniziati all'evento "turno iniziato":** il turno appena iniziato è
  già contato. "Al turno 4" è "turni iniziati = 4".

## Bozza del formato

```json
{"all": [
  {"has_status": "mark", "of": "other"},
  {"not": {"hit": {"tag": "reaction"}}},
  {"compare": {"quantity": "hp", "of": "bearer", "percent": true}, "op": "<", "value": 10},
  {"compare": {"quantity": "resource", "resource": "ap", "of": "bearer"}, "op": ">=", "value": 1},
  {"compare": {"quantity": "count", "team": "opponent", "state": "on_field"}, "op": "=", "value": 0},
  {"hit": {"from": ["side", "back"]}}
]}
```

`"of"` vale `bearer`, `other`, `cause`, `subject` o l'id di un'unità.
Altre quantità: `{"quantity": "charges", "status": "foretell", "of": "other"}`,
`{"quantity": "charging", "of": "bearer"}`,
`{"quantity": "variable", "variable": "phase"}`, `{"quantity": "turns"}`
(della battaglia; con `"of"` di un'unità), `{"quantity": "elevation_diff"}`. Altre condizioni: `{"any": [...]}`,
`{"unit_state": "ko", "of": "rafa"}`, `{"relation": ["enemy"]}`; nel colpo
anche `"skill"`, `"critical"`, `"element"`.

Modificatore a scalini:
`{"stat": "outgoing_damage", "op": "add", "value": 10, "per": {"quantity": "resource", "resource": "grado", "of": "bearer"}}`.
Elemento: `{"id": "fire", "name": "Fire"}`. Effetto con condizione e
probabilità: i campi `"if"` e `"chance"` accanto all'effetto.
