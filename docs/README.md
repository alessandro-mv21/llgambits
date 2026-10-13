# Documentazione

Aggiornata il 25 settembre 2026. **Traguardo 1 chiuso:** combattimento manuale
con CLI e NiceGUI. **Traguardo 2:** ampliare il motore e usare la GUI come
laboratorio per creare abilità, configurare scenari e provare le meccaniche.
Gambit e LLM vengono dopo.

## Percorso di lettura

| Documento | Contenuto | Stato |
|---|---|---|
| [Note e decisioni](scratchpad/Note.md) | Direzione concordata e percorso a lungo termine | Decisioni |
| [Roadmap](roadmap.md) | Incrementi, priorità e criteri di chiusura | Obiettivo concordato; piano proposto |
| [Combattimento manuale](manual-combat.md) | Cosa permette oggi il motore | Implementato |
| [Architettura](architecture.md) | Responsabilità attuali e confini da mantenere | Implementato + indicazioni |
| [Meccaniche](mechanics-roadmap.md) | Azioni, effetti, eventi e regole da decidere | Proposta |
| [Abilità](skills.md) | Come comporre contenuti con primitive del motore; formato dei file | Proposta; formato implementato |
| [Scenari](scenarios.md) | Formato e regole degli scenari su file, editor | Implementato |
| [Stati](statuses.md) | Stati sulle unità: regole, formato dei file, editor | Implementato |
| [Passive](passives.md) | Tratti permanenti delle unità: regole, formato dei file, editor | Implementato (primo passo) |
| [Zone](zones.md) | Effetti legati alle celle: regole, formato dei file, editor | Implementato |
| [Laboratorio ed editor](combat-lab.md) | Creazione, taratura, salvataggio e prove nella GUI | Proposta |
| [Arena e officina](arena.md) | Webapp, animazioni, audio, contenuti e condivisione | Implementato |
| [Riferimenti](references.md) | Giochi e idee utili, con fonti | Ispirazioni |

Il codice descrive il comportamento effettivo; le guide marcate **Proposta**
non certificano funzionalità disponibili. Prima di implementare un incremento,
concordiamo le sue regole e aggiorniamo la guida pertinente. I nomi dei tipi
futuri sono indicativi, non API già approvate.

## Storico

In [archive/](archive/) sono conservate le precedenti guide: alcune descrivono
un altro prototipo con abilità v2 e motore browser duplicato. Non usarle per
avviare il progetto o dedurre regole attuali. Gli altri appunti in `scratchpad/`
restano materiale di ricerca; `scratchpad/Note.md` è il riepilogo corrente.
