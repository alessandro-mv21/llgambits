# Passive

Aggiornata il 13 ottobre 2026. **Implementato:** motore, formato dei file,
assegnazione negli scenari, scheda Passive dell'officina e ispettore
dell'arena. Nate per adattare i Pictos di Expedition 33 (battaglia del
Lampmaster); oggi sono il primo passo: solo modificatori sempre attivi.

## Cosa è una passiva

Un tratto permanente di un'unità, descritto come dati (`PassiveDef`). Lo
scenario assegna le passive a ogni unità, che le tiene per tutta la battaglia.
A differenza di uno stato, una passiva non ha durata, non viene consumata né
rimossa e resta anche dopo il KO.

Una passiva ha dei **modificatori di statistica** sempre attivi, con le stesse
regole di quelli degli stati: si combinano con loro in un unico calcolo
(prima tutte le addizioni, poi le moltiplicazioni, arrotondando una volta).
Glass Cannon (`outgoing_damage` ×125) insieme a uno stato ×130 dà ×162.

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
| `modifiers` | lista | Oggetti `{stat, op, value}` come negli [stati](statuses.md#formato-dei-file); facoltativa |

Le unità di uno scenario le elencano nel campo `passives`; vedi
[Scenari](scenarios.md).

## Prossimi passi

Dai Pictos scelti per il Lampmaster: condizioni (At Death's Door, Augmented
Attack), reazioni a eventi (Immaculate a inizio battaglia, Energising Pain,
Burning Mark, Healing Fire) e modifica del colpo in corso con un costo
(Defensive Mode).
