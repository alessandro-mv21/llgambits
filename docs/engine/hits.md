# Il colpo

Parte della specifica del motore ([indice della revisione](coverage.md)).
**Decisa il 10 dicembre 2026**.

Implemented in `src/engine/`: see the [code map](code-map.md#the-hit).
Si appoggia su [Eventi e reazioni](events-and-reactions.md).

## In una frase

Un colpo è il tentativo di un'unità di ferirne un'altra con una skill. Passa
per tre passi (tiro difensivo, annuncio, danno), chiusi da un evento di
conclusione; tra un passo e l'altro le reazioni possono intervenire.

## Colpo e danno indiretto

| | Colpo | Danno indiretto |
|---|---|---|
| Da dove viene | Una skill usata, anche da una reazione (vedi *Contrattacchi*) | Stati, zone, effetti `damage` delle reazioni |
| Fonte | Sempre un'unità | Un'unità o nessuna (zona dello scenario) |
| Schivata, scudi | Sì | No |
| Roll e critico | Sì | No |
| Formula | Diretta (difesa per il fisico) | Indiretta (niente difesa né `outgoing_damage`) |
| Reazioni ai colpi | Sì | No; solo quelle a "danno subito" |

## Le fasi

```text
Colpo(fonte → bersaglio)
  1. Tiro difensivo
       bersaglio KO → niente, nessun tiro, nessun evento
       tira schivata, roll, critico (sempre tutti e tre)
       schivato   → evento ColpoEvitato → figlio: Conclusione(evitato)
       altrimenti → figlio: Annuncio
  2. Annuncio
       evento ColpoInArrivo             ← reazioni: riduci il colpo,
       figlio: Danno                        annulla il colpo (assorbito)
  3. Danno
       bersaglio KO → figlio: Conclusione(a vuoto)
       annullato → evento ColpoAssorbito → figlio: Conclusione(assorbito)
       altrimenti calcolo → evento Danno → figli: KO se 0 HP,
                                        ←   Conclusione(a segno)
                            reazioni ai colpi, consumo di stati
  4. Conclusione
       evento ColpoConcluso(esito)      ← reazioni "dopo essere stato
                                            attaccato" (contrattacco di FFT)
```

Ogni passo è un effetto e il passo successivo è suo figlio, quindi le reazioni
a un passo si risolvono prima del successivo (regola 1 di
[Eventi e reazioni](events-and-reactions.md#1-dove-vanno-gli-effetti-di-una-reazione)).
Il colpo in corso è un oggetto dello stato, con un identificativo: gli eventi
lo nominano, e le reazioni all'annuncio lo modificano. Esiste dal tiro
difensivo alla conclusione, poi si toglie. Events carry a copy of its
data (skill, tags, direction, critical, element and the two chances read, see
below): the reactions that apply later, those to the KO included, read that
copy. Reductions and
cancelation act only on a hit still in progress.

## 1. Tiro difensivo

Una statistica nuova del bersaglio, `dodge_chance`: la probabilità di
**schivare**, tra 0 e 100, modificabile come le altre (anche con condizioni).
Il tiro è un numero da 0 a 99, riuscito se minore della probabilità. Un colpo
schivato non fa danno, non applica roll né critico e non consuma gli stati
legati ai colpi subiti: non è arrivato.

C'è un solo esito "evitato". In E33 parata e schivata si distinguono per il
tempismo del giocatore; con un esito estratto a caso sarebbero due tiri uguali
con due nomi. Cosa segue una schivata (un contrattacco, un bonus) lo decide il
contenuto, con le reazioni a `ColpoEvitato`.

Ogni colpo che arriva al tiro difensivo estrae sempre i tre valori, in
quest'ordine: schivata, roll, critico. Così, in laboratorio, cambiare
una probabilità non sposta i tiri dei colpi successivi, e due varianti si
confrontano sullo stesso seed.

Every event of the hit (`hit_evaded`, `hit_incoming`, `damage`,
`hit_concluded`, ...) carries both chances in its snapshot, `crit_chance` of the
source and `dodge_chance` of the target, as the hit read them when it started:
the critical chance first, before the hit is known to be critical, then the
dodge chance, knowing whether the hit is critical. While one is being read, the snapshot given to the
calculation has it null, so a modifier that depends on the hit never sees a
chance that is not computed yet. In the numeric example below, the three events
of case A carry `crit_chance` 10 and `dodge_chance` 20; if a passive of Ultima
adds 30 to her `dodge_chance` only against critical hits, a critical hit
(roll below 10) carries 50 and any other carries 20. Edge case: a dodged hit
still carries both (`hit_evaded` and `hit_concluded` read 10 and 20 in case B),
and a hit whose target does not fight is not created, so it has none.

## 2. Annuncio e modifiche del colpo

`ColpoInArrivo` arriva solo per i colpi che stanno per andare a segno. Le
reazioni all'annuncio possono usare due effetti nuovi, che agiscono sul colpo
nominato dall'evento:

- **riduci il colpo** di una percentuale: un passo `riduzione` alla fine del
  calcolo. Più riduzioni si moltiplicano (30% e 20% danno ×0,56), con un solo
  arrotondamento;
- **annulla il colpo**, con esito *assorbito*: il colpo non fa danno.

Con questi due effetti:

- **Defensive Mode** è una reazione a `ColpoInArrivo` di cui il portatore è
  bersaglio. Condizione: almeno 1 AP. Effetti: spendi 1 AP, riduci il colpo
  del 30%.
- **Scudo** è uno stato con cariche (vedi l'area degli stati) e una reazione a
  `ColpoInArrivo` di cui il portatore è bersaglio. Effetti: annulla il colpo,
  togli una carica; a zero cariche lo stato si rimuove.

## 3. Danno

Il calcolo è quello di oggi, con un passo in più. Ogni passo arrotonda per
difetto:

1. `base`: attacco effettivo della fonte × potenza della skill, oppure una
   percentuale degli HP massimi del bersaglio;
2. `defence` per il fisico (− difesa effettiva, mai sotto 0), oppure
   `element` (− la resistenza all'elemento, in percentuale);
3. `roll`: × il roll estratto;
4. `multiplier`: × `outgoing_damage` della fonte × `incoming_damage` del
   bersaglio, arrotondati una volta;
5. `crit`: × il moltiplicatore del critico, solo se critico;
6. `reduction` *(nuovo)*: × le riduzioni dell'annuncio, solo se ce ne sono;
7. `minimum`: almeno 1, tranne quando un **fattore** del calcolo è zero: la
   resistenza all'elemento è 100, `outgoing_damage` o `incoming_damage` vale
   0, una riduzione è del 100%. È l'**immunità**: il danno resta 0. La difesa
   non è un fattore: per quanto alta, il colpo fisico fa almeno 1.

Il danno indiretto (base, `element`, `incoming_damage`) segue la stessa regola
sul minimo: un'unità immune al fuoco non brucia.

Le statistiche si leggono nel contesto del colpo, quindi valgono le condizioni
che guardano l'altra unità, la skill e la direzione. La formula resta
provvisoria; qui ne è fissata solo la struttura a passi.

L'evento `Danno` di un colpo porta: fonte, bersaglio, danno subito, HP
rimasti, elemento, passi del calcolo, e del colpo la skill, le etichette, la
direzione e il critico.

## Contrattacchi e colpi dalle reazioni

Nuovo effetto per le reazioni: **usa una skill**, mirando la cella di
un'unità dell'evento (l'altra, la causa o il soggetto) oppure quella del
portatore; senza griglia mira l'unità. Segue
[L'uso di una skill](events-and-reactions.md#luso-di-una-skill), senza costi
e senza consumare l'azione; i colpi che produce sono colpi veri, con
l'etichetta *da reazione*. Se la mira è fuori dalla portata della skill, o il
portatore è KO quando l'effetto si applica, non succede nulla.

- **Contrattacco di E33:** reazione a `ColpoEvitato` di cui il portatore è
  bersaglio → usa la skill di contrattacco.
- **Contrattacco di FF Tactics:** reazione a `ColpoConcluso` di cui il
  portatore è bersaglio, con qualunque esito: in FF Tactics il contrattacco
  scatta anche quando il colpo è schivato o parato → usa Attack. Condizione
  "il colpo non è da reazione", così un contrattacco non ne provoca un altro.
  Un bersaglio KO non reagisce, quindi dopo un colpo letale non contrattacca.

Un effetto `damage` dentro una reazione resta **danno indiretto** (spine,
esplosioni): non si schiva e non fa scattare le reazioni ai colpi.

La condizione "il colpo non è da reazione" usa il *non* di
[Modificatori e condizioni](conditions.md).

## Direzione

Il colpo registra da dove arriva rispetto all'orientamento del bersaglio:
**fronte**, **lato** o **spalle**. Orientamento e calcolo della direzione
sono nello [spazio](space.md). Una condizione nuova, "il colpo arriva da",
la rende usabile ovunque. Per esempio la schivata di FF Tactics, dimezzata di
lato e nulla alle spalle, sono due modificatori condizionali su
`dodge_chance`.

## Esempio numerico

**Ultima spiaggia:** HP 40/80, difesa 5, 2 AP, `dodge_chance` 20. Passive
*Defensive Mode*, *Energising Pain* (+1 AP al danno di un colpo subito),
*Riposta* (colpo evitato → usa la skill Riposta).
**Boss:** attacco 30, `crit_chance` 10, `dodge_chance` 0.
Il Boss usa su Ultima spiaggia una skill fisica di potenza 100.

**Caso A.** Tiri: schivata 57, roll 100%, critico 83.

| # | Effetto | Eventi | Reazioni | Stato dopo |
|---|---|---|---|---|
| 1 | Tiro difensivo: 57 ≥ 20 | — | — | figlio: Annuncio |
| 2 | Annuncio | ColpoInArrivo(Boss→Ultima) | Defensive Mode ✓ (2 AP) | coda: SpendiAP(1), Riduci(30%), Danno |
| 3 | SpendiAP | AP spesi (resta 1) | — | |
| 4 | Riduci il colpo | — | — | colpo ×70% |
| 5 | Danno: 30 → −5 = 25 → ×100% = 25 → ×100% = 25 → ×70% = 17 | Danno(17; restano 23) | Energising Pain ✓ | coda: GuadagnaAP(1), Conclusione |
| 6 | GuadagnaAP | AP guadagnati (2) | — | |
| 7 | Conclusione | ColpoConcluso(a segno) | — | fine del colpo |

**Caso B.** Stessi dati, tiro di schivata 12 (< 20).

| # | Effetto | Eventi | Reazioni |
|---|---|---|---|
| 1 | Tiro difensivo: 12 < 20 | ColpoEvitato | Riposta ✓ → UsaSkill(Riposta → cella del Boss) |
| 2 | UsaSkill: Colpo(Ultima→Boss, da reazione), con le sue fasi | … | … |
| 3 | Conclusione del colpo del Boss | ColpoConcluso(evitato) | — |

Nel caso B non c'è annuncio: Defensive Mode non scatta e gli AP restano 2. La
Riposta, reazione al tiro difensivo, viene prima della conclusione del colpo
che l'ha provocata (regola 1): per un momento ci sono due colpi in corso.

## Casi limite

- **Bersaglio già KO** quando il colpo inizia: niente, e nessun tiro. KO
  durante l'annuncio: niente danno; i tiri sono già stati estratti.
- **Fonte KO prima del colpo** (per esempio per un `lose_hp` su se stessa
  nella stessa skill) o durante l'annuncio: il colpo avviene comunque, come il
  resto della skill.
- **Annullato e ridotto** insieme: vince l'annullamento.
- **Riduzione del 100%, resistenza 100:** danno 0 per immunità. Il colpo è
  arrivato: l'evento `Danno` c'è, con 0, le reazioni ai colpi scattano e gli
  stati legati ai colpi subiti si consumano. Con "annulla il colpo", invece,
  il colpo è assorbito e nulla di questo succede.
- **Defensive Mode e Scudo sullo stesso bersaglio:** scattano entrambi
  (stessa fotografia, regola 2), quindi l'AP si spende anche se lo scudo
  annulla il colpo. Per evitarlo basta una condizione nel contenuto ("non ho
  lo Scudo").
- **Schivata 100:** riesce sempre; i tiri si estraggono comunque.
- **Danno indiretto:** non passa dalle fasi 1 e 2.

### More rules a rewrite has to keep

- **A hit that is over cannot be changed.** *Reduce the hit* and *cancel the
  hit* act on the hit of the event the reaction answers, while it is still in
  progress. In a reaction to `hit_concluded`, or to an event that belongs to no
  hit, they are **silent no-ops**: no error, no event, no `effect_skipped`.
- **Two cancellations** are one absorption. A canceled hit whose target falls
  before phase 3 is `missed`, not `absorbed`.
- **The source may be gone.** A source that falls or exits still lands its hit;
  a target that exits during the announcement makes it `missed`.
- **An evaded hit has its critical roll already**: the events of `hit_evaded`
  carry `critical` as drawn, although nothing is dealt.
- **Direction without a cell.** If the source has no cell (no grid, or it has
  left the field) the hit comes from the front.
- **Inside a reaction** a `damage` effect stays indirect even when the event
  being answered is a hit; a skill used by a reaction makes real hits.
- **Rounding.** Every step rounds down, and all the reductions of a hit are
  applied with a single rounding: 25 reduced by 30% and by 20% is
  25 × 70 × 80 / 10000 = **14**, not 17 and then 13. A critical hit is ×250%
  (25 gives 62), and it comes before the reductions.

## Anteprima nell'interfaccia

Con le reazioni all'annuncio, il calcolo da solo non basta per mostrare il
danno previsto (Defensive Mode lo cambia). L'anteprima diventa una
**simulazione su una copia dello stato** con tiri neutri: roll centrale,
schivata e critico solo se certi (probabilità 100). Mostra il danno e anche le
reazioni che ne seguono (cure, contrattacchi).

The preview shows the chances it reads from the events of the simulated hit
(`crit_chance` and `dodge_chance` of the snapshot) instead of recomputing them,
so the studio shows the numbers the engine used, conditional modifiers
included. Example: a source with `crit_chance` 100 against a target with
`dodge_chance` 50: the `hit_incoming` of the preview carries 100 and 50.

## Fuori perimetro

- Precisione di chi attacca (la percentuale di colpire di FF Tactics).
- Colpi multipli con regole proprie (in E33: parare tutti i colpi di un
  attacco per contrattaccare).
- Parata come esito distinto dalla schivata.
