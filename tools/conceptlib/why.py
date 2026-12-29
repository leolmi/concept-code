"""Il perché di ogni segnalazione del controllo: uno per codice, non per frase.

Per ciascun codice: il motivo, al massimo `SHORT` caratteri, che si legge accanto alla segnalazione; e il
dettaglio, che si apre a richiesta e dice che cosa fare.
"""
SHORT = 60

WHY = {
    'ERR01': ('Può riferirsi a più cose.',
              'Chi legge o realizza il programma dovrebbe indovinare quale. Scrivi il termine al posto del pronome: '
              '«l\'Importo dell\'Ordine», non «il suo Importo».'),
    'ERR03': ('Non si sa se gli estremi contano.',
              'Con «tra 100 e 500», 100 e 500 possono valere o no. Aggiungi (inclusi) se valgono, (esclusi) se no.'),
    'ERR07': ('Non si può verificare.',
              'Ognuno la intende a modo suo. Scrivi una quantità, una durata o una condizione precisa.'),
    'ERR08': ('L\'ordine dell\'elenco sarebbe casuale.',
              'Senza un ordinamento lo stesso elenco può uscire ogni volta diverso. Scrivi per quale dato è ordinato.'),
    'ERR10': ('Il programma non dice che cos\'è.',
              'Una parola con la maiuscola è un termine e deve essere dichiarata. Dichiarala, correggi il nome, '
              'o usa la minuscola se è una parola comune.'),
    'ERR11': ('Quello che c\'è scritto verrebbe ignorato.',
              'Il linguaggio riconosce solo le etichette previste per quell\'elemento. Spesso è un errore di battitura.'),
    'ERR12': ('Chi realizza sceglierebbe al posto tuo.',
              'Il programma contiene qualcosa che dipende da questa convenzione. Dichiarala in concept.md.'),
    'ERR13': ('Una parte del programma resterebbe fuori.',
              'I moduli elencati in concept.md e i file della cartella devono corrispondere, uno a uno.'),
    'ERR14': ('Nessuno dei moduli si capisce da solo.',
              'Se due moduli si usano a vicenda, non ce n\'è uno da cui partire. Sposta ciò che hanno in comune in uno '
              'solo, o in un terzo.'),
    'ERR15': ('Un caso resterebbe senza un valore.',
              'Ogni segnaposto prende il valore dalla colonna con lo stesso nome: devono corrispondere, ogni riga deve '
              'avere tutte le celle, e serve la colonna del risultato atteso.'),
    'ERR16': ('Non si sa da quale situazione parte l\'esempio.',
              'Un esempio può riprendere lo stato di un altro citandone il nome: il nome deve esistere nel modulo, '
              'essere unico e non riportare all\'esempio di partenza.'),
    'ERR17': ('Un attore dice chi agisce, non quali dati ha.',
              'Per registrarlo serve un concetto con i suoi dati. Dichiara il concetto e collegalo all\'attore.'),
    'ERR18': ('Sembrerebbero lo stesso termine.',
              'I nomi si confrontano senza la desinenza, per riconoscere singolari e plurali. Cambiane uno.'),
    'ERR19': ('Non c\'è niente da realizzare o da verificare.',
              'Un\'azione deve cambiare qualcosa o restituire un risultato, e un esempio può verificare solo un risultato '
              'che l\'azione dichiara.'),
    'ERR20': ('Non dice a chi o a che cosa serve.',
              'Una funzionalità cita almeno un elemento. Un compito ha un solo attore, un risultato e almeno un\'azione, '
              'un\'interrogazione o una reazione.'),
    'ERR21': ('Non si sa a quale funzionalità appartiene.',
              'Ogni azione, reazione o servizio sta in una sola funzionalità. Lascialo in quella principale.'),
    'WRN01': ('Niente mostra come deve comportarsi.',
              'Dagli esempi nascono i test. Aggiungine almeno uno in cui l\'azione riesce.'),
    'WRN02': ('Chi viene fermato non saprebbe il motivo.',
              'Scrivi il messaggio da mostrare quando la condizione non vale.'),
    'WRN03': ('Niente porta mai a questo stato.',
              'Manca l\'azione o la reazione che lo assegna, oppure lo stato non serve.'),
    'WRN04': ('Non ce ne sarebbe mai uno.',
              'Manca l\'azione che lo crea. Se i dati arrivano da fuori, dichiara il sistema che li custodisce.'),
    'WRN06': ('Una regola nella descrizione non viene applicata.',
              'La descrizione serve solo a spiegare. Se è una regola, spostala fra le regole.'),
    'WRN07': ('Non si sa quale valore dargli.',
              'Scrivi la regola con cui il sistema lo assegna o, se il concetto è custodito da un sistema esterno, '
              'che cosa ci si aspetta da quel sistema.'),
    'WRN08': ('L\'attore non può arrivarci.',
              'Serve una schermata iniziale per l\'attore, e da lì un percorso fino a ogni sua schermata.'),
    'WRN09': ('Con questo layout non si saprebbe dove mostrarla.',
              'Aggiungi la schermata a una finestra del layout.'),
    'WRN10': ('Nessun test verificherebbe questo rifiuto.',
              'Dagli esempi nascono i test. Aggiungi un esempio in cui l\'azione è rifiutata con questo messaggio.'),
    'WRN11': ('Quel risultato non comparirebbe mai.',
              'Il risultato si vede solo dove si esegue l\'azione. Permetti l\'azione in questa schermata, o togli il risultato.'),
    'WRN12': ('Non si sa a che cosa serve.',
              'Il programma dichiara delle funzionalità, ma nessuna cita questo elemento. Aggiungilo a una, o toglilo se '
              'non serve.'),
    'INT01': ('Si potrebbe realizzare in modo sbagliato.',
              'La frase non ha nessuna delle forme previste dal linguaggio, quindi non c\'è un solo modo di tradurla. '
              'Riscrivila in una di quelle forme.'),
    'FMT01': ('Un ordine fisso aiuta a trovare le cose.',
              'Il significato non cambia. Sposta la dichiarazione secondo l\'ordine dei tipi.'),
    'FMT02': ('Un ordine fisso aiuta a trovare le cose.',
              'Il significato non cambia. Riordina le clausole.'),
}

# Ciò che trova la mappa, senza un codice.
UNREACHABLE = ('L\'attore non potrebbe mai eseguirla.',
               'Permetti l\'azione in una schermata dell\'attore, o aggiungi il percorso per arrivarci.')
