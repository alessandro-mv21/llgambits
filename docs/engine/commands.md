# Comandi e legalità

Parte della specifica del motore ([indice della revisione](coverage.md)).
**Decisa il 10 dicembre 2026**.

Implemented in `src/engine/`: see the [code map](code-map.md#commands).

## In una frase

Nel suo turno un'unità dà **comandi**: muoversi, usare una skill, finire il
turno. Ogni comando si **valida** senza toccare lo stato e, se è legale, si
risolve in effetti. Il motore sa **elencare tutti i comandi legali**, ed è su
questo elenco che lavorano il controller automatico di oggi e i gambit di
domani.

## Il turno

Una **mossa** e un'**azione**, in qualunque ordine, poi **fine turno**.
Nessuna delle due è obbligatoria. Fuori dal proprio turno nessuno decide
niente: reazioni, regia e cariche agiscono da sole.

Le skill **libere** (`free`) non consumano l'azione: si usano prima o dopo
di lei, quante volte si possono pagare. Sono la mira libera di E33, con cui
si colpiscono le lampade del Lampmaster. Una skill libera ha almeno un costo.

| Scenario | Mossa | Azione | Fine turno |
|---|---|---|---|
| Con la griglia (Lampmaster, FF Tactics) | un percorso, una volta | una skill, una volta; le skill libere a parte | con orientamento facoltativo |
| Senza griglia (E33, Undertale) | non esiste | una skill, una volta; le skill libere a parte | senza parametri |

Un turno extra ha di nuovo mossa e azione. Un turno saltato non accetta
comandi: finisce da solo ([La timeline](timeline.md)).

Il motore non chiude il turno da solo dopo l'azione: serve il comando di
fine turno, che sulla griglia porta l'orientamento. Senza griglia è il
laboratorio a mandarlo da solo, dopo l'azione (non dopo una skill libera).

**Tetto di comandi.** Un turno accetta al massimo 100 comandi; oltre, la
battaglia finisce **interrotta**, come per il tetto di effetti
([Contenuti](content.md#fine-della-battaglia)). Serve quando una skill libera
si ripaga da sola con una reazione e chi decide non smette mai di usarla.

## I comandi

Regole comuni: la battaglia non è finita; chi dà il comando è l'unità di
turno ed è in campo.

| Comando | Parametri | È legale se |
|---|---|---|
| **Muovi** | il percorso, cella per cella | non si è ancora mossa; ogni passo va a una cella vicina, sulla griglia, libera da ostacoli e unità, con dislivello entro `jump`; il percorso non ripassa da una cella; il costo totale è entro `movement_range` |
| **Usa skill** | la skill e la mira: una cella, o un'unità senza griglia | non ha ancora agito, oppure la skill è libera; ha la skill; può pagarne tutti i costi; la mira è valida (portata, dislivello, raggiunge qualcosa: l'area, con il filtro, contiene almeno un destinatario); con area *tutti* la mira è la sua cella |
| **Fine turno** | l'orientamento, facoltativo | sempre |

Aim checks of *usa skill* and their messages, in this order. With a grid: no
cell (`this skill needs an aim`), a unit given (`aim at a cell, not a unit`), a
cell off the board (`(9, 9) is outside the board`), out of reach (`(3, 1) is
out of reach`; for an *all* skill any cell but the user's: `this skill aims at
its user`), nobody reached (`(0, 0) reaches no one`). Without a grid: a cell
given (`aim at a unit, not a cell`), no unit for a skill that is not *all*
(`this skill needs an aim`), a unit that does not exist, has exited or is in
the reserve (`"x" cannot be targeted`; a KO unit can be aimed at), a unit
given to an *all* skill (`this skill takes no target`), nobody reached (`"x"
reaches no one`; `this skill reaches no one` for an *all* skill). Example: Ivy
is KO; `strike` (`alive: true`) aimed at her is refused with `"ivy" reaches no
one`, a revive written with `alive: false` is legal.

Un comando illegale lascia lo stato com'è e dice **perché** è illegale, con
un messaggio. Serve al laboratorio, e servirà a capire cosa sbaglia un
gambit scritto dal modello.

Le condizioni `if` degli effetti non contano per la legalità: si valutano
quando l'effetto si applica. *Risparmia* è legale anche con umore 0, ed è
così che parte il dialogo di Froggit ([La regia](direction.md)).

Un comando *usa skill* legale si risolve con i passi di
[L'uso di una skill](events-and-reactions.md#luso-di-una-skill). Una skill
con carica si usa con lo stesso comando: costi e azione si pagano subito, e la
carica entra in timeline.

**Non sono comandi:** le reazioni (anche "usa una skill"), gli effetti della
regia e la risoluzione delle cariche. Nascono dagli eventi, non da una
scelta.

## Le mosse legali

Il motore elenca i comandi legali dell'unità di turno, sempre nello stesso
ordine:

1. **Muovi:** una voce per ogni cella raggiungibile, con il percorso più
   economico e lo spareggio fisso dello [spazio](space.md); in ordine di
   costo, poi y, poi x. Un umano può dare anche un altro percorso legale
   verso la stessa cella (per esempio per evitare una zona), ma l'elenco ne
   porta uno solo.
2. **Usa skill:** per ogni skill dell'unità, nell'ordine in cui le ha, ogni
   mira valida: per distanza, poi y, poi x; senza griglia, le unità
   nell'ordine dello scenario.
3. **Fine turno:** sulla griglia quattro voci, una per orientamento: prima
   quello attuale, poi gli altri tre nell'ordine su, giù, sinistra, destra;
   senza griglia una voce sola.

I gambit sceglieranno tra queste voci: un gambit non può inventare una mossa
che le regole non consentono. Per decidere servono anche **domande
ipotetiche**, che non cambiano lo stato: "da questa cella, quali mire avrei
con questa skill?" e "questa mira, quali destinatari prende?" (per evitare il
fuoco amico di un'area). Il motore le offre con le stesse regole delle mire
vere.

## Simulare senza vedere il futuro

Un comando si può **simulare** su una copia dello stato, per l'anteprima e
per chi decide. La copia usa **tiri neutri**: roll al 100%, schivata e
critico solo se certi (probabilità 100), come l'anteprima del
[colpo](hits.md#anteprima-nellinterfaccia).

Chi decide, umano o controller, non legge mai i tiri futuri della battaglia.
Se simulasse con i dadi veri saprebbe già se il prossimo colpo verrà
schivato. Un controller che vuole del caso usa un generatore suo, con un
seed suo: se pescasse dai dadi della battaglia, cambierebbe i tiri di tutto
quello che viene dopo, e due prove con lo stesso seed non sarebbero più
confrontabili.

**Chances in a preview.** The same rule as for dodge and critical holds for the
`chance` of an effect: in a simulation it acts only if it is 100. A preview never
shows an effect that might not happen.

## Il controller automatico minimo

Un segnaposto per far muovere i nemici finché non ci sono i gambit, in tre
regole, sempre sulle mosse legali:

1. **Agisci.** Se una skill raggiunge almeno un nemico, usa la prima voce
   dell'elenco che lo fa.
2. **Avvicinati.** Altrimenti, se non si è mossa e non ha ancora agito, va
   nella cella più vicina al nemico più vicino (a parità, la prima
   dell'elenco), e riprova la regola 1. Dopo aver agito non si avvicina: un
   arciere che ha tirato da fermo resta dov'è.
3. **Finisci** il turno guardando il nemico più vicino.

Chi progetta lo guida con l'ordine delle skill dell'unità: la prima è la
preferita. Il controller minimo non usa le skill libere: le usano le persone
e, nella fase 3, i gambit, nei quali queste tre regole diventeranno una lista
predefinita.

**Exact definitions.** An *enemy* is a unit of the other team that is on the
field with hit points left. The nearest enemy is measured from the cell where the
unit stands now (ties: the order of the scenario). Rule 2 moves only to a cell
**strictly** nearer to that enemy than the current one, so a unit that is boxed in
does not walk back; among equally near cells the first of the list wins. A
command that the rules refuse is not counted towards the cap of 100 commands.

## Esempi

### Sulla griglia

Griglia piana 4 × 3. **Ramza** in (0, 1): `movement_range` 2, 1 AP, skill
*Attacco* (portata 1, nemici) e *Fuoco* (portata 3, costa 2 AP). **Goblin**
in (3, 1).

| Momento | Comandi legali | Quanti |
|---|---|---|
| Inizio del turno | Muovi in (0, 0), (1, 1), (0, 2) a costo 1; in (1, 0), (2, 1), (1, 2) a costo 2. Attacco: nessun nemico a distanza 1. Fuoco: 1 AP non bastano. Fine turno × 4 | 10 |
| Dopo Muovi in (2, 1) | Attacco su (3, 1); Fine turno × 4 | 5 |
| Dopo Attacco | Fine turno × 4 | 4 |

Il controller automatico fa proprio questo: nessuna skill raggiunge il
Goblin, quindi va in (2, 1), la cella più vicina a lui (distanza 1); poi
Attacco su (3, 1); poi fine turno guardando a destra, verso il Goblin.

### Senza griglia

**Frisk** contro **Froggit**, con *Attacco*, *Complimenta* e *Risparmia*.
Comandi legali: le tre skill su Froggit e Fine turno, quattro voci. Dopo
l'azione resta solo Fine turno, che il laboratorio manda da solo.

## Casi limite

- **Skill senza mire valide o costi che non si possono pagare:** non è
  nell'elenco; il laboratorio la mostra spenta, con il motivo.
- **`movement_range` 0 o unità circondata:** nessuna voce Muovi.
- **Agire prima di muoversi:** legale; dopo l'azione resta la mossa.
- **Skill libera dopo l'azione:** legale, se si può pagare; resta nell'elenco
  finché si può pagare.
- **KO or exit during one's own turn** (a counterattack, for example): the
  turn ends at once. A unit that is revived in the same chain (Reraise) does
  not get the turn back: `KnockOut` marks the turn as lost (`Turn.knocked_out`)
  and `consequences` closes it. The unit is back on the timeline with readiness 0.
- **Area *tutti*:** una voce sola, mirata sulla propria cella.
- **Due percorsi con lo stesso costo:** l'elenco porta quello dello
  spareggio fisso; uno diverso, dato da un umano, è legale lo stesso.

## Bozza del formato

I comandi sono anche il formato del replay (area dei contenuti):

```json
{"type": "move", "unit": "ramza", "path": [[1, 1], [2, 1]]}
{"type": "skill", "unit": "ramza", "skill": "attack", "aim": [3, 1]}
{"type": "skill", "unit": "maelle", "skill": "free_aim", "aim": [4, 0]}
{"type": "skill", "unit": "frisk", "skill": "spare", "target": "froggit"}
{"type": "end_turn", "unit": "ramza", "facing": "right"}
```
