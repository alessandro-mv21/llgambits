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

## Come aggiungere altri riferimenti

Per ogni meccanica utile registrare gioco, fonte primaria, comportamento
osservabile e scelta che vogliamo sperimentare. Tenere separati fatti verificati,
interpretazione e regola proposta. Le formule riportate nei vecchi appunti,
comprese quelle sulla timeline di altri giochi, non diventano vincoli del motore.
