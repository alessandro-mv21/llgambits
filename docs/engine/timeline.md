# La timeline

Parte della specifica del motore ([indice della revisione](coverage.md)).
**Decisa il 10 dicembre 2026** (modello a prontezza).

Implemented in `src/engine/`: see the [code map](code-map.md#the-timeline).

## In una frase

Ogni voce della timeline (il turno di un'unità o un'azione in carica) ha una
**prontezza** che cresce con la sua **velocità**; agisce la prima che
raggiunge la **soglia**.

## Cosa serve

Dal [banco di prova](coverage.md): ritardare o anticipare il turno di
un'unità, effetti di velocità che si vedono subito (Rush e Slow di E33), turno
extra, saltare un turno (break), azioni con tempo di carica che si risolvono
più avanti (FF Tactics), unità che entrano a metà battaglia (rinforzi).

## Due modelli considerati

**A. Orari fissati (il modello di oggi, esteso).** Ogni unità ha l'istante
del suo prossimo turno; a fine turno si aggiunge un ritardo che dipende dalla
velocità. Ritardi e anticipi spostano l'istante; le cariche sono voci con un
istante fisso.
Il limite: la velocità si legge solo a fine turno, quindi Rush dato a un
alleato cambia l'ordine *dal suo turno successivo*, non da subito. In
laboratorio è controintuitivo ("ho dato Rush e la barra non è cambiata").

**B. Prontezza** *(scelto)*. Ogni voce accumula prontezza alla sua velocità
attuale. Una velocità cambiata vale dal prossimo istante che passa; ritardare
e anticipare sono cambi di prontezza; le cariche sono voci come i turni, con
la loro velocità. È, in piccolo, il sistema CT di FF Tactics.

Il resto del documento descrive B.

## Il modello

- **Soglia:** 1000, uguale per tutte le voci.
- **Voci:** un turno per ogni unità viva, con la sua velocità effettiva
  (letta ogni volta, quindi con stati e passive); un'azione in carica per ogni
  carica in corso, con la velocità fissata dalla skill.
- **Prontezza iniziale:** 0 per tutti, salvo diversa indicazione dello
  scenario (o del rinforzo).

### Come passa il tempo

```text
prossima voce:
    se c'è un turno extra in attesa → è quello (vedi sotto)
    per ogni voce: attesa = 0 se già pronta,
                   infinita se la velocità è 0,
                   altrimenti ⌈(soglia − prontezza) / velocità⌉
    se tutte le attese sono infinite → pareggio (nessuno può più agire)
    Δ ← la più piccola attesa
    ogni voce: prontezza ← prontezza + velocità × Δ
    pronte ← voci con prontezza ≥ soglia, ordinate:
        1. prima le cariche, poi i turni
        2. prontezza più alta (chi ha "sforato" di più)
        3. velocità più alta
        4. per i turni l'ordine dello scenario, per le cariche quello di creazione
    agisce la prima
```

Quando il turno di un'unità inizia, la sua prontezza scende di 1000
(l'eccedenza resta): durante il turno la barra mostra già quanto manca al
prossimo. Una carica pronta esce dalla timeline e si risolve. Durante un turno
il tempo non passa: le velocità cambiate in un turno contano dal passaggio
successivo.

## Il turno, passo per passo

**Inizio** di un turno, normale, extra o saltato:

1. la prontezza scende di 1000 (non per un turno extra);
2. i turni iniziati crescono di 1, della battaglia e dell'unità;
3. si azzerano i limiti "una volta per turno" di tutte le reazioni;
4. le zone contano un turno; quelle scadute si rimuovono;
5. le risorse dell'unità recuperano il loro `per_turn`;
6. evento *turno iniziato*: qui scattano i periodici degli stati e le altre
   reazioni di inizio turno;
7. se l'unità ha uno stato che fa saltare il turno: evento *turno saltato*, e
   il turno è segnato come saltato;
8. gli stati dell'unità contano un turno; quelli scaduti si rimuovono;
9. se il turno è saltato si passa alla fine, altrimenti si aspettano i
   comandi.

**Fine**, con il comando *fine turno* o, per un turno saltato, da sola:

1. l'orientamento scelto con il comando, se c'è;
2. se l'unità è in campo: evento *turno in chiusura* (le zone sotto di lei
   reagiscono);
3. evento *turno finito*.

Se l'unità va KO o esce durante il turno, anche durante l'inizio, i passi
rimasti non avvengono e il turno si chiude con il solo *turno finito*.

**Tra un turno e l'altro** (le conseguenze di
[Eventi e reazioni](events-and-reactions.md#il-ciclo)): l'esito si controlla
ogni volta che la coda si svuota; poi la prossima voce. Una carica si risolve
e si ricomincia; un turno, prima di iniziare, guarda il limite di turni dello
scenario ([Contenuti](content.md#fine-della-battaglia)).

## Le operazioni

| Operazione | Effetto sulla timeline | Da dove viene |
|---|---|---|
| Ritardare il turno di X% | prontezza − X% della soglia (può scendere sotto 0) | effetto di skill o reazione |
| Anticipare il turno di X% | prontezza + X% della soglia | effetto di skill o reazione |
| Cambiare la velocità | niente da fare: conta dal passaggio successivo | modificatori (stati, passive) |
| Turno extra | un turno subito dopo quello in corso; la prontezza non cambia | effetto di skill o reazione |
| Saltare un turno | il turno inizia e finisce subito, senza comandi | proprietà di uno stato (area degli stati) |
| Carica | una voce nuova con prontezza 0 e la velocità della skill | skill con carica |
| Annullare le azioni in carica | le voci *carica* dell'unità escono | effetto *annulla le azioni in carica* |
| Rinforzo | una voce nuova per l'unità che entra | regia |
| KO | la voce dell'unità esce; le sue cariche si annullano | — |

### Turno extra

È un turno completo ([passo per passo](#il-turno-passo-per-passo)), con
mossa e azione, tranne la prontezza, che non cambia. Più turni extra si
mettono in fila nell'ordine in cui sono concessi e vengono prima di qualsiasi
altra voce. Un turno extra di un'unità caduta nel frattempo si perde.

### Turno saltato

Uno stato con la proprietà "salta il turno" (lo stordimento del break). Il
turno del portatore inizia come sempre (prontezza, zone, recupero, periodici);
dopo *turno iniziato*, se il portatore ha lo stato, c'è l'evento *turno
saltato*; poi gli stati contano il turno e il turno finisce senza comandi,
passando per *turno in chiusura* come ogni altro. Lo stato si guarda
**prima** del conteggio delle durate: uno stordimento di 1 turno fa saltare
esattamente un turno, e scade nel conteggio di quello stesso turno.

### Carica

Una skill può avere una **velocità di carica**, almeno 1. Usarla paga subito
costi e azione e mette in timeline una voce *carica*, con un evento *carica
iniziata* (chi, quale skill, quale cella, quando è prevista). Gli effetti non
si applicano subito. Quando la voce è pronta esce dalla timeline, poi arrivano
l'annuncio *skill usata* e gli effetti
([L'uso di una skill](events-and-reactions.md#luso-di-una-skill)):

- la mira resta la **cella** scelta, e i destinatari si calcolano su quella
  cella **adesso**: chi si è spostato evita il colpo, chi è arrivato lo prende.
  Without a grid the aim is the unit chosen, and the same holds as on a grid
  (where a KO unit keeps its cell): if it went KO meanwhile, only the effects
  with `alive: false` reach it, so a skill with a single `alive: true` damage
  has no recipient; if it has exited or is back in the reserve, no effect
  reaches it. Example: Mira charges a skill with an `alive: true` heal of 10
  and an `alive: false` revive of 5 at Ivy (50 HP); Ivy goes KO before the
  charge is ready: `skill_used` lists Ivy as recipient, the heal does not
  happen and the revive leaves her at 5 HP;
- la portata non si ricontrolla;
- le statistiche di chi lancia sono quelle del momento della risoluzione;
- i colpi sono colpi normali ([Il colpo](hits.md)), con schivata e reazioni.

Se chi lancia va KO o esce prima, la carica si annulla con un evento *carica
annullata*. Chi carica continua ad avere i suoi turni.

**Interrompere.** L'effetto *annulla le azioni in carica* toglie dalla
timeline le cariche lanciate dal suo destinatario, ognuna con l'evento *carica
annullata* (motivo: annullata). In una reazione a *carica iniziata*, la carica
dell'evento non si annulla: si annullano solo quelle di prima. La quantità
*azioni in carica* dice quante cariche ha in corso un'unità
([Modificatori e condizioni](conditions.md#quantità-e-confronti)). Con
questi due mattoni:

- **Lampmaster:** la *Spada di luce* è una carica del boss; la regia segue in
  una variabile l'ordine in cui le lampade cadono e, quando è quello giusto,
  annulla le azioni in carica del boss;
- **FF Tactics**, come contenuti: "skill usata, sono la causa → annulla le mie
  azioni in carica" (agire interrompe la carica); "se ho azioni in carica,
  `dodge_chance` ×0%" (chi carica non schiva).

"Azioni in carica" e non "cariche": le cariche sono anche quelle degli stati
([Risorse e stati](resources-and-statuses.md#cariche)), un'altra cosa.

## Esempio numerico 1: ritardo e rallentamento

Ali (velocità 100) e Boss (velocità 80), prontezza 0.

| Passo | Attese | Δ | Ali | Boss | Agisce |
|---|---|---|---|---|---|
| 1 | Ali 10, Boss ⌈1000/80⌉ = 13 | 10 | 1000 | 800 | Ali |

All'inizio del turno Ali scende da 1000 a 0. Nel turno usa *Gelo* sul Boss:
stato Rallentato (velocità ×75%, quindi 60) e "ritarda il turno del 50%"
(800 → 300).

| Passo | Attese | Δ | Ali | Boss | Agisce |
|---|---|---|---|---|---|
| 2 | Ali 10, Boss ⌈700/60⌉ = 12 | 10 | 1000 | 900 | Ali, di nuovo |
| 3 | Ali 10, Boss ⌈100/60⌉ = 2 | 2 | 200 | 1020 | Boss |

Senza Gelo, dopo il passo 1 il Boss (800, attesa ⌈200/80⌉ = 3) avrebbe agito
prima del secondo turno di Ali.

## Esempio numerico 2: una carica

Ali ha appena finito il turno (prontezza 0, velocità 100); il Boss è a 500
(velocità 100). Nel turno appena finito Ali ha lanciato *Meteora* su una
cella, con velocità di carica 50.

| Passo | Attese (Ali, Boss, Meteora) | Δ | Ali | Boss | Meteora | Agisce |
|---|---|---|---|---|---|---|
| 1 | 10, 5, 20 | 5 | 500 | 1000 | 250 | Boss (può uscire dalla cella) |
| 2 | 5, 10, 15 | 5 | 1000 | 500 | 500 | Ali |
| 3 | 10, 5, 10 | 5 | 500 | 1000 | 750 | Boss |
| 4 | 5, 10, 5 | 5 | 1000 | 500 | 1000 | Meteora, poi Ali |

Al passo 4 Meteora e Ali sono pronte insieme: la carica viene prima. Il Boss
ha avuto due turni per spostarsi. L'anteprima della barra dei turni mostra
Meteora come una voce tra le altre.

## Casi limite

- **Velocità 0:** la voce non avanza (un "Stop"): la sua attesa è infinita,
  salvo che sia già pronta, e una voce pronta resta pronta. Se nessuna voce
  può più diventare pronta, la battaglia finisce in pareggio.
- **Due cariche pronte insieme**, con la stessa prontezza e velocità: prima
  quella creata prima.
- **Ritardo oltre lo zero:** la prontezza diventa negativa; serve più tempo.
- **Anticipo oltre la soglia:** l'unità è pronta al passaggio successivo;
  tra più voci pronte decide l'ordine sopra.
- **Più turni extra:** in fila, prima di qualsiasi altra voce.
- **Carica su una cella vuota quando si risolve:** non colpisce nessuno, ma
  gli effetti sulle celle (zone) si applicano.
- **Battaglia finita prima della risoluzione:** la carica non si risolve.

### Exact rules of the operations

- A delay or an advance of X% moves the readiness by `X * 1000 // 100`. There is
  no clamp: the readiness can go below 0 or above the threshold.
- Delay, advance, extra turn and *cancel charging* act only on a unit that
  fights; on any other they do nothing and the log has `effect_skipped`
  (`not_fighting`).
- `extra_turn` has no data. The unit joins a queue of extra turns; if it no
  longer fights when its place comes, the turn is lost.
- An extra turn counts as a turn started, for the battle and for the unit, and
  so towards the turn limit. A charge is not a turn: a charge that is ready
  still resolves after the last turn allowed.
- A charge is ready after `ceil(1000 / charge_speed)` units of time: the speed
  of the user does not count. The charge remembers whether a reaction started it
  (`from_reaction`), so that the hits it makes when it resolves keep the tag.
- A user that no longer fights when the charge should start (a reaction to its
  turning or paying took it out) starts no charge.
- Without a grid, a charge aimed at a unit that has gone KO still names it: an
  effect with `alive: false` reaches it, an effect on living units does not.
  Whether this is wanted is an
  [open design point](code-map.md#open-design-points).

## Cosa non cambia

- Le durate degli stati contano gli inizi dei turni del portatore, turni
  extra e saltati compresi.
- Le zone contano ogni inizio di turno di un'unità, non le cariche.
- Il numero di turni della battaglia (per la regia: "al turno 5") conta i
  turni di tutte le unità: con sei unità, dieci turni sono meno di due giri.
  Per "dieci turni di Ramza" si contano i turni di un'unità
  ([Modificatori e condizioni](conditions.md#quantità-e-confronti)).

## Anteprima

La barra dei turni simula il passare del tempo su una copia delle voci, con le
velocità di adesso: mostra turni extra in attesa, turni e cariche, nell'ordine
previsto se nulla cambia.

## Per il porting

Tutto è aritmetica intera: attesa per eccesso, prontezza per moltiplicazione.
Niente tempo reale e niente tick uno per uno: si salta direttamente alla
prossima voce pronta, quindi una battaglia simulata in blocco resta veloce.
