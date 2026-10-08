# Arena e officina

La nuova interfaccia è una webapp autonoma: Canvas 2D, CSS e moduli JavaScript
nel browser, con un server FastAPI che esegue il motore Python. Non usa NiceGUI,
non richiede Node, una compilazione o servizi esterni.

## Avvio e condivisione

```sh
uv sync
./scripts/run-gui.sh
# equivalente:
uv run python -m src.web.app
```

Il browser apre `http://127.0.0.1:8080`. Opzioni: `--port 8081`, `--no-browser`.
Per un amico che clona la repository bastano questi stessi comandi. Il browser
non esegue Python: condividere solo la cartella statica non basta.

Per accedere da un altro dispositivo sulla stessa rete fidata:

```sh
uv run python -m src.web.app --host 0.0.0.0 --no-browser
```

Aprire `http://IP-DEL-SERVER:8080`. Le battaglie sono indipendenti per pagina,
mentre la raccolta di contenuti in `user/` è condivisa. Non c'è autenticazione
utente: questo comando è per una rete fidata, non per pubblicare direttamente
il laboratorio su Internet. La pubblicazione richiederebbe autenticazione e
HTTPS davanti al server.

Ogni caricamento della pagina crea una nuova battaglia; le sessioni inattive
scadono dopo 24 ore. Il server tiene al massimo 128 sessioni contemporanee.
I contenuti salvati restano su disco; stato della battaglia e bozze non salvate
non sopravvivono al riavvio. Per condividere i propri contenuti, includere i JSON
in `user/` (la cartella non è versionata), oppure esportarli e importarli
nell'officina, prima stati e zone, poi abilità e scenari.

## Nell'arena

- Scegli lo scenario. Non è richiesto un ID o un insieme di esempi particolare.
- Le squadre hanno pedine azzurre e terracotta; l'anello verde indica chi agisce.
  Entrambe le squadre sono controllate manualmente.
- Seleziona movimento o un'abilità, poi una cella evidenziata. Il passaggio del
  puntatore mostra il percorso o l'area forniti dal motore. Le stime del danno
  non includono critici e modifiche provocate da effetti precedenti dell'abilità.
- Le animazioni seguono gli eventi in ordine, anche quando una zona interrompe
  un movimento con un KO. Durante la riproduzione i comandi sono bloccati.
- Trascina il campo per spostare la visuale; usa la rotella per lo zoom e `⌖`
  per ripristinarlo. Il pulsante audio attiva effetti sonori sintetizzati.
- Impostazioni: volume, animazioni rapide, movimento ridotto. La preferenza
  di sistema per il movimento ridotto viene rispettata.
- Ispeziona pedine, statistiche effettive, stati e abilità. La timeline è una
  previsione a stato invariato, prodotta dal motore.
- Esporta JSON scarica lo snapshot e la cronaca completa, non un replay caricabile.

Scorciatoie: `M` movimento, `1–9` abilità, `E` fine turno, `Esc` ispezione.
Sul campo con focus, frecce per scegliere una cella e `Invio` per confermare.
I controlli HTML permettono anche di ispezionare unità e selezionare destinazioni
con tecnologie assistive. I KO restano visibili e occupano la cella secondo il motore.

## Nell'officina

Le quattro raccolte sono **abilità, stati, zone e scenari**. I moduli permettono
di combinare e riordinare gli effetti disponibili, aggiungere modificatori,
configurare unità e assegnare le loro abilità. Per campi complessi o modifiche
in blocco si può passare alla definizione JSON, importarla o esportarla.

I contenuti del progetto sono di sola lettura: **Duplica** crea una bozza
modificabile. **Salva contenuto** usa i validatori esistenti e scrive in `user/`.
Gli errori riportano il campo problematico; i file non validi nel catalogo
compaiono nella diagnostica. **Prova scenario** avvia anche una bozza non salvata.
I contenuti salvati si applicano alle battaglie successive, mai a quella in corso.

Gli ID sono tecnici e stabili; i nomi sono liberi. Cambiare l'ID di un contenuto
esistente va fatto duplicandolo e aggiornandone i riferimenti. Eliminare un
contenuto può invalidare i contenuti che lo referenziano.

Con un catalogo vuoto l'officina rimane accessibile: crea abilità e uno scenario
con entrambe le squadre. Il modello iniziale dello scenario è solo una bozza
editabile, non una nuova regola di combattimento.

## Confini del codice

- `src/web/app.py`: HTTP, sessioni isolate e file statici. I token di sessione
  sono in memoria nel browser; le modifiche sono serializzate sul server.
- `src/web/session.py`: adattatore che riusa `DebugSession`, i formati di
  `src/content`, le query e i comandi del simulatore.
- `src/web/static/arena.js`: proiezione isometrica, pedine, riproduzione degli
  eventi e sintesi audio. Non decide danni, legalità, bersagli o percorsi.
- `src/web/static/app.js`: interazione della battaglia e visualizzazione dati.
- `src/web/static/workshop.js`: moduli di contenuto, importazione/esportazione.
- `src/sim/`: invariato. Il frontend invia solo comandi e legge i risultati.

La vecchia UI resta avviabile con `uv run python -m src.gui.app` come riferimento.
La nuova app riusa solo la sua sessione Python, che non importa NiceGUI.

## Verifiche

```sh
uv run pytest
uv run ruff check src
uv run ruff format --check src
uvx pyright src
```

I test API in `tests/web/test_api.py` controllano isolamento, revisioni, legalità,
parità con i comandi del motore, catalogo vuoto, salvataggio e protezione dei file.
I test browser sono facoltativi e usano cataloghi e directory temporanee:

```sh
uv run --with playwright python -m playwright install chromium
uv run --with playwright pytest tests/web/test_browser.py
```

Coprono movimento, anteprima, KO, reset, sessioni indipendenti, creazione tramite
modulo, assegnazione a uno scenario, lancio della prova e layout mobile.
