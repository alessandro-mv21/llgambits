# Risorse e stati

Parte della specifica del motore ([indice della revisione](coverage.md)).
**Decisa il 10 dicembre 2026**.

Implemented in `src/engine/`: see the [code map](code-map.md#resources-and-statuses).

## In una frase

Una **risorsa** è un contatore di un'unità, con un massimo, che le skill
spendono e gli effetti cambiano (AP, barra di break, umore). Uno **stato** è
una condizione temporanea con modificatori e reazioni, che ora può avere
**cariche**, appartenere a un **gruppo** esclusivo e **far saltare il turno**.

## Cosa serve

Dal [banco di prova](coverage.md):

| Meccanica | Con cosa si costruisce |
|---|---|
| AP | risorsa |
| Risorse dei personaggi di E33 (macchie di Lune, grado di Verso) | risorse |
| Barra di break di E33 | risorsa sul nemico + stato che fa saltare il turno |
| Umore dei nemici di Undertale | risorsa sul nemico |
| Scudi di E33 | stato con cariche ([Il colpo](hits.md)) |
| Posture di Maelle | stati di un gruppo esclusivo |
| Stordimento | stato che fa saltare il turno ([La timeline](timeline.md)) |

## Risorse

### Definizione

Una risorsa è un contenuto, come stati e passive, con:

- `id`, `name`, `description`;
- `max`: il massimo predefinito;
- `start`: il valore a inizio battaglia predefinito;
- `per_turn`: quanto si recupera a ogni inizio del turno di chi la porta,
  predefinito;
- `all_units`: se ce l'hanno tutte le unità di ogni scenario, senza
  elencarla.

Lo scenario dà le risorse alle unità, e per ogni unità può cambiare `max`,
`start` e `per_turn`. Un'unità senza una risorsa non può pagarla, e gli
effetti che la toccano non le fanno nulla. `max` e `per_turn` non sono
negativi e `start` sta tra 0 e `max`; un valore fuori, anche sovrascritto
dallo scenario, è un errore di caricamento. Il decadimento si scrive con una
reazione ("inizia il mio turno → perdi 1").

Gli AP diventano la risorsa `ap` (`max` 10, `start` 3, `per_turn` 1,
`all_units`). Spariscono `max_ap`, `ap_per_turn`, `current_ap` e `cost_ap`.

### Regole

- **Il massimo è fisso** per ogni unità: nessun modificatore lo cambia, come
  oggi `max_ap`. Il valore resta tra 0 e il massimo.
- **Recupero:** all'inizio di ogni turno dell'unità, anche extra o saltato,
  prima dell'evento *turno iniziato*
  ([passo per passo](timeline.md#il-turno-passo-per-passo)), ogni risorsa
  guadagna il suo `per_turn`. I bonus vanno con le reazioni: Energising Turn
  diventa "inizia il mio turno → +1 AP", invece di un modificatore di
  `ap_per_turn`.
- **Costi:** una skill ha una lista di costi (risorsa, quantità). È legale
  solo se l'unità ha abbastanza di ognuna. I costi si pagano subito **prima**
  dell'annuncio *skill usata*, quindi prima delle sue reazioni e degli
  effetti: prima si spende, poi si fa
  ([L'uso di una skill](events-and-reactions.md#luso-di-una-skill)). Oggi è il
  contrario.
- **Effetti:** *guadagna* (fino al massimo), *perdi* (fino a 0, senza
  requisiti, a differenza di un costo), *imposta* un valore (limitato tra 0 e
  il massimo). Valgono per qualunque destinatario: chi usa la skill, i
  bersagli, chi porta la reazione, l'altra unità, la causa o il soggetto
  dell'evento.
- **Evento:** *risorsa cambiata* (unità, risorsa, valore prima e dopo,
  motivo: costo, guadagno, perdita, recupero, impostazione). Solo se il
  valore cambia davvero.
- **Condizione:** la risorsa del soggetto confrontata con un numero, o con il
  suo massimo.

### Esempio: la barra di break

Risorsa `break`: `max` 10, `start` 0, `per_turn` 0. Il boss ce l'ha, gli eroi
no. Stato *Stordito*: fa saltare il turno. Passiva del boss *Rottura*:
reazione a "risorsa cambiata (break, sono io)", se break è al massimo →
Stordito per 1 turno, poi break a 0. La skill *Colpo pesante* costa 2 AP e
ha due effetti: danno, e break +3 al bersaglio.

| # | Cosa succede | Valori |
|---|---|---|
| 1 | Il boss ha break 8; un eroe usa Colpo pesante | AP dell'eroe −2 (pagati prima) |
| 2 | Danno al boss | … |
| 3 | Break +3, limitato al massimo | break 8 → 10 (guadagnati 2) |
| 4 | Rottura scatta (break al massimo) | Stordito 1 turno; break 10 → 0 |
| 5 | Inizia il turno del boss | periodici, poi il turno salta; poi conteggio: Stordito scade |

È un adattamento. In E33 il break non scatta da solo: lo dà una skill con la
proprietà *break*, a barra piena. Anche questo si scrive con i mattoni di
oggi, senza *Rottura*: la skill che rompe ha un effetto condizionato, *se* il
break del bersaglio è al massimo → Stordito per 1 turno e break a 0.

Una versione che tiene conto dello scudo: in E33 il break non si riempie
finché il bersaglio ha uno scudo. *Breaking Blow* (esempio `e33_advanced`)
ha il guadagno di break *prima* del danno, con la condizione *se* il
bersaglio non ha lo stato Scudo. Il fatto che l'ordine conti è una trappola:
la condizione `if` di un effetto si legge quando quell'effetto si applica,
cioè dopo gli effetti che lo precedono e dopo le reazioni che questi hanno
scatenato. Con il guadagno *dopo* il danno, il colpo che porta via l'ultima
carica dello scudo (reazione a `hit_incoming`, che toglie la carica e, a zero,
lo stato) troverebbe lo scudo già sparito e riempirebbe la barra: un colpo
assorbito conterebbe come uno andato a segno.

## Stati

Restano quelli di oggi, cioè uno per tipo su ogni unità, con modificatori,
durata scelta da chi li applica (almeno 1 turno, oppure permanente) e
riapplicazione che tiene la durata maggiore. Riapplicato, uno stato resta lo
stesso: tiene il suo posto nell'ordine di applicazione e i limiti delle sue
reazioni; la fonte diventa chi l'ha riapplicato. Le reazioni li completano:
`periodic` e `consumed_by` diventano reazioni
([Eventi e reazioni](events-and-reactions.md)). Si aggiungono tre proprietà
della definizione.

### Cariche

`charges`: il numero massimo di cariche, almeno 1, oppure niente per uno stato
senza cariche.

- `apply_status` porta il numero di cariche da dare (almeno 1; 1 se non
  indicato).
  Riapplicato, lo stato **somma** le cariche fino al massimo e tiene la durata
  maggiore.
- Un effetto nuovo, *togli cariche* (quante); a 0 cariche lo stato si rimuove.
- Una condizione legge le cariche ("ha almeno 3 cariche di Presagio").

Le cariche sono l'unico modo di accumulare: uno stato resta uno per tipo. Due
veleni dello stesso tipo sono un veleno con due cariche (e il suo danno
periodico può dipendere dalle cariche con condizioni).

**Scudo:** `charges` 3. Reazione a "colpo in arrivo, sono il bersaglio":
annulla il colpo, togli 1 carica. Con 2 cariche, il primo colpo lo porta a 1,
il secondo a 0 (lo Scudo si rimuove), il terzo va a segno.

### Gruppi esclusivi

`group`: un nome. Quando un'unità riceve uno stato di un gruppo, perde gli
stati **diversi** dello stesso gruppo (motivo *sostituito*): prima gli eventi
*stato rimosso*, poi *stato applicato*. Le posture di Maelle sono tre stati
del gruppo `stance`: entrare in Offensiva toglie Difensiva.

### Salta il turno

`skips_turn`: sì o no. All'inizio del turno del portatore, dopo l'evento
*turno iniziato* (quindi dopo i periodici) e **prima** del conteggio delle
durate degli stati, si guarda se ha uno stato che fa saltare il turno
([passo per passo](timeline.md#il-turno-passo-per-passo)). Se sì, c'è
l'evento *turno saltato* e il turno è segnato come saltato; il conteggio delle
durate avviene comunque, poi il turno finisce senza comandi, passando per
*turno in chiusura*. Vale anche per i turni extra. Uno Stordito da 1 turno fa
saltare esattamente un turno, e scade nel conteggio di quello stesso turno.

## Passive e stati

Passive e stati condividono gli stessi mattoni, modificatori e reazioni. La
passiva è un tratto senza tempo: niente durata, niente cariche, non si rimuove
e resta al KO. I due concetti restano separati nei contenuti, perché per chi
progetta sono cose diverse (un Picto e un buff), ma nel motore usano la stessa
macchina.

## Casi limite

- **Costo di una risorsa che l'unità non ha:** skill illegale.
- **Guadagno oltre il massimo:** limitato; l'evento riporta il guadagno vero.
  Se non guadagna nulla, nessun evento. Lo stesso per *imposta* oltre il
  massimo o sotto 0.
- **Massimo 0:** la risorsa esiste ma non si può mai spendere.
- **Togliere più cariche di quante ce ne siano:** a 0, e lo stato si rimuove.
- **Riapplicare lo stesso stato di un gruppo:** vale la riapplicazione
  normale; il gruppo toglie solo gli stati *diversi*.
- **KO e uscita:** gli stati si svuotano come oggi; le risorse restano, ma
  nessuno le usa.

## Exact rules from the implementation

- **Cause of a resource change.** Costs and recovery have no cause; gain, loss
  and set have the source of the effect as cause.
- **Consumed or removed.** A status removed by a reaction of **that very
  instance** goes with reason `consumed` (a mark that goes away when it is
  used); removed by anything else, also by another status of the same unit, the
  reason is `removed`.
- **Charges above the maximum are a load error:** an `apply_status` that writes
  4 charges for a status whose maximum is 3 is refused at load (`status
  "shield" holds at most 3 charges`). Applying again caps at the maximum at run
  time: 2 charges plus 2 more give 3.
- **Starting hit points.** The `hp` written in the scenario, or else the
  **effective** maximum, so that a passive that raises `max_hp` counts from the
  start. The written `hp` is checked at load against the base `max_hp` only: if
  a passive lowers the maximum below it, the unit keeps the higher value until
  its first turn, where `hp_capped` takes the excess away (when the statuses
  count the turn, after `turn_started`). Example: `hp` 80 and an effective
  maximum of 50 give 80 at the start and, on the first turn, `hp_capped` with
  `amount` 30 and `hp` 50.
- **Percentages of hit points** (`heal`, `lose_hp`, `revive`) are of the effective
  maximum, rounded down. A `lose_hp` that comes to 0 does nothing and emits
  nothing; a `revive` that comes to 0 gives 1 HP.

## Bozza del formato

```json
{"id": "break", "name": "Break", "max": 10, "start": 0, "per_turn": 0, "all_units": false}
```

Nello scenario, per unità: `"resources": {"ap": {"max": 6, "start": 2}, "break": {}}`.
Nella skill: `"costs": [{"resource": "ap", "amount": 2}]`.
Nello stato: `"charges": 3`, `"group": "stance"`, `"skips_turn": true`.
