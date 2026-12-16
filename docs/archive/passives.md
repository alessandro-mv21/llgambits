# Passive

Aggiornata il 13 ottobre 2026. **Implementato:** motore, formato dei file,
assegnazione negli scenari, scheda Passive dell'officina e ispettore
dell'arena. Nate per adattare i Pictos di Expedition 33 (battaglia del
Lampmaster); hanno modificatori, anche condizionali, e reazioni.

## Cosa è una passiva

Un tratto permanente di un'unità, descritto come dati (`PassiveDef`). Lo
scenario assegna le passive a ogni unità, che le tiene per tutta la battaglia.
A differenza di uno stato, una passiva non ha durata, non viene consumata né
rimossa e resta anche dopo il KO.

Una passiva ha dei **modificatori di statistica** sempre attivi, con le stesse
regole di quelli degli stati: si combinano con loro in un unico calcolo
(prima tutte le addizioni, poi le moltiplicazioni, arrotondando una volta).
Glass Cannon (`outgoing_damage` ×125) insieme a uno stato ×130 dà ×162.

## Modificatori condizionali

Ogni modificatore, di una passiva o di uno stato, può avere una `condition`:
è attivo solo quando la condizione vale. Le condizioni sono **regole del
motore**, separate da quelle dei futuri gambit: il motore le valuta nel
contesto che ha (questa unità, questo colpo), non cercano nulla nello stato e
non scelgono comandi.

Una condizione guarda un **soggetto**, visto da chi porta il modificatore:

- `bearer`: chi porta la passiva o lo stato;
- `other`: l'altra unità del colpo, cioè il bersaglio quando chi porta il
  modificatore colpisce, la sorgente quando viene colpito. Serve un colpo.

| Tipo | Campi | Vale quando |
|---|---|---|
| `hp_below` | `subject`, `percent` (1–100) | HP attuali × 100 < `percent` × HP massimi effettivi |
| `has_status` | `subject`, `status_id` | il soggetto ha lo stato |
| `skill_is` | `skill_id` | il colpo viene da quella skill; serve un colpo |

**Dove si valutano.** Il calcolo del danno legge ogni statistica (attacco,
difesa, resistenza, critico, moltiplicatori) con il contesto del colpo: valgono
tutte le condizioni. Fuori da un colpo, per esempio nell'ispettore, valgono solo
quelle che non hanno bisogno di un colpo; le altre contano come false. Così At
Death's Door si vede nelle statistiche, Augmented Attack solo nel danno. Il
danno indiretto (veleno, zone) non ha skill: `skill_is` è falsa, `other` è chi
ha applicato lo stato o creato la zona, se c'è.

**Limite.** Un modificatore di `max_hp` non può avere condizioni: `hp_below`
legge gli HP massimi, che non devono dipendere a loro volta da una condizione.

Esempio, `content/passives/at_deaths_door.json`:

```json
{
  "schema": 1,
  "id": "at_deaths_door",
  "name": "At Death's Door",
  "modifiers": [
    {
      "stat": "outgoing_damage", "op": "multiply", "value": 150,
      "condition": {"type": "hp_below", "subject": "bearer", "percent": 10}
    }
  ]
}
```

## Reazioni

Una reazione applica degli effetti quando succede qualcosa a chi porta la
passiva. Ha:

- `trigger`: `battle_start` (inizio battaglia, prima del primo turno),
  `hit_dealt` (chi la porta infligge un colpo diretto; l'altra unità è il
  bersaglio), `hit_received` (chi la porta riceve un colpo diretto; l'altra
  unità è chi colpisce);
- `condition` facoltativa, con le stesse condizioni dei modificatori;
- `effects`: almeno uno, ognuno con un destinatario `to` (`bearer` o `other`)
  e un `effect` del formato delle skill, senza effetti sulle celle;
- `once_per_turn`: se vero, scatta al massimo una volta per turno, di
  chiunque sia il turno.

**Regole.**

- Un'unità KO non reagisce. Una reazione a `battle_start` non può avere effetti
  su `other`: non c'è un colpo.
- Nei colpi, le reazioni scattano **dopo il danno e prima che il colpo consumi
  gli stati**: le condizioni vedono gli stati com'erano quando il colpo è
  arrivato. Burning Mark vede quindi il Marchio che lo stesso colpo consuma.
- Prima reagisce chi colpisce, poi chi è colpito; gli effetti seguono il KO del
  bersaglio, se c'è.
- Gli effetti di una reazione sono **indiretti**, con chi porta la passiva come
  fonte: il danno che infliggono non è un colpo, quindi non fa scattare altre
  reazioni e non consuma stati. Niente catene di reazioni.
- Il danno indiretto (veleno, zone) non fa scattare `hit_dealt` né
  `hit_received`.
- Ogni reazione che scatta emette un `ReactionFiredEvent`, seguito dai suoi
  effetti.

Esempio, `content/passives/healing_fire.json`:

```json
{
  "schema": 1,
  "id": "healing_fire",
  "name": "Healing Fire",
  "reactions": [
    {
      "trigger": "hit_dealt",
      "condition": {"type": "has_status", "subject": "other", "status_id": "burn"},
      "effects": [
        {"to": "bearer", "effect": {"type": "heal", "max_hp_percent": 25}}
      ],
      "once_per_turn": true
    }
  ]
}
```

Immaculate è una reazione a `battle_start` che applica a chi la porta lo stato
`immaculate` (×130 ai danni, consumato dal primo colpo ricevuto).

## Altre regole

Se una passiva abbassa `max_hp` sotto gli HP iniziali dell'unità, la battaglia
parte con gli HP abbassati al nuovo massimo.

Il limite di passive per unità (in Expedition 33, tre Pictos) non è una regola
del motore: lo decide chi scrive lo scenario.

## Formato dei file

Un file JSON per passiva: `content/passives/<id>.json` (progetto, versionato)
e `user/passives/<id>.json` (editor, ignorato da git), come per gli stati.

Esempio, `content/passives/glass_cannon.json`:

```json
{
  "schema": 1,
  "id": "glass_cannon",
  "name": "Glass Cannon",
  "description": "Expedition 33: deal 25% more damage, but take 25% more damage.",
  "modifiers": [
    {"stat": "outgoing_damage", "op": "multiply", "value": 125},
    {"stat": "incoming_damage", "op": "multiply", "value": 125}
  ]
}
```

| Campo | Tipo | Regola |
|---|---|---|
| `schema` | intero | Versione del formato; oggi solo `1` |
| `id` | stringa | Solo `a-z`, `0-9` e `_`; uguale al nome del file senza `.json` |
| `name` | stringa | Nome visibile, non vuoto |
| `description` | stringa | Facoltativo, `""` se assente; testo libero |
| `modifiers` | lista | Oggetti `{stat, op, value, condition}` come negli [stati](statuses.md#formato-dei-file); facoltativa |
| `reactions` | lista | Oggetti `{trigger, condition, effects, once_per_turn}`; `condition` e `once_per_turn` facoltativi; facoltativa |

Le unità di uno scenario le elencano nel campo `passives`; vedi
[Scenari](scenarios.md).

## Prossimi passi

Dai Pictos scelti per il Lampmaster manca la modifica del colpo in corso con
un costo (Defensive Mode). Le reazioni potrebbero poi passare anche agli stati,
come in Baldur's Gate 3.
