# Riferimenti per il laboratorio

Fonti consultate il 25 settembre 2026. Le applicazioni a llgambits sotto sono
**nostre proposte**, non descrizioni dell'implementazione interna dei giochi.

## Into the Breach — rendere leggibili le decisioni

La presentazione ufficiale di Subset Games mette in evidenza gli attacchi
nemici annunciati in anticipo e la possibilità di pianificare una risposta.
Fonte: [Subset Games, Into the Breach](https://www.subsetgames.com/itb.html).

Spunto per noi: mostrare con chiarezza bersagli e conseguenze previste, così
il playtest valuta decisioni comprensibili. Non implica adottare lo stesso
sistema di turni o aggiungere subito intenzioni dell'IA: oggi controlliamo
manualmente entrambe le squadre.

## The Battle for Wesnoth — contenuti con regole esplicite

La documentazione del progetto distingue abilità delle unità e proprietà
speciali degli attacchi, con effetti, filtri e parametri. Descrive anche le
politiche di combinazione dei valori.
Fonte: [Wesnoth, AbilitiesWML](https://wiki.wesnoth.org/AbilitiesWML).

Spunto per noi: definizioni modificabili come dati, con bersagli e combinazioni
ammessi descritti esplicitamente. L'editor può guidare l'autore attraverso
queste opzioni. Non occorre riprodurre WML o la sua ampiezza: iniziamo da pochi
tipi Python e da un formato di salvataggio semplice.

## Formule del danno — fonti consultate il 26 settembre 2026

Fatti riportati da wiki e guide; per Expedition 33 la formula esatta non è
pubblica.

- **Expedition 33:** potenza d'attacco (Might + potenza dell'arma) per il
  moltiplicatore della skill; stati percentuali (Powerful +25% danno inflitto,
  Defenceless +25% subito, Shell −20% subito, Mark +50% subito per un solo
  colpo); debolezza +50%; tetto di 9999 per colpo rimosso da Painted Power. La
  statistica Defense esiste; la community la ritiene sottratta dall'attacco.
  Fonti: [Status Effects](https://expedition33.wiki.fextralife.com/Status_Effects),
  [Attributes](https://expedition33.wiki.fextralife.com/Attributes),
  [Damage cap](https://brokenbuilds.gg/expedition-33/guides/expedition-33-damage-cap-guide).
- **FF XII:** `(ATK × rand − DEF) × scala`, anche zero danni.
  Fonte: [StrategyWiki](https://strategywiki.org/wiki/Final_Fantasy_XII/Damage_Formula).
- **FF Tactics:** `PA × WP`, con Brave per alcune armi; nessuna difesa sottratta.
  Fonte: [Battle Mechanics Handbook](https://www.neoseeker.com/finalfantasytactics/faqs/26855-final-fantasy-tactics-battle-mechanics.html).
- **Baldur's Gate 3:** dadi; resistenza ×0.5, vulnerabilità ×2, immunità ×0, non
  cumulabili. Fonte: [Damage Resistance](https://baldursgate3.wiki.fextralife.com/Damage_Resistance).
- **Mewgenics:** bonus additivo da Strength/Dexterity; nessuna difesa, solo
  Shield come HP temporanei. Fonte: [Stats](https://mewgenics.wiki.gg/wiki/Stats).
- **Teoria:** sottrattiva, a rapporto e percentuale a confronto; formula ibrida
  che non azzera il danno. Fonti:
  [Tung](https://tung.github.io/posts/simplest-non-problematic-damage-formula/),
  [Toolhub](https://toolhub.software/articles/rpg-damage-formulas/).

Scelta per llgambits (nostra): difesa sottrattiva dopo la base, con il gradino
voluto; vedi *Decisioni per 2.3* in `archive/roadmap-traguardo-2.md`.

## Come aggiungere altri riferimenti

Per ogni meccanica utile registrare gioco, fonte primaria, comportamento
osservabile e scelta che vogliamo sperimentare. Tenere separati fatti verificati,
interpretazione e regola proposta. Le formule riportate nei vecchi appunti,
comprese quelle sulla timeline di altri giochi, non diventano vincoli del motore.
