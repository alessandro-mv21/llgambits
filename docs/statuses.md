# Stati

Aggiornata il 28 settembre 2026. **Implementato:** motore, formato dei file,
editor nella scheda Statuses e visualizzazione nella scheda Battle. Le regole
decise sono in [roadmap](roadmap.md), sezione *Decisioni per 2.3*.

## Cosa è uno stato

Una condizione temporanea su un'unità, descritta come dati (`StatusDef`). Ogni
parte è facoltativa e si combina con le altre:

- **modificatori di statistica**, attivi finché lo stato dura: `ADD` somma un
  valore, `MULTIPLY` moltiplica per una percentuale (200 raddoppia, 50 dimezza);
  prima tutte le addizioni, poi le moltiplicazioni in sequenza, arrotondando
  una sola volta;
- **effetti periodici**, applicati a chi porta lo stato all'inizio di ogni suo
  turno, prima del conteggio; usano gli stessi oggetti effetto delle skill;
- **durata** in turni di chi lo porta (`turns`), e/o **consumo** da un evento
  (`consumed_by`): lo stato vale ancora per l'evento che lo consuma.

Uno stato senza modificatori né effetti è un'etichetta che altre regole possono
leggere. Un'unità ha al massimo uno stato per tipo: riapplicarlo lo sostituisce,
con durata piena e nuova fonte. Stati **diversi** sulla stessa statistica si
combinano: Marchio (×200) e un secondo stato ×125 danno ×250. Il KO svuota gli
stati; un'unità KO non ne riceve.

**HP massimi.** Un modificatore di `max_hp` non riscala gli HP attuali: quando il
massimo effettivo scende sotto gli HP attuali (stato applicato, scaduto o
consumato), gli HP vengono abbassati al nuovo massimo con un `HpCappedEvent`.
Non è danno: non passa dalla formula e non manda mai KO, perché il massimo è
almeno 1. Cure e danni a percentuale usano il massimo effettivo.

Le skill applicano uno stato con l'effetto `apply_status` e lo tolgono con
`remove_status` (per esempio una purificazione). La rimozione emette uno
`StatusRemovedEvent` con motivo `consumed`, come il consumo da `consumed_by`; se
l'unità non ha lo stato, KO compresi, non succede nulla.

## Formato dei file

Un file JSON per stato: `content/statuses/<id>.json` (progetto, versionato) e
`user/statuses/<id>.json` (editor, ignorato da git), come per le skill.

Esempio, `content/statuses/mark.json`:

```json
{
  "schema": 1,
  "id": "mark",
  "name": "Mark",
  "modifiers": [
    {"stat": "incoming_damage", "op": "multiply", "value": 200}
  ],
  "periodic": [],
  "turns": 2,
  "consumed_by": "hit_received"
}
```

| Campo | Tipo | Regola |
|---|---|---|
| `schema` | intero | Versione del formato; oggi solo `1` |
| `id` | stringa | Solo `a-z`, `0-9` e `_`; uguale al nome del file senza `.json` |
| `name` | stringa | Nome visibile, non vuoto |
| `description` | stringa | Facoltativo, `""` se assente; testo libero, come per le skill |
| `modifiers` | lista | Oggetti `{stat, op, value}`; facoltativa |
| `periodic` | lista | Oggetti effetto del formato delle skill, senza `recipient` (vanno sempre a chi porta lo stato); facoltativa |
| `turns` | intero o `null` | ≥ 1; `null` per nessun limite |
| `consumed_by` | stringa o `null` | `hit_received`, `hit_dealt`, oppure `null` |

Valori di `stat`: `max_hp`, `attack`, `defence`, `speed`, `movement_range`,
`outgoing_damage`, `incoming_damage` (questi ultimi due in percentuale, base
100), `ap_per_turn`, `fire_resistance`, `ice_resistance`,
`lightning_resistance`, `wind_resistance` (punti percentuali tolti al danno di
quell'elemento, tra −100 e 100: `add` 20 aggiunge 20 punti; vedi
[Elementi](skills.md#elementi)), `crit_chance` (probabilità % di critico dei
colpi diretti, tra 0 e 100). Valori di `op`: `add`, `multiply`
(percentuale, non negativa).

`hit_received` e `hit_dealt` contano solo i **colpi diretti** delle skill: i
danni indiretti, come il veleno, non consumano gli stati.

## Riferimenti tra file

Un effetto `apply_status` o `remove_status` deve nominare uno stato del
catalogo. Una skill che nomina uno stato inesistente è esclusa dal catalogo
delle skill, con l'errore sul campo (`effects[0].status_id: unknown status
'ghost'`), e gli scenari che la usano diventano non validi. Lo stesso vale per
questi effetti tra i periodici di uno stato. Eliminare uno stato dall'editor
esclude le skill che lo nominano finché non vengono modificate.

## Contenuti del progetto

| Stato | Effetto | Durata |
|---|---|---|
| `poison` | 5% degli HP massimi a inizio turno | 3 turni |
| `guard` | danno ricevuto ×50% | 1 turno |
| `mark` | danno ricevuto ×200% | consumato dal prossimo colpo ricevuto, al massimo 2 turni |
| `focus` | danno inflitto ×200% | consumato dal prossimo colpo inflitto, al massimo 2 turni |

Le skill `poison_dart`, `guard`, `mark` e `focus` li applicano.
