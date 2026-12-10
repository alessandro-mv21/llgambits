# Eventi e reazioni

Parte della specifica del motore ([indice della revisione](coverage.md)).
**Decisa il 10 dicembre 2026** (scelta B); non ancora implementata.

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
esegui(comando):
    valida il comando (lo stato non cambia)
    svuota(effetti del comando)
    conseguenze()

svuota(coda):
    finché la coda non è vuota:
        effetto ← primo della coda
        figli, eventi ← applica(effetto)            # lo stato cambia qui
        registro ← registro + eventi
        nuovi ← []
        per ogni evento, nell'ordine di emissione:
            per ogni istanza in ascolto, nell'ordine della regola 2:
                se trigger, condizione e limiti la lasciano scattare
                   e non è nell'origine dell'effetto (regola 3):
                    segna il limite
                    nuovi ← nuovi + i suoi effetti, con origine allungata
        metti in testa alla coda: nuovi, poi figli    # regola 1

conseguenze():
    ripeti:
        se c'è un esito: fissalo, svuota([BattagliaFinita]), fine
        se il turno in corso è aperto:
            se l'unità di turno è in campo e il turno non è saltato:
                aspetta il prossimo comando, fine
            svuota(chiusura del turno)
        altrimenti:
            svuota(prossima voce della timeline: una carica, o un turno che inizia)
```

L'esito si controlla quindi **ogni volta che la coda si svuota**: dopo il
comando, dopo ogni carica, dopo l'inizio di un turno. Inizio e chiusura del
turno, passo per passo, sono nella [timeline](timeline.md#il-turno-passo-per-passo);
la fine della battaglia nei [contenuti](content.md#fine-della-battaglia).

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

### 3. Arresto

**Un'istanza di reazione non scatta per eventi causati, anche indirettamente,
da se stessa.** Ogni effetto porta con sé la sua *origine*, cioè l'elenco
delle istanze di reazione da cui discende. Gli effetti di un comando hanno
origine vuota, i figli ereditano quella del genitore, e gli effetti di una
reazione la allungano con quell'istanza.

Così ogni ciclo infinito è escluso: una catena infinita dovrebbe ripetere
un'istanza sulla propria origine, perché le istanze sono in numero finito.
L'unica eccezione sono le catene che creano portatori nuovi (rinforzi con
passive, zone che ne creano altre); per quelle resta il tetto di effetti per
comando, oggi 1000.

Più istanze diverse possono scattare in fila, e la stessa istanza può scattare
più volte nella stessa catena per eventi indipendenti: tre colpi di un attacco
multiplo fanno scattare tre volte "+1 AP quando vengo colpito".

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

1. **Validazione:** per un comando, la legalità
   ([Comandi e legalità](commands.md)); per "usa una skill" di una reazione,
   solo che il portatore sia in campo e la mira nella portata.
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

Gli eventi sono un contratto, e questa tabella è **normativa**. Ogni evento ha
una **causa** (chi l'ha provocato; può mancare) e un **soggetto** (a chi
succede; può mancare), più i dati che trigger e condizioni leggono. Gli
annunci della regola 4 sono in corsivo.

| Evento | Quando | Causa | Soggetto | Dati |
|---|---|---|---|---|
| Battaglia iniziata | prima del primo turno | — | — | — |
| Turno iniziato | inizio del turno, dopo il recupero delle risorse ([passo per passo](timeline.md#il-turno-passo-per-passo)) | — | l'unità di turno | turni iniziati della battaglia e dell'unità; se è extra |
| Turno saltato | dopo *turno iniziato*, se l'unità ha uno stato che fa saltare il turno | — | l'unità | lo stato |
| *Turno in chiusura* | fine del turno, se l'unità è in campo | — | l'unità | la cella |
| Turno finito | ultimo passo di ogni turno | — | l'unità | |
| *Skill usata* | dopo costi e azione, prima degli effetti; per una carica, alla risoluzione | chi la usa | — | skill, mira, destinatari; se viene da una reazione o da una carica |
| Carica iniziata / annullata | uso di una skill con carica / KO o uscita di chi lancia, effetto *annulla le azioni in carica* | chi lancia | — | skill, mira, quando è prevista; motivo: KO, uscita, annullata |
| Unità girata | quando l'orientamento cambia davvero | — | l'unità | prima, dopo, motivo |
| Passo | ogni passo di un movimento | — | chi si muove | da, a |
| Colpo evitato | tiro difensivo, se schiva | la fonte | il bersaglio | il colpo |
| *Colpo in arrivo* | annuncio del colpo | la fonte | il bersaglio | il colpo |
| Colpo assorbito | fase 3, se il colpo è annullato | la fonte | il bersaglio | il colpo |
| Colpo concluso | ultimo passo di ogni colpo che ha tirato ([Il colpo](hits.md#le-fasi)) | la fonte | il bersaglio | il colpo; esito: evitato, assorbito, a segno, a vuoto |
| Danno | ogni danno, di un colpo o indiretto, anche 0 per immunità | la fonte, se c'è | chi lo subisce | quantità, HP rimasti, elemento, passi del calcolo; il colpo, se è un colpo |
| Cura, HP persi, HP limitati | cura; perdita di HP senza difese; HP massimi scesi sotto gli HP | la fonte, se c'è | chi cambia | quantità, HP rimasti |
| KO | dopo il danno o la perdita che porta a 0 HP | la fonte di quel danno, se c'è | chi cade | |
| Stato applicato | anche quando è riapplicato | chi l'applica | chi lo porta | stato, durata, cariche |
| Stato rimosso | | — | chi lo portava | stato; motivo: scaduto, consumato, sostituito, tolto, cariche finite, KO, uscita |
| Cariche cambiate | effetto *togli cariche* | — | chi porta lo stato | stato, prima, dopo |
| Zona creata / rimossa | | chi la crea / — | — | zona, cella, durata; motivo |
| Risorsa cambiata | solo se il valore cambia | chi l'ha fatta cambiare, se c'è | l'unità | risorsa, prima, dopo; motivo: costo, guadagno, perdita, recupero, impostazione |
| Prontezza cambiata, turno extra | ritardi, anticipi, turni extra concessi | chi l'ha cambiata | l'unità | prima, dopo |
| Dialogo | | — | — | righe, `id` |
| Variabile cambiata | | — | — | variabile, prima, dopo |
| Unità entrata / uscita | rinforzo / uscita dalla battaglia | — / chi la fa uscire, se c'è | l'unità | cella; motivo |
| Obiettivo cambiato | | — | — | obiettivo, attivo |
| Battaglia finita | quando l'esito si fissa | — | — | esito, motivo |
| Reazione scattata / bloccata | solo per il registro | — | — | istanza, evento; perché è bloccata |

Gli eventi del solo registro (reazione scattata o bloccata) non fanno
scattare reazioni: raccontano, non succedono.

### I trigger

Un trigger è un tipo di evento, oppure **qualsiasi evento**, con:

- il **ruolo del portatore**: è la causa, è il soggetto, oppure qualsiasi.
  Per una zona il ruolo guarda la cella: "il soggetto è sulla mia cella" (per
  *passo*, la cella d'arrivo);
- **filtri** facoltativi: sugli attori (un'unità per id, una squadra, la
  relazione con il portatore; per *skill usata* uno dei destinatari) e sui
  dati (la skill, lo stato, la risorsa, il motivo, l'esito).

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
