# Storico — posizione, combo e ruoli

> Archiviato il 25 settembre 2026. Idee utili, ma presupposti sul motore e sul
> frontend superati. Vedi la [roadmap corrente](../roadmap.md).

**Stato: piano da implementare, non funzionalità già disponibili.** Base di
riferimento: `91ae354` su `mobile-agents`. Questo branch resta una guida didattica;
non è previsto il merge nel gioco principale. Questo documento non cambia le
regole v2 né i file eseguibili.

Obiettivo: una piccola battaglia manuale in cui un'unità prepara un vantaggio e
un'altra lo sfrutta, attraverso posizione e ordine delle attivazioni. Tutte le
unità restano controllate dall'umano. I numeri qui sotto sono valori iniziali
per i test e il playtest, non un bilanciamento definitivo.

## Ordine di lavoro e punto di arresto

Ogni riga è un incremento autonomo: prima test Python, poi adattatore browser,
anteprima e scenario dimostrativo. Non aggiungere tutte le primitive insieme.

| Passo | Risultato giocabile | Dipende da | Commit suggerito |
|---|---|---|---|
| 1 | Ruoli con abilità realmente assegnate | Motore attuale | `Add per-unit ability loadouts` |
| 2 | Ostacoli e percorsi leggibili | Nessun nuovo effetto | `Add blocked terrain and explicit movement paths` |
| 3 | Spinta e collisione | 2 | `Add forced movement and collision effects` |
| 4 | Fuoco e Bruciatura | 3, infrastruttura stati del passo 4 | `Add fire hazards and timed burning` |
| 5 | Marchio consumato da una detonazione | 4, coda effetti circoscritta | `Add mark and detonation combo` |
| 6 | Ruoli completi e scenario per la combo | 1–5 | `Add tactical combo encounter` |
| 7, opzionale | Sbilanciamento, protezione e obiettivo centrale | 6 già verificato | Un commit per meccanica |

**Primo traguardo sufficiente:** tre ruoli, una spinta, alcune caselle di fuoco,
Marchio e detonazione. Fermarsi al passo 6 e provare una partita completa prima
di aggiungere altre meccaniche. Tenere fuori critici, altezze, facing, diagonali,
IA, gambit e parry in tempo reale.

## 1. Separare il catalogo dalle abilità possedute

Oggi `SkillAction` controlla che una skill esista nel catalogo della battaglia;
ogni unità può quindi usare qualunque definizione presente. Il primo cambiamento
deve essere questa distinzione, non tre copie diverse di `SkillAction`.

1. Aggiungere a `BattleUnit` un insieme immutabile di ID, per esempio
   `ability_ids: frozenset[str]`. Tenere il catalogo condiviso in `BattleState`.
2. Aggiungere `role_id` e le assegnazioni in un nuovo `content/roles.py`, con
   definizioni immutabili. Il ruolo descrive il loadout, non esegue effetti.
3. In `new_battle_state` rifiutare ID sconosciuti e ruoli non validi; in
   `SkillAction._validate` rifiutare un'abilità non posseduta dall'attore.
4. Aggiornare `manual.py`, scenario JSON e build. Serializzare gli ID ordinati:
   l'ordine di iterazione di un set non deve influenzare snapshot e replay.
5. Filtrare i pulsanti in `web/ui.js` e validare l'assegnazione anche in
   `web/engine.js`. Nascondere un pulsante da solo non è una regola del motore.

**Test/criterio di completamento:** comando costruito a mano con una skill del
ruolo sbagliato respinto senza spendere mana; due unità condividono gli asset ma
non cooldown/stati; un loadout invalido fallisce alla creazione dello scenario.
Per la migrazione degli scenari esistenti assegnare esplicitamente le skill v2;
non mantenere un fallback implicito «nessun loadout = tutte le abilità».

## 2. Dare significato al terreno e al percorso

Prima implementare solo terreno passabile/ostacolo: niente costi differenti.

1. Estendere `Board` in `src/sim/board.py` con ostacoli immutabili e una query
   `is_walkable(position)`. Validare ostacoli in bounds e nessuna unità iniziale
   sopra un ostacolo in `new_battle_state`.
2. Fare usare la stessa query a BFS, validazione movimento e anteprima. Le
   unità vive restano bloccanti; i KO continuano a liberare la casella.
3. Estendere la ricerca con i predecessori e una funzione di ricostruzione del
   percorso. L'azione può ancora ricevere soltanto la destinazione: inizialmente
   il motore sceglie un cammino minimo canonico, seguendo l'ordine già presente
   dei vicini. Dichiararlo in UI e mostrare quel cammino prima della conferma.
4. Registrare il percorso nell'evento di movimento. Quando introdurremo il fuoco,
   attraversare una casella conterà: non basterà controllare il punto di arrivo.
5. Aggiungere due ostacoli allo scenario, verificando che rimangano corridoi
   percorribili. Aggiornare la costruzione della board nel client JS.

**Test:** percorso che aggira un muro; destinazione oltre il budget; cella
isolata; occupante vivo/KO; due percorsi minimi con scelta stabile e uguale in
Python/JS. Se più avanti si vuole scegliere il cammino manualmente, introdurre
un input `path` e validarne ogni passo; non cambiarlo silenziosamente nel renderer.

## 3. Spinta: movimento forzato e collisioni

Prima abilità del guardiano: bersaglio nemico adiacente ortogonale, spostato di
una casella nella direzione attore → bersaglio. È un'azione di combattimento;
non consuma il movimento del bersaglio né quello dell'attore.

1. Aggiungere `PushSpec(distance=1, collision_damage=4)` alla union `EffectSpec`,
   validazione asset, serializzazione e dispatch di `resolve_effect`.
2. Implementare `PushEffect` in `effects.py`. Direzione da differenza delle
   coordinate adiacenti: nessuna ambiguità diagonale nella prima versione.
3. Se la destinazione è libera e passabile, spostare il bersaglio; se è muro,
   bordo o unità viva, lasciarlo fermo e applicare 4 danni di collisione soltanto
   al bersaglio spinto. Guard riduce questi danni come quelli normali.
4. Non usare `MoveAction` per la spinta: le sue regole di turno e budget sono
   diverse. Estrarre invece una mutazione spaziale comune che produca anche
   l'ingresso nel terreno. Far applicare il danno tramite `DamageEffect`.
5. Aggiungere eventi `pushed` e `collision`, con origine, destinazione tentata e
   motivo del blocco. La UI evidenzia destinazione oppure collisione prevista.

**Test:** tutti e quattro i versi, bordo, muro, unità alleata/nemica bloccante,
casella di un KO libera, morte da collisione e vittoria conseguente. Nessuna
spinta a catena tra corpi in questa fase. Nessun precipizio con morte istantanea.

## 4. Fuoco e stati con una durata esplicita

Fare due incrementi: **4a** fuoco statico nello scenario; **4b** abilità che crea
fuoco su una cella. Le zone inizialmente restano fino a fine battaglia: aggiungere
una durata globale richiederebbe un'altra politica temporale, da progettare dopo.

### 4a. Stato e ordine di risoluzione

1. Creare `src/sim/statuses.py` con una definizione immutabile e un'istanza
   runtime: ID, sorgente, magnitudine, durata e politica di rinnovo. Aggiungere
   `statuses` a `BattleUnit`. Evitare un sacco di attributi `is_burning`,
   `is_marked`, ecc.; non migrare subito `speed_modifier` se non serve al passo.
2. Rappresentare il fuoco in `BattleState.hazards`, separato dagli ostacoli della
   board. Un esempio proposto è `HazardInstance(id, position, source_id)`.
3. Regola iniziale: entrare nel fuoco infligge 3 danni e applica **Bruciatura**.
   Bruciatura infligge 2 danni a fine delle prossime due attivazioni dell'unità.
   L'ingresso durante il suo turno conta: può subire il primo tick a fine turno.
   Ingressi successivi infliggono il danno e rinnovano la durata a 2, senza stack.
   Non scatta un nuovo ingresso solo perché si inizia il turno già sul fuoco.
4. Eseguire il movimento un passo alla volta sul percorso del passo 2. Ogni
   ingresso applica l'hazard, anche per movimento forzato. Se l'unità muore,
   fermare il percorso immediatamente; il budget dell'input è comunque speso.
5. Introdurre un lifecycle esplicito per Fine turno: tick degli stati → rimozione
   KO → verifica vittoria → eventuale selezione del prossimo attore. Solo
   l'attore vivo viene ripianificato. Il vecchio `advance_timeline` assume un
   attore vivo: separare la ripianificazione dall'estrazione del prossimo ID.
6. Aggiornare `preview_schedule`: deve usare lo stesso lifecycle su una copia e
   prevedere anche i KO causati da Bruciatura, non chiamare solo lo scheduler.
   Una morte all'inizio della futura attivazione, se aggiunta in seguito,
   richiederebbe lo stesso trattamento e non deve lasciare il gioco senza attore.

**Test:** ingresso volontario e forzato identici; attraversamento di più caselle;
KO a metà percorso; rinnovo senza stack; tick esattamente due volte; fine turno
con attore morto, ultima unità eliminata e nessun loop nella timeline. Provare
Bruciatura con Rapidità: più attivazioni significano tick più ravvicinati nel
tempo globale. È la conseguenza intenzionale della durata per attivazione.

### 4b. Bersagliare celle senza fingere che siano unità

1. Introdurre un bersaglio tipizzato, per esempio `UnitTarget` / `CellTarget`,
   e aggiungere il tipo accettato alla definizione dell'abilità.
2. Estendere parsing in `manual.submit`, CLI e client browser. Validare bounds,
   portata e passabilità. Prima versione: si può creare fuoco solo su una cella
   passabile vuota; un fuoco già presente rende il cast illegale senza costi.
3. Aggiungere `CreateHazardSpec` e relativo effetto. La selezione della cella non
   deve essere confusa con un comando di movimento.

**Test:** cella vuota valida, muro, occupante, fuoco duplicato, distanza e JSON
malformato. La presenza del fuoco non blocca il movimento; ne cambia le conseguenze.

## 5. Marchio → detonazione: una combo consumabile

Regola di partenza: il duellante applica un solo Marchio a un nemico. Il mago
può consumarlo con Dardo per provocare un'esplosione. Marchio scade alla fine
della prossima attivazione del bersaglio; riapplicarlo rinnova, non accumula.

1. Riutilizzare il modello stati del passo 4 per `marked`; associare allo stato
   la squadra che l'ha applicato. Un cast può detonare solo un Marchio alleato
   alla squadra del caster; l'ultimo Marchio applicato sostituisce il precedente.
2. Aggiungere `ApplyStatusSpec` e una primitiva dedicata, per esempio
   `DetonateMarkedSpec`. Il normale `DamageSpec` non deve conoscere la skill Dardo.
3. Ordinare la risoluzione così: controllare e consumare il Marchio → memorizzare
   la cella centrale → danno principale → esplosione sugli altri nemici vivi
   entro distanza Manhattan 1 dal centro. Danno iniziale proposto: 4 a ciascuno;
   escludere caster, alleati e bersaglio principale dalla parte ad area.
4. Se il danno principale uccide il bersaglio, l'esplosione parte comunque dalla
   cella memorizzata. Questo è un cambiamento circoscritto rispetto alla regola
   attuale «effetti successivi su un bersaglio KO = no-op»: documentarlo e testarlo.
5. Ordinare le vittime ad area per ID, non per ordine casuale di set/dizionari.
   Guard riduce i danni; la verifica vittoria avviene dopo tutta la risoluzione.
   Nessuna detonazione a catena nella prima versione.

### Perché e dove introdurre una coda

Oggi `SkillAction.resolve` costruisce tutti gli effetti prima che se ne applichi
uno. Una reazione che dipende da un Marchio appena consumato o da un ingresso nel
fuoco deve poter generare effetti durante l'esecuzione.

Nel passo 4 o, al più tardi, qui, introdurre un piccolo `EffectExecutor` in un
nuovo `src/sim/execution.py`. Contratto proposto: `Effect.apply(state)` restituisce
una sequenza ordinata di effetti figli, vuota quando non ne produce. L'executor
li esegue **subito dopo il genitore e prima del prossimo effetto originario**;
con una deque, inserirli davanti in ordine inverso conserva l'ordine dichiarato.

Spostare il controllo vittoria nel confine di risoluzione dell'executor, non
lasciarlo duplicato fra `SkillAction`, reazioni ed end-turn. Specificare che
l'ordine dei figli è parte delle regole. Aggiungere un limite diagnostico al
numero di effetti risolti per comando, per scoprire cicli introdotti dai nuovi
handler. Non usare gli eventi di log come comandi: sono un resoconto, non un bus
che può modificare la partita.

**Test/criterio di completamento:** senza Marchio Dardo resta normale; Marchio
consumato una volta; nessun consumo su input illegale; esplosione anche dopo KO
primario; niente friendly fire; vittime e log nello stesso ordine Python/JS;
costi pagati una sola volta; anteprima non consuma realmente lo stato.

## 6. Chiudere un piccolo scenario completo

| Ruolo | Abilità distintive al primo traguardo | Abilità comuni |
|---|---|---|
| Guardiano | Spinta | Attacco, Guardia |
| Duellante | Marchio | Attacco, Guardia |
| Arcanista | Dardo con detonazione, creazione fuoco | Attacco, Guardia |

Distribuire cura e manipolazione della speed in un secondo passaggio di
bilanciamento. Mantenere uno scenario separato dedicato alla timeline v2 per
confrontare il prima/dopo, invece di conservare tutte le skill su ogni unità.

Creare un nuovo scenario con due ostacoli e caselle pericolose. La demo deve
permettere questa sequenza **legale**: duellante marchia un nemico → guardiano
lo spinge vicino a un altro nemico/in zona pericolosa → mago detona. Tarare
speed, posizioni, portate e durata del Marchio affinché il bersaglio non abbia
già consumato la propria attivazione e fatto scadere il Marchio prima del mago.

Registrare la sequenza completa come fixture di comandi, non come clic fragili
nella UI. Verificare posizione finale, HP, risorse, stati, timeline e log.
Aggiungere una seconda fixture in cui il nemico agisce prima e la preparazione
scade: cambiare ordine deve produrre una differenza osservabile.

## 7. Estensioni opzionali dopo il primo playtest

| Meccanica | Passaggi concreti | Regola iniziale e test discriminante |
|---|---|---|
| Sbilanciamento → colpo potente | Stato consumabile, variante della primitiva condizionale del passo 5; riuso di `DelayEffect` | Consumo prima del danno; +40 tick se il bersaglio sopravvive; nessuna reinserzione in timeline di un KO |
| Protezione adiacente | Stato con ID del protettore; controllo nell'applicazione del danno, non in UI | Quando colpiscono l'alleato protetto, protettore vivo e adiacente dimezza il danno al protetto, senza trasferimento e senza stack con Guardia; spingerlo lontano disattiva il beneficio |
| Attacco con riposizionamento | Comando con bersaglio e destinazione oppure regola di arretramento deterministica; validare entrambi prima di spendere | Prima versione: passo obbligatorio su casella libera; se non è possibile, intero input illegale; test di atomicità |
| Casella centrale contesa | Definizione obiettivo nello scenario; effetto nel lifecycle di inizio turno | +1 mana, capped, soltanto all'unità che inizia lì; un'unità KO non controlla. Le unità veloci ricevono più spesso il beneficio: valutarlo nel playtest |

La protezione proposta non è un reindirizzamento di danno: quel sistema richiede
regole aggiuntive per ricorsioni, guardia del protettore e catene di protezione.
Analogamente l'obiettivo non introduce subito una seconda condizione di vittoria.

## Checklist comune a ogni incremento

- [ ] Scrivere prima la regola, un esempio numerico e un caso limite. Nelle
  docstring Google esplicitare mutazioni, proprietà dei dati, Args/Returns/Raises.
- [ ] Aggiungere definizione tipizzata, validazione, handler e serializzazione.
  Tenere i contenuti concreti in `content/`; niente `if skill_id == ...` in UI.
- [ ] Aggiornare snapshot: board/ostacoli, hazard, loadout e stati devono essere
  presenti quando introdotti. Oggi lo snapshot non include tutta la board:
  aggiungerla prima di confrontare mappe differenti.
- [ ] Estendere i casi di parità in `tests/browser_parity.cjs` e la generazione
  degli input in `tests/test_manual_combat.py`: il generatore deve filtrare i
  loadout e supportare i bersagli cella. I vecchi generatori non coprono questi casi.
- [ ] Portare la stessa regola in `web/engine.js`, poi aggiornare `web/ui.js`.
  Usare `ManualBattle.predict` su una copia per percorso, spinta, area, stati
  consumati e vittime; non duplicare le formule nel renderer.
- [ ] Usare lo stesso contesto di attributi/board/hazard in esecuzione e anteprima.
  Tenere visibili i costi e il risultato completo prima di Conferma, anche su touch.
- [ ] Versionare scenario e replay quando cambia la semantica. Il prossimo formato
  può essere v3: rifiutare v2 nel nuovo scenario oppure fornire una migrazione
  esplicita verificata. Non cancellare automaticamente i vecchi salvataggi locali.
- [ ] Testare replay/undo anche dopo KO, consumo di stato e vittoria; nessuna
  azione invalida deve lasciare costi o modifiche parziali.
- [ ] Rigenerare `web/index.html` dal build, mai modificarlo a mano. Aggiornare
  `manual-combat.md` solo per le funzionalità effettivamente implementate.

Comandi di verifica previsti nell'ambiente di sviluppo completo:

```sh
uv run pytest
uv run python -m scripts.build_web
node tests/ui_smoke.cjs
uv run ruff check .
uv run ruff format --check src content scripts tests
uvx pyright src content scripts tests
```

Gli smoke test attuali usano un DOM sostitutivo. Per ogni incremento UI aggiungere
una prova in browser reale a 320/390 px e desktop: selezione, annullamento,
bersagli illegali, log ed esportazione replay. Non chiamare questa verifica
«passata» soltanto perché sono passati i test del motore.

## Come capire se è più divertente

Fare una partita manuale con lo scenario nuovo e una senza combo. Annotare tre
momenti: quando hai preferito una posizione al danno immediato, quando hai
cambiato ordine per proteggere una preparazione, quando hai rinunciato a una
combo per salvare un alleato. Se non succede mai, rivedere scenario e incentivi
prima di moltiplicare le abilità.

Per il metodo architetturale e le fonti già consultate, partire dalla
[guida al motore](architecture.md#1-fonti-consultate-e-cosa-abbiamo-effettivamente-ripreso).
Queste nuove regole sono proposte originali per il laboratorio: non descrivono
né pretendono di riprodurre le formule o l'implementazione di Expedition 33.
