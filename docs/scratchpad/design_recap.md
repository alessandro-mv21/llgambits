> THIS IS A RECAP FROM CLAUDE IT IS NOT EXHAUSTIVE, NEITHER PRECISE. IT'S ALSO A BIT OUTDATED

> Storico: per decisioni e ordine dei traguardi usare [Note.md](Note.md) e
> l'[indice delle guide correnti](../README.md).

# Design — reference

Note dalle discussioni iniziali. Non è una spec: registra l'idea, le decisioni prese con il loro perché, e quello che è ancora aperto. Da aggiornare quando qualcosa cambia.

## Concept

Combattimento tattico a turni su griglia (riferimenti: FF Tactics, Mewgenics, Baldur's Gate 3), semplificato, giocato come un autobattler. Prima della battaglia il giocatore scrive in linguaggio naturale la strategia di ciascun personaggio; un LLM la traduce in regole; la battaglia gira da sola.

Idee a contorno, non core: un personaggio "capo" controllato a mano, sezioni skill-based alla Undertale / Mario & Luigi, banter e dialoghi generati, nemici con strategie generate.

## Ipotesi da validare, in ordine

1. Una battaglia risolta in automatico è **leggibile e interessante** da guardare?
2. Il testo libero si traduce in regole **abbastanza bene da non frustrare**?
3. Dopo una sconfitta, il giocatore sa dire **cosa cambierebbe**? Se alza le spalle, il loop non funziona e nessun contenuto lo aggiusta.

Nessuno ha pubblicato dati su quanto sia divertente *scrivere* una strategia rispetto a comporla a nodi (Gladiabots) o a menu (FF XII). È il rischio principale e il motivo per cui vale la pena provare.

## Architettura

```
testo del giocatore
      │
      ▼
 compiler/  ── LLM + validazione + cache ──►  Strategy (JSON)
                                                  │
 content/ (JSON) ────────────────────────────►  sim/  ◄── driver: regole | umano | AI nemica
                                                  │
                                            stream di eventi
                                             │            │
                                          web/ (ora)    tools/ (metriche)
                                          Godot (poi)
```

- **Lo stream di eventi è il contratto** tra motore e qualsiasi frontend. Il renderer Godot consumerà la stessa lista che consuma oggi la pagina HTML.
- **L'LLM compila una volta, fuori dalla battaglia.** Mai chiamate per turno: niente latenza, costi trascurabili, battaglie riproducibili e bilanciabili, e il giocatore può vedere e correggere quello che ha ottenuto.
- Il sim headless in Python **resta vivo anche dopo il porting**, come banco di prova per ogni meccanica nuova e per il bilanciamento.

**Criterio dentro/fuori dal sim:** dentro tutto ciò che può cambiare l'esito della battaglia; fuori tutto ciò che cambia solo come viene presentata. Un'abilità da 20 danni è dentro; la durata della sua animazione è fuori.

## Il DSL delle strategie

Schema e prompt del compilatore in `docs/dsl/`. Semantica:

- Lista ordinata di regole `quando → fai → su chi`. A ogni turno si esegue la **prima regola applicabile**: condizioni vere, almeno un bersaglio valido, azione disponibile, PA sufficienti. Altrimenti si scende alla successiva.
- L'ultima regola è un fallback senza condizioni.
- **`when` e `target.filter` sono separati.** `when` parla di sé e del campo; i filtri parlano dei candidati. Evita l'ambiguità di "attacca se è ferito" (ferito chi?).
- **Solo AND.** Un OR sono due regole consecutive. Limite voluto: regole piatte = regole leggibili in UI.
- Posizionamento con un enum solo: `approach | none | kite`.
- **`unsupported`**: il compilatore dichiara cosa non è riuscito a esprimere, invece di approssimare in silenzio. Va mostrato al giocatore.
- **`explanation`**: una riga per regola nella lingua del giocatore, evidenziata in UI quando la regola scatta.
- Schema piatto (un oggetto con campi opzionali, niente union): l'output strutturato è più affidabile così.

Riferimento diretto: i gambit di FF XII hanno esattamente questa semantica di valutazione.

## Sistema degli effetti

- **Si fissano le forme, non i contenuti.** Registri `tipo → handler` con firma `apply(state, params, ctx) -> list[Event]`, validi anche per condizioni, `pick`, aree, trigger.
- Si parte con tre effetti: `damage`, `heal`, `apply_status`. Gli altri emergono da abilità reali.
- Il vocabolario degli effetti è il **budget di complessità**: finché una meccanica è combinazione di effetti esistenti, costa una entry JSON; un effetto nuovo costa codice su due motori (Python e il port).
- **Regola di stop:** niente logica nei JSON. Condizionali o cicli → handler in codice.
- **Coda, non lista:** oggi nessun effetto ne genera altri, ma le reazioni ("quando vengo colpito, contrattacco") diventeranno un handler che accoda, senza riscrivere il loop.
- Lo stato cambia solo negli handler; gli eventi sono un resoconto.

## Casi particolari già ragionati

- **Oggetti** = abilità con cariche. Gli effetti stanno nel sim, l'inventario no.
- **Dialoghi**: nel sim ci sono solo i **trigger** (`UnitDroppedBelow`, `AllyDied`, `CritLanded`, ...). Il testo lo genera l'LLM fuori, guardando l'evento. Testare i dialoghi nel sim = verificare che i momenti giusti vengano riconosciuti.
- **PG capo a controllo diretto** = un'unità con un driver diverso. Nessun caso speciale nel motore; si possono mescolare unità a regole e unità a mano.

## Metriche del batch runner

- Win rate, durata media delle battaglie.
- **Istogramma delle regole che scattano**: una condizione che non scatta mai in centinaia di battaglie è vocabolario morto.
- **PA sprecati per turno**: se alti, il DSL non è abbastanza espressivo o i fallback sono scritti male.

## Frontend di test

Minimo indispensabile: griglia con quadrati colorati, barre HP, numeri di danno, **evidenziazione della regola che scatta** (la feature vera in prova), log, pausa / step / 2x / 4x, replay dallo stesso seed, textarea per la strategia con risultato della compilazione visibile e modificabile a mano. Deve essere condivisibile con un link.

## Decisioni prese

| Decisione | Perché |
|---|---|
| Griglia quadrata, iniziativa semplice, PA per turno | Leggibilità; il linguaggio naturale descrive bene le distanze su griglia |
| Python prima, Godot dopo | Velocità di iterazione; il sim resta utile dopo il porting |
| Frontend HTML invece di pygame | La UI è soprattutto testo; condivisibile con un link |
| Compilazione una volta, non per turno | Latenza, costi, riproducibilità, debug |
| Registri con firma uniforme | Aggiungere contenuti senza toccare il motore |
| Eventi come resoconto, stato mutato solo negli handler | Semplicità; l'event sourcing richiederebbe un sistema più rigido |
| Coda di effetti | Le reazioni si aggiungono senza riscrivere il loop |
| Due RNG (logica / presentazione) | Una modifica cosmetica non deve alterare i replay |
| Replay = seed + sequenza di input | Non serve altro |

## Decisioni aperte

- **Bersaglio che muore a metà di un effetto multi-bersaglio**: gli altri bersagli si risolvono comunque? Serve una risposta prima di scrivere il secondo handler, perché ogni handler la assume.
- **Iniziativa**: ordine fisso per tutta la battaglia o ricalcolato a ogni round?
- **Rappresentazione delle aree** (linea, cono, raggio): come dati, ma con quale forma?
- **Quando introdurre le reazioni.**
- **Modello per la compilazione**: hosted per il prototipo; verificare presto se un modello locale piccolo regge, perché cambia l'economia del prodotto finito.
- **Lingua del prompt del compilatore**: ora inglese con input in qualsiasi lingua; da verificare sul campo.

## Piano a fasi

0. **Forme**: registri e firme, tre effetti, tipi di evento, le decisioni aperte bloccanti.
1. **Sim headless**: griglia, iniziativa, PA, driver, RNG, batch runner con metriche. → *Il combattimento è bilanciabile e il DSL esprime qualcosa di sensato?*
2. **Compilatore**: 20 strategie in italiano come banco di prova, misurate una per una. → *La traduzione funziona abbastanza?*
3. **Frontend HTML.** → *Una battaglia automatica è leggibile?*
4. **Playtest** con 5 persone. → *Dopo una sconfitta sanno cosa cambiare?*
5. Solo se reggono: PG capo, trigger narrativi con testo generato, nemici a strategia generata.
6. **Godot**: port dell'esecutore e dell'interprete, JSON riusati identici, renderer sullo stesso stream di eventi.

## Lezioni dalla ricerca

- Gli **esempi few-shot sono necessari** per far generare DSL complessi a un LLM; il ragionamento esplicito migliora l'aderenza all'intento (arXiv 2510.16952).
- Nell'output strutturato le **union sono fragili** e alcuni vincoli dello schema non vengono imposti: validazione locale obbligatoria.
- In Gladiabots la visualizzazione delle regole valutate in tempo reale è considerata lo strumento di debug fondamentale.
- Separare RNG di logica e di presentazione, altrimenti i replay si rompono per ragioni cosmetiche.

## Riferimenti

**Sistemi a regole**
- Gambit FF XII: https://finalfantasy.fandom.com/wiki/Gambits
- Implementazione gambit in Unity: https://immersivenick.wordpress.com/2019/03/31/programming-the-ffxii-gambit-system/
- Gladiabots: https://gladiabots.com/ — recensione con focus sul debug delle regole: https://www.cordinc.com/blog/2016/06/gladiabots.html
- Gladiabots Wiki, best practices: https://wiki.gladiabots.com/index.php?title=Strategies_BestPractices

**LLM → DSL**
- Real-Time World Crafting (LLM → DSL vincolato → ECS): https://arxiv.org/abs/2510.16952
- Limiti degli schemi per l'output strutturato: https://genkit.dev/docs/integrations/anthropic/

**Architettura**
- Replay e RNG separati: https://www.gamedeveloper.com/design/things-that-can-muddle-your-replay-feature
- Simulazione deterministica separata dalla presentazione: https://medium.com/my-games-company/divide-and-conquer-a-deterministic-and-scripted-match-3-engine-7b6e1ee16ec

**Tactical RPG**
- Liquid Fire, Tactics RPG series (Unity): http://theliquidfire.com/2015/05/04/tactics-rpg-series-intro/
- GDQuest, movimento su griglia in Godot: https://github.com/stjordanis/godot-2d-tactical-rpg-movement
- Design di sistemi tattici su griglia: https://vocal.media/education/creating-tactical-combat-systems-for-grid-based-rp-gs-a-deep-dive
