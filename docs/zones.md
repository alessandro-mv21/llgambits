# Zone

Aggiornata il 6 ottobre 2026. **Implementato (Z1-Z3):** definizione, zone
nello scenario, durata, effetti su chi inizia il turno sulla cella e su chi ci
entra, costo di movimento, formato dei file, scheda Zones, pennello
nell'editor degli scenari e visualizzazione in Battle e nella CLI. **Non
ancora fatta:** la creazione da skill (Z4). Le decisioni sono in [roadmap](roadmap.md), sezione
*Decisioni per 2.5*.

## Cosa è una zona

Effetti legati a una cella della board, descritti come dati (`ZoneDef`), per
esempio fuoco o fango. Una cella ha al massimo una zona, mai su un ostacolo;
un'unità può starci sopra.

- **`on_stay`:** effetti applicati, in ordine, a chi **inizia il turno** sulla
  cella. Usano gli stessi oggetti effetto delle skill e sono indiretti, come i
  periodici degli stati: niente difesa, niente consumo `hit_*`.
- **`on_enter`:** effetti su chi entra nella cella, a ogni passo del percorso,
  destinazione compresa: attraversare tre celle di fuoco vuol dire tre colpi.
  Gli effetti di un passo si applicano prima del passo successivo; se l'unità
  va KO si ferma su quella cella, e nel proprio turno il turno finisce. La
  cella di partenza non conta.
- **`turns`:** durata in turni **di tutti**: a ogni inizio turno, di qualunque
  unità, ogni zona con un limite perde un turno e sparisce a 0
  (`ZoneRemovedEvent`). Una zona da 3 turni messa prima del primo turno agisce
  nei turni 1 e 2 e sparisce all'inizio del turno 3. Senza `turns` dura tutta
  la battaglia.
- **`move_cost`:** movimento speso per entrare nella cella (1 senza zona). Un
  percorso costa la somma delle celle in cui entra, partenza esclusa, e deve
  costare al massimo `movement_range`. Destinazioni raggiungibili e percorso
  proposto sono i più economici (Dijkstra); a parità di costo vince il
  percorso trovato prima, come per gli ostacoli. Con `movement_range` 3, una
  cella di fango da 3 si raggiunge ma ci si ferma lì.

**Inizio turno di un'unità**, in ordine: le zone perdono un turno (quelle che
scadono non agiscono più), l'unità recupera gli AP, agiscono e scalano i suoi
stati, poi agisce la zona sotto di lei. Uno stato messo dalla zona inizia così
con tutti i suoi turni.

**Fonte.** Gli effetti di una zona hanno come fonte chi l'ha creata. Le zone
dello scenario **non hanno fonte**: negli eventi compare *The terrain*, e non
possono avere effetti che richiedono una fonte, cioè `damage` (usa l'ATTACK di
chi colpisce) e `apply_status` di uno stato con `damage` tra i periodici, anche
attraverso altri stati. `max_hp_damage`, `heal`, `gain_ap` e gli stati senza
danno da ATTACK vanno bene.

## Formato dei file

Un file JSON per zona: `content/zones/<id>.json` (progetto, versionato) e
`user/zones/<id>.json` (editor, ignorato da git), come per stati e skill.

```json
{
  "schema": 1,
  "id": "fire",
  "name": "Fire",
  "on_enter": [],
  "on_stay": [{"type": "max_hp_damage", "max_hp_percent": 10}],
  "turns": 3,
  "move_cost": 1
}
```

| Campo | Tipo | Regola |
|---|---|---|
| `schema`, `id`, `name` | | Come per stati e skill |
| `on_enter`, `on_stay` | lista di effetti | Facoltativi, `[]` se assenti; gli oggetti effetto delle [skill](skills.md) |
| `turns` | intero o `null` | Facoltativo; ≥ 1, oppure `null` (o assente) per nessun limite |
| `move_cost` | intero | Facoltativo, `1` se assente; ≥ 1 |

Gli effetti che nominano uno stato devono nominarne uno del catalogo, come per
skill e stati: altrimenti la zona è esclusa dal catalogo, con l'errore sul
campo (`on_stay[0].status_id: unknown status 'ghost'`).

## Nello scenario

Le zone iniziali sono una lista `zones` del file di scenario; vedi
[Scenari](scenarios.md).

## Nel laboratorio

La scheda **Zones** crea, modifica ed elimina le zone come le altre schede di
contenuto. Nella scheda **Scenarios** il selettore *Click places* sopra
l'anteprima sceglie cosa mette un clic: un ostacolo (solo su celle vuote) o una
zona (su qualunque cella; un secondo clic la toglie). In **Battle** la cella di
una zona è colorata, con nome e turni rimasti; nella CLI è un `~`, con l'elenco
delle zone sotto la griglia.
