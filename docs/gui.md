# Battle lab con NiceGUI

**GUI attuale, traguardo 1 concluso.** I testi dell'interfaccia sono in inglese. Il prossimo sviluppo è descritto nel
[progetto del laboratorio ed editor](combat-lab.md) e nella [roadmap](roadmap.md).
Creazione di abilità/scenari e salvataggi sono ancora da implementare.

## Avvio

Richiede `uv` e Python 3.14. Dalla radice della repository:

```sh
uv sync
uv run python -m src.gui.app
```

Si apre il browser su **http://127.0.0.1:8080**. Il programma resta nel terminale:
**Ctrl+C** ferma il server. Non servono Node, npm o una compilazione del frontend.

In alternativa, su sistemi con Bash:

```sh
./scripts/run-gui.sh
```

Per scegliere un'altra porta o non aprire automaticamente il browser:

```sh
uv run python -m src.gui.app --port 8081 --no-browser
```

Lo script accetta gli stessi argomenti e può essere richiamato da qualsiasi directory.
Il server ascolta solo su localhost. Dopo una modifica al codice, riavvia il programma.

## Uso

Ogni pagina crea una **battaglia indipendente**. Aprire un'altra scheda non cambia la
prima. **Ricaricare la pagina ricomincia la battaglia**; non ci sono salvataggi.
NiceGUI può recuperare una connessione temporaneamente interrotta entro il proprio
intervallo di riconnessione, ma questo non sostituisce la persistenza.

Scenario: Pippo e Pluto contro Paperino e Paperina, griglia 5 × 4, 100 HP per unità,
ATTACK 20, DEFENCE 5 e velocità 100; ognuno ha abilità diverse. I pareggi della timeline sono risolti dal motore per ID:
inizia Paperina.

- **Inspect**: seleziona qualsiasi unità dalla griglia, dall'elenco o dalla timeline.
  La selezione non cambia l'unità di turno. I KO sono ancora ispezionabili.
- **Move**: evidenzia le destinazioni legali, con il movimento che costano
  (1 per cella, il `move_cost` della zona dove ce n'è una). Passando sopra una
  destinazione si vede il percorso più economico, cella per
  cella; il clic muove l'unità lungo quel percorso. Dopo il movimento una scia
  del colore dell'unità ripercorre i passi in ordine.
- **Un pulsante per abilità** (per esempio *Attack*, *Fireball*, *Heal*), nell'ordine
  dell'unità: evidenzia i bersagli
  consentiti dal targeting della skill, con il danno previsto su ogni bersaglio; il
  click la usa e consuma l'azione del turno.
- **End turn**: avanza la timeline. Movimento e attacco non terminano da soli il turno.
- **Stati**: sotto le unità nella griglia e nell'elenco, con turni rimasti e fonte.
- **Inspector**: statistiche dell'unità (base → effettiva quando uno stato le cambia),
  stati attivi, posizione, HP, ritardo e prossimo tempo d'azione.
  Espandi il JSON per leggere tutti i dati. Le risorse `has_moved` e `has_acted`
  appartengono al turno corrente.
- **Command log**: azioni dalla più recente, con eventi e dettagli espandibili; filtro
  per gli attacchi. Il danno riportato è la perdita effettiva di HP.
- **Engine state**: stato completo e disponibilità delle azioni in JSON.
- **Restart scenario**: ripristina unità e registro dopo conferma.

Ogni unità ha un colore proprio: Pippo verde, Pluto turchese, Paperino ambra e
Paperina pesca; le unità di altri scenari ricevono un colore ricavato dal loro ID. Il bordo pieno identifica chi è
di turno; il tratteggio la selezione. Il corpo KO resta un ostacolo.

## Schede Scenarios, Skills, Statuses e Zones

La pagina ha cinque schede, **Battle**, **Scenarios**, **Skills**, **Statuses** e
**Zones**, che condividono la stessa sessione. Le due schede di contenuto funzionano allo stesso modo:

- **Catalog:** gli elementi di `content/…` (del progetto) e di `user/…` (tuoi). I
  file non validi sono esclusi e il loro errore compare in cima alla scheda.
- **Form:** modifica una bozza nel formato del file; il riquadro JSON mostra il
  contenuto che verrà salvato. Gli elementi del progetto sono in sola lettura:
  *Duplicate and edit* crea una copia con un nuovo ID. I tuoi si possono eliminare.
- **Save to user/…:** valida la bozza con le stesse regole della lettura da disco e
  mostra l'errore, con il campo, sopra il form e sotto l'input interessato.
- **Try in battle:** avvia una battaglia e passa alla scheda Battle; se non può
  partire mostra il motivo e la battaglia in corso resta com'è.

Specifico di **Scenarios**: board con anteprima della griglia (il numero su ogni
cella è quello dell'unità), unità con ID, squadra, posizione, HP iniziali,
statistiche e abilità possedute; il selettore *Click places* sopra
l'anteprima mette ostacoli o zone. *Try in battle* gioca la bozza anche senza
salvarla. Formato e regole in [Scenari](scenarios.md).

Specifico di **Skills**: bersaglio ed effetti in ordine. *Try in battle* rigioca lo
scenario in corso con le abilità rilette dai file; per dare un'abilità a
un'unità si usa la scheda Scenarios. Formato in [Abilità](skills.md).

Specifico di **Statuses**: durata, consumo, modificatori di statistica ed effetti a
inizio turno. Le skill li applicano con l'effetto *Apply status*. Formato in
[Stati](statuses.md).

Specifico di **Zones**: durata in turni di tutti, costo di movimento ed effetti
su chi inizia il turno o entra nella cella. Gli scenari le piazzano sulla
board. Formato in [Zone](zones.md).

*Restart scenario* nella scheda Battle rigioca lo scenario in corso rileggendo i
file di stati e abilità. La battaglia in corso non cambia mai le sue definizioni.

## Struttura e responsabilità

```text
src/gui/
  app.py           entry point, pagina e configurazione NiceGUI
  view.py          scheda Battle: pannelli, selezione, modalità e callback
  draft_editor.py  base degli editor: catalogo, bozza, salva/duplica/elimina, errori
  scenario_editor.py  scheda Scenarios: board, anteprima, unità e loro abilità
  skill_editor.py  scheda Skills: bersaglio ed effetti
  status_editor.py scheda Statuses: durata, modificatori ed effetti periodici
  zone_editor.py   scheda Zones: durata, costo ed effetti della zona
  effect_list.py   liste di effetti condivise da Skills, Statuses e Zones
  widgets.py       widget di base: pulsante, riga statistica, barra HP
  styles.css       aspetto e layout responsive
  session.py       collegamento al motore, storico, cataloghi di abilità e
                   scenari, scenario in gioco, salvataggi; senza import NiceGUI
  presentation.py  nomi, colori e descrizioni degli eventi; senza widget
src/sim/           motore
src/content/       formati dei file, scenari e cataloghi
src/cli/           interfaccia da terminale esistente
```

Il click costruisce una `MoveCommand`, `UseSkillCommand` o `EndTurnCommand`.
`DebugSession.execute()` la passa a `execute_command()` e conserva gli eventi
restituiti per il registro. La GUI rilegge lo stato dopo ogni comando. Non ci sono
API HTTP nostre né una rappresentazione TypeScript da mantenere in parallelo.
NiceGUI gestisce internamente la comunicazione col browser.

`ViewState` contiene esclusivamente dati di presentazione: selezione, modalità,
pannelli aperti, filtro ed errore. La sessione conserva il `BattleState` e lo
storico delle azioni. Tutte le modifiche durante il combattimento passano dalle
azioni del motore; il reset crea una nuova battaglia.

Le evidenziazioni usano `reachable_destinations()` e
`UseSkillCommand.targets_in_range()`; il controller
della vista nasconde le opzioni dopo il consumo della risorsa o la fine battaglia.
L'anteprima usa `preview_turns()`. L'anteprima del danno chiama `compute_damage`
con roll centrale, minimo e massimo e senza critico ("−15 13–16"), senza
toccare i dadi della battaglia. La GUI non copia BFS, danni, KO o timeline.
Una revisione della sessione impedisce a click accodati prima di un'azione o di un
reset di essere applicati allo stato successivo.

La GUI non chiama `Battle.run()` né il controller che aspetta `input()`: il ciclo
NiceGUI riceve i click e ogni click esegue una sola azione. I controller automatici
potranno usare lo stesso percorso; l'avanzamento dovrà essere programmato nel ciclo
dell'interfaccia senza bloccarlo.

## Aggiungere meccaniche e portare a Godot

Le regole e i relativi test continuano a vivere in `src/sim/`. L'interfaccia legge
i dati e descrive gli eventi. L'ispettore elenca già tutti i campi di `UnitStats`;
un evento ancora senza descrizione specifica viene mostrato col nome e i dati.
Per un nuovo comando vanno aggiunti il controllo nella vista e la costruzione
dell'azione, mantenendo validazione e targeting nel motore.

Il futuro porting a Godot userà regole, azioni, eventi e scenari con risultati
attesi come riferimento. Non richiede contratti di rete né la stessa struttura
interna delle classi. Non sono state modificate le regole per adattarle a NiceGUI.

## Verifiche

```sh
uv run pytest
uv run ruff check src tests/gui
uv run ruff format --check src tests/gui
uvx pyright src
```

I test in `tests/gui/test_session.py` verificano isolamento tra sessioni, disponibilità,
rifiuto di comandi illegali e duplicati, KO, fine battaglia e reset.

I test browser sono opzionali e non aggiungono dipendenze al normale avvio:

```sh
uv run --with playwright python -m playwright install chromium
uv run --with playwright python -m pytest tests/gui/test_browser.py
```

Avviano un server temporaneo su una porta libera e verificano comandi, partita
completa, reset, pagine indipendenti, colori e layout mobile. Senza Playwright,
questa parte della suite viene saltata. Il browser di test serve solo a queste
verifiche, non per usare la GUI nel proprio browser.

Riferimento: [documentazione ufficiale NiceGUI](https://nicegui.io/documentation).
