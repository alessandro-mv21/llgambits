# Storico — guida al motore di un altro prototipo

> Archiviato il 25 settembre 2026. Le funzionalità descritte come implementate
> non rappresentano il checkout attuale. Vedi la [documentazione corrente](../README.md).

Questo branch è una guida di apprendimento, non una migrazione obbligatoria per
`dev`. Il criterio non è «più classi = più professionale»: è rendere espliciti
invarianti, proprietà dei dati, punti di estensione e contratti verificabili.

Il seguito operativo è nella [roadmap delle nuove meccaniche](mechanics-roadmap.md):
loadout, terreno, spinta, fuoco, stati consumabili e combo. Quella pagina descrive
interventi futuri; questa guida descrive il motore attualmente implementato.

## 1. Fonti consultate e cosa abbiamo effettivamente ripreso

Fonti primarie consultate il 22 settembre 2026. Non stiamo usando queste librerie
né riproducendo un intero engine; prendiamo alcuni pattern e li adattiamo.

| Fonte ufficiale | Pattern documentato | Applicazione qui |
|---|---|---|
| [Unreal — Gameplay Ability System](https://dev.epicgames.com/documentation/unreal-engine/gameplay-ability-system-for-unreal-engine) | Separazione tra abilità, attributi ed effetti che modificano gli attributi | `SkillDefinition`, `UnitStats`/`BattleUnit`, classi `Effect` distinte |
| [Unreal — Gameplay Effects](https://dev.epicgames.com/documentation/unreal-engine/gameplay-effects-for-the-gameplay-ability-system-in-unreal-engine) | Asset condivisi immutabili distinti dalle istanze runtime; durata e politiche di stacking esplicite | `SpeedSpec` è la definizione; `SpeedModifier` contiene il countdown di una singola unità. Rapidità/Lentezza si sostituiscono, non si sommano |
| [Godot 4.5 — Resources](https://docs.godotengine.org/en/4.5/tutorials/scripting/resources.html) | Resources come contenitori di dati, separati dal comportamento dei nodi; condivisione e serializzazione degli asset | Catalogo di definizioni congelate in `content/skills.py`; copia solo dello stato runtime; futura mappatura a custom Resource |
| [SimPy 4.0.2 — Time and Scheduling](https://simpy.readthedocs.io/en/4.0.2/topical_guides/time_and_scheduling.html) | Simulazione a eventi discreti, ordinamento temporale deterministico e gestione esplicita dei pareggi | Timeline con tick interi e priorità totale. Non adottiamo la libreria né il suo tie-break FIFO |
| [Google — Python docstrings](https://google.github.io/styleguide/pyguide.html#38-comments-and-docstrings) | Contratto documentato con sezioni Args, Returns e Raises quando applicabili | Docstring delle API Python, Attributes per i dati; nessun Returns artificiale per funzioni che restituiscono solo None |

**Distinzione importante:** la formula `ceil(1000 / speed)`, i moltiplicatori
×2/×½, la durata di due arrivi, il rinvio di 40 tick e l'ordine dei pareggi sono
nostre scelte di design. Non sono «lo standard Unreal», né una formula dichiarata
di Final Fantasy. Le fonti supportano i pattern architetturali, non quel bilanciamento.

## 2. Percorso di lettura consigliato

1. `unit.py`: attributi base immutabili e stato modificabile di una singola unità.
2. `skills.py`: tipi per targeting e composizione degli effetti.
3. `content/skills.py`: abilità concrete, senza codice di esecuzione.
4. `actions.py`: un'intenzione umana viene validata e risolta.
5. `effects.py`: costi e modifiche effettive dello stato.
6. `timeline.py`: quando può agire ciascuna unità, inclusi buff e scadenze.
7. `battle.py`: collega i passaggi; `manual.py`: confine JSON per i client.
8. `tests/test_initiative.py`: esempi piccoli da eseguire nel debugger.

## 3. Definizione, comando e istanza non sono la stessa cosa

| Oggetto | Proprietario / durata | Può cambiare? |
|---|---|---|
| `SkillDefinition`, `Targeting`, `DamageSpec`, `SpeedSpec`, … | Catalogo di contenuti condiviso da più battaglie | No: dataclass frozen e composizione in tuple |
| `SkillCatalogue` | Asset lookup condiviso | API di sola lettura, indice interno non modificabile |
| `UnitStats` | Attributi base di un'unità/archetipo | No |
| `SkillAction` | Singolo input: attore, abilità, bersaglio | No |
| `DamageEffect`, `SpeedEffect`, … | Singola esecuzione con parametri già risolti | I parametri no; `apply` modifica la battaglia |
| `BattleUnit`, `SpeedModifier`, cooldown e mana | Singola battaglia e singola unità | Sì |

Un dizionario **non è sbagliato** in un gioco vero. È un buon indice per ID.
Il problema precedente era usare dizionari anonimi come modello di dominio,
mescolando definizioni e logica d'azione. Ora l'indice contiene oggetti con tipi,
validazione e responsabilità definite. JSON resta al confine di serializzazione.

Una battaglia riceve il proprio catalogo tramite `new_battle_state(..., skills=...)`.
Per i test puoi iniettare un'abilità temporanea senza cambiare variabili globali.
`deepcopy` copia unità e timer ma condivide il catalogo immutabile.

## 4. Pipeline di esecuzione

`input → Action.validate → Action.resolve → Effect.apply → eventi/snapshot`

- La validazione è di sola lettura: attore, fine battaglia, risorse, bersaglio e portata.
- `resolve` compone costo, effetti primitivi e controllo vittoria. Non muta lo stato.
- Il costo viene pagato una volta, anche se l'abilità ha due effetti.
- Ogni effetto si occupa di una sola responsabilità. Nessun handler sceglie il
  comportamento confrontando il nome `firebolt` o `power_strike`.
- Le primitive sono una union tipizzata. `resolve_effect` è il punto esplicito
  da estendere quando nasce una meccanica nuova.
- Se un bersaglio va KO durante un'abilità composta, gli effetti successivi su
  quel bersaglio non hanno effetto. La vittoria si valuta alla fine della sequenza.
- Un input illegale non cambia nulla. Un bug interno in un nuovo handler non
  viene nascosto con un generico catch/rollback: va trovato dai test.

Esempio: un doppio colpo è solo un nuovo asset con
`effects=(DamageSpec(), DamageSpec())`. Non richiede `DoubleAttackAction`.
Il test `test_new_composed_skill_needs_no_new_action_or_skill_name_branch`
dimostra anche che il mana viene scalato una sola volta.

Non introduciamo un ECS, un event bus globale, networking o replication di GAS:
nessuno di questi risolve un problema necessario in questo piccolo laboratorio.
La lista di effetti è sufficiente finché nessun effetto accoda reazioni dinamiche.
Se arrivano contrattacchi e trigger, quello sarà un motivo concreto per una coda.

## 5. Timeline, speed e stato temporaneo

La timeline non è una lista ordinata una volta per round. Ogni unità viva ha un
tempo assoluto `next_action_time`. L'attore corrente resta fissato fino a Fine turno.
I pareggi vengono risolti con `(tempo, -speed_effettiva, id)`.
Si usa la speed dell'unità mentre è ancora in attesa; l'eventuale scadenza di
un modificatore avviene dopo la selezione, all'inizio della sua attivazione.

La speed era già operativa nella v1: nelle prime 60 attivazioni della demo, A1
(speed 12) agisce 12 volte, A2 (10) 10 volte e A3 (8) 8 volte. Ora la UI mostra
anche tempi, recupero e speed effettiva, così la differenza non rimane implicita.

Per una modifica di speed a un'unità in attesa:

```text
restante = max(0, tempo_previsto - tempo_corrente)
nuovo_tempo = tempo_corrente + ceil(restante × vecchia_speed / nuova_speed)
```

Esempio verificato: al tick 84 Iris deve arrivare al tick 100. Rapidità porta la
speed da 10 a 20: restano 16 tick, che diventano 8; il nuovo arrivo è 92. Non si
ricomincia a contare un recupero completo, perdendo il progresso già maturato.

Le speed sono intere: moltiplicatore razionale, arrotondamento verso il basso e
minimo 1. I tempi si arrotondano verso l'alto. Questo mantiene il motore Python
e quello browser deterministici; può introdurre un tick di quantizzazione.

Durata: Rapidità/Lentezza influenzano i prossimi due **arrivi** del bersaglio.
Il contatore scende quando il bersaglio viene selezionato. Al secondo arrivo il
modificatore scade prima che agisca. Per Iris nell'esempio: arrivo accelerato a
92, secondo arrivo a 142 con scadenza, successivo recupero normale fino a 242.
Un cast su se stessi non consuma subito un arrivo: il turno era già iniziato.

Rilanciare lo stesso stato ne rinnova la durata; uno stato opposto lo sostituisce.
Gli attributi base non vengono mai riscritti. Un KO elimina il modificatore.

Se l'unità era già pronta, la sola speed non annulla il lavoro completato.
**Disturbo** è un'altra primitiva: aggiunge 40 tick anche a un'unità pronta.
All'apertura, Disturbo di A1 su B1 lo sposta da 84 a 124: A2 e B2 agiscono prima.
L'attore corrente non viene mai interrotto a metà input.

`preview_schedule` simula Fine turno su una copia usando `advance_timeline`,
la stessa funzione del gioco: include le scadenze, non assume buff eterni.
Non prevede le decisioni future dell'umano; la UI lo dichiara.

Con sei unità, `min` su una mappa è semplice e adeguato. SimPy documenta una
heap per la propria coda di eventi: qui una heap richiederebbe anche gestire
voci obsolete dopo una ripianificazione. Non la introduciamo senza necessità.

## 6. Browser, regressioni e limiti noti

Il Python resta il riferimento. Il browser ha un adattatore JS perché la demo
in chat non può chiamare un server Python. Il build serializza i medesimi asset:
nessuna seconda tabella di costi/abilità scritta a mano nella UI. Il renderer
legge etichette e targeting dal catalogo, e simula un input su una copia per
mostrare danni o cambi di timeline prima della conferma.

La logica duplicata rimane un costo reale, non una soluzione universale. Per
un client con backend disponibile preferiremmo far parlare la UI con il motore
autorevole. Qui test di parità confrontano snapshot, timeline e tutti gli eventi.

Gli input dei replay sono dati; non viene eseguito codice contenuto nel JSON.
La versione è ora **2**: i replay v1 vengono rifiutati, non reinterpretati con
semantiche nuove. I vecchi salvataggi locali restano nella chiave v1 e non sono
cancellati; il client v2 usa una chiave distinta.

I test non certificano un layout visivo o l'accessibilità completa. La verifica
browser reale resta separata dagli smoke test di handler e dalla parità logica.

## 7. Convenzione per le docstring

Docstring Google su moduli, classi e API Python; tipi nelle firme, `Attributes`
per i dati, `Args`, `Returns`, `Raises` dove pertinenti. Le funzioni che mutano
lo stato lo dichiarano. Non promettiamo eccezioni arbitrarie di implementazione.
Nei metodi JS usiamo JSDoc, non una docstring Python incollata nel linguaggio sbagliato.

Quando aggiungi una meccanica, documenta prima: cosa possiede i dati, quando
cambia lo stato, chi può essere bersaglio, cosa succede su KO, come scade e quale
test distingue il comportamento voluto da quello apparentemente simile.
