# Abilità come contenuti

**Proposta, non ancora implementata.** [Meccaniche di riferimento](mechanics-roadmap.md).

## Tre oggetti diversi

| Concetto | Contiene | Esempio |
|---|---|---|
| Definizione dell'abilità | ID, nome, portata, area, costi, effetti con i loro destinatari | Cura: alleato vivo, portata 2, recupero 3 HP |
| Comando di utilizzo | Attore, ID abilità e bersaglio scelto | Pippo usa Cura su Pluto |
| Stato durante la partita | HP, cooldown individuali, istanze degli stati | Cura di Pippo disponibile; Bruciatura su Pluto con durata residua |

Definizioni condivisibili e immutabili durante la partita. Cooldown e stati
appartengono alle singole unità/istanze: modificare quelli di Pippo non modifica
quelli di Pluto. L'elenco delle abilità possedute è distinto dal catalogo.

Una descrizione di effetto, per esempio “cura 3 al bersaglio”, è un dato della
definizione. Un `HealEffect` concreto contiene gli ID coinvolti nell'uso corrente.
I nomi e i tipi esatti si decidono quando scriviamo il primo incremento.

## Composizione iniziale

Una skill contiene una sequenza ordinata di descrizioni degli effetti,
ciascuna con parametri e destinatario. Inizialmente bastano selettori come
attore e bersaglio scelto; area e condizioni arrivano con le relative regole.

Esempi illustrativi, con numeri di prova:

| Abilità | Bersaglio | Effetti |
|---|---|---|
| Colpo | Nemico vivo entro 1 | Danno 2 al bersaglio |
| Dardo | Nemico vivo entro 3 | Danno 1 al bersaglio |
| Cura | Alleato vivo entro 2, sé incluso | Recupero 3 al bersaglio, entro max HP |
| Colpo incendiario, successivo | Nemico vivo | Danno, poi applicazione Bruciatura se ancora vivo |

Le prime tre differiscono per dati. La quarta richiede che stato e condizione
“ancora vivo” siano supportati; non basta aggiungere testo nel campo nome.
Costi e consumo dell'azione appartengono all'uso della skill, non vengono
duplicati per ciascun bersaglio o effetto nell'area.

L'attacco è la skill `attack` del catalogo, senza regole proprie nel motore: la
portata sta nella skill, non nelle statistiche dell'unità. Unità diverse possono
avere attacchi diversi (per esempio uno a distanza) assegnando skill diverse nello
scenario.

## Cosa può creare l'editor

- Nuovi nomi e combinazioni di effetti già supportati.
- Varianti di portata, potenza, costo, durata e area entro i vincoli disponibili.
- Stati composti da comportamenti e politiche implementate, quando esistono.
- Assegnazioni alle unità e scenari per provarli.

Il primo contrattacco, furto di risorse o reindirizzamento del danno richiede
nuova semantica nel motore. Procedura: regola → primitiva Python e test →
parametri e validazione → supporto nell'editor → nuove definizioni create in GUI.
Non inserire codice Python, `eval` o formule libere nei file di contenuto.

## Validazione su due livelli

**Alla creazione/caricamento:** ID unici, riferimenti esistenti, numeri ammessi,
effetti conosciuti, destinatari compatibili con l'area, politiche supportate.
Per esempio una skill che seleziona una cella non può curare “l'unità bersaglio”
senza una regola esplicita che ricavi i destinatari da quella cella.

**All'uso:** attore valido e di turno, abilità posseduta, disponibilità/costi,
bersaglio valido, portata e condizioni sullo stato corrente. Disabilitare un
pulsante non sostituisce questa verifica nel motore.

## File delle abilità

**Concordato e implementato il 25 settembre 2026 (schema 1)** in
`src/content/skill_files.py`; casi di prova in `tests/content/test_skill_files.py`.

### Un file per abilità

Ogni abilità è un file JSON, sul modello delle Resource di Godot (un file `.tres`
per istanza). Due cartelle, come `res://` e `user://` in Godot:

| Cartella | Contenuto | Versionata |
|---|---|---|
| `content/skills/` | Abilità curate del progetto | Sì |
| `user/skills/` | Abilità create o modificate dall'editor | No (`.gitignore`) |

Il catalogo di una battaglia è l'unione delle due cartelle. L'editor scrive solo
in `user/skills/`: modificare un'abilità di `content/` significa salvarne una copia
con un nuovo `id`.

Ogni partita conserva le definizioni con cui è iniziata. Salvare una modifica
aggiorna il catalogo per una nuova prova; il comando “Prova” crea una nuova
battaglia con quel contenuto.

### Struttura

`content/skills/heal_half.json`:

```json
{
  "schema": 1,
  "id": "heal_half",
  "name": "Heal",
  "max_distance": 10,
  "effects": [
    {"on": {"type": "units", "side": ["self", "ally", "enemy"]}, "effect": {"type": "heal", "max_hp_percent": 50}}
  ]
}
```

Una skill risponde a tre domande, ciascuna in un posto solo:

- **dove si mira** (`max_distance`): la **mira** è una cella entro quella
  distanza da chi usa la skill;
- **quali celle copre** (`area`): l'area attorno alla mira;
- **cosa fa e a chi**: ogni voce di `effects` unisce un `effect` (cosa fa,
  lo stesso oggetto dei periodici degli stati e delle zone) e un `on` (chi lo
  riceve, i suoi **destinatari**).

| Campo | Tipo | Regola |
|---|---|---|
| `schema` | intero | Versione del formato; oggi solo `1` |
| `id` | stringa | Solo `a-z`, `0-9` e `_`; uguale al nome del file senza `.json`; unico nel catalogo |
| `name` | stringa | Nome visibile, non vuoto; può cambiare senza rompere riferimenti |
| `description` | stringa | Facoltativo, `""` se assente. Testo libero per chi legge o modifica la skill; le regole lo ignorano |
| `max_distance` | intero | ≥ 0; distanza Manhattan massima tra chi usa la skill e la mira; `0` solo la propria cella |
| `area` | oggetto | Facoltativo, solo la cella mirata se assente; vedi *Area* |
| `effects` | lista | Almeno una voce `{"on": …, "effect": …}`, applicate in ordine; almeno una non deve andare a `user` |
| `cost_ap` | intero | Facoltativo, `0` se assente. ≥ 0; punti azione spesi a ogni uso, che l'unità deve avere |

Ogni oggetto che può avere più varianti ha un campo `"type"`, anche quando oggi
ne esiste una sola. I valori di `"type"` sono nomi stabili del formato, non i
nomi delle classi Python; la corrispondenza è una tabella esplicita nel codice.

### Tipi supportati

| `"type"` | Dove | Classe | Campi |
|---|---|---|---|
| `units` | `on` | `UnitsInArea` | Le unità dell'area che rispettano il filtro. `side`: lista non vuota, senza ripetizioni, di `self`, `ally` (stessa squadra, escluso chi usa la skill), `enemy`; salvata in quest'ordine. `requires_alive`: booleano, predefinito `true`; con `false` include le unità KO |
| `user` | `on` | `SkillUser` | Chi usa la skill, **una volta sola**, dovunque sia mirata e qualunque sia l'area |
| `cells` | `on` | `CellsInArea` | Le celle dell'area che non sono ostacoli, chiunque ci stia sopra; solo per gli effetti di cella |
| `damage` | `effect` | `DamageDef` | `power`: intero ≥ 0, percentuale dell'ATTACK di chi usa la skill. `element`: facoltativo, `physical` se assente; vedi *Elementi* |
| `max_hp_damage` | `effect` | `MaxHpDamageDef` | `max_hp_percent`: intero tra 0 e 100, percentuale degli HP massimi del bersaglio. `element`: come per `damage` |
| `heal` | `effect` | `HealDef` | `max_hp_percent`: intero tra 0 e 100 |
| `lose_hp` | `effect` | `LoseHpDef` | `max_hp_percent`: intero tra 0 e 100, percentuale degli HP massimi del bersaglio. **Non è danno:** nessun passo della formula, non conta come colpo (non consuma `hit_received`), ma può mandare KO. Con `on` `user` è il prezzo in HP di una skill |
| `apply_status` | `effect` | `ApplyStatusDef` | `status_id`: ID di uno stato del catalogo, vedi [Stati](statuses.md); `turns`: obbligatorio, intero ≥ 1 o `null` per nessun limite. Riapplicato tiene la durata maggiore |
| `remove_status` | `effect` | `RemoveStatusDef` | `status_id`: ID di uno stato del catalogo; lo toglie al bersaglio se ce l'ha, altrimenti non fa nulla |
| `create_zone` | `effect` | `CreateZoneDef` | `zone_id`: ID di una [zona](zones.md) del catalogo; `turns`: obbligatorio, intero ≥ 1 o `null` per nessun limite. **Effetto di cella:** vuole `on` `cells`, e `cells` accetta solo effetti di cella; solo nelle skill |
| `gain_ap` | `effect` | `GainAPDef` | `amount`: intero ≥ 0, punti azione dati al bersaglio, senza superare il suo `max_ap` |

### Destinatari

Esempio: `[{"on": {"type": "user"}, "effect": {"type": "lose_hp", "max_hp_percent": 20}},
{"on": {"type": "units", "side": ["enemy"]}, "effect": {"type": "damage", "power": 300}}]`
costa il 20% degli HP massimi e colpisce i nemici nell'area. Effetti diversi
possono andare a unità diverse: danno ai nemici e cura agli alleati nella
stessa area, oppure una cura con `requires_alive: false` che raggiunge anche
i KO.

- Gli effetti si applicano nell'ordine del file, ciascuno a tutti i suoi
  destinatari prima del successivo: un prezzo messo per primo si paga prima
  del colpo. I destinatari si calcolano tutti prima di applicare il primo
  effetto.
- Se un effetto `user` manda KO chi usa la skill, gli effetti successivi si
  applicano comunque; il turno finisce dopo, con le conseguenze della catena.
- **Mire valide:** una cella entro `max_distance` è una mira valida se almeno
  un effetto vi ha un destinatario: un'unità selezionata per `units`, una
  cella che non è un ostacolo per `cells`. Gli effetti `user` non contano: una
  skill che agisce solo su chi la usa si scrive con `max_distance: 0` e
  `on: {"type": "units", "side": ["self"]}`.
- Una skill ad area con `self` in `side` e un effetto `user` colpisce chi la
  usa due volte.
- Solo nelle skill: i periodici degli stati vanno a chi porta lo stato, gli
  effetti delle zone all'unità sulla cella, e i loro file non hanno `on`.

### Elementi

Ogni effetto di danno ha un `element`: `physical`, `fire`, `ice`, `lightning`,
`wind`. L'elemento decide come il danno viene ridotto:

- `physical`: dalla `defence` del bersaglio, sottratta solo ai colpi diretti;
  nessuna resistenza;
- gli altri: dalla resistenza del bersaglio a quell'elemento
  (`fire_resistance`, …), una percentuale tolta al danno, diretto o indiretto;
  la `defence` non conta. Resistenza tra −100 e 100: `50` dimezza, `−50`
  aumenta della metà, `100` annulla il danno, che però resta al minimo di 1 e
  conta come colpo (consuma `hit_received`).

Esempio: `power` 250, ATTACK 20, resistenza al fuoco 50 → base 50, elemento
25, poi il moltiplicatore globale.

### Area

L'area sono le celle attorno alla mira in cui gli effetti cercano i loro
destinatari. Il fuoco amico dipende dal `side` di ciascun effetto: con `self`,
chi usa la skill è colpito dalla propria area; le zone create invece colpiscono
chiunque stia sulla cella.

| `area.shape` | `area.radius` | Celle colpite |
|---|---|---|
| `point` (predefinita) | 0 (predefinito) | Solo la cella mirata: la skill "su unità" |
| `ball` | ≥ 1 | Le celle entro `radius` passi (distanza Manhattan): un rombo |
| `cross` | ≥ 1 | Le celle nella stessa riga o colonna, fino a `radius` passi, **esclusa la cella mirata**: con `max_distance` 0 non colpisce chi usa la skill |

Le celle fuori dalla board sono escluse; gli ostacoli no (non bloccano le
skill). I destinatari sono ordinati per distanza dalla cella mirata, poi per
riga e colonna. Esempio, `content/skills/blast.json`:

```json
"max_distance": 4,
"area": {"shape": "ball", "radius": 1},
"effects": [
  {"on": {"type": "units", "side": ["self", "ally", "enemy"]}, "effect": {"type": "damage", "power": 150}}
]
```

Un nuovo tipo di effetto o di destinatari aggiunge una riga a questa tabella: i file
esistenti restano validi.

### Compatibilità

- La scrittura salva sempre tutti i campi, anche quelli con valore predefinito.
- La lettura accetta l'assenza solo dei campi con valore predefinito.
- Un campo nuovo con valore predefinito non cambia `schema`: i file vecchi
  restano validi.
- Rinominare un campo, un `"type"` o un valore (per esempio un `side`), o cambiarne
  il significato, richiede `schema` successivo e una migrazione esplicita. Una
  vecchia prova non deve essere reinterpretata silenziosamente.

### Errori

Ogni errore indica file, campo e motivo; i valori sono mostrati come nel file.
Per esempio:

```text
user/skills/fire.json: effects[0].power: Input should be a valid integer, found true
user/skills/burn.json: effects[0]: Input tag 'burn' found using 'type' does not match any of the expected tags: 'damage', 'heal'
user/skills/heal_x.json: effects[0]: max_hp_percent must be in [0, 100], got 150
```

I primi due messaggi vengono dalla validazione del formato (pydantic); il terzo
dalla validazione di `HealDef`, riferito all'oggetto che la contiene.

Nel laboratorio i file validi vengono caricati e gli errori elencati; nei test e
negli scenari un file non valido fa fallire il caricamento.

| Caso | Esito |
|---|---|
| JSON non leggibile | Errore con riga e colonna |
| `schema` mancante o diverso da `1` | Errore: versione non supportata |
| `id` diverso dal nome del file | Errore |
| Stesso `id` in due file, anche tra `content/` e `user/` | Errore su entrambi i file |
| `"type"` sconosciuto | Errore con l'elenco dei tipi ammessi |
| Campo obbligatorio mancante | Errore |
| Campo sconosciuto (per esempio `max_distnce`) | Errore, per intercettare i refusi |
| Tipo JSON sbagliato (`"3"` o `true` al posto di un intero) | Errore |
| Valore fuori intervallo | Errore con il messaggio della validazione della classe |
| `effects` vuota | Errore |
| File senza estensione `.json` | Ignorato |

`true` va rifiutato dove serve un intero: in Python `bool` è una sottoclasse di
`int`. La modalità rigida di pydantic (`strict=True`) lo rifiuta, insieme alle
stringhe numeriche come `"3"`.

### Codice

La lettura e la scrittura stanno fuori dalle regole, nel pacchetto `src/content/`,
insieme agli scenari. Il motore riceve `SkillDef` già costruite e non conosce i
file.

Il formato è descritto da modelli pydantic (`SkillFile`, `TargetingFile`, `AreaFile`,
`DamageFile`, `HealFile`), separati dalle classi del motore: così un rename in
Python non cambia i file salvati. Ogni modello converte da e verso la sua classe
(`to_def`, `from_def`). Campi sconosciuti e conversioni implicite sono rifiutati
(`extra="forbid"`, `strict=True`); gli effetti sono un'unione discriminata sul
campo `"type"`. Funzioni:

- `load_skill(path) -> SkillDef`, che solleva `ContentFileError` (in `files.py`) con file e campo;
- `save_skill(skill, directory)`, che scrive `<id>.json` con tutti i campi;
- `load_skill_catalog(directories) -> (skills, errors)`, che raccoglie gli errori
  invece di fermarsi al primo (per il laboratorio);
- `load_skill_catalog_or_raise(directories)`, che solleva un `ExceptionGroup` con tutti
  gli errori (per scenari e test).

Aggiungere un tipo di effetto significa scrivere il suo modello con `to_def`,
aggiungerlo all'unione `EffectFile` e aggiungere il caso corrispondente in
`_effect_file` per la scrittura.

Gli stessi file potranno essere letti dalla versione Godot (`JSON.parse_string`)
e usati come casi di prova del porting.

## Prima verifica end-to-end

Creare Cura, assegnarla a Pippo, ferire Pluto nello scenario, usarla, leggere
recupero effettivo e consumo dell'azione. Salvare una variante con altro valore,
riavviare lo stesso scenario e osservare la differenza. Ricaricare il file deve
preservare definizione e assegnazione; un file invalido deve spiegare l'errore.
