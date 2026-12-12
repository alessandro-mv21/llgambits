# Riprendere l'esecuzione del piano del motore da un'altra postazione

Il piano (`docs/superpowers/plans/2026-12-10-motore.md`) si esegue
*subagent-driven* (skill `superpowers:subagent-driven-development`) sul branch
`engine`. Lo stato vive in due posti: il codice nel branch, e il registro
(*ledger*) in questa cartella. La copia di lavoro del registro sta in
`.superpowers/sdd/2026-12-10-motore/`, che è ignorata da git: qui se ne tiene
una copia tracciata, aggiornata a ogni push.

## File

- `progress.md` — il registro: decisioni ("Ruling"), compiti completati, difetti
  minori rimandati (*deferred*) da portare alla revisione finale.
- `constraints.md` — i vincoli globali del piano e le convenzioni date a
  implementatori e revisori.

I brief dei compiti (`task-N-brief.md`) non servono: si rigenerano dal piano.
I report e i diff di review sono storia e non si portano.

## Ripristino

```bash
git fetch origin && git switch engine           # codice allo stato dell'ultimo push
S=~/.claude/plugins/cache/claude-plugins-official/superpowers/<versione>/skills/subagent-driven-development
W=$(bash $S/scripts/sdd-workspace docs/superpowers/plans/2026-12-10-motore.md)
cp docs/superpowers/ledger/2026-12-10-motore/{progress,constraints}.md "$W"/
```

Poi si riparte dalla skill: il primo compito senza riga `Task N: complete` nel
registro è il prossimo (`references/resuming.md` della skill). I brief si
generano con `bash $S/scripts/task-brief docs/superpowers/plans/2026-12-10-motore.md N`.

## Regole di esecuzione da non perdere

- Un implementatore nuovo (sonnet) e un revisore nuovo (opus) per ogni compito;
  mai più implementatori in parallelo; i subagenti non lanciano subagenti.
- Un commit per compito sul branch `engine`, con il trailer
  `Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>`.
- Le correzioni dopo una review le fa l'implementatore ripreso, non il
  controllore; i difetti minori vanno nel registro come `minor (deferred)`.
- Le decisioni di design si concordano con l'utente; le scelte tecniche si
  dichiarano nel registro come `Ruling`.
- Push: l'utente ha chiesto di pushare `engine` ogni tanto (dopo il Task 6, poi
  circa ogni dieci compiti). Prima di ogni push si copia il registro qui
  (`cp .superpowers/sdd/2026-12-10-motore/{progress,constraints}.md docs/superpowers/ledger/2026-12-10-motore/`)
  e lo si committa. Nessun merge su `main` o `dev` senza richiesta.
- Controlli: `uv run ruff check src tests`, `uv run ruff format src tests`,
  `uvx pyright src`, `uv run pytest`.
- Alla fine: revisione finale dell'intero branch (modello più capace, con
  l'elenco dei `deferred`), poi `superpowers:finishing-a-development-branch`.
