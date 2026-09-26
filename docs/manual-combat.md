# Combattimento manuale attuale

**Implementato al 25 settembre 2026; traguardo 1 concluso.**
Avvio e comandi grafici nella [guida NiceGUI](gui.md).

## Regole disponibili

- Scenario 2v2 su griglia 5×4: Pippo/Pluto contro Paperino/Paperina.
  Ogni unità ha 4 HP, movimento 2, portata 1 e speed 100.
- In un turno si può muovere una volta e attaccare una volta, in qualsiasi
  ordine. Si può anche passare senza usarli. Serve Fine turno per avanzare.
- Movimento ortogonale, entro il budget di passi, senza attraversare celle
  occupate. Non si può scegliere come destinazione la posizione corrente.
- L'attacco è una skill del catalogo come le altre (`content/skills/attack.json`:
  un nemico vivo a distanza Manhattan 1, danno **fisso a 2**); un'unità attacca
  solo se lo scenario gliela assegna. Il campo `attack` delle statistiche non
  modifica il danno.
- Gli HP si fermano a zero. Il KO esce dalla timeline ma rimane sulla griglia
  e blocca il passaggio; non può essere attaccato.
- Ritardo `BASE_DELAY // speed`; pareggi risolti per speed maggiore e poi ID.
  Nello scenario inizia Paperina. Movimento e attacco non avanzano la timeline.
- La battaglia termina quando una squadra ha tutte le unità KO.

Da terminale:

```sh
uv run python -m scripts.test_battle
```

Comandi: `move X Y`, `attack ID` (abbreviazione di `skill attack ID`), `skill SKILL_ID ID`, `end`. Il ciclo è in `Battle.run()`.

## Cosa si può osservare

La GUI mostra unità, HP, statistiche, risorse del turno, posizioni, timeline,
azioni ed eventi con dettagli espandibili. Il danno nel registro è quello
effettivamente sottratto. Reset ricrea lo scenario; ricaricare la pagina perde
la partita. Ogni pagina ha una sessione indipendente.

## Cosa arriverà nel traguardo 2

Abilità definite come dati, cure, stati, cooldown, aree, terreno, spinta,
composizione e salvataggio nell'editor sono **proposte da implementare**.
Non sono presenti mana, resurrezione, replay persistente o controller casuale.
Il piano è nella [roadmap](roadmap.md).
