# Revisione della specifica del motore

**Data:** 10 dicembre 2026  
**Ambito:** revisione documentale delle dieci aree elencate in
[Copertura del banco di prova](../coverage.md), lette nell'ordine indicato.
Questa è una revisione di coerenza e completezza dei documenti, non un audit
del comportamento del codice.

## Giudizio

La direzione è buona e corrisponde allo scopo del progetto: un motore di
prova per il game design, con regole spiegabili e trasferibili, dati
componibili, battaglie deterministiche e scenari sia su griglia sia senza.
La separazione fra comandi, effetti, eventi e presentazione è una base
adatta. Anche il banco di prova dà alle nuove meccaniche un criterio concreto.

La specifica, però, non è ancora pronta per essere implementata come un unico
contratto. Le singole aree sono leggibili e spesso precise; nei punti in cui
si incontrano rimangono ordini di esecuzione incompatibili o sottintesi. Il
problema principale è il ciclo di vita: annuncio della skill, costo, reazioni,
effetti, inizio/fine turno ed esito della battaglia. Prima di procedere con
l'implementazione conviene fissare questi passaggi una volta sola e farli
valere in tutte le aree.

I documenti chiamano molte scelte «decise il 10 dicembre», mentre
[Note.md](../../scratchpad/Note.md) raccoglie decisioni aggiornate al 9
dicembre e non contiene ancora queste regole dettagliate. Poiché il piano
assegna all'utente le decisioni di design, non deduco dal solo testo che ogni
scelta descritta sia già stata approvata. Fino alla conferma, le considero
proposte dell'autore della specifica.

## Cosa funziona

- **Il perimetro è verificabile.** Le quattro battaglie richiedono meccaniche
  riconoscibili e sufficienti a guidare il lavoro, senza promettere copie
  complete dei giochi di riferimento.
- **Gli eventi come contratto osservabile** collegano motore, registro,
  laboratorio e futuro frontend; la valutazione simultanea delle reazioni a
  uno stesso evento evita che il loro ordine di applicazione alteri le
  condizioni delle altre.
- **Determinismo e legalità enumerabile** sostengono esperimenti confrontabili
  e forniscono in futuro una base chiara per i gambit.
- **Risorse, stati, condizioni e modificatori condividono mattoni semplici.**
  La specifica distingue inoltre i colpi dalle fonti di danno indiretto.
- **Il modello senza griglia è esplicito.** Riutilizza timeline, effetti,
  reazioni e obiettivi eliminando le regole spaziali che non si applicano.
- **La documentazione dà esempi e casi limite**, non solo nomi di classi o
  strutture del codice. Questo serve all'obiettivo di poter reimplementare il
  motore in un altro ambiente.

## Punti da risolvere prima dell'implementazione

| Priorità | Punto | Perché blocca una specifica unica | Lavoro necessario |
|---|---|---|---|
| Alta | Ordine della skill e dei costi | [Risorse e stati](../resources-and-statuses.md) paga i costi dopo l'evento «skill usata». Per la regola di [Eventi e reazioni](../events-and-reactions.md), le reazioni all'evento vengono prima dei figli, quindi possono spendere o cambiare la risorsa prima del costo della skill. Non è definito cosa accade se l'attore viene messo KO o il costo non è più disponibile. | Scrivere la sequenza canonica di validazione, annuncio, costo, rotazione, effetti e reazioni; decidere quali parti sono già impegnate quando un comando è accettato. |
| Alta | Vocabolario e ciclo degli eventi | Gli eventi sono descritti sia come fatti già accaduti sia come annunci di fatti futuri. L'elenco non definisce per ogni evento quando viene emesso, i campi obbligatori, i ruoli causa/soggetto, quali portatori ascoltano né se eventi di servizio come «reazione scattata» attivino altre reazioni. | Aggiungere una tabella normativa evento per evento: momento, payload, portatori eleggibili, condizioni disponibili e ordine. Distinguere chiaramente annunci, fatti e notifiche di registro. |
| Alta | Sequenza del turno | Le aree menzionano recupero risorse, periodici, zone, controllo del turno saltato, durata degli stati, trigger di turno iniziato/chiusura e avanzamento timeline, ma non danno una sequenza completa comune. La valutazione delle reazioni dipende dall'ordine. | Definire una sola sequenza dall'avvio del turno all'inserimento della voce successiva in timeline, indicando dove partono eventi e reazioni e quando si azzerano i limiti «per turno». |
| Alta | Esito e chiusura della battaglia | Gli obiettivi si valutano a fine catena; si dice anche che le reazioni alla fine della battaglia possono scattare, ma che l'esito resta fissato. Non è definito l'evento che annuncia la fine, se le sue reazioni possono ancora mutare lo stato o come si rappresentano vittoria/sconfitta simultanee nel registro. | Definire il punto di fissaggio dell'esito e gli eventi ammessi dopo quel punto; specificare come dialoghi finali e altre reazioni vengono registrati senza riaprire la battaglia. |
| Alta | Limite minimo del danno | La formula del colpo termina con «almeno 1». Così resistenza o moltiplicatori che portano il danno a zero infliggono comunque 1 HP. Potrebbe essere una regola voluta, ma non è esplicitata come scelta di design e non è chiaro come modellare un'immunità senza usare uno scudo. | Confermare se un colpo può fare zero danni; chiarire come resistenza elementale, minimo e annullamento si combinano. |
| Media | Conteggio dei turni | Timeline e condizioni usano «turni iniziati» della battaglia o dell'unità; la regia parla di «turno 4 della battaglia»; la timeline conta i turni delle unità e il limite dello scenario ferma l'avvio del turno 1001. In una timeline a prontezza non ci sono round naturali. | Definire un contatore globale di attivazioni, i contatori per unità e il significato esatto di «turno N» per obiettivi, trigger e limite. |
| Media | Invarianti sullo stato | Il modello dice che solo gli effetti cambiano lo stato, ma timeline, esecuzione dei comandi, contatori, limiti delle reazioni, orientamento, ingresso/uscita e generatore casuale hanno transizioni interne. | Separare gli effetti configurabili dalle transizioni interne del motore e dichiarare quali transizioni producono eventi. Rendere precisa la regola senza far dipendere la reimplementazione da dettagli di Python. |
| Media | Dati e replay | I modelli di unità possono sovrascrivere «qualunque campo», ma sono specificate solo alcune regole di fusione. Il replay copia i contenuti e registra comandi/eventi, ma non è chiaro come conservi comandi illegali, fine turno automatica, versione del motore e stato al momento di un'interruzione. | Specificare merge per campo e snapshot risolto; definire cosa si registra per input rifiutati e comandi automatici, e come il replay segnala una divergenza. |

### Dettagli che dipendono da questi punti

1. **Reazioni e portatori:** precisare quando si consuma un limite «una volta
   per turno/battaglia», se una passiva ancora presente su un'unità KO ascolta,
   come si trattano evento e portatore quando causa e soggetto coincidono, e
   come si identifica un'istanza dopo rimozione o riapplicazione di uno stato.
   La regola dell'origine arresta le ricorsioni, ma non sostituisce queste
   definizioni.
2. **Effetti condizionati e costi:** il controllo per destinatario al momento
   dell'applicazione è utile. Va chiarito se un costo è un normale effetto
   condizionato e se una serie di costi è atomica.
3. **Risorse:** «imposta» deve dire se limita il valore a 0..max, come fa
   già il guadagno/perdita, e quali validazioni si applicano a per_turn.
4. **Colpi:** oltre al minimo, fissare soglie e arrotondamenti esatti di
   schivata, critico, roll, resistenza e riduzioni; specificare se eventi di
   danno a 0 HP, danno assorbito e KO sono distinti e in che ordine.
5. **Timeline:** dichiarare i valori ammessi di velocità e velocità di
   carica, inclusi zero e valori negativi; chiarire l'effetto di anticipo e
   ritardo quando una voce è già pronta e l'ordine degli effetti che
   modificano una carica in corso.
6. **Modelli di unità e replay:** indicare se mappe di risorse/statistiche si
   uniscono campo per campo, se le liste sostituiscono sempre quelle del
   modello e se il replay conserva i contenuti grezzi o la composizione già
   risolta. Un replay dovrebbe anche poter riprodurre le scelte automatiche
   della UI come comandi registrati.

## Revisione per area

1. **[Eventi e reazioni](../events-and-reactions.md)** è il nucleo più
   importante e la parte meglio motivata: ordine, snapshot e origine delle
   reazioni danno una semantica leggibile. Rimane il bisogno di un contratto
   completo degli eventi e di una distinzione rigorosa tra annuncio e fatto.
2. **[Il colpo](../hits.md)** rende visibili le fasi necessarie per schivata,
   scudi e Defensive Mode. La separazione dal danno indiretto è utile. Il
   minimo di 1 e alcuni dettagli numerici della formula restano decisioni
   sostanziali, non solo omissioni editoriali.
3. **[La timeline](../timeline.md)** dà un modello di prontezza comprensibile
   e include esempi numerici. Le transizioni a inizio/fine turno, il conteggio
   globale e il trattamento dei valori di velocità richiedono un'unica
   definizione condivisa.
4. **[La regia](../direction.md)** copre con dati obiettivi, dialoghi,
   riserve e uscite. L'esempio di Undertale dimostra che un'azione non basata
   sul danno è possibile. Va allineata al contratto degli eventi e alla
   fissazione dell'esito.
5. **[Risorse e stati](../resources-and-statuses.md)** generalizza gli AP e
   offre una costruzione semplice per break, scudi e posture. L'ordine di
   pagamento dei costi confligge con l'annuncio della skill; il valore
   impostato e le interazioni durata/cariche/gruppo vanno precisati.
6. **[Lo spazio](../space.md)** definisce altezza, movimento, orientamento e
   il caso senza griglia con esempi verificabili. Va chiarito come mira e
   destinatari si fissano se le reazioni all'annuncio muovono o rimuovono
   unità prima degli effetti della skill.
7. **[Modificatori e condizioni](../conditions.md)** è riutilizzabile e
   precisa bene il contesto io/altro, la logica booleana e i dati mancanti.
   Deve ereditare i ruoli evento formalizzati nell'area eventi; il contatore
   di turni dipende dalla definizione della timeline.
8. **[Comandi e legalità](../commands.md)** risponde al requisito dei gambit:
   i comandi validi sono enumerabili e l'anteprima non consuma i dadi reali.
   Servono la stessa sequenza comando/skill/costo e una regola esplicita per
   registrare fine turno automatica e input illegali nel replay.
9. **[Contenuti, replay e fine della battaglia](../content.md)** dà una buona
   direzione per validazione, determinismo e snapshot riproducibili. Merge dei
   modelli, formato del replay, numero di turno e semantica dell'interruzione
   devono diventare normativi.
10. **[Il modello dei dati](../data-model.md)** è una sintesi leggibile e
    correttamente segnalata come da confermare. Non può ancora essere la
    specifica definitiva: raccoglie campi, ma lascia aperti alcuni valori
    ammessi e contraddice in pratica «solo gli effetti cambiano lo stato» se
    le transizioni interne non vengono descritte.

## Allineamento della documentazione

- [Copertura](../coverage.md) dice ancora che la scelta sull'uso degli eventi
  come ingresso delle reazioni è «da decidere», ma
  [Eventi e reazioni](../events-and-reactions.md) la marca come scelta B già
  decisa il 10 dicembre. Va chiarito lo stato della decisione e aggiornato uno
  dei due testi.
- [Indice generale](../../README.md) e coverage.md classificano diverse
  scelte come «decise»; il registro delle decisioni non ne riporta ancora i
  dettagli. Dopo la conferma, conviene registrare in Note.md solo le scelte
  effettivamente adottate e mantenere nelle aree i collegamenti alla regola
  normativa.
- Roadmap e banco di prova sono coerenti sullo scopo generale. La copertura
  descrive però il minimo da emulare, non ancora scenari completi con numeri,
  sequenze attese e criterio di completamento per ogni battaglia.

## Prossimo passo consigliato

Fare un passaggio breve e mirato sul **ciclo canonico di una catena**: comando
accettato, skill annunciata, costi, reazioni, effetti e controllo dell'esito;
poi estendere la stessa tabella all'inizio e alla fine del turno. È il punto
che sblocca e allinea quasi tutte le aree. Quando l'ordine è chiaro, aggiornare
coverage.md e Note.md in base alle scelte confermate; solo dopo trattare
il modello dei dati come sintesi normativa.
