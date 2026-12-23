# Eventi e reazioni

Parte della specifica del motore ([indice della revisione](coverage.md)).
**Decisa il 10 dicembre 2026** (scelta B).

Implemented in `src/engine/`: see the [code map](code-map.md#events-and-reactions).

## In una frase

Gli effetti cambiano lo stato ed emettono **eventi**; le **reazioni**
ascoltano gli eventi e, se la loro condizione vale, mettono altri effetti in
coda subito dopo la causa.

## Concetti

- **Effetto:** una mutazione dello stato. Applicato, restituisce i suoi
  *figli* (effetti che continuano lo stesso processo, come il KO dopo un danno
  letale) e i suoi *eventi*.
- **Evento:** un fatto osservabile ("Boss perde 40 HP"). Racconta cosa è
  successo all'interfaccia e al registro, ed è l'ingresso delle reazioni. Un
  evento non si "riesegue": non è un comando.
- **Reazione:** una regola scritta come dati, con quattro parti:
  - *trigger*: quale evento ascolta, e che ruolo vi ha il portatore ("subisco
    un colpo", "un'unità entra nella mia cella", "un turno qualsiasi inizia");
  - *condizione* facoltativa, con le stesse condizioni dei modificatori;
  - *effetti*, ognuno con il suo destinatario;
  - *limiti* facoltativi: una volta per turno, una volta per battaglia. Un
    limite si consuma quando la reazione scatta, durante la valutazione: se un
    effetto emette due eventi, una reazione "una volta per turno" scatta al
    primo e non al secondo. "Per turno" vuol dire tra due inizi di turno
    consecutivi, di qualunque unità: i limiti si azzerano a ogni inizio di
    turno, anche extra o saltato.
- **Portatore:** chi possiede la reazione: una passiva o uno stato su
  un'unità, una zona su una cella, la regia della battaglia. La *fonte* degli
  effetti è l'unità della passiva, chi ha applicato lo stato, chi ha creato la
  zona; la regia non ha fonte.
- **Istanza di reazione:** una reazione su un portatore preciso (la passiva
  Burning Mark *di Incendiario*). Due unità con la stessa passiva hanno due
  istanze. Uno stato riapplicato resta la stessa istanza: tiene il suo posto
  nell'ordine di applicazione e i limiti già consumati. Uno stato rimosso e
  poi riapplicato è un'istanza nuova.
- **Catena:** tutto ciò che un comando provoca, compresi il cambio di turno e
  l'inizio del turno successivo.

## Il ciclo

```text
execute(command):
    validate the command                      # changes nothing
    log <- numeric_overflow, one for each calculation of the validation that overflowed
    if the turn already had 100 commands: end as command_cap, stop
    start a new chain                         # effect count = 0
    drain(effects of the command)
    consequences()

drain(queue):
    while the queue is not empty:
        effect, lineage, reaction <- first of the queue
        if the chain has already applied 1000 effects: end as effect_cap, stop
        children, events <- apply(effect)     # the state changes here
        fired <- []
        for each event, in the order of emission:
            log <- event, with `reaction`     # the event first
            for each listener, in the order of rule 2:
                if bearer, trigger, limit and condition let it fire:
                    if it is in the lineage of the effect (rule 3):
                        log <- reaction_blocked       # right after its event
                    else:
                        spend the limit
                        log <- reaction_fired         # right after its event
                        fired <- fired + its effects, with a longer lineage
                                 and `reaction` = index of the report just logged
        log <- numeric_overflow, one for each calculation that overflowed
        put at the head of the queue: fired, then children      # rule 1
                                      (children keep lineage and reaction)

consequences():
    while there is no outcome:
        if the objectives give one:
            set it, start a new chain, drain([battle_ended])
        else if no turn is open:
            take the next entry of the timeline (a charge, or a turn):
            none left -> draw (no_one_can_act)
            a turn past the turn limit -> draw (turn_limit)
            otherwise drain([next entry])
        else if the unit in turn fights and the turn is neither skipped
                nor lost (its unit was knocked out during it):
            wait for the next command, stop
        else:
            drain([close the turn])
```

L'esito si controlla quindi **ogni volta che la coda si svuota**: dopo il
comando, dopo ogni carica, dopo l'inizio di un turno. Inizio e chiusura del
turno, passo per passo, sono nella [timeline](timeline.md#il-turno-passo-per-passo);
la fine della battaglia nei [contenuti](content.md#fine-della-battaglia).

Three details of the loop matter to whoever rewrites it, because the log (and
so the fingerprint of a battle) depends on them:

- Each event is logged and immediately followed by the `reaction_fired` and
  `reaction_blocked` reports of the reactions to it, before the next event of
  the same effect is logged. `reaction_fired.event` is the index of the
  answered event in the log.
- A reaction is reported as blocked only if it would otherwise have fired: a
  spent limit or a false condition is silent. A blocked reaction spends no
  limit.
- The announcement of the end of the battle is a chain of its own, so the cap
  of effects cannot swallow it and its reactions have a fresh count. A command
  and everything it causes, the following turns included, is one chain; so is
  the start of the battle.

### Which reaction an event comes from

Every event in the log has a `reaction` field: the index in the log of the
`reaction_fired` report of the nearest reaction the event descends from, or
none if it descends from none. A studio uses it to draw the tree of causes
without replaying anything.

- The effects a command gives to the loop (and those of the cycle: the start of
  the battle, the next entry, the closing of the turn, the end of the battle)
  have none.
- The effects of a reaction that fires have the index of its `reaction_fired`
  report. Children keep their parent's.
- Every event logged while an effect is applied has that effect's value: its
  own events, the `reaction_fired` and `reaction_blocked` reports of the
  reactions that answer them, and the `numeric_overflow` reports of the effect.
- An event logged outside any effect has none: the `numeric_overflow` reports
  of the validation of a command and of the check of the objectives, and the
  `battle_ended` of the effect cap.

Example: the direction has R0 (on `battle_started`: set the variable `x` to 1,
then say "hello") and R1 (on `variable_changed`: say "changed"). The log:

| Index | Event | `reaction` | Why |
|---|---|---|---|
| 0 | `battle_started` | none | the effect of the start of the battle has none |
| 1 | `reaction_fired` R0 | none | reports take the value of the event they answer |
| 2 | `variable_changed` | 1 | the effect `set_variable` belongs to R0, reported at 1 |
| 3 | `reaction_fired` R1 | 1 | it answers event 2 |
| 4 | `dialogue` "changed" | 3 | the effect of R1, reported at 3 |
| 5 | `dialogue` "hello" | 1 | the second effect of R0 |
| 6 | `turn_started` | none | the consequences are outside any reaction |

A `reaction_blocked` report has the value of the event it would have answered,
so it points at the reaction that caused the loop it stops. The indices of a
preview (`simulate`) are those of the log of its own copy, which starts as a
copy of the real log: they are at least the length of the real log.

## Le quattro regole

### 1. Dove vanno gli effetti di una reazione

**Subito dopo l'effetto che ha emesso l'evento: prima dei suoi figli, prima
dei suoi fratelli.**

I figli di un effetto sono il passo successivo dello stesso processo: il KO
dopo il danno letale, la fase successiva di un colpo. Le reazioni si
inseriscono *tra un passo e l'altro*. È questo che permette a Defensive Mode di
agire tra "un colpo sta arrivando" e "il danno" (regola 4).

Conseguenza: le reazioni a un danno letale avvengono prima del KO del
bersaglio. Il bersaglio ha già 0 HP, quindi per le regole è fuori
combattimento: non reagisce, non riceve stati, non si cura. L'evento KO arriva
subito dopo, e ha le sue reazioni.

A unit at 0 HP whose KO is not applied yet is not KO, so `revive` on it is
skipped with `not_ko`; only a reaction to `knocked_out` can save it.

**A bearer does not hear the effect that created it.** A unit that enters the
battle, a status and a zone listen only to the events of *later* effects: none
of the events of the effect that created them reaches them, not even the one
that announces their creation. So a zone laid under a unit does nothing to it
at that moment; an "on creation" effect belongs in the skill that lays the
zone. A status applied again keeps its instance, so it does hear that event.

### 2. Valutazione e ordine

**Tutte le reazioni a un evento si valutano insieme, subito dopo l'effetto,
sullo stato di quel momento.** Le reazioni allo stesso evento non vedono gli
effetti l'una dell'altra.

Ordine in cui scattano (e quindi in cui i loro effetti vanno in coda):

1. la **causa** dell'evento (chi colpisce, chi usa la skill);
2. il **soggetto** (chi è colpito, chi si muove, chi inizia il turno);
3. le **altre unità**, nell'ordine dello scenario;
4. le **celle** (zone);
5. la **regia**.

Dentro un'unità, prima le passive, poi gli stati nell'ordine in cui sono stati
applicati; dentro un portatore, le reazioni nell'ordine della definizione. Se
un effetto emette più eventi, si procede evento per evento, nell'ordine di
emissione.

La regia viene per ultima: commenta e cambia la battaglia dopo che le unità
hanno reagito.

**The unit that falls hears its own knock out.** A KO unit is out of the fight,
so it is not listed for any event; the one exception is its own `knocked_out`.
When that event is answered, its subject is listed right after its cause (where
the subject always goes), with its passives and the statuses it had just before
the KO, in their usual order. Of these only the reactions whose trigger is
`knocked_out` with the role `subject` can fire; filters, limits, condition and
rule 3 are as usual. Their keys and "I" are as if the statuses were still there
(`b/status/7/0`), while the conditions see the unit as it is now: KO, with no
statuses. The KO takes the statuses away in the same effect, so they would be
gone by the time the event is answered: `KnockOut` records them in
`BattleState.fallen_statuses` first (the loop empties it before each effect).
The log order does not change: `knocked_out`, its reports, the `status_removed`
and `charge_canceled` events, then the effects of the reactions that fired.

Example: b has 60 maximum HP and the status Reraise, applied by a: "when I am
knocked out, I am revived with 25% of my maximum". a takes all of b's HP. The
log, leaving out the reports, is `hp_lost` (b), `knocked_out` (b),
`status_removed` (b, reason `ko`), `revived` (b): 25% of 60 is 15 HP, and the
cause of `revived` is a, who applied the status. With a passive `mourn` on a
and on c (both on `knocked_out`, role `any`) the reports of the KO are, in
order: `a/passive/mourn/0` (the cause), `b/status/1/0` (the fallen unit),
`c/passive/mourn/0` (the others).

Edge cases:

- A reaction with the role `any` does not hear the KO of the unit that holds
  it, nor does one on another event (a `status_removed` with the role
  `subject` on a status of the fallen unit stays silent).
- A limit works as usual: Auto-life with `once_per_battle` revives the unit the
  first time; the second time it stays KO, with no `revived`.
- The outcome is checked only after the chain, as always: a boss revived in the
  chain of its KO keeps its team in the battle.
- The damage that takes a unit to 0 is still not heard by the unit (see rule 1):
  between the damage and the KO it is out of the fight.
- A revive inside the KO chain is queued before the rest of the hit and of the
  skill (rule 1), so a unit revived by a lethal hit fights again for what
  follows: (a) it hears the `hit_concluded` of that same hit and can counter
  it; (b) it receives the later entries of the same skill (an `apply_status`
  after the damage, a second hit), since it is fighting when they apply. The
  log, leaving out the reports, is `knocked_out` (b), `status_removed` (b),
  `revived` (b), the dialogue of b's passive that answers `revived`,
  `hit_concluded` (b), then the counter that answers it.
- A unit knocked out during its own turn loses the rest of the turn even if it
  is revived in the same chain (`Turn.knocked_out`): see
  [commands](commands.md#casi-limite).

### 3. Arresto

**Un'istanza di reazione non scatta per eventi causati, anche indirettamente,
da se stessa.** Ogni effetto porta con sé la sua *origine*, cioè l'elenco
delle istanze di reazione da cui discende. Gli effetti di un comando hanno
origine vuota, i figli ereditano quella del genitore, e gli effetti di una
reazione la allungano con quell'istanza.

In the code, and in the pseudo-code of the cycle, the *origine* of this rule is
called *lineage*: the word *origin* is kept for the reaction an event comes from
([above](#which-reaction-an-event-comes-from)).

Così ogni ciclo infinito è escluso: una catena infinita dovrebbe ripetere
un'istanza sulla propria origine, perché le istanze sono in numero finito.
L'unica eccezione sono le catene che creano portatori nuovi (rinforzi con
passive, zone che ne creano altre); per quelle resta il tetto di effetti per
comando, oggi 1000.

Più istanze diverse possono scattare in fila, e la stessa istanza può scattare
più volte nella stessa catena per eventi indipendenti: tre colpi di un attacco
multiplo fanno scattare tre volte "+1 AP quando vengo colpito".

**The two caps end a battle differently.**

- *Effect cap.* The 1001st effect of a chain is not applied. The battle ends as
  interrupted (`effect_cap`), `battle_ended` goes in the log **with no reaction
  answering it**, and the queue is dropped: the queue is evidently in a loop,
  and answering more events could enter it again. If the outcome was already
  set, it stays and nothing at all is logged.
- *Command cap.* A turn accepts 100 commands. The next one is not carried out:
  the battle ends as interrupted (`command_cap`) in the normal way, and the
  reactions to `battle_ended` do fire.

### 4. Eventi di annuncio

Alcuni eventi annunciano qualcosa che **sta per** succedere: una skill che sta
per fare effetto (anche un'azione in carica che parte), un colpo in arrivo,
il turno che sta per chiudersi. L'effetto che annuncia restituisce come figlio
il passo che fa succedere la cosa; per la regola 1, le reazioni all'annuncio
si risolvono prima.

Defensive Mode diventa: trigger "un colpo sta arrivando, sono il bersaglio";
condizione "ho almeno 1 AP"; effetti "spendo 1 AP" e "riduci il colpo del
30%" ([Il colpo](hits.md)). Il danno, calcolato dopo, vede la riduzione.

## L'uso di una skill

Ogni uso di una skill, da un comando, da una reazione o da una carica, segue
gli stessi passi:

1. **Validation:** for a command, its legality
   ([commands](commands.md)); for the `use_skill` effect of a reaction, only
   that the user **fights** (on the field with hit points left) and that the
   aim is in reach (`vertical_range` included with a grid).
2. **Orientamento:** chi la usa si gira verso la mira
   ([Lo spazio](space.md#quando-cambia)).
3. **Costi e azione:** per un comando, paga i costi e spende l'azione; una
   reazione non paga e non spende.
4. **Annuncio:** evento *skill usata*, con i destinatari, che si **fissano
   qui**. Le sue reazioni vengono prima degli effetti (regola 1): un dialogo
   arriva prima di ciò che la skill fa.
5. **Effetti:** uno alla volta, nell'ordine della skill; ognuno destinatario
   per destinatario.

Prima si spende, poi si annuncia, poi si fa. Chi reagisce all'annuncio vede le
risorse già spese, e nessuna reazione può rendere il costo impagabile. Un
destinatario che va KO durante l'annuncio resta nell'elenco: ogni effetto
decide cosa fare con le unità KO (un colpo, per esempio, non parte).

**Con carica** ([La timeline](timeline.md#carica)): all'uso avvengono i passi
1–3 e l'evento *carica iniziata*; alla risoluzione i passi 4 e 5, con i
destinatari calcolati in quel momento. Chi l'ha lanciata non si gira di nuovo.

**A user that falls before the announcement.** The reactions to its turning or
to its payments may take the user out (KO or exit). Then nothing is announced
(or, for a charged skill, no charge starts) and no effect happens; the costs
stay paid and the action stays spent. After the announcement the effects
happen even if the user has fallen.

**Uses started by a reaction** (`use_skill`). The bearer of the reaction is the
user (for a zone, its creator). It pays nothing, spends no action, need not
have the skill in its list, and may reach nobody: it is announced with no
recipients. Its hits carry the tag `reaction`, and a charged skill starts a
charge that keeps the tag when it resolves. The aim depends on the skill:

| Skill | With a grid | Without a grid |
|---|---|---|
| area `all` | the user's own cell; the recipient of `use_skill` is not looked at | nothing |
| any other | the cell of the recipient, also if it is KO (a KO unit keeps its cell) | the recipient, also if it is KO (it is still on the board) |

When it does nothing, the log has `effect_skipped` with the first reason that
holds: `not_fighting` (the user), `no_recipient` (a recipient that is off the
board: with a grid one with no cell, without one a unit that has exited or is
in the reserve), `out_of_reach` (distance or `vertical_range`, with a grid
only). The two modes read the same: a KO recipient gives an announcement with
no recipients (unless the skill reaches the dead), and one that has exited
gives `no_recipient`.

## Esempio numerico

Numeri d'esempio, senza roll né critico; il colpo è riassunto in un passo
solo (le sue fasi sono in [Il colpo](hits.md)).

- **Incendiario:** attacco 20, HP 30/60. Passive *Burning Mark* (colpo
  inflitto, se il bersaglio ha Marchio → Bruciatura per 3 turni al bersaglio)
  e *Healing Fire* (colpo inflitto, se il bersaglio ha Bruciatura → cura 25%
  a sé; una volta per turno).
- **Boss:** HP 70/100, difesa 0, stato *Marchio* (danno subito ×200; reazione:
  colpo subito → rimuovi questo stato).
- **Regia:** *R1*: a ogni evento, se il Boss è vivo e sotto il 50% degli HP →
  dialogo `boss_half`, poi il Boss riceve *Furia*. Una volta per battaglia.

Incendiario usa Attack (potenza 100) sul Boss. Costi e azione sono già
pagati, e l'annuncio *skill usata* non fa scattare nulla (per R1 il Boss è
al 70%): restano gli effetti della skill, `[Colpo(Incendiario→Boss)]`.

| # | Effetto applicato | Eventi | Reazioni che scattano | Coda dopo |
|---|---|---|---|---|
| 1 | Colpo: 20 × 100% = 20, × 200% (Marchio) = 40 | Danno(Incendiario→Boss, 40; restano 30) | Causa: Burning Mark ✓ (il Marchio c'è). Healing Fire ✗ (la Bruciatura non c'è ancora). Soggetto: Marchio, rimozione ✓. Regia: R1 ✓ (30 < 50) | ApplicaStato(Bruciatura), RimuoviStato(Marchio), Dialogo(boss_half), ApplicaStato(Furia) |
| 2 | ApplicaStato(Bruciatura→Boss, 3) | StatoApplicato | — | … |
| 3 | RimuoviStato(Marchio) | StatoRimosso(consumato) | — | … |
| 4 | Dialogo(boss_half) | Dialogo | — | … |
| 5 | ApplicaStato(Furia→Boss) | StatoApplicato | R1 no: già scattata (limite) ed è nell'origine (regola 3) | vuota |

Poi le conseguenze: nessun esito, il turno continua. Al colpo successivo di
Incendiario, Healing Fire vede la Bruciatura e lo cura di 15 (25% di 60).

Al passo 1 Healing Fire non scatta, perché Burning Mark e Healing Fire
reagiscono allo stesso evento e si valutano sulla stessa fotografia
(regola 2).

## Secondo esempio: contrattacchi

A e B hanno entrambi *Contrattacco* (colpo subito → colpisci chi ti ha
colpito).

1. A colpisce B. B·Contrattacco scatta (origine `[B·Contrattacco]`) →
   Colpo(B→A).
2. A·Contrattacco scatta (origine `[B·Contrattacco, A·Contrattacco]`) →
   Colpo(A→B).
3. B·Contrattacco è nell'origine: non scatta. Fine.

Risultato: attacco, contrattacco, contro-contrattacco. Il motore garantisce
che finisce; *quanto* dura lo decide il contenuto. Per la regola di FF Tactics
(un contrattacco non provoca contrattacchi) basta una condizione "il colpo non
è un contrattacco": un colpo porta l'etichetta della reazione che l'ha
generato.

## Casi limite

- **Bersaglio KO dal colpo:** le sue reazioni non scattano; quelle della
  causa sì; gli effetti diretti al bersaglio non fanno nulla. Le reazioni al KO
  (la regia "boss sconfitto") scattano sull'evento KO, subito dopo.
- **Portatore KO a metà catena:** le reazioni non ancora valutate non
  scattano; gli effetti già in coda si applicano, come oggi gli effetti di una
  zona il cui creatore è KO, e ogni effetto decide cosa fare con le unità KO.
  Un contrattacco già in coda di un'unità appena caduta non avviene: "usa una
  skill" non fa nulla se il portatore è KO
  ([Il colpo](hits.md#contrattacchi-e-colpi-dalle-reazioni)).
- **Portatori nuovi:** un rinforzo o una zona creati a metà catena ascoltano
  solo gli eventi successivi alla loro creazione.
- **Fine della battaglia a metà catena:** la catena si completa; l'esito si
  controlla quando la coda si svuota (vedi *Il ciclo*).
- **Annuncio senza seguito:** se il colpo annunciato non arriva (il bersaglio
  cade per una reazione all'annuncio, o il colpo è annullato), gli effetti
  delle reazioni all'annuncio restano (Defensive Mode ha speso l'AP). Se cade
  chi colpisce, invece, il colpo arriva comunque
  ([Il colpo](hits.md#casi-limite)).

## Cosa diventa reazione

La meccanica interna resta fatta di effetti espliciti: conteggio delle durate
di stati e zone, recupero delle risorse a inizio turno, cambio di turno, KO,
esito.
Diventa reazione ciò che è contenuto:

| Oggi, scritto nel codice | Con le reazioni |
|---|---|
| Reazioni delle passive (`battle_start`, `hit_dealt`, `hit_received`) | Reazioni delle passive, con qualsiasi trigger |
| `periodic` degli stati | Reazione dello stato a "inizia il turno del mio portatore" |
| `consumed_by` degli stati | Reazione dello stato a un evento, con effetto "rimuovi questo stato" |
| `on_enter` delle zone | Reazione della zona a "un'unità entra nella mia cella" |
| `on_stay` delle zone | Reazione della zona a "il turno di un'unità sta per chiudersi sulla mia cella" |
| — | Reazioni della regia |

Nel motore c'è un solo meccanismo. Il formato dei file e l'editor potranno
offrire scorciatoie ("si consuma al primo colpo subito") che diventano
reazioni. Le reazioni delle zone agiscono sul **soggetto** dell'evento,
l'unità sulla cella, anche quando è chi ha creato la zona.

## Il vocabolario degli eventi

The events are a contract, and this table is **normative**. An event has five
parts: `kind`, `cause` (the unit that provoked it, or none), `subject` (the unit
it happens to, or none), `data` (the values that triggers and conditions read)
and, for the events of a hit, `hit`. The values of `kind` and the keys of `data`
are part of the [fingerprint](content.md#fingerprint-of-the-events), so a port uses
exactly these names. The second column is the name the other documents use.
Kinds in *italics* are the announcements of rule 4.

| `kind` | Italian name | When | Cause | Subject | `data` |
|---|---|---|---|---|---|
| `battle_started` | Battaglia iniziata | before the first turn | — | — | — |
| `turn_started` | Turno iniziato | start of a turn, after the resources recover ([step by step](timeline.md#il-turno-passo-per-passo)) | — | unit in turn | `battle_turns`, `unit_turns`, `extra` |
| `turn_skipped` | Turno saltato | after `turn_started`, if a status of the unit skips the turn | — | unit | `status` |
| *`turn_closing`* | Turno in chiusura | end of a turn, if the unit is on the field | — | unit | `cell` (null without a grid) |
| `turn_ended` | Turno finito | last step of every turn | — | unit | — |
| `battle_ended` | Battaglia finita | when the outcome is set | — | — | `result`, `reason`, `objectives` |
| *`skill_used`* | Skill usata | after costs and action, before the effects; for a charge, when it resolves | user | — | `skill`, `aim`, `target`, `recipients`, `from_reaction`, `from_charge` |
| `charge_started` | Carica iniziata | use of a charged skill | caster | — | `charge`, `skill`, `aim`, `target`, `wait` |
| `charge_canceled` | Carica annullata | KO or exit of the caster, `cancel_charging` | caster | — | `charge`, `skill`, `reason`: `ko`, `exited`, `canceled` |
| `unit_turned` | Unità girata | the facing changes (and always on entering) | — | unit | `before` (may be null), `after`, `reason`: `step`, `skill`, `end_turn`, `entered` |
| `step` | Passo | every step of a movement | — | who moves | `from`, `to` |
| `hit_evaded` | Colpo evitato | the defensive roll evades | source | target | — |
| *`hit_incoming`* | Colpo in arrivo | announcement of a hit | source | target | — |
| `hit_absorbed` | Colpo assorbito | phase 3, the hit was canceled | source | target | — |
| `hit_concluded` | Colpo concluso | last step of every hit that rolled ([the hit](hits.md#le-fasi)) | source | target | `outcome`: `evaded`, `absorbed`, `landed`, `missed` |
| `damage` | Danno | all damage, of a hit or indirect, also 0 for immunity | source, if any | who takes it | `amount`, `element`, `hp` (left), `steps` (pairs name and value), `immune` |
| `heal` | Cura | hit points given back | source, if any | unit | `amount`, `hp` |
| `hp_lost` | HP persi | loss with no defences | source, if any | unit | `amount`, `hp` |
| `hp_capped` | HP limitati | the maximum HP fell below the HP | — | unit | `amount`, `hp` |
| `knocked_out` | KO | after the damage or loss that leaves 0 HP | source of that damage, if any | who falls | — |
| `revived` | Rianimato | `revive` on a KO unit | source of the effect, if any | who comes back | `amount` (HP given), `hp` (now: the same) |
| `status_applied` | Stato applicato | also when applied again | who applies it, if any | bearer | `status`, `turns` (null: permanent), `charges` (null: no charges) |
| `status_removed` | Stato rimosso | | — | bearer | `status`, `reason`: `expired`, `consumed`, `replaced`, `removed`, `no_charges`, `ko`, `exited` |
| `charges_changed` | Cariche cambiate | effect `remove_charges` | — | bearer | `status`, `before`, `after` |
| `zone_created` | Zona creata | | creator, if any | — | `zone`, `cell`, `turns` |
| `zone_removed` | Zona rimossa | | — | — | `zone`, `cell`, `reason`: `expired`, `replaced` |
| `resource_changed` | Risorsa cambiata | | who made it change, if any (none for costs and recovery) | unit | `resource`, `before`, `after`, `reason`: `cost`, `gain`, `loss`, `recovery`, `set` |
| `readiness_changed` | Prontezza cambiata | delay or advance | who changed it, if any | unit | `before`, `after` |
| `extra_turn` | Turno extra | an extra turn is granted | who grants it, if any | unit | none |
| `dialogue` | Dialogo | | — | — | `id` (may be null), `lines`: each `speaker`, `unit`, `text` |
| `variable_changed` | Variabile cambiata | | — | — | `variable`, `before`, `after` |
| `objective_changed` | Obiettivo cambiato | | — | — | `objective`, `active` |
| `unit_entered` | Unità entrata | reinforcement | — | unit | `cell` (null without a grid) |
| `unit_exited` | Unità uscita | the unit leaves the battle | who makes it leave, if any | unit | `reason` |
| `reaction_fired` | Reazione scattata | log only | — | — | `instance` (listener key), `event` (index in the log) |
| `reaction_blocked` | Reazione bloccata | log only, rule 3 | — | — | `instance`, `event` |
| `effect_skipped` | — | log only: an effect did nothing | — | — | `effect`, `recipient`, `why` |
| `numeric_overflow` | — | log only: a calculation went beyond 64 bits | — | — | `where` |
| `entry_failed` | — | log only: a reinforcement found no cell | — | — | `unit`, `why` (`no_free_cell`) |

**The hit.** The events of a hit, its `damage` included, carry a snapshot in
`hit`: `id`, `source`, `target`, `skill`, `tags`, `direction`, `critical`,
`element`.

**Only if something changes.** `resource_changed`, `variable_changed`,
`objective_changed` and `heal` are emitted only when a value really changes, and
`hp_lost` only for an amount above 0. A `set_variable` to the current value or a
heal at full hit points leave no event, so nothing reacts to them.

**Extra turns carry no data.** A turn granted is a place in a queue: there is no
value before and after to report.

**Log-only events.** `reaction_fired`, `reaction_blocked`, `effect_skipped`,
`numeric_overflow` and `entry_failed` never trigger reactions, not even a
trigger on any event: they tell what the engine did. They are part of the log
and therefore of the fingerprint. `why` of `effect_skipped` is `condition`,
`chance`, `no_recipient`, `out_of_reach`, `not_fighting`, `not_ko` (a `revive`
on a unit that is not KO) or `occupied`. For an
effect with a condition or a probability the checks run in the order
condition, probability, recipient present, recipient fighting, and the
probability roll is drawn even when the condition is false, so that the
sequence of the dice does not depend on the state.

### I trigger

Un trigger è un tipo di evento, oppure **qualsiasi evento**, con:

- il **ruolo del portatore**: è la causa, è il soggetto, oppure qualsiasi.
  Per una zona il ruolo guarda la cella: "il soggetto è sulla mia cella" (per
  *passo*, la cella d'arrivo);
- **filtri** facoltativi: sugli attori (un'unità per id, una squadra, la
  relazione con il portatore) e sui dati (la skill, lo stato, la risorsa, il
  motivo, l'esito).

**I destinatari di una skill.** Solo *skill usata* ha un filtro `recipient`,
dello stesso tipo di quelli su causa e soggetto (unità, squadra, relazione col
portatore): vale se **almeno uno** dei destinatari lo soddisfa, e tutti i campi
del filtro devono valere per lo stesso destinatario. I destinatari sono solo
unità, quelli fissati dall'annuncio: le celle coperte da un'area non contano, e
una skill con mira libera su una cella vuota non ha destinatari, quindi nessun
filtro `recipient` la soddisfa. Il filtro non guarda il campo `target` dei dati
dell'evento, che è l'unità indicata dal comando.
`relation: ["self"]` dice «io sono tra i destinatari»: una passiva risponde a
una skill usata sul suo portatore, chiunque sia, senza nominarne l'id, e due
unità con la stessa passiva rispondono ognuna per sé. Una relazione ha bisogno
di un portatore con un «io» (per la regia, e per le zone senza creatore, non
vale mai).

Esempio: A (giocatore) usa una skill ad area che colpisce B (avversario) e C
(giocatore); D (giocatore) ed E (avversario) guardano da fuori. Ogni portatore
ha una passiva con il trigger `skill_used` e
`recipient: {"team": "opponent", "relation": ["enemy"]}`:

1. **A** scatta: B è un avversario ed è nemico di A.
2. **C** scatta: B è un avversario ed è nemico di C (essere anche destinatario
   non cambia nulla).
3. **D** scatta: la skill non lo tocca, ma B soddisfa il filtro per lui.
4. **B** non scatta: è un avversario, ma per se stesso è «io», non un nemico; e
   l'altro destinatario, C, non è della squadra avversaria.
5. **E** non scatta: B è un avversario, ma per E è un alleato; C è un nemico di
   E, ma è della squadra del giocatore.

**Colpi e danni.** *Colpo inflitto* e *colpo subito* sono il *danno* di un
colpo, con il portatore come fonte o come bersaglio; *danno subito* è
qualsiasi danno, anche indiretto. Una reazione ai colpi non scatta mai per il
veleno, quindi le sue condizioni sul colpo hanno sempre un colpo da leggere.
*Colpo concluso* arriva dopo ogni colpo, qualunque sia l'esito: è il trigger
di "dopo essere stato attaccato".

*Qualsiasi evento* salta gli eventi del registro. Serve alla regia per le
soglie ("il Boss è sotto il 50%"): la condizione dice cosa guardare, il
trigger solo quando.

### Chi nominano condizioni ed effetti

Le condizioni e gli effetti di una reazione nominano le unità per ruolo:
**io** (il portatore; per una zona chi l'ha creata; per la regia nessuno),
la **causa** e il **soggetto** dell'evento, **l'altro**
([Modificatori e condizioni](conditions.md#io-e-laltro)), oppure un'unità per
id. Causa e soggetto servono dove "l'altro" non basta: una zona che cura chi
chiude il turno sulla sua cella cura il soggetto, anche quando è chi l'ha
creata (per lui, soggetto di un evento senza causa, l'altro è nessuno).

**"I" and the source are two different things.** "I" answers the questions of
conditions and recipients; the *source* is the cause of the events that the
reaction's effects emit (and the unit that hits, for a hit):

| Bearer | "I" | Source of its effects |
|---|---|---|
| passive | the unit that has it | the same unit |
| status | the unit that has it | whoever applied the status last (none if the direction did, or a zone or a status without a source) |
| zone | the creator | the creator (none for a zone of the board) |
| direction | nobody | nobody |

A zone made by the direction, or by a zone or a status without a source, has no
creator, like a zone of the board. Contents that would need a source where there
is none do not load ([content, validation](content.md#validazione)).

So the damage of a poison is *caused by the unit that poisoned*, and a passive
that reacts to "damage I caused" also reacts to its own poison. The damage a
reaction deals outside a hit is indirect.

**Instances and limits.** A limit (`once_per_turn`, `once_per_battle`) and the
block of rule 3 belong to the instance of a reaction on its bearer, not to the
definition: two units with the same passive count separately. The instance keys
are `<unit>/passive/<passive id>/<i>`, `<unit>/status/<status number>/<i>`,
`zone/<zone number>/<i>` and `direction/<i>`, where `<i>` is the place of the
reaction in its definition.

## Per il porting

Il ciclo è una trentina di righe; la sostanza sta nel vocabolario degli eventi
e nelle regole di ordine. In Godot i segnali sono chiamate immediate: se un
gestore di segnale modificasse lo stato direttamente, l'ordine della coda
andrebbe perso. La struttura da riprodurre resta evento → reazioni → effetti
in coda.

## Decisioni minori *(10 dicembre)*

1. Nell'ordine della regola 2 la **regia reagisce per ultima**.
2. Il registro del laboratorio mostra anche le **reazioni bloccate** dalla
   regola 3, perché "perché non è scattata?" è la domanda più comune quando si
   progettano reazioni.
3. Nei file c'è un solo formato, le **reazioni**; le scorciatoie ("si
   consuma al primo colpo subito") esistono solo nell'editor.
4. Il danno inflitto da una reazione: vedi [Il colpo](hits.md).
