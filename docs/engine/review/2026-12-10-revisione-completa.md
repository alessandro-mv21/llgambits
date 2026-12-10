# Revisione completa della specifica del motore

**Data:** 10 dicembre 2026.
**Ambito:** i dieci documenti di [docs/engine/](../coverage.md), nell'ordine
dell'indice, con [Note.md](../../scratchpad/Note.md), la
[roadmap](../../roadmap.md) e il codice di `src/sim/` dove serviva capire da
dove si parte. Le affermazioni sui giochi di riferimento, su Godot e sugli
output strutturati di Claude sono verificate su fonti online, elencate in
fondo. Le due revisioni precedenti ([specifica-motore](2026-12-10-specifica-motore.md),
[spec-review](spec-review.md)) sono valutate nella sezione 7.
**Stato:** definitiva. Le decisioni della sezione 6 sono state accettate il 10
dicembre, come raccomandate, e sono scritte nei documenti; il modello dei dati
è confermato. Il [piano di implementazione](../../superpowers/plans/2026-12-10-motore.md)
parte da qui.

## 1. Verdetto

La specifica regge e si può implementare. Il modello (comandi → effetti →
eventi → reazioni, con le quattro regole) è semplice, si spiega in una pagina
e copre il banco di prova senza codice specifico per un gioco. Ho ricalcolato
tutti gli esempi numerici: tornano.

I problemi trovati sono di quattro tipi, nessuno strutturale.

1. **Sequenze sparse.** L'uso di una skill, l'inizio e la fine del turno e la
   fine della battaglia erano descritti a pezzi in più documenti, e in due
   punti i pezzi si contraddicevano (i costi pagati dopo l'annuncio; chi
   colpisce che cade durante l'annuncio). *Corretto:* ogni sequenza è scritta
   una volta sola.
2. **Ruoli degli eventi non normativi.** Senza una tabella che dica, per ogni
   evento, chi è la causa e chi il soggetto, una zona non tocca chi l'ha
   creata e un contrattacco "al danno" scatta sul veleno. *Corretto:*
   vocabolario normativo di eventi e trigger.
3. **Porting.** Tre affermazioni non reggono alla verifica: "il motore divide
   solo numeri non negativi" (le resistenze possono essere negative), "il
   generatore casuale non si porta" (si può, ed è utile), "lo schema generato
   è la forma da chiedere al modello" (gli output strutturati non accettano
   schemi ricorsivi). *Corretto*, con scelte tecniche dichiarate.
4. **Lacune del banco di prova**, emerse verificando i giochi: la mira libera
   di E33 (le lampade del Lampmaster), l'interruzione di un'azione in carica
   (Lampmaster, FF Tactics), il contrattacco di FF Tactics anche sui colpi
   schivati. *Deciso:* erano regole, quindi le ho proposte; sono state
   accettate (sezione 6).

Il [modello dei dati](../data-model.md) è confermato, con le aggiunte fatte
qui e quelle delle decisioni. Le sette decisioni non cambiano la struttura:
aggiungono voci al vocabolario (skill libere, annullare le azioni in carica,
probabilità sugli effetti, colpo concluso, pareggio, dialogo come effetto) e
due regole (le diagonali, l'immunità).

## 2. Come ho lavorato

- Letti i dieci documenti in ordine, poi riletti per incroci: ogni regola
  citata in un documento e definita in un altro è confrontata con la sua
  definizione.
- Ricalcolati gli esempi numerici: eventi, colpo, timeline, spazio,
  condizioni, comandi.
- Confrontato il punto di partenza nel codice (`battle.py`, `effects.py`,
  `damage.py`, `modifiers.py`, `timeline.py`, `commands.py`), per capire cosa
  cambia e cosa no.
- Verificati online i comportamenti dei giochi del banco di prova e le ipotesi
  di porting.
- Valutate le due revisioni precedenti punto per punto.

Le correzioni della sezione 4, le scelte tecniche della sezione 5 e le
decisioni della sezione 6 sono nei documenti.

## 3. Verifiche online

| Tema | Cosa dicono le fonti | Conseguenza per la specifica |
|---|---|---|
| FF Tactics, CT | A ogni tick CT += Speed; si agisce a CT ≥ 100. Dopo il turno CT −100 se ci si è mossi e si è agito, −80 se una delle due, −60 se nessuna, con un resto di al massimo 60. Le abilità con carica hanno un loro contatore, alla velocità dell'abilità, che la velocità di chi lancia non cambia. | La timeline a prontezza è il CT di FF Tactics con soglia 1000: scelta giusta. Il bonus a chi aspetta non c'è: adattamento accettabile, nessuna meccanica del perimetro lo chiede. |
| FF Tactics, carica | Se la carica non è finita al turno successivo di chi lancia, per continuare deve aspettare: un altro comando la annulla. Chi carica non schiva. | La specifica lasciava agire chi carica senza annullare nulla e non sapeva dire "sta caricando". Ora sì, con contenuti (D2). |
| FF Tactics, contrattacco | Probabilità legata al Brave; scatta anche se l'attacco è schivato o parato; solo se chi ha attaccato è nella portata. | L'esempio della specifica scattava solo sul danno: ora ascolta *colpo concluso*, con qualunque esito (D4). Una probabilità fissa si scrive con `chance` (D3); quella legata al Brave è fuori perimetro. |
| FF Tactics, direzione | Vince la maggiore tra distanza in avanti, di lato e all'indietro; a parità vince la direzione più avanti (fronte su lato, lato su spalle). C-Ev vale solo di fronte, S-Ev di fronte e di lato, A-Ev sempre. | La specifica metteva le diagonali di lato; ora segue FF Tactics (D5). Le schivate per direzione si scrivono già con modificatori condizionali. |
| E33, Defensive Mode | 1 AP per ridurre del 30% il danno di un colpo subito, se ci sono AP. | Coperto: reazione a `ColpoInArrivo` + "riduci il colpo". |
| E33, mira libera e Lampmaster | La mira libera costa 1 AP a colpo e si usa più volte nel turno, prima dell'azione. Le lampade del Lampmaster si distruggono così; nella seconda fase si accendono in un ordine e, colpite in quell'ordine, interrompono la *Spada di luce*. | Due lacune, chiuse: skill che non consumano l'azione del turno (D1) e annullare un'azione in carica (D2). |
| E33, break | La barra si riempie con i danni; il break lo dà una skill con la proprietà "break" a barra piena; il nemico salta il turno. | L'esempio della specifica rompeva da solo al massimo: adattamento. La versione fedele si scrive già con un effetto condizionato; aggiunta all'esempio. |
| E33, scudi | Ogni scudo blocca tutto il danno di un colpo; gli attacchi a più colpi ne tolgono uno a colpo. | Coperto dalle cariche. |
| Undertale, Froggit | Testi di Complimenta e Minaccia come nell'esempio; "sembra restio a combattere" quando lo si può risparmiare. | L'esempio della regia è fedele. |
| FF XII, gambit | Si valutano dall'alto in basso, scatta il primo vero. Esistono condizioni come "Nemico: bersaglia un alleato". | Nota per la fase 3: "chi bersaglia chi" non è nello stato (D7d). Le cariche in timeline sì. |
| Godot, interi | `int` a 64 bit con segno, in overflow ricomincia dal fondo senza errore; `/` tronca verso lo zero e `%` segue il troncamento; esiste `posmod`. | La divisione per difetto va scritta dove ci sono negativi; il prodotto unico dei modificatori ha un limite (T3, T4). |
| Godot, casualità | `RandomNumberGenerator` oggi usa PCG32, ma l'algoritmo è un dettaglio d'implementazione che può cambiare tra versioni. | Il generatore va specificato nel motore, non preso da Godot (T2). |
| Godot, segnali e copie | I segnali sono chiamate sincrone, differite solo con `CONNECT_DEFERRED`. `Resource.duplicate_deep()` esiste dalla 4.5; `RefCounted` non ha una copia profonda. | Confermano le note di porting; aggiunto che la copia dello stato si scrive a mano. |
| Claude, output strutturati | Non supportati: schemi ricorsivi, `oneOf`, vincoli numerici. Limiti per richiesta: 20 strumenti strict, 24 parametri facoltativi, 16 parametri con unioni; oltre, "Schema is too complex for compilation". | Lo schema dei contenuti, con condizioni annidate senza limite, non si dà così al modello (T6). |
| Hearthstone | Le regole avanzate hanno una fase di "attacco proposto" prima del danno, e le morti si risolvono dopo la fase più esterna. | Conferma esterna degli eventi di annuncio (regola 4) e del KO come passo separato. |

Un punto non ha trovato una fonte affidabile: se in FF Tactics una magia in
carica mirata su un'unità la segue quando si sposta. La specifica mira la
cella; resta così, perché è l'interpretazione più diffusa ed è quella che
rende utile spostarsi.

## 4. Correzioni applicate

Contraddizioni o lacune con una sola risposta ragionevole, coerente con le
regole già decise. Per ognuna: cosa non andava, cosa c'è ora, dove.

### 4.1 L'uso di una skill

**Problema.** [Risorse e stati](../resources-and-statuses.md) pagava i costi
"subito dopo l'annuncio skill usata"; per la regola 1 le reazioni
all'annuncio vengono prima, quindi potevano spendere la risorsa prima del
costo e lasciare la skill senza AP. L'esempio di
[Eventi e reazioni](../events-and-reactions.md) metteva *SpendiAzione* in
fondo, come il codice di oggi.

**Ora** ([L'uso di una skill](../events-and-reactions.md#luso-di-una-skill)):
validazione → chi la usa si gira verso la mira → paga i costi e spende
l'azione → evento *skill usata*, con i destinatari **fissati** qui → gli
effetti, uno alla volta, destinatario per destinatario. Prima si spende, poi
si annuncia, poi si fa: chi reagisce all'annuncio vede le risorse già spese, e
nessuna reazione rende il costo impagabile. Vale anche per "usa una skill"
delle reazioni (senza costi né azione). Per le cariche, all'uso si paga e
c'è *carica iniziata*; *skill usata* arriva alla risoluzione, quando si
calcolano i destinatari.

### 4.2 Il turno

**Problema.** Inizio e fine turno erano descritti a pezzi in timeline, risorse
e stati, eventi. "Zone" a inizio turno voleva dire il conteggio delle durate
delle zone, non `on_stay`. Non era detto se un turno saltato passa per
*turno in chiusura*, né cosa succede se l'unità cade durante il suo turno.

**Ora** ([Il turno, passo per passo](../timeline.md#il-turno-passo-per-passo)),
una sola sequenza. Inizio: prontezza −1000 (non per un turno extra);
contatori; azzeramento dei limiti "una volta per turno"; durate delle zone;
recupero delle risorse; *turno iniziato*; controllo del turno saltato; durate
degli stati. Fine: orientamento scelto; se l'unità è in campo, *turno in
chiusura* (anche per un turno saltato: l'unità è rimasta sulla cella); *turno
finito*. Un KO o un'uscita durante il turno salta i passi rimasti e chiude con
il solo *turno finito*.

### 4.3 Il vocabolario degli eventi e i ruoli

**Problema.** Il bug delle zone ([spec-review](spec-review.md), §2.1): per
una zona "io" è chi l'ha creata; se è lui a chiudere il turno sulla zona,
l'evento non ha causa e "l'altro" è nessuno, quindi la zona non lo tocca. La
trappola del veleno (§2.3): una reazione al danno con *non (il colpo è da
reazione)* scatta anche sul danno indiretto, perché senza colpo la condizione
è falsa e il *non* la rende vera.

**Ora** ([Il vocabolario degli eventi](../events-and-reactions.md#il-vocabolario-degli-eventi)):

- una tabella **normativa**: per ogni evento, quando nasce, la causa, il
  soggetto e i dati;
- i **trigger**: un evento, il ruolo del portatore (causa, soggetto,
  qualsiasi) e filtri. *Colpo subito* e *colpo inflitto* sono distinti da
  *danno subito*: valgono solo per i colpi, quindi il contrattacco ascolta il
  colpo e la trappola sparisce;
- **causa** e **soggetto** dell'evento diventano anche soggetti delle
  condizioni e destinatari degli effetti, accanto a "io" e "l'altro"
  ([Modificatori e condizioni](../conditions.md#io-e-laltro)). Le zone
  agiscono sul soggetto dell'evento, chiunque sia;
- *reazione scattata* e *bloccata* sono eventi del solo registro: non fanno
  scattare reazioni;
- il trigger *qualsiasi evento*, usato dalla regia *R1* dell'esempio, è nel
  vocabolario e salta gli eventi del registro.

### 4.4 Il colpo

- **Fase 3:** "bersaglio KO → niente" anche qui. Una reazione all'annuncio può
  mettere KO il bersaglio, che altrimenti subirebbe un secondo danno e un
  secondo KO.
- **Fonte KO:** vale la regola già decisa nel [colpo](../hits.md#casi-limite):
  il colpo va avanti. L'"annuncio senza seguito" di
  [Eventi e reazioni](../events-and-reactions.md#casi-limite) parlava di chi
  colpisce che cade; ora parla del bersaglio che cade o del colpo annullato.
- **Durata del colpo in corso:** dal tiro difensivo alla conclusione (con D4,
  la fase 4). Gli eventi portano una copia dei suoi dati; le reazioni che si
  applicano dopo leggono quella.
- **Contrattacco già in coda di un'unità caduta:** era "da decidere" negli
  eventi, ma il colpo l'aveva già deciso (non succede nulla).
- **Contrattacco di FF Tactics:** scattava solo sul danno. Con D4 ascolta
  *colpo concluso*, con qualunque esito, quindi anche sulla schivata, come nel
  gioco.

### 4.5 Reazioni: limiti e istanze

- Un limite si **consuma quando la reazione scatta**, durante la valutazione:
  se un effetto emette due eventi, una reazione "una volta per turno" scatta
  al primo e non al secondo.
- "Una volta per turno" vuol dire tra due inizi di turno consecutivi, di
  qualunque unità: i limiti si azzerano a ogni inizio di turno, anche extra o
  saltato.
- Uno stato **riapplicato** resta la stessa istanza: tiene il posto
  nell'ordine di applicazione e i limiti già consumati; la fonte diventa chi
  l'ha riapplicato, come oggi nel codice. Rimosso e poi riapplicato è
  un'istanza nuova, in fondo all'ordine.
- Sostituzione nel gruppo: prima *stato rimosso (sostituito)*, poi *stato
  applicato*.

### 4.6 Fine della battaglia

**Problema.** L'esito si controllava "alla fine della catena", ma una catena
comprende cambi di turno e risoluzioni di cariche. La regia diceva che le
reazioni alla fine della battaglia scattano, ma nessun evento di fine passava
dal ciclo (anche oggi, nel codice, `BattleEnded` è solo appeso al registro).

**Ora** ([Fine della battaglia](../content.md#fine-della-battaglia)): l'esito
si controlla **ogni volta che la coda si svuota**: dopo il comando, dopo ogni
carica, dopo l'inizio di un turno. Se c'è, si fissa, poi l'evento *battaglia
finita* passa dal ciclo: le sue reazioni scattano (il dialogo di vittoria) e
i loro effetti si applicano, ma l'esito non cambia più, nessun turno inizia e
i comandi si rifiutano.

### 4.7 Timeline

- **Velocità 0:** l'attesa è infinita, senza dividere per zero; una voce già
  pronta resta pronta. Il minimo di `speed` diventa 0 (oggi è 1).
- **Spareggio tra cariche:** l'"ordine dello scenario" non esiste per una
  carica; vale l'ordine di creazione.
- **Velocità di carica:** almeno 1, controllata al caricamento.
- **Mira delle cariche senza griglia:** l'unità mirata; se alla risoluzione
  non è in campo, la carica non ha destinatari.

### 4.8 Risorse e stati

- *Imposta* limita il valore tra 0 e il massimo, come guadagno e perdita.
- `start` fuori da 0…`max`, `max` o `per_turn` negativi: errore di
  caricamento, anche quando li sovrascrive lo scenario. Il decadimento si
  scrive con una reazione.
- Il recupero avviene anche nei turni saltati: fa parte dell'inizio del turno,
  che c'è sempre.
- Validazione: cariche almeno 1, nella definizione e negli effetti; durate
  almeno 1, oppure permanenti.
- Esempio della barra di break: aggiunta la versione fedele a E33, con una
  skill che rompe a barra piena.

### 4.9 Regia

- **Obiettivi predefiniti e riserva:** con unità in riserva gli obiettivi
  vanno scritti; senza, lo scenario non si carica. Altrimenti la battaglia
  finirebbe vinta prima dei rinforzi.
- **"Sopravvivi":** "è iniziato il turno 10" conta i turni di **tutte** le
  unità; con sei unità sono meno di due giri. L'esempio ora conta i turni di
  un'unità.
- **Dialogo:** `id` facoltativo nel formato (T7).

### 4.10 Spazio e comandi

- **Senza griglia e cataloghi condivisi:** lo stesso modello di unità serve
  sulla griglia e senza, che è lo scopo dei modelli. Senza griglia si ignorano
  `movement_range`, `jump`, `vertical_range`, `vertical` e l'orientamento; lo
  scenario non è valido solo se una sua unità **ha** skill con palla, croce o
  effetti sulle celle.
- **Mira:** una cella, un'unità (senza griglia) o nessuna (area *tutti*); la
  stessa nei comandi, nelle cariche e in "usa una skill" delle reazioni.
- **Controller minimo:** "Avvicinati" solo se l'unità non si è mossa **e non
  ha agito**; altrimenti un arciere che ha tirato da fermo andrebbe incontro
  al nemico.
- **Legalità:** "raggiunge qualcosa" guarda area e filtro, non le condizioni
  `if` degli effetti. Risparmia resta legale con umore 0, ed è così che parte
  il dialogo di Froggit.
- **Fine turno:** quattro voci, prima l'orientamento attuale, poi gli altri
  tre.
- **Domande ipotetiche:** anche "quali destinatari prende questa mira", che
  serve ai gambit per evitare il fuoco amico.

### 4.11 Contenuti, replay, modello dei dati, indici

- **Modelli di unità:** le risorse si sovrascrivono una per una, e campo per
  campo, come le statistiche.
- **Validazione:** una zona messa dallo scenario non ha fonte, quindi non
  usa "io" né i lati.
- **Replay:** un'impronta anche per l'avvio della battaglia; si registrano i
  comandi accettati, compresi i fine turno mandati dal laboratorio; i rifiutati
  no, perché non cambiano nulla.
- **Modello dei dati:** "solo gli effetti cambiano lo stato" ha tre eccezioni
  dichiarate (registro, dadi, segni dei limiti); aggiunti i campi mancanti
  (boss; mira e numero d'ordine della carica; danno da fare nel colpo in
  corso), l'elenco dei vocabolari e i limiti delle statistiche.
- **Indici:** [coverage.md](../coverage.md) diceva ancora "da decidere" su due
  punti decisi (gli eventi come ingresso delle reazioni; il contrattacco come
  colpo vero). Allineati, insieme a [README](../../README.md) e
  [Note.md](../../scratchpad/Note.md).

## 5. Scelte tecniche dichiarate

Le prendo io, come da regole di lavoro; sono già nei documenti.

| # | Scelta | Perché |
|---|---|---|
| T1 | La prontezza scende di 1000 quando il turno **inizia**, non quando finisce. | Stesso risultato (somme e sottrazioni si scambiano), ma durante il turno la barra mostra il valore vero e l'anteprima non deve correggere l'unità di turno. |
| T2 | **Dadi portabili:** PCG32 (XSH-RR, stato a 64 bit, uscita a 32), con un'estrazione limitata per rifiuto e un vettore di prova, in [Contenuti](../content.md#per-il-porting). | Un replay del simulatore diventa un test del gioco in Godot: stessi contenuti, seed e comandi devono dare le stesse impronte. È il modo più diretto per sapere se la riscrittura rispetta le regole. Costa una ventina di righe per parte. |
| T3 | **Divisione per difetto** anche con i negativi, con la ricetta per GDScript. | Le resistenze possono essere negative: −3750 // 100 fa −38 in Python e −37 in GDScript. |
| T4 | **Limite dei 64 bit nei modificatori:** il simulatore calcola con interi senza limite e segnala nel registro un calcolo che supera 2⁶³ − 1. | L'arrotondamento unico moltiplica tutte le percentuali prima di dividere: con dieci moltiplicazioni il divisore 100¹⁰ supera già i 64 bit; con otto moltiplicatori da 150% su un valore di 1000, il prodotto. È raro, ma un LLM che genera contenuti nella fase 4 ci arriva; la segnalazione mostra dove il gioco darebbe un altro numero. |
| T5 | **Anteprima:** i tiri neutri lasciano gli esiti certi (schivata 100, critico 100). | Altrimenti l'anteprima mostra il danno pieno su chi lo schiva sempre. |
| T6 | **Schema per l'LLM:** lo schema generato dal codice resta il contratto dei file; per la fase 4 se ne deriva uno senza ricorsione (condizioni a profondità fissa), e la validazione del motore resta il cancello. | Verificato: niente schemi ricorsivi negli output strutturati, e limiti di complessità per richiesta. |
| T7 | `id` facoltativo sui dialoghi. | Il ponte verso Dialogue Manager, Dialogic, Ink o Yarn passa per un identificativo. |
| T8 | **Tetto di 100 comandi per turno:** oltre, la battaglia finisce *interrotta*. | Con le skill libere (D1) un turno non finisce più dopo l'azione: una skill libera che si ripaga con una reazione, in mano a un controller che non smette, girerebbe per sempre. Come il tetto di effetti, ferma il ciclo con un esito che si legge nel registro. |

## 6. Decisioni *(accettate il 10 dicembre)*

Regole e perimetro: le ho proposte con una raccomandazione ciascuna, e sono
state accettate tutte come raccomandate. Per ognuna: il problema, cosa è
deciso, dove è scritto.

**D1. Skill libere (la mira libera di E33).** Nel Lampmaster le lampade si
colpiscono con la mira libera: 1 AP a colpo, più colpi per turno, prima
dell'azione. Con "una mossa e un'azione" non si costruisce.

*Deciso:* una proprietà della skill, `free`: non consuma l'azione e si usa
quante volte si può pagare; per questo ha almeno un costo, controllato al
caricamento. Senza griglia il laboratorio chiude il turno dopo l'azione
principale, non dopo una libera. Il controller minimo non usa le skill
libere. Contro i turni senza fine, il tetto di comandi (T8). In
[Comandi e legalità](../commands.md#il-turno). L'alternativa scartata faceva
di ogni colpo a una lampada l'azione del turno.

**D2. Interrompere un'azione in carica.** Serve al Lampmaster (le lampade
colpite nell'ordine giusto interrompono la *Spada di luce*) e a FF Tactics
(agire annulla la propria carica; chi carica non schiva).

*Deciso:* l'effetto *annulla le azioni in carica* di un'unità, con l'evento
*carica annullata* e un motivo (KO, uscita, annullata), e la quantità *azioni
in carica* di un'unità, per le condizioni. In una reazione a *carica
iniziata* la carica dell'evento non si annulla: si annullano solo quelle di
prima. Il nome "azioni in carica", e non "cariche", evita lo scontro con le
cariche degli stati. Le regole di FF Tactics diventano contenuti: "skill
usata, sono la causa → annulla le mie azioni in carica"; "se ho azioni in
carica, `dodge_chance` ×0%". In [La timeline](../timeline.md#carica) e in
[Modificatori e condizioni](../conditions.md#quantità-e-confronti).

**D3. Probabilità sugli effetti.** In FF Tactics e in E33 molti effetti hanno
una probabilità ("40% di Veleno"; il contrattacco al Brave%).

*Deciso:* un campo `chance` (0–100) su ogni effetto. Il tiro viene dai dadi
della battaglia e si fa sempre, per ogni destinatario, anche se la condizione
dell'effetto è falsa o il destinatario è KO: come i tre tiri del colpo, così
cambiare una probabilità non sposta i tiri che seguono. Senza `chance`
nessun tiro. In [Modificatori e condizioni](../conditions.md#condizioni-sugli-effetti).

**D4. Un evento alla fine di ogni colpo.** Il contrattacco di FF Tactics
chiedeva due reazioni (a *colpo subito* e a *colpo evitato*), più una terza
per *colpo assorbito*.

*Deciso:* la fase 4 del colpo, con l'evento *colpo concluso* e l'esito
(evitato, assorbito, a vuoto, a segno). Il contrattacco di FF Tactics è una
reazione sola. È anche il punto naturale per "dopo essere stato attaccato"
nei gambit. In [Il colpo](../hits.md#le-fasi).

**D5. Le diagonali.** Erano di lato. In FF Tactics, a parità vince la
direzione più avanti.

*Deciso:* fronte se avanti ≥ di lato; spalle se −avanti > di lato;
altrimenti lato. Sparisce il caso speciale di chi colpisce dalla cella del
bersaglio (0 ≥ 0 è fronte). Nell'esempio di Wiegraf, (3, 3) è fronte e
(3, 1) è lato. In [Lo spazio](../space.md#direzione-del-colpo).

**D6. Danno minimo e immunità.** Un colpo faceva sempre almeno 1, anche con
resistenza 100 (lo dice il codice). In FF Tactics un elemento annullato fa 0;
in E33 "immune" fa 0.

*Deciso:* il minimo 1 non si applica quando un fattore del calcolo è zero:
resistenza 100, `outgoing_damage` o `incoming_damage` a 0, una riduzione del
100%. È l'immunità, e vale anche per il danno indiretto, altrimenti un'unità
immune al fuoco brucerebbe. Il colpo immune è comunque arrivato: l'evento
`Danno` c'è, con 0. In [Il colpo](../hits.md#3-danno).

**D7. Piccole aggiunte e confini.**

- (a) *Deciso:* il dialogo è un effetto normale, usabile in passive, stati,
  skill e regia; chi parla è un'unità (per id o per ruolo) o un nome libero.
  Le risposte di un nemico alle ACT stanno nel suo modello, e due Froggit non
  chiedono regole doppie nella regia. In [La regia](../direction.md#3-effetti-della-regia).
- (b) *Deciso:* obiettivi con esito *pareggio* (fuga, tregua). Obiettivi con
  esiti diversi nello stesso controllo danno pareggio. In
  [Contenuti](../content.md#fine-della-battaglia).
- (c) *Deciso:* nessun effetto "valore a caso" per ora; l'ordine delle
  lampade si scrive nello scenario, con variabili.
- (d) *Confermati fuori perimetro*, senza lavoro ora: rianimare un'unità KO
  (Fenice, Reraise); il bonus di FF Tactics a chi aspetta; una probabilità
  legata a una statistica; "chi bersaglia chi" per le condizioni stile FF XII
  (nella fase 3, un "ultimo bersaglio" sull'unità); il tetto condiviso delle
  macchie di Lune (con risorse separate si approssima). L'elenco completo è
  in [Copertura](../coverage.md#fuori-perimetro-confermato-il-10-dicembre).

## 7. Le revisioni precedenti

### [specifica-motore](2026-12-10-specifica-motore.md)

Ha visto giusto sui punti alti: sequenza skill e costi, vocabolario degli
eventi, sequenza del turno, fine della battaglia sono i problemi veri, e sono
risolti (4.1, 4.3, 4.2, 4.6). Il danno minimo è deciso con D6. Tra i
punti medi, il conteggio dei turni è chiarito (4.9), gli invarianti e i dati
del replay sono in 4.11.

Non adotto due richieste. Soglie e arrotondamenti di schivata, critico e roll
sono già fissati (tiri da 0 a 99, roll da 95 a 105, arrotondamento per
difetto a ogni passo). Un criterio di completamento per ogni battaglia del
banco di prova è utile, ma appartiene al piano di implementazione (scenari di
prova con l'esito atteso), non alla specifica. Sulla prudenza riguardo alle
decisioni "del 10 dicembre": è giusta, perché Note.md non le registrava; ora
Note.md rimanda alla specifica e a questa revisione.

### [spec-review](spec-review.md)

La più utile sui dettagli. I due bug (§2.1 zone, §2.3 veleno) sono veri e
sono corretti con i ruoli e i trigger (4.3); §2.2, §2.4, §2.5 e §2.6 sono
adottati (4.2, 4.4, 4.6, T3), e così quasi tutti i punti per documento.

Adotto diversamente quattro punti:

- **Fonte KO durante l'annuncio:** propone di fermare il colpo. Tengo la regola
  decisa nel colpo (il colpo va avanti): vale uguale in ogni momento e non
  chiede di sapere in che fase è il colpo. Cambiarla è una riga, se la vuoi.
- **Sequenza della carica:** propone *skill usata* al lancio. La metto alla
  risoluzione, quando si sa chi viene colpito; al lancio c'è *carica
  iniziata*.
- **`exit_reason` sull'unità:** non serve. L'evento *unità uscita* ha il
  motivo, e i trigger filtrano sui dati dell'evento.
- **Obiettivi predefiniti con la riserva:** invece di contare la riserva,
  chiedo obiettivi espliciti: una riserva che non entra mai terrebbe aperta
  la battaglia fino al limite di turni.

## 8. Il banco di prova dopo la revisione

| Combattimento | Coperto dalla specifica | Grazie alle decisioni |
|---|---|---|
| Lampmaster (griglia) | Defensive Mode, fasi del boss, lampade come unità | lampade colpite con la mira libera (D1); *Spada di luce* interrotta (D2) |
| E33 avanzato (senza griglia) | risorse dei personaggi, ordine dei turni, scudi, break (fedele con un effetto condizionato), schivata, contrattacco | mira libera, se il gruppo scelto la usa (D1); probabilità fisse (D3); immunità (D6) |
| FF Tactics (griglia) | altezza, orientamento, cariche, dialoghi, rinforzi, obiettivi | contrattacco con una reazione sola, anche sulla schivata (D4); diagonali come nel gioco (D5); carica annullata agendo, chi carica non schiva (D2); probabilità degli stati (D3) |
| Undertale (senza griglia) | ACT, risparmio, dialoghi contestuali | risposte di Froggit nel suo modello (D7a); una fuga come pareggio, se serve (D7b) |

Alla specifica non manca più nulla per il banco di prova. Resta da
implementarla e da scrivere le quattro battaglie come scenari di prova, con
l'esito atteso: è il lavoro del piano.

## 9. Fonti

**FF Tactics** (Final Fantasy Wiki):
[Charge time](https://finalfantasy.fandom.com/wiki/Charge_time),
[Speed (stat)](https://finalfantasy.fandom.com/wiki/Speed_(stat)),
[Counter (Tactics)](https://finalfantasy.fandom.com/wiki/Counter_(Tactics)),
[Evasion](https://finalfantasy.fandom.com/wiki/Evasion),
[Jump (stat)](https://finalfantasy.fandom.com/wiki/Jump_(stat)).

**Clair Obscur: Expedition 33:**
Defensive Mode su [Deltia's Gaming](https://deltiasgaming.com/?p=266930),
[Hungry Geeks](https://hungrygeeks.com.ph/expedition-33-defensive-mode-picto-guide-how-to-get)
e [AppMedia](https://appmedia.jp/?p=78859766);
Lampmaster su [Kotaku](https://kotaku.com/clair-obscur-expedition-33-lampmaster-boss-fight-phase-1851781088),
[Sportskeeda](https://www.sportskeeda.com/esports/how-defeat-lampmaster-clair-obscur-expedition-33),
[Gameranx](https://gameranx.com/features/id/536827/article/clair-obscur-expedition-33-lampmaster-boss-fight-guide/)
e [PPE.pl](https://www.ppe.pl/poradniki/367326/clair-obscur-expedition-33-lampmistrz-uderzenia-ciosy-taktyka-jak-pokonac-bossa.html);
mira libera, scudi e break su [Maxroll](https://maxroll.gg/clair-obscur-expedition-33/guides/combat-guide),
[Sportskeeda](https://sportskeeda.com/esports/how-break-system-work-clair-obscur-expedition-33),
[Gameranx](https://gameranx.com/features/id/536314/article/clair-obscur-expedition-33-how-to-break-enemies/)
e [Deltia's Gaming](https://deltiasgaming.com/?p=212821).

**Undertale:** [Froggit su Undertale Wiki](https://undertale.wiki/w/Froggit),
[Froggit su StrategyWiki](https://strategywiki.org/wiki/UNDERTALE/Froggit).

**FF XII:** [Gambit su StrategyWiki](https://strategywiki.org/wiki/Final_Fantasy_XII/Gambits).

**Hearthstone:** [Advanced rulebook](https://hearthstone.wiki.gg/wiki/Advanced_rulebook),
[Combat](https://hearthstone.wiki.gg/wiki/Combat).

**Godot:** [int](https://docs.godotengine.org/en/stable/classes/class_int.html),
[RandomNumberGenerator](https://docs.godotengine.org/en/stable/classes/class_randomnumbergenerator.html),
[Resource](https://docs.godotengine.org/en/4.5/classes/class_resource.html),
[segnali sincroni (forum)](https://forum.godotengine.org/t/are-signals-fired-synchronically/80009).

**Claude:** [Structured outputs, limiti degli schemi](https://platform.claude.com/docs/en/build-with-claude/structured-outputs#json-schema-limitations).

**PCG32:** [pcg-random.org](https://www.pcg-random.org/); il vettore di prova
in [Contenuti](../content.md#per-il-porting) è stato ricalcolato con
un'implementazione scritta per questa revisione.
