# Traguardo 2 — combattimento manuale e laboratorio

**Direzione concordata il 25 settembre 2026. Sequenza e contenuti sotto proposti,
da confermare un incremento alla volta.**

## Risultato desiderato

Giocare una battaglia manuale con scelte di danno, sostegno, posizione e tempo;
creare abilità nella GUI usando le primitive disponibili; modificare parametri,
salvare contenuti e scenari, ripetere esperimenti e capire perché è successo
qualcosa. Il laboratorio diventa parte dello sviluppo del motore.

“Motore completo” significa completo per questo insieme di meccaniche e per
questo ciclo di lavoro. Il catalogo potrà continuare a crescere in seguito.

## Stato al 25 settembre 2026

- **2.1 chiuso.** Danno e cura, abilità su file ([formato](skills.md)), editor
  nella scheda Skills, uso in battaglia.
- **2.2 chiuso, tranne il replay.** Scenari su file ([formato](scenarios.md)),
  editor nella scheda Scenarios, abilità assegnate nello scenario. "Ripetere la
  stessa sequenza" (salvare e rigiocare i comandi) passa al 2.6.

## Prossimi passi concordati

1. **Piccoli debiti**, prima di 2.3:
   - ✓ CLI: introduzione generata dai dati (`render_intro`); descrizioni di
     eventi e skill condivise con la GUI in `src/describe.py`; tutto in inglese.
   - ✓ Attacco base: ora è la skill `attack` del catalogo; `attack_range` e
     `AttackCommand` sono stati rimossi. La differenza con le altre skill
     (posizione nella GUI, costi) arriverà con i costi in 2.3.
   - ✓ GUI: il filtro del registro è diventato "Skills only"; tolta la nota
     sulla statistica `attack`, che resta non usata dalla formula del danno.
   - Resta com'è `effects_from_def` con il suo `match`; si riconsidera con i
     destinatari degli effetti (2.4).
2. **2.3 Stati e tempo**, con le regole decise sotto.

## Decisioni per 2.3

- ✓ **Esito nel motore:** squadre fisse `Team.PLAYER`/`Team.OPPONENT`; una
  squadra perde quando sono KO tutti i suoi boss (`boss` nello scenario), o
  tutte le sue unità se non ne ha. Dopo la catena di effetti di un comando,
  `resolve_consequences` controlla prima l'esito (`BattleOutcome`,
  `BattleEndedEvent`; pareggio se perdono entrambe insieme), poi il KO
  dell'attore. A battaglia finita ogni comando è illegale; una battaglia già
  decisa non può iniziare.
- ✓ **KO dell'attore nel proprio turno:** il turno finisce subito, con un
  `TurnEndedEvent`.
- **Danni periodici:** si applicano all'inizio del turno di chi li subisce.
  I dettagli (ordine tra più effetti nello stesso momento, KO causato
  all'inizio del turno) si decidono quando si implementano; il controllo di
  fine catena va riusato anche lì.
- **Da decidere:** durata degli stati in turni di chi li porta o in tick della
  timeline; riapplicazione (rinnovo, somma o nessun effetto).

## Incrementi proposti

| Passo | Motore e contenuti | Risultato nella GUI / criterio di uscita |
|---|---|---|
| 2.1 Abilità minime ✓ | Definizione, assegnazione alle unità, uso, danno e cura su un bersaglio | Creare due varianti, cambiare potenza/portata, salvarle e provarle senza modificare Python |
| 2.2 Scenari ✓ (replay in 2.6) | Configurazione validata di board, squadre, unità, statistiche e abilità | Creare, salvare, ricaricare e riavviare un incontro; ripetere la stessa sequenza |
| 2.3 Stati e tempo | Applicazione/rimozione, durata, rinnovo; Guardia e danno periodico come primi casi; cooldown | Vedere origine, valore, durata residua e scadenza; tararli nell'editor |
| 2.4 Spazio | Ostacoli, bersagli cella, aree e spinta; percorsi espliciti prima dei pericoli di attraversamento | Vedere area, percorso e destinazione forzata; provare collisioni e KO |
| 2.5 Interazioni | Una superficie pericolosa e una combo con stato consumabile | Comporre, ad esempio, Marchio + Detonazione e Spinta + Fuoco; leggere la catena di conseguenze |
| 2.6 Consolidamento | Piccolo catalogo, scenari di regressione e riproduzione delle prove | Giocare incontri completi, confrontare varianti e condividere un caso riproducibile |

Nessun passo attende un editor universale. In 2.1 bastano form per i tipi già
supportati; si ampliano insieme al motore. La persistenza minima delle abilità
entra già in 2.1. Il passo 2.2 estende il lavoro agli incontri.

Prima di 2.3 vanno risolti KO dell'attore nel proprio turno e ordine dei tick
(vedi *Decisioni per 2.3*).
Una risorsa aggiuntiva come mana è opzionale: introdurla quando permette una
scelta che il consumo dell'azione e il cooldown non rappresentano bene.
Anche manipolare speed e ritardo richiede una decisione esplicita sulla timeline.

## Catalogo dimostrativo proposto

- Attacco, colpo a distanza e cura: targeting e parametri.
- Guardia e Bruciatura: modificatori e durata.
- Spinta e abilità ad area: posizione e bersagli multipli.
- Marchio e Detonazione: preparazione e consumo di una condizione.
- Creazione di fuoco: interazione con board e movimento.

Non sono dieci classi di azione da implementare. Sono contenuti che dovrebbero
riusare pochi effetti. Nomi, numeri e assegnazioni ai ruoli restano da scegliere.

## Quando possiamo chiudere il traguardo

- [ ] Due squadre giocabili manualmente fino all'esito finale; almeno tre
  loadout con scelte differenti nel catalogo concordato.
- [ ] Dalla GUI si crea un'abilità nuova composta da primitive esistenti,
  si assegna a un'unità, si salva e si usa in una nuova battaglia.
- [ ] Si modificano potenza, portata, durata e cooldown dove supportati;
  gli input incoerenti sono rifiutati con motivi comprensibili.
- [ ] Si crea e ricarica uno scenario con posizioni, statistiche e contenuti.
- [ ] Ogni meccanica concordata ha un caso minimo, un caso limite e una prova
  visibile nel laboratorio. Il registro spiega costi, effetti, KO e scadenze.
- [ ] Una prova si riproduce con scenario, definizioni e comandi salvati;
  le versioni incompatibili sono segnalate.
- [ ] Almeno una partita mostra una scelta utile di sostegno/posizione o
  preparazione, oltre al danno immediato. Se manca, rivedere le regole o lo
  scenario prima di aggiungere altre abilità.

## Metodo per ogni incremento

1. Scrivere la regola, un esempio numerico e i casi limite.
2. Concordare quali parti sono codice e quali dati modificabili.
3. Implementare e verificare nel motore, secondo il percorso di apprendimento.
4. Esporre comandi, parametri, anteprime e risultati nella GUI.
5. Provare uno scenario piccolo; registrare osservazioni e correggere.
6. Aggiornare lo stato delle guide: proposto → implementato.

**Dopo questo traguardo:** gambit, spiegazione delle scelte, LLM, Godot.
Random controller utile ma non bloccante. Campagna, inventario, equipaggiamento,
altezze, facing, multiplayer, editor a nodi, scripting arbitrario, undo completo
e bilanciamento definitivo restano fuori dal perimetro iniziale.
