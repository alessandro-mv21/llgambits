# Zone

Aggiornata il 12 ottobre 2026. **Implementato (Z1-Z4):** definizione, zone
nello scenario e create dalle skill, durata, effetti su chi finisce il turno
sulla cella e su chi ci entra, costo di movimento, formato dei file, scheda
Zones, pennello nell'editor degli scenari e visualizzazione in Battle e nella
CLI. Le decisioni sono in [roadmap del traguardo 2](archive/roadmap-traguardo-2.md), sezione *Decisioni per 2.5*.

## Cosa è una zona

Effetti legati a una cella della board, descritti come dati (`ZoneDef`), per
esempio fuoco o fango. Una cella ha al massimo una zona, mai su un ostacolo;
un'unità può starci sopra.

- **`on_stay`:** effetti applicati, in ordine, a chi **finisce il turno** sulla
  cella, cioè chi ci resta dopo essersi mosso o non si è mosso: chi viene
  preso da una zona nuova ha un turno per uscirne. Usano gli stessi oggetti effetto delle skill e sono indiretti, come i
  periodici degli stati: niente difesa, niente consumo `hit_*`.
- **`on_enter`:** effetti su chi entra nella cella, a ogni passo del percorso,
  destinazione compresa: attraversare tre celle di fuoco vuol dire tre colpi.
  Gli effetti di un passo si applicano prima del passo successivo; se l'unità
  va KO si ferma su quella cella, e nel proprio turno il turno finisce. La
  cella di partenza non conta.
- **Durata:** non fa parte della definizione. La sceglie chi crea la zona: il
  campo `turns` dell'effetto `create_zone` di una skill, oppure quello della
  zona nello scenario. Si contano i turni **di tutti**: a ogni inizio turno, di
  qualunque unità, ogni zona con un limite perde un turno e sparisce a 0
  (`ZoneRemovedEvent`). Una zona da 3 turni messa prima del primo turno agisce
  alla fine dei turni 1 e 2 e sparisce all'inizio del turno 3. Con `turns` a `null` dura
  tutta la battaglia. Una zona creata su una cella che ne ha già una la
  sostituisce, durata compresa.
- **`move_cost`:** movimento speso per entrare nella cella (1 senza zona). Un
  percorso costa la somma delle celle in cui entra, partenza esclusa, e deve
  costare al massimo `movement_range`. Destinazioni raggiungibili e percorso
  proposto sono i più economici (Dijkstra); a parità di costo vince il
  percorso trovato prima, come per gli ostacoli. Con `movement_range` 3, una
  cella di fango da 3 si raggiunge ma ci si ferma lì.

**Inizio turno di un'unità**, in ordine: le zone perdono un turno (quelle che
scadono non agiscono più), l'unità recupera gli AP, agiscono e scalano i suoi
stati.

**Fine turno di un'unità** (`EndTurnCommand`): agisce la zona sotto di lei, poi
il turno passa. Il passaggio avviene nelle conseguenze del comando, dopo il
controllo dell'esito: se la zona decide la battaglia, il turno successivo non
inizia. Chi va KO durante il proprio turno non riceve l'`on_stay`. Uno stato
messo dalla zona scala al successivo inizio turno di chi lo porta: con `turns`
1 dura fino a quel momento, quindi conta per il calcolo del turno successivo
(per esempio Slow allunga l'attesa) ma non durante il turno.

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
  "move_cost": 1
}
```

| Campo | Tipo | Regola |
|---|---|---|
| `schema`, `id`, `name` | | Come per stati e skill |
| `description` | stringa | Facoltativo, `""` se assente; testo libero, come per stati e skill |
| `on_enter`, `on_stay` | lista di effetti | Facoltativi, `[]` se assenti; gli oggetti effetto delle [skill](skills.md) |
| `move_cost` | intero | Facoltativo, `1` se assente; ≥ 1 |

Gli effetti che nominano uno stato devono nominarne uno del catalogo, come per
skill e stati: altrimenti la zona è esclusa dal catalogo, con l'errore sul
campo (`on_stay[0].status_id: unknown status 'ghost'`).

## Create dalle skill

L'effetto `create_zone` (`CreateZoneDef`) è un **effetto di cella**: invece di
andare ai destinatari della skill si applica a **ogni cella dell'area** che non
sia un ostacolo, vuota od occupata, in qualunque squadra sia chi ci sta sopra:
il terreno colpisce chiunque, anche chi usa la skill se l'area lo comprende.
`side` filtra solo gli effetti sulle unità.

- La zona nuova sostituisce quella che c'era, che sparisce senza agire
  (`ZoneCreatedEvent` riporta `replaced_id`). Ha come fonte chi usa la skill.
- Chi è sulla cella riceve subito l'`on_enter` della zona, come se ci fosse
  entrato, anche se è KO: ogni effetto decide cosa fa su un'unità KO (oggi
  nessuno fa nulla).
- Gli effetti si applicano nell'ordine della skill: con `[damage,
  create_zone]` prima il colpo su tutti i destinatari, poi la zona su tutte le
  celle; con l'ordine inverso la zona può mandare KO prima del colpo.
- **Mire valide:** una skill con effetti di cella si può mirare anche su una
  cella senza destinatari, purché la sua area contenga almeno una cella che
  non è un ostacolo. Una skill `point` non si mira su un ostacolo.
- Gli effetti di una zona vanno all'unità sulla cella: non hanno `on`, come i
  periodici degli stati.
- Solo le skill hanno effetti di cella: un `create_zone` tra i periodici di uno
  stato o negli effetti di una zona è un errore del file (una zona che si
  ricrea al proprio ingresso non finirebbe mai). La zona deve esistere nel
  catalogo: altrimenti la skill è esclusa, con l'errore su
  `effects[i].zone_id`.

## Nello scenario

Le zone iniziali sono una lista `zones` del file di scenario; vedi
[Scenari](scenarios.md).

## Nel laboratorio

La scheda **Zones** crea, modifica ed elimina le zone come le altre schede di
contenuto. Nella scheda **Skills** l'effetto *Create zone* sceglie una zona
del catalogo; le schede Statuses e Zones non lo offrono. Nella scheda **Scenarios** il selettore *Click places* sopra
l'anteprima sceglie cosa mette un clic: un ostacolo (solo su celle vuote) o una
zona (su qualunque cella; un secondo clic la toglie). In **Battle** la cella di
una zona è colorata, con nome e turni rimasti; nella CLI è un `~`, con l'elenco
delle zone sotto la griglia.
