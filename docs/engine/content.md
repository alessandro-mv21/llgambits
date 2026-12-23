# Contenuti, replay e fine della battaglia

Parte della specifica del motore ([indice della revisione](coverage.md)).
**Decisa il 10 dicembre 2026**.

Implemented in `src/engine/`: see the [code map](code-map.md#content-replay-and-end-of-the-battle).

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

### Where a unit's values come from

A unit of a scenario gets each value from a stack of layers; the topmost layer
that gives the value wins. From the bottom: the resources every unit has
(`all_units`), the unit model, the scenario unit. `explain_unit` returns the
merged unit together with the layer of each value, from one single walk over
the layers: the values and their sources cannot disagree, and the merge that a
battle uses (`merge_unit`, `resolve_unit`) is that same walk.

Rules, independent of the language:

- **Statistics** are merged one by one. A statistic the model writes comes
  from `model`; one the scenario writes replaces it and comes from `scenario`.
  A statistic that neither writes takes the default of `Stats` and is
  `default` (`jump` 2, `crit_chance` 10, `movement_range` none, which a grid
  then refuses). `max_hp`, `attack`, `defence` and `speed` have no default: a
  unit without a model has to write them.
- **Resistances** are merged element by element, so a scenario that lists
  `fire` keeps the other elements of the model. Only elements some layer lists
  have a source; the others count as 0 and have none.
- **Skills and passives** are lists taken whole: the scenario's list replaces
  that of the model, it does not add to it. A model whose list is empty gives
  nothing (files do not write empty lists), so a unit whose model and scenario
  give no skills has an empty list, from `default`; a scenario that writes `[]`
  does give a list, and empties that of the model.
- **Resources** are merged one by one and, for each, field by field (`max`,
  `start`, `per_turn`). A resource with `all_units` is there from the first
  layer, with the amounts it is defined with: those fields are `every_unit`
  until the model or the scenario replaces them. A resource that only the model
  or the scenario lists has the amounts it is defined with for the fields
  nobody replaces: those are `default`.
- **Name**: the scenario's, else the model's, else the id of the unit
  (`default`).
- **`hp`, `facing`**: `scenario` if it writes them, else `default` (the unit
  starts unhurt; it faces the nearest enemy). **`readiness`, `boss`**: they
  always have a value, so they are `scenario` only when it differs from the
  default (0, false), else `default`.
- An unknown unit model, or statistics that cannot be built, give no unit and
  no sources, only the problems. Other problems (`hp` above `max_hp`, a
  resource whose `start` is above its `max`) leave the unit and its sources in
  place, next to the problem.

Example: the model `goblin` has `max_hp` 60, `attack` 12, `defence` 3,
`speed` 90, `movement_range` 4, resistance `fire` -20, the skill `hit` and the
resource `rage` (`max` 8, defined with `start` 1 and `per_turn` 2); the
resource `ap` (`max` 10, `start` 3, `per_turn` 1) is on every unit. The scenario
unit `goblin_2` uses the model and writes `max_hp` 80, resistance `ice` 30 and
`rage.start` 4. The unit has:

| Value | Result | Source |
|---|---|---|
| `stats.max_hp` | 80 | `scenario`: it replaces the 60 of the model |
| `stats.attack` | 12 | `model` |
| `stats.jump` | 2 | `default`: no layer writes it |
| `stats.resistances.fire` | -20 | `model` |
| `stats.resistances.ice` | 30 | `scenario` |
| `skills` | `["hit"]` | `model`: the scenario gives no list |
| `resources.ap.max` | 10 | `every_unit`: nobody replaces it |
| `resources.rage.start` | 4 | `scenario` |
| `resources.rage.max` | 8 | `model` |
| `resources.rage.per_turn` | 2 | `default`: the amount `rage` is defined with |
| `name` | Goblin | `model` |
| `hp` | unhurt, 80 | `default` |
| `readiness`, `boss` | 0, false | `default` |
| `facing` | toward the nearest enemy | `default` |

The sources are the keys `name`, `stats.<stat>`, `stats.resistances.<element>`,
`skills`, `passives`, `resources.<id>.max`, `.start` and `.per_turn`, `hp`,
`readiness`, `facing` and `boss`; their values are `scenario`, `model`,
`every_unit` and `default`. Pinned: `content/test_units.py`.

## File e cataloghi

- Un file JSON per elemento, con il nome uguale all'id; gli id usano lettere
  minuscole, cifre e `_`.
- Una cartella per tipo, dentro la cartella `content/` di un progetto
  (l'esempio è `examples/sampler/`). Il catalogo è l'unione delle radici
  lette; lo stesso id in due radici è un errore.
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

**Strict types.** A file is read with strict types: where an integer is
expected, `"80"`, `true` and `100.0` are load errors (at the field, for
example `units/goblin.json: stats.max_hp`), and so is `1` where a boolean is
expected. Cells are still written as arrays and elements, teams and the like
as strings. Definitions built in code are not affected.

**Rules added to the checks across files.**
- `apply_status` with more `charges` than the status holds is refused at
  `charges`: `status "shield" holds at most 3 charges` (3 loads, 4 does not).
- In a skill entry with `to: cells` or `to: user`, writing `sides` or `alive`
  is refused, even with their default values: `sides is only for to=units`,
  `alive is only for to=units`.
- `enter` of a unit that is not in the reserve of the scenario is refused at
  `unit`: `unit "b" is not in the reserve of scenario "test"`.

**Sources.** A status or a zone has a source when a unit gives or creates it.
It has none when it comes from the direction, from a zone of the board, or from
a status or a zone that itself has none. What such a status or zone does is
checked accordingly: `damage` by `power` is a load error, since it needs the
attack of a source. A zone without a source has no "I" either, so `use_skill`,
`hit_dealt`, `hit_taken`, sides and relations are refused in it too; a status
keeps its bearer and may use them. A status or a zone that a scenario applies
or creates both ways is checked both ways; only naming it (`has_status`,
`remove_status`) is neither. For example, a
poison whose reaction deals damage by `power` loads if only skills apply it, and
is refused as soon as the direction applies it too:
`statuses/poison.json: reactions[0].effects[0].effect.power: power needs a
source, and a status applied without a source has none`.

Ogni errore ha file, percorso del campo e motivo, così il laboratorio lo
mostra sul campo giusto:

```
content/skills/fireball.json: area.radius: a ball area needs radius >= 1
content/scenarios/zeirchele.json: units[2].skills[1]: unknown skill "holy_swrod"
content/scenarios/froggit.json: direction[0].condition: "allies" needs a bearer
```

The path of a field names only what is written in the file. The tags that the
loader uses to choose a member of a union (which kind of condition, of effect, of
trigger) never appear: a misspelt field of an effect reads
`effects[0].effect.powr`, not the name of the model it was checked against.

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

**What the implementation adds.** Commands are saved in full, defaulted fields
included (`"facing": null`, `"target": null`); the content is written as the
files are, without the fields left at their defaults. Playing a replay again
stops at the first difference and says where: at the start (no command index), at
a command whose events differ, or at a command that the rules now refuse
(`illegal: ` and the reason). Only the fingerprints are compared; the recorded
outcome is not checked on its own.

**On another catalog.** `check_replay(replay, catalog)` plays the replay on
the definitions of a catalog instead of its own copy: the scenario is looked up
in the catalog by the id it has in the replay (`replay_scenario`), and the seed
and the commands are the recorded ones. If the catalog has no such scenario the
check fails with `unknown scenario: <id>`. No divergence means that the battle,
played on the current contents, still goes as it was recorded. A divergence
tells that the contents changed in a way that matters to that battle, and where
the change first shows: at the start (no command index), at a command whose
events differ, or at a command that the rules now refuse. A change that the
battle never reaches (a skill nobody uses, a number never rolled) does not
show. The catalog comes from `catalog_of(content)` (the replay's own `content`,
or a copy of it with some definitions edited), or from loading the files.

The copy of the contents holds every definition that the scenario refers to,
directly or through another one, also those that the battle can never use: a
skill that is only named (by the filter of a trigger, by the condition about a
hit, or by `take_skill`) with all that it names, and the lists of a unit model
that the scenario replaces. Loading a replay checks them as it checks files. A
replay edited by hand whose content has lost its shape (a kind missing, a value
that is not a list, a document without an `id`) is refused with content errors.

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

### Schemas for tools

`schema_for(kind)` (or `cli schema KIND`) gives more than the types: it carries
what a form needs to help whoever fills it. All of it comes from the models, so
it cannot drift from the code.

- **`description`.** An object has the first paragraph of the docstring of its
  model; a property has its entry in the `Attributes:` section of the model
  that declares the field, or of a base class (`id` of every content comes from
  `ContentDef`). The entry of `if_` documents `if`: entries are by Python name.
- **`x-refers-to`.** On a property that holds an id, a list of ids or a map
  keyed by ids that name something, it says what. The value is a kind of
  content (`elements`, `resources`, `statuses`, `passives`, `skills`, `zones`,
  `units`, `scenarios`), or `who` (a unit by id or by role: `bearer`, `other`,
  `cause`, `subject`), `unit` (a unit of the scenario by id), `variables` and
  `objectives` (of the scenario), or `stats` (a statistic name,
  `resistance.<element id>` included). It agrees with `Ref.kind` of
  `content/refs.py`, the walk that validation uses, except that the element of a
  modifier of `resistance.<element id>` is `stats` here, because the property
  holds the whole name.
- **Free ids.** The ids that name nothing are not annotated: the `id` of a
  content, of a unit or an objective of a scenario, the names of the variables,
  the `group` of a status, the `reason` of an exit and of a trigger, the `id` of
  a dialogue. `FREE_IDS` in `content/schema.py` lists them, and a test fails for
  an id property that is neither annotated nor free.
- **`x-unit`.** On a number (or a list or map of numbers, where it is the unit
  of the values) with a unit: `percent` (`power`, `chance`, `*_percent`,
  `*_chance`, `outgoing_damage`, `incoming_damage`, `resistances`), `cells`
  (`radius`, `max_distance`, `vertical`, `vertical_range`, `movement_range`,
  `jump`) or `turns` (`turns`, `turn_limit`). A boolean named `percent` has no
  unit.

A schema still says less than the engine checks: which fields a trigger can
filter on for an event is not in it. `EVENT_FILTERS` in `defs/reactions.py` is
that table, for each event a trigger can listen to: `role`, `cause` and
`subject` where the event has a cause or a subject; `skill`, `status`,
`resource` and `reason` where its data (or its hit) has them; `recipient` only
for `skill_used` and `outcome` only for `hit_concluded`. It is documentation for
form builders and ports: the validators keep their own checks, and a filter that
is not listed for an event never matches it.

### Sentences

`content/sentences.py` says what a definition does in plain English, so an editor
can show it beside the fields and `cli describe KIND ID` can print it. It never
needs a battle, only the definition and a way to name what it mentions. Where
`describe.py` narrates what happened, this says what is written. It is the
specification of a text, not of the engine: a port needs it only if its editor
shows sentences.

- **Names.** A `Namer` turns `(kind, id)` into a display name: the `name` of a
  content (`catalog_namer`), the id for what it cannot name, and for the unit
  words `the bearer`, `the other`, `the cause`, `the subject`. `with_units`
  wraps a namer so the units of a scenario, reserve included, are called by their
  name, or their model's, or their id.
- **Wording.** Present tense; one sentence per entry, ending with a period;
  names, never ids (ids that name nothing, such as a reason or a variable, are
  written as they are); a number with its unit, the same as `x-unit` (`250% of
  attack`, `3 turns`, `10 cells`); conditions as clauses after `if` (reactions,
  effects) or `while` (modifiers); no field names.
- **What there is.** `describe_effect_entry`, `describe_reaction`,
  `describe_modifier`, `describe_cost`, `describe_objective`, `describe_unit`,
  `describe_condition` (a clause, used inside the others) and `summarize`, one
  or two sentences for any of the eight kinds.
- **Entries.** `ENTRY_LISTS` names, for each kind, the lists described entry by
  entry: `effects` and `costs` of a skill; `modifiers` and `reactions` of a
  status and a passive; `reactions` of a zone; `units`, `reserve`, `objectives`
  and `direction` of a scenario. `describe_entries(kind, data, name)` takes the
  content as written, even invalid or half-edited, and gives the sentence of
  each entry by its path (`effects[0]`). An entry is validated on its own, as a
  file is (strictly), and has no sentence (`None`) if it fails; a missing or
  non-list field has no entries. It never raises on bad data.

Examples, from the example project:

| Definition | Sentence |
|---|---|
| status `poison`, reaction | When its turn starts, the bearer loses 5% of its maximum HP. |
| passive `at_deaths_door`, modifier | Outgoing damage ×150% while the bearer's HP is below 10%. |
| passive `healing_fire`, reaction | When it deals a hit, if the other has Burn, heals the bearer by 25% of its maximum HP, at most once per turn. |
| resource `ap` | Up to 10, starts at 3, +1 each turn. Every unit has it. |
| skill `fireball` | Deals Fire damage at 250% of attack to an enemy within 10 cells. |

Edge cases: a modifier of `mul` is written `×150%`, one of `add` with its sign
(`Attack +10`, `Movement range +1 cell`); a quantity read as a percentage is
compared with a `%` (`the bearer's HP is below 10%`). An empty `all` reads
`always` and an empty `any` `never`; a group inside a group, and a negation, are
put in parentheses so `and` and `or` never mix. The reach of a skill (`within 10
cells`) ends its first sentence; costs, charging and the shape of the area come
in a second one (`It costs 2 AP.`). A skill with `max_distance` 0 says no reach.

### Writing files

`content/writing.py` is how a content goes back to a file. Every save goes
through `format_document(kind, data)`, so the same data always gives the same
text and a file changes only where its content does, whatever wrote it. A port
needs it only if it has an editor. `content_hash(text)` is the first 16 hex
digits of the SHA-256 of the UTF-8 text: the version of a file, which an editor
sends back with its changes so the server can tell that the file moved on
meanwhile.

- **Valid data** is written from its definition, not as it came: the keys are
  those of the files (`if`, `not`, `from`), in the order of the fields of the
  model, which is the order of its schema (`format`, `id`, `name`, then the
  rest; the `effect` of an entry before its `sides` or `to`; a field of a base
  model before those of the model that extends it) with one exception: `type`
  comes first in every object that has it, so an effect that inherits
  `resource` and `amount` is `{"type": "gain_resource", "resource": "ap",
  "amount": 1}`, not the order of the model; a field equal to its default is
  left out. `format`, `id`, `name` and every field without a default
  are always there, and so is whatever a union needs to tell its member: `type`
  of an effect, `quantity` of a quantity and the key of a condition (`all`,
  `has_status`, `hit`...) have no default, so leaving out defaults can never
  make a document ambiguous. A port that writes files has to keep that: a field
  that picks the member of a union is never defaulted.
- **Invalid data** is written as it is, keys in the order given (`type` is not
  moved), so half-edited work can be saved. It is never a reason to fail, with
  one exception: `NaN` and `Infinity` are not JSON, but Python's `json.loads`
  reads them, so a request can carry them; they raise `ValueError` (`not JSON:
  ...`) rather than be written as non-standard JSON.
- **Layout.** Two spaces per level, characters that are not ASCII as they are,
  a final newline. The document is always broken, one key per line. Any other
  object or list is written on one line (`{"a": 1}`, `[1, 2]`: `, ` between
  items, `: ` after a key) if the whole line is at most 88 characters: its
  indentation, its key and colon, its text and the comma that follows it unless
  it is the last item of its parent. If it does not fit, it is broken: its
  items go one per line, one level deeper, and each decides again. Empty
  containers are `{}` and `[]`; a string is never split, however long.

Example, a skill with a long first entry:

```json
{
  "format": 2,
  "id": "fireball",
  "name": "Fireball",
  "max_distance": 10,
  "effects": [
    {"effect": {"type": "damage", "power": 250, "element": "fire"}, "sides": ["enemy"]}
  ]
}
```

The entry is 87 characters with its indentation, so it stays on one line; the
list that holds it would be 98 with its key, so it is broken. An entry that does
not fit is broken in turn, `"effect"` on a line of its own.

Edge cases: a comma can decide. A list that is 88 characters with its
indentation and key is on one line if it is the last item of its object and
broken if something follows, since its line is then 89. Defaults are compared by
value, so `"percent": false` and `"chance": null` disappear when they are the
default and stay when they are not (`"percent": true` is written). A document
with an unknown key, a wrong type or a missing field is invalid whole: the
layout rule applies to it all the same, but nothing is reordered or dropped.

#### Renaming what is named

`rename_references(kind, data, renamed_kind, old, new)` in `content/refs.py`
rewrites a document so that what named the content `renamed_kind`/`old` names
`new`. It needs the document to validate (`ValueError("cannot read <kind>")`
otherwise): the references are found with the same walk as validation
(`walk_content`, `walk_scenario`, `node_refs`), whose `Ref.field` paths say
where each id sits. The raw data is then edited at those paths, on a copy, so
key order and layout stay as the document had them; `format_document` is what
puts it in the stable form afterwards. It gives None if nothing changes.

An id can sit in four ways: as a string value (`"status": "burn"`), as an item
of a list (`"skills": ["attack", "burn_touch"]`), as a key of a map (the
resources of a unit, its resistances: the key is renamed and keeps its place),
and inside `resistance.<id>`, the statistic of a modifier. The `physical`
element is not a content and never renamed. The units a scenario defines, and
the roles `bearer`, `other`, `cause`, `subject`, are not contents: renaming a
content never touches them. The rewrite does not check that `new` is free: that
is the job of whoever renames.

Example: renaming the status `burn` to `scorch` changes `burning_mark`
(an `apply_status` effect) and `healing_fire` (a `has_status` condition) among
the documents of the example project, and nothing else.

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

### Fingerprint of the events

A port is checked against the simulator by comparing fingerprints, so this is the
one format that has to be reproduced byte for byte.

A fingerprint is the first **12 hexadecimal digits** (lowercase) of the SHA-256
of the UTF-8 bytes of the **canonical JSON** of a list of events. Each event is
an object with the six keys `kind`, `cause`, `subject`, `data`, `hit` and
`reaction` (an index in the log, or null)
([the vocabulary](events-and-reactions.md#il-vocabolario-degli-eventi)); `hit` is
null or an object with `id`, `source`, `target`, `skill`, `tags`, `direction`,
`critical`, `element`, `crit_chance` and `dodge_chance` (the last two are
integers, or null while the hit has not read them).

Canonical JSON:

- the keys of every object in order of code point;
- `,` and `:` as the only separators, no whitespace anywhere;
- cells and pairs as arrays, enumerations as their string, numbers as integers,
  `true`, `false`, `null`;
- in strings only these are escaped: `"` as `\"`, `\` as `\\`, backspace, form
  feed, line feed, carriage return and tab as `\b`, `\f`, `\n`, `\r`, `\t`, and
  every other character from U+0000 to U+001F as `\u00xx` with lowercase digits.
  Everything else is written as it is, non-ASCII included: many serializers
  escape `/`, `'`, `<` or non-ASCII by default, which changes the hash.

The list covers all the events of the log, the log-only ones too. A replay has
one fingerprint for the start of the battle and one for the events added by each
command.

Test vectors:

| Events | Fingerprint |
|---|---|
| none: `[]` | `4f53cda18c2b` |
| a step and a line of dialogue (text A) | `0f5ae3a25121` |
| the damage of a critical hit, from the reaction reported at index 3 (text B) | `d9be8c157aa7` |
| a `unit_turned` of `ramza` with `before` null, `after` `back` and `reason` `step`: the enum is its string | `0c9807e2a1d3` |
| a dialogue line whose text has `"`, `\`, line feed, tab, U+0001, U+000B and U+001F (escaped) and `'`, `/`, `<>&+`, `è`, DEL and U+2028 (written as they are) | `90a3e7e3c255` |

Text A:

```text
[{"cause":null,"data":{"from":[3,4],"to":[3,3]},"hit":null,"kind":"step","reaction":null,"subject":"ramza"},{"cause":null,"data":{"id":"intro","lines":[{"speaker":"Narratore","text":"Città","unit":null}]},"hit":null,"kind":"dialogue","reaction":null,"subject":null}]
```

Text B:

```text
[{"cause":"boss","data":{"amount":12,"element":"fire","hp":30,"immune":false,"steps":[["attack",20],["marked",40]]},"hit":{"crit_chance":100,"critical":true,"direction":"side","dodge_chance":15,"element":"fire","id":7,"skill":"slash","source":"boss","tags":["reaction"],"target":"ultima"},"kind":"damage","reaction":3,"subject":"ultima"}]
```

The vectors exercise the serialization; their values are not a battle.

### 64-bit: checked and unchecked sites

This makes the *64 bit* point above precise: not every calculation is checked.
The simulator computes with unbounded integers. It never changes a result
because of the 64-bit limit: it reports the calculation and goes on with the
exact value. A game with 64-bit integers would give another number there.

**Checked**: the products and divisors that values of the content can push beyond
the range. Each has a name, used as `where` in the `numeric_overflow` event:

| `where` | What is multiplied |
|---|---|
| `<stat> of <unit>` | value of an `add` modifier × its `per` quantity; the sum × the percentages of the `mul` modifiers; the divisor 100ⁿ |
| `damage to <unit>` | every product of a damage, hit or indirect; numerator and denominator after each reduction |
| `hit points of <unit>` | a percentage of the maximum hit points in a heal or a loss |
| `turn of <unit>` | percentage × threshold in a delay or an advance |
| `condition of <unit>` | hit points or resource × 100, and threshold × maximum, when a percentage is compared |

**Unchecked**:

| Where | Calculation |
|---|---|
| sums | a resource gain, the recovery of a turn, `add_variable`, the plain `add` modifiers of a statistic |
| timeline | readiness + speed × elapsed time, and the wait |
| grid | coordinates and movement costs |

So a sum that goes beyond the range and is then only compared, clamped or divided
by the wait is not reported.

The divisor is the one limit that does not depend on the values: ten `mul`
modifiers on a statistic, or ten reductions on one hit, make it 100¹⁰, beyond
2⁶³ − 1. The numerator can get there sooner with large values (a base of 1000
with eight `mul` 150 gives 2.6e20; 11 damage with nine reductions of 1% gives
1.0e19). A game with 64-bit integers needs wider integers for these products, or
content that avoids such stacks; the flag says when content gets there.

**When it is reported.** For calculations made inside the battle: applying an
effect and answering its events, the validation done by `execute`, the check of
the objectives, the setup and start of the battle. Questions that change nothing
(legal commands, aims, recipients, the preview of the turn order, `validate`) do
not report once the battle has started; those asked between the creation of the
battle and its start are reported by the start, with those of the setup. Each
name is written once per place, in the order of first
appearance. `numeric_overflow` is a log-only event and is part of the
fingerprint.

## Casi limite

- **Modello di unità cambiato:** cambia ogni scenario che lo usa, tranne
  dove lo scenario lo sovrascrive. I replay non cambiano: hanno la loro copia.
- **Stesso id in due radici:** errore di caricamento, con i due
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
{"format": 2, "seed": 1,
 "content": {"scenario": {"...": "..."}, "elements": [], "resources": ["..."],
             "statuses": [], "passives": ["..."], "skills": ["..."],
             "zones": [], "units": []},
 "start_fingerprint": "9b17ccc288a5",
 "commands": [
   {"command": {"type": "move", "unit": "ramza", "path": [[3, 3], [3, 2]]},
    "fingerprint": "1a7b6dc03807"},
   {"command": {"type": "skill", "unit": "ramza", "skill": "attack",
                "aim": [2, 2], "target": null},
    "fingerprint": "91e84f2732a0"},
   {"command": {"type": "end_turn", "unit": "ramza", "facing": "left"},
    "fingerprint": "0ec39fcf65f9"}
 ],
 "outcome": {"result": "victory", "reason": "objective", "turns": 17,
             "objectives": ["opponents_out"]}}
```

These are the first three commands of the 34 that
`play wiegraf --seed 1 --content tests/engine/fixtures/content` records (see
[how to run it](code-map.md#command-line)); the `"..."` stand for documents cut
here.
