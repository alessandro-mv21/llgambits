# Contenuti, replay e fine della battaglia

Parte della specifica del motore ([indice della revisione](coverage.md)).
**Decisa il 10 dicembre 2026**; non ancora implementata.

## In una frase

Tutto ciò che si progetta è un **contenuto**: un file JSON per elemento,
validato in tre livelli, con errori che dicono file, campo e motivo. Una
battaglia è determinata da contenuti, **seed** e **comandi**; un **replay**
li conserva tutti e tre, e una battaglia finisce sempre, anche quando nessuno
vince.

## I tipi di contenuto

| Tipo | Cosa contiene | Dettagli |
|---|---|---|
| Elementi | id, nome; ognuno porta una resistenza | [Modificatori e condizioni](conditions.md) |
| Risorse | massimo, inizio, recupero, se ce l'hanno tutti | [Risorse e stati](resources-and-statuses.md) |
| Stati | modificatori, reazioni, durata, cariche, gruppo, salta il turno | [Risorse e stati](resources-and-statuses.md) |
| Passive | modificatori, reazioni | [Eventi e reazioni](events-and-reactions.md) |
| Skill | costi, portata, area, effetti, carica | [Il colpo](hits.md), [Lo spazio](space.md) |
| Zone | costo di movimento, reazioni | [Eventi e reazioni](events-and-reactions.md) |
| **Unità** *(nuovo)* | un modello riusabile: nome, statistiche, skill, passive, risorse | sotto |
| Scenari | griglia (facoltativa), unità, riserva, variabili, obiettivi, regia, limite di turni | sotto |

### Modelli di unità

Oggi ogni unità è scritta per intero dentro lo scenario. Un **modello di
unità** è un contenuto a sé (Ramza, Goblin, Froggit) che gli scenari
richiamano: nello scenario l'unità ha il suo id, la squadra, la posizione e
il modello, e può **sovrascrivere** qualunque campo. Le statistiche si
sovrascrivono una per una; le risorse una per una e, per ogni risorsa, campo
per campo (`max`, `start`, `per_turn`); le liste (skill, passive) si
sostituiscono intere.
Due Goblin dello stesso modello sono due unità con id diversi. Un'unità
senza modello si scrive per intero, come oggi.

Serve alla fase 2: lo stesso gruppo di E33 passa dal Lampmaster al
combattimento avanzato, e cambiare una statistica di Ramza la cambia in
tutti gli scenari.

## File e cataloghi

- Un file JSON per elemento, con il nome uguale all'id; gli id usano lettere
  minuscole, cifre e `_`.
- Due cartelle per tipo: `content/` del progetto, sotto git, e `user/`,
  scritta dagli editor del laboratorio. Il catalogo è l'unione delle due; lo
  stesso id in entrambe è un errore.
- Ogni file dichiara la **versione del formato**, una sola per tutti i tipi.
  Quando il formato cambia, la versione sale e i file vecchi danno un errore
  chiaro ("formato 1, atteso 2"): niente conversioni automatiche, si
  riscrivono.

## Validazione

Tre livelli, tutti al caricamento, con **tutti** gli errori insieme:

1. **Forma:** tipi, campi obbligatori, nessun campo sconosciuto (un refuso in
   un nome di campo è un errore, non un campo ignorato).
2. **Regole di un elemento:** quelle che non chiedono di guardare altri file
   (un'area a palla ha raggio almeno 1; uno stato con cariche ha un massimo
   almeno 1; cariche e durate date da un effetto sono almeno 1; una velocità
   di carica è almeno 1; una risorsa ha `start` tra 0 e `max`; una skill
   libera ha almeno un costo; una `chance` sta tra 0 e 100).
3. **Riferimenti:** ogni id nominato esiste; le condizioni con "io" o con i
   lati non stanno dove non c'è un "io", e una zona messa dallo scenario, che
   non ha fonte, non ha un "io"; causa e soggetto solo nelle reazioni; in uno
   scenario senza griglia nessuna unità ha skill con palle, croci o effetti
   sulle celle, e nessuna condizione usa le celle (i campi della griglia nei
   modelli di unità si ignorano); le unità nominate dalla regia sono nello
   scenario o nella riserva; uno scenario con una riserva ha obiettivi
   scritti.

Ogni errore ha file, percorso del campo e motivo, così il laboratorio lo
mostra sul campo giusto:

```
content/skills/fireball.json: area.radius: a ball area needs radius >= 1
content/scenarios/zeirchele.json: units[2].skills[1]: unknown skill "holy_swrod"
content/scenarios/froggit.json: direction[0].condition: "allies" needs a bearer
```

## Determinismo

Stessi contenuti, stesso seed e stessi comandi danno la stessa battaglia,
evento per evento. Le regole che lo garantiscono:

1. Ogni numero casuale viene dai **dadi della battaglia**, creati dal seed:
   un generatore preciso, descritto in *Per il porting*.
2. I tiri si estraggono **sempre**, anche quando l'esito è già deciso
   ([Il colpo](hits.md)): così due prove con lo stesso seed restano
   allineate anche se una schiva e l'altra no. Lo stesso per la probabilità
   degli effetti ([Modificatori e condizioni](conditions.md#condizioni-sugli-effetti)).
3. Ogni ordine è **definito**: unità nell'ordine dello scenario, celle per
   y poi x, reazioni con le regole di [Eventi e reazioni](events-and-reactions.md).
   Mai l'ordine di un insieme o di un hash.
4. **Interi ovunque**, con arrotondamenti dichiarati: nessun numero con la
   virgola nel motore.
5. Niente orologio e niente input esterni durante una catena; chi decide non
   pesca dai dadi ([Comandi e legalità](commands.md)).

Il seed non è nello scenario: lo sceglie il laboratorio a ogni battaglia,
per poter rigiocare lo stesso scenario con dadi diversi o uguali.

## Replay

Un replay contiene:

- una **copia dei contenuti** usati (scenario e ogni definizione che
  richiama), non i loro id: un replay resta valido anche se poi i file
  cambiano;
- il **seed**;
- l'**impronta** degli eventi dell'avvio (battaglia iniziata, primo turno);
- i **comandi** accettati, in ordine, chiunque li abbia dati (umano,
  controller, gambit), compresi i fine turno mandati dal laboratorio; per
  ognuno un'**impronta** degli eventi che ha prodotto. I comandi rifiutati non
  cambiano nulla e non si registrano;
- l'**esito**.

Rigiocare un replay riesegue i comandi e confronta le impronte. Se il motore
è cambiato e la battaglia diverge, il replay dice **a quale comando**.

Usi:

- **rivedere** una battaglia passo per passo;
- **tornare indietro** nel laboratorio: lo stato al comando N è il replay
  fino a N;
- **test di regressione**: una battaglia giocata nel laboratorio, salvata,
  diventa un test che controlla che il motore produca ancora gli stessi
  eventi.

Quando il formato cambia, i replay vecchi si buttano come gli altri file.

## Fine della battaglia

| Esito | Quando |
|---|---|
| Vittoria | vale un obiettivo di vittoria ([La regia](direction.md)) |
| Sconfitta | vale un obiettivo di sconfitta |
| Pareggio | vale un obiettivo di pareggio; obiettivi con esiti diversi nello stesso controllo; nessuno può più agire ([La timeline](timeline.md)); **limite di turni** raggiunto |
| Interrotta | una catena supera il **tetto di effetti**, o un turno il **tetto di comandi** ([Comandi e legalità](commands.md#il-turno)) |

Ogni esito porta il suo motivo, che il laboratorio mostra.

**Quando.** L'esito si controlla **ogni volta che la coda degli effetti si
svuota**: dopo un comando, dopo ogni carica risolta, dopo l'inizio di un turno
([Il ciclo](events-and-reactions.md#il-ciclo)). Una catena non si interrompe
a metà: un boss KO a metà di un attacco ad area lascia finire l'attacco. Se
c'è un esito, si fissa; poi l'evento *battaglia finita* passa dal ciclo come
gli altri: le sue reazioni scattano (il dialogo di vittoria della regia) e i
loro effetti si applicano, ma l'esito non cambia più, nessun turno inizia e i
comandi si rifiutano.

**Limite di turni.** Uno scenario ha un numero massimo di turni della
battaglia, 1000 se non indicato. Quando starebbe per iniziare il turno
1001, la battaglia finisce in pareggio. Serve alle battaglie automatiche:
due guaritori che non riescono a farsi male girerebbero per sempre.

**Tetto di effetti.** Resta il limite di 1000 effetti per comando. Superarlo
vuol dire che i contenuti si richiamano a vicenda senza fermarsi: invece di
un errore che ferma il programma, la battaglia finisce **interrotta**, con
gli eventi fin lì nel registro, così si vede dove gira a vuoto.

## Il formato come ponte

Il formato dei file è descritto da modelli nel codice, da cui si genera uno
**schema JSON** per tipo. Lo schema serve a tre cose:

- **documentazione** del formato sempre allineata al codice;
- **il gioco vero** può leggere e validare gli stessi file;
- **la fase 4:** è la forma che il modello deve rispettare quando genererà
  gambit e contenuti.

Per la fase 4 lo schema non si passa così com'è all'output strutturato. Le
condizioni si annidano senza limite, e gli output strutturati di Claude non
accettano schemi ricorsivi; hanno anche limiti di complessità per richiesta
(parametri facoltativi, unioni). Per il modello se ne deriva uno più semplice,
con le condizioni a profondità fissa e solo i campi che servono a quel
compito; ogni risposta passa comunque dalla validazione del motore, che resta
il cancello.

## Per il porting

- **Divisione.** Le divisioni intere arrotondano **per difetto**, anche con
  numeri negativi, e le resistenze lo sono: −3750 // 100 fa −38. GDScript,
  come C, tronca verso lo zero e dà −37. Serve una funzione: `q = a / b`,
  poi, se `a % b != 0` e `a` e `b` hanno segni diversi, `q -= 1`.
- **64 bit.** Gli interi di Godot sono a 64 bit con segno e, in overflow,
  ricominciano dal fondo senza errore. L'arrotondamento unico dei
  modificatori moltiplica tutte le percentuali prima di dividere: il divisore
  100ⁿ supera i 64 bit con dieci moltiplicazioni, il prodotto anche prima con
  valori grandi (1000 × 150%⁸). Il simulatore calcola con interi senza limite
  e segnala nel registro ogni calcolo oltre 2⁶³ − 1: lì un motore a 64 bit
  darebbe un altro numero.
- **Dadi.** I dadi sono un generatore preciso, **PCG32** (variante XSH-RR:
  stato a 64 bit, uscita a 32), non quello della libreria: Python e Godot ne
  hanno di diversi, e Godot non garantisce che il suo resti lo stesso tra
  versioni. Con lo stesso generatore, un replay del simulatore si rigioca nel
  gioco vero e ne verifica le regole, impronta per impronta.
  - *Avvio:* stato 0, incremento `(flusso << 1) | 1` con flusso 0; un passo;
    stato += seed; un passo.
  - *Passo:* `vecchio = stato`;
    `stato = vecchio × 6364136223846793005 + incremento` (modulo 2⁶⁴);
    uscita: `x = ((vecchio >> 18) ^ vecchio) >> 27`, tenendo 32 bit,
    `r = vecchio >> 59`, e `x` ruotato a destra di `r` bit.
  - *Un numero da 0 a n − 1:* si scartano le uscite minori di
    `(2³² − n) mod n`, poi si prende il resto della divisione per n. Il tiro
    "da 0 a 99" usa n = 100; il roll è 95 più un numero con n = 11.
  - *Prova:* con seed 42 e flusso 54 le prime uscite sono `0xa15c02b7`,
    `0x7b47f409`, `0xba1d3330`, e i primi tiri con n = 100 sono 83, 97, 24.
  - *In GDScript* lo stato sta in un `int` con segno: la moltiplicazione in
    overflow dà gli stessi 64 bit, ma gli spostamenti a destra vanno
    mascherati, `(x >> k) & ((1 << (64 - k)) - 1)`, perché su un numero
    negativo `>>` porta dentro il segno.

## Casi limite

- **Modello di unità cambiato:** cambia ogni scenario che lo usa, tranne
  dove lo scenario lo sovrascrive. I replay non cambiano: hanno la loro copia.
- **Stesso id in `content/` e in `user/`:** errore di caricamento, con i due
  percorsi.
- **Riferimento a un contenuto con errori:** lo scenario segnala il proprio
  errore ("unknown skill"), il file della skill il suo.
- **Limite di turni con un obiettivo "sopravvivi N turni":** sono cose
  diverse; se il limite è più basso dell'obiettivo, la battaglia finisce in
  pareggio prima.
- **Battaglia interrotta:** lo stato resta com'era al momento del tetto e la
  battaglia non riprende; il replay la registra.
- **Calcolo oltre i 64 bit:** nel simulatore il risultato è giusto; il
  registro lo segnala, perché il gioco vero lo sbaglierebbe.

## Bozza del formato

Modello di unità (`content/units/goblin.json`):

```json
{"format": 2, "id": "goblin", "name": "Goblin",
 "stats": {"max_hp": 60, "attack": 12, "defence": 3, "speed": 90, "movement_range": 4},
 "skills": ["attack"], "passives": []}
```

Nello scenario:

```json
{"id": "goblin_2", "unit": "goblin", "team": "opponent", "position": [3, 1],
 "stats": {"max_hp": 80}}
```

Altri campi dello scenario: `"turn_limit": 300`. Replay:

```json
{"format": 2, "seed": 42,
 "content": {"scenario": {}, "skills": [], "statuses": [], "passives": [], "units": []},
 "start_fingerprint": "1b7e03",
 "commands": [{"command": {"type": "end_turn", "unit": "ramza"}, "fingerprint": "9f2c41"}],
 "outcome": {"result": "draw", "reason": "turn_limit", "turns": 1000}}
```
