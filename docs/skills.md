# Abilità come contenuti

**Proposta, non ancora implementata.** [Meccaniche di riferimento](mechanics-roadmap.md).

## Tre oggetti diversi

| Concetto | Contiene | Esempio |
|---|---|---|
| Definizione dell'abilità | ID, nome, targeting, costi, descrizioni degli effetti | Cura: alleato vivo, portata 2, recupero 3 HP |
| Comando di utilizzo | Attore, ID abilità e bersaglio scelto | Pippo usa Cura su Pluto |
| Stato durante la partita | HP, cooldown individuali, istanze degli stati | Cura di Pippo disponibile; Bruciatura su Pluto con durata residua |

Definizioni condivisibili e immutabili durante la partita. Cooldown e stati
appartengono alle singole unità/istanze: modificare quelli di Pippo non modifica
quelli di Pluto. L'elenco delle abilità possedute è distinto dal catalogo.

Una descrizione di effetto, per esempio “cura 3 al bersaglio”, è un dato della
definizione. Un `HealEffect` concreto contiene gli ID coinvolti nell'uso corrente.
I nomi e i tipi esatti si decidono quando scriviamo il primo incremento.

## Composizione iniziale

Una skill contiene una sequenza ordinata di descrizioni degli effetti,
ciascuna con parametri e destinatario. Inizialmente bastano selettori come
attore e bersaglio scelto; area e condizioni arrivano con le relative regole.

Esempi illustrativi, con numeri di prova:

| Abilità | Bersaglio | Effetti |
|---|---|---|
| Colpo | Nemico vivo entro 1 | Danno 2 al bersaglio |
| Dardo | Nemico vivo entro 3 | Danno 1 al bersaglio |
| Cura | Alleato vivo entro 2, sé incluso | Recupero 3 al bersaglio, entro max HP |
| Colpo incendiario, successivo | Nemico vivo | Danno, poi applicazione Bruciatura se ancora vivo |

Le prime tre differiscono per dati. La quarta richiede che stato e condizione
“ancora vivo” siano supportati; non basta aggiungere testo nel campo nome.
Costi e consumo dell'azione appartengono all'uso della skill, non vengono
duplicati per ciascun bersaglio o effetto nell'area.

L'attacco attuale può diventare una definizione di abilità, mantenendo eventualmente
`AttackCommand` come comodità che usa la stessa risoluzione. Scegliere la migrazione
con l'utente; evitare due formule indipendenti per attacco e skill.

## Cosa può creare l'editor

- Nuovi nomi e combinazioni di effetti già supportati.
- Varianti di portata, potenza, costo, durata e area entro i vincoli disponibili.
- Stati composti da comportamenti e politiche implementate, quando esistono.
- Assegnazioni alle unità e scenari per provarli.

Il primo contrattacco, furto di risorse o reindirizzamento del danno richiede
nuova semantica nel motore. Procedura: regola → primitiva Python e test →
parametri e validazione → supporto nell'editor → nuove definizioni create in GUI.
Non inserire codice Python, `eval` o formule libere nei file di contenuto.

## Validazione su due livelli

**Alla creazione/caricamento:** ID unici, riferimenti esistenti, numeri ammessi,
effetti conosciuti, selettori compatibili con il targeting, politiche supportate.
Per esempio una skill che seleziona una cella non può curare “l'unità bersaglio”
senza una regola esplicita che ricavi i destinatari da quella cella.

**All'uso:** attore valido e di turno, abilità posseduta, disponibilità/costi,
bersaglio valido, portata e condizioni sullo stato corrente. Disabilitare un
pulsante non sostituisce questa verifica nel motore.

## Persistenza proposta

File JSON versionati per catalogo e scenari, leggibili e modificabili dalla GUI.
Formato preciso da definire dopo il primo modello Python, con versione dello
schema e ID stabili. I nomi visibili possono cambiare senza rompere riferimenti.
Le modifiche semantiche richiedono una versione delle regole o una migrazione
esplicita; una vecchia prova non deve essere reinterpretata silenziosamente.

Ogni partita conserva le definizioni con cui è iniziata. Salvare una modifica
aggiorna il catalogo per una nuova prova; il comando “Prova” crea una nuova
battaglia con quel contenuto. I contenuti distribuiti nel repository e gli
esperimenti locali dovranno avere una destinazione distinguibile nell'editor.

## Prima verifica end-to-end

Creare Cura, assegnarla a Pippo, ferire Pluto nello scenario, usarla, leggere
recupero effettivo e consumo dell'azione. Salvare una variante con altro valore,
riavviare lo stesso scenario e osservare la differenza. Ricaricare il file deve
preservare definizione e assegnazione; un file invalido deve spiegare l'errore.
