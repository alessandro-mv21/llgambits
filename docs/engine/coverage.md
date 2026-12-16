# Copertura del banco di prova

Prima sezione della revisione del motore (fase 1, vedi [roadmap](../roadmap.md)).
Per ogni meccanica del banco di prova: quale parte del motore tocca, e se ci
entra **aggiungendo**, **generalizzando** qualcosa che esiste o
**riprogettando** una struttura. Iniziata il 9 dicembre 2026, chiusa il 10,
con il modello dei dati confermato.

**Status, 16 December 2026.** The specification is implemented in
`src/engine/`. The [code map](code-map.md) says where each rule lives, in which
order to rewrite the modules, and collects the
[design decisions](code-map.md#design-decisions). What the documents
say about the laboratory (interface, editors) belongs to the second plan; the
four reference battles to the third.

Le revisioni critiche delle dieci aree sono in [review/](review/). La
[revisione completa](review/2026-12-10-revisione-completa.md), definitiva,
valuta anche le altre due e raccoglie le correzioni e le decisioni del 10
dicembre. Il [piano di implementazione](../superpowers/plans/2026-12-10-motore.md)
parte da qui.

## La specifica

Un documento per area, in ordine di lettura:

1. [Eventi e reazioni](events-and-reactions.md): il meccanismo su cui poggia tutto il resto.
2. [Il colpo](hits.md)
3. [La timeline](timeline.md)
4. [La regia](direction.md): narrativa, obiettivi, rinforzi.
5. [Risorse e stati](resources-and-statuses.md)
6. [Lo spazio](space.md): altezza, orientamento, scenari senza griglia.
7. [Modificatori e condizioni](conditions.md)
8. [Comandi e legalità](commands.md)
9. [Contenuti, replay e fine della battaglia](content.md)
10. [Il modello dei dati](data-model.md): la sintesi.

## Perimetro *(deciso il 9 dicembre)*

I combattimenti si emulano fino a un certo punto: contano le meccaniche
elencate qui, il resto non è fondamentale. Sono adattamenti a un motore su
griglia, non copie. Lampmaster e FF Tactics si giocano sulla griglia; E33
avanzato e Undertale **senza griglia**, più vicini all'originale
([Lo spazio](space.md#senza-griglia), deciso il 10 dicembre).

| Combattimento | Meccaniche da emulare |
|---|---|
| Lampmaster (E33) | Defensive Mode: riduce un colpo in arrivo spendendo AP; il boss, con le lampade da colpire con la mira libera e la *Spada di luce* da interrompere |
| E33 avanzato | Risorse proprie dei personaggi; manipolazione dell'ordine dei turni; scudi e break; schivata |
| FF Tactics | Altezza; orientamento; magie con tempo di carica; dialoghi a metà battaglia; rinforzi; obiettivi come "proteggi X" |
| Undertale | Azioni che cambiano lo stato del nemico senza danno (ACT); vittoria senza KO (risparmio); dialoghi contestuali |

**Schivata** *(decisa il 9 dicembre, unificata con la parata il 10)*: è un
**esito del colpo**, estratto con una probabilità (statistica). Chi difende
non sceglie: nessuna decisione fuori dal proprio turno. Una schivata è un
evento che può far scattare reazioni, come il contrattacco.

## Verdetto in breve

Lo **scheletro regge**. Tre strutture vanno **riprogettate**, due pezzi
**generalizzati**; il resto si **aggiunge**.

| Meccanica | Parte del motore | Tipo |
|---|---|---|
| Defensive Mode | Colpo | Riprogettare |
| Schivata | Colpo | Riprogettare |
| Scudi | Colpo, stati | Riprogettare + generalizzare |
| Contrattacco (dalla schivata) | Colpo, reazioni | Riprogettare |
| Ordine dei turni manipolabile | Timeline | Riprogettare |
| Tempo di carica | Timeline | Riprogettare |
| Rinforzi | Timeline, battaglia | Riprogettare |
| Dialoghi a metà battaglia, dialoghi contestuali | Battaglia | Riprogettare |
| Obiettivi ("proteggi X", risparmio) | Battaglia | Riprogettare |
| Fasi del boss | Battaglia | Riprogettare |
| Risorse dei personaggi, ACT | Risorse | Generalizzare |
| Break | Risorse, stati | Generalizzare |
| Altezza | Spazio | Aggiungere |
| Orientamento | Spazio, colpo | Aggiungere |
| Mira libera (skill libere) | Comandi | Aggiungere |
| Interrompere un'azione in carica | Timeline | Aggiungere |
| Revive a KO unit (Phoenix, Reraise): [Direction](direction.md) | Life, reactions | Added |

## Fuori perimetro *(confermato il 10 dicembre)*

Non servono al banco di prova; ogni area dice come si aggiungerebbero, dove
serve.

- Il bonus di FF Tactics a chi aspetta (CT −60, −80 o −100).
- Una probabilità che dipende da una statistica (il Brave del contrattacco di
  FF Tactics): la `chance` degli effetti è un numero fisso.
- "Chi bersaglia chi", per le condizioni stile FF XII ("Nemico: bersaglia un
  alleato"): da decidere con i gambit, nella fase 3.
- Il tetto condiviso delle macchie di Lune: con risorse separate si
  approssima.
- Un effetto "valore a caso" (l'ordine delle lampade estratto dai dadi):
  l'ordine si scrive nello scenario.
- Quelli già elencati nelle aree: precisione di chi attacca, colpi multipli
  con regole proprie, parata distinta dalla schivata ([Il colpo](hits.md#fuori-perimetro));
  linea di vista, spinta, salti e cadute, portata che cresce con l'altezza,
  effetto "gira" ([Lo spazio](space.md#fuori-dal-perimetro)).

## Cosa regge così com'è

- **Comando → effetti → eventi.** Un comando viene validato senza toccare lo
  stato, poi si risolve in effetti applicati in profondità (i figli prima dei
  fratelli); gli eventi raccontano cosa è successo.
- **Contenuti come dati validati:** formato del file, regole della
  definizione, riferimenti tra cataloghi.
- **Casualità da un seed:** stesso seed e stessi comandi, stessa battaglia.
- **Statistiche con modificatori e condizioni:** addizioni, poi
  moltiplicazioni; condizioni valutate nel contesto del colpo.

Nessuna meccanica del banco di prova chiede di cambiarli.

## Da riprogettare

### 1. Il colpo

Deciso in [Il colpo](hits.md).

**Oggi.** Un unico effetto (`DamageEffect`) fa tutto in un passo: calcola e
applica il danno, accoda il KO, fa scattare le reazioni di chi colpisce e di
chi è colpito (sempre dopo il danno, con effetti indiretti), consuma gli
stati. Le fasi esistono, ma sono implicite nel codice.

**Serve.** Defensive Mode agisce *prima* del danno e ha un costo. Schivata
e scudi danno al colpo un *esito* diverso da "colpito". Il
contrattacco è un colpo vero che nasce da una reazione. L'orientamento fa
sapere al colpo da dove arriva.

**Direzione.** Il colpo come sequenza esplicita di fasi: dichiarazione →
reazioni prima del colpo → esito (colpito, schivato, assorbito) →
danno → reazioni dopo il colpo → consumo degli stati. Ogni esito è un evento.

**Deciso.** Un contrattacco è un colpo vero, con l'etichetta *da reazione*:
fa scattare Healing Fire e consuma il Marchio. La regola anti-catena di FF
Tactics (un contrattacco non provoca contrattacchi) è una condizione sul colpo
([Il colpo](hits.md#contrattacchi-e-colpi-dalle-reazioni)).

### 2. La timeline

Decisa in [La timeline](timeline.md).

**Oggi.** Ogni unità ha l'istante del suo prossimo turno; a fine turno si
aggiunge `BASE_DELAY // speed`. Cambiare la velocità vale solo dal turno
successivo. Non esistono azioni in attesa, né modi di spostare un turno già
fissato.

**Serve.** Ritardare o anticipare il turno di un'unità; turno extra; saltare
un turno (break); azioni con tempo di carica che si risolvono più avanti, e
che si annullano se chi le lancia va KO; unità che entrano a metà battaglia.

**Direzione.** Una coda di voci in ordine di tempo, che contiene turni di
unità e azioni in attesa, con operazioni esplicite: inserire, spostare,
rimuovere. L'anteprima dell'ordine dei turni mostra anche le azioni in carica.

### 3. Il livello della battaglia

Deciso in [La regia](direction.md).

**Oggi.** Le regole stanno sulle unità (passive, stati) e sulle celle (zone).
L'esito è fisso nel codice: perde la squadra con tutti i boss, o tutte le
unità, KO.

**Serve.** Dialoghi su eventi e dialoghi che dipendono da cosa è successo
prima; rinforzi; obiettivi di vittoria e sconfitta come dati ("proteggi X",
"sopravvivi N turni"); uscita dalla battaglia senza KO (risparmio); contatori
("quante volte hai usato quell'ACT"); fasi del boss.

**Direzione.** Una regia della battaglia: variabili; trigger (evento più
condizione → azioni come dialogo, rinforzi, cambio di obiettivo, effetti);
obiettivi come condizioni sullo stato; unità in riserva e unità uscite.

**Deciso: era la domanda centrale della revisione.** Scelta B: gli eventi
sono l'ingresso delle reazioni, con ordine, arresto e annunci definiti in
[Eventi e reazioni](events-and-reactions.md). Oggi ogni conseguenza è un
figlio esplicito dell'effetto che la causa, e l'architettura esclude che un
evento produca altre mutazioni; un trigger della battaglia, invece, per natura
*ascolta* gli eventi. Lo stesso meccanismo unifica le due liste di trigger che
esistono già: consumo degli stati (`consumed_by`) e reazioni delle passive.

## Da generalizzare

### 4. Risorse

Decise in [Risorse e stati](resources-and-statuses.md).

**Oggi.** Gli AP sono cablati: `max_ap`, `ap_per_turn`, `current_ap`,
`cost_ap`.

**Serve.** Risorse dei personaggi di E33 (macchie, posture), barra di break,
lo "stato d'animo" del nemico che le ACT di Undertale cambiano.

**Direzione.** Risorse con nome definite come dati (massimo, recupero a ogni
turno), su qualunque unità, nemici compresi; effetti per guadagnarle e
spenderle; costi delle skill in qualunque risorsa; condizioni sulla quantità.
Gli AP diventano una risorsa come le altre.

### 5. Stati

Decisi in [Risorse e stati](resources-and-statuses.md).

Cariche (uno scudo assorbe N colpi), salto del turno (break), gruppi di stati
che si escludono a vicenda (posture). Oggi uno stato per tipo, senza cariche.

## Da aggiungere

### 6. Spazio

Deciso in [Lo spazio](space.md).

- **Altezza** per cella: limita il movimento (dislivello massimo superabile),
  cambia portata e aree; il danno solo con modificatori condizionali.
- **Orientamento** dell'unità: scelto a fine turno o dato dal movimento; il
  colpo sa se arriva di fronte, di lato o alle spalle, e condizioni e
  modificatori possono usarlo.
