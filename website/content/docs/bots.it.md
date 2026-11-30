# Bot e assistenti IA

Dove trovare i bot, come usare gli assistenti IA con la tua chiave, quanto costa e chi vede la tua conversazione con un bot.

## Cos'è un bot in Nevod

Un bot è un membro della rete come una persona, solo che risponde un programma. Ci sono bot semplici — per esempio **Echo** su Nevod Open ripete i tuoi messaggi, comodo per verificare che la connessione funzioni — e **assistenti IA** che rispondono con Claude, ChatGPT o Gemini.

## Dove trovare i bot

- **Nodi** → tocca un nodo: la sua pagina mostra i bot e le pagine che il nodo offre ai suoi utenti. Tocca un bot per aprire una chat con lui. Se non sei ancora registrato, l'app ti chiede un nome o un soprannome e ti registra su quel nodo.
- **Contatti → Su questo nodo**: i bot del tuo nodo di casa.

Su Nevod Open oggi funzionano **AI Assistant**, un assistente per tutto, e **Tolmach**, un traduttore.

I bot sui nodi privati li configura l'amministratore del nodo: quali bot hai dipende dal tuo nodo.

## Assistenti IA con la tua chiave

Gli assistenti IA di Nevod non hanno un proprio accesso a pagamento a Claude, ChatGPT o Gemini. Un bot risponde con **la tua chiave personale**: così scegli tu il provider e lo paghi direttamente, e né il nodo né gli sviluppatori di Nevod partecipano a questo pagamento.

**Come collegare una chiave:**

1. Apri una chat con un assistente IA. Compare «Questo bot risponde usando la tua chiave IA personale.» → **Aggiungi chiave IA**.
2. Se il bot funziona con più provider, scegli il **Provider**: Claude (Anthropic), ChatGPT (OpenAI) o Gemini (Google).
3. Ottieni una chiave sul sito del provider: il link **Dove trovo una chiave?** porta direttamente alla pagina giusta. Copia la chiave e incollala nel campo **Incolla la tua chiave API**.
4. Leggi dove vanno i tuoi messaggi, attiva **Accetto** e tocca **Verifica e salva**. L'app controlla che la chiave funzioni.

Fatto: puoi scrivere al bot. Per cambiare provider o chiave, usa il pulsante **Cambia** nella chat con il bot. Una chiave per provider vale per tutti i bot: se una chiave è già salvata, l'app propone **Usa la chiave salvata**.

## Foto, messaggi vocali e video

A un assistente IA puoi mandare non solo testo. **⊕ → Foto o video** e il microfono funzionano nella chat con un bot come con una persona.

| Cosa | Claude | ChatGPT | Gemini |
|---|---|---|---|
| Foto | ✓ | ✓ | ✓ |
| Messaggio vocale (fino a 10 minuti) | — | ✓ | ✓ |
| Video (fino a 50 MB) | — | — | ✓ |

A un messaggio vocale il bot risponde così: prima «Riconosciuto: …», cioè quello che ha sentito, e sotto la risposta. Se il tuo provider non capisce un messaggio del genere, il bot ti dice la chiave di quale provider serve. I documenti non si possono inviare a un bot con **File**.

Il bot ricorda l'ultima foto per 10 minuti: puoi fare altre domande su di essa senza inviarla di nuovo.

## Come risponde il bot

- Il bot risponde nella lingua dell'app, a meno che tu non ne chieda un'altra. Il traduttore Tolmach traduce nella lingua dell'app, e il testo che è già in quella lingua in inglese.
- Mentre il bot prepara la risposta, in cima alla chat compare «sta scrivendo…».
- Le risposte dell'IA possono richiedere tempo, soprattutto a messaggi vocali e video con una chiave gratuita. Se il provider non risponde entro il tempo scelto, il bot avvisa che il provider IA non risponde.

## Impostazioni dei bot IA

**Profilo → Sicurezza → Impostazioni dei bot IA**. Il tempo di attesa e il limite di token si possono cambiare anche nella finestra della chiave, nella chat con il bot (pulsante **Cambia**).

- **Chiavi salvate.** Scorri una chiave verso sinistra → **Elimina chiave**.
- **Attendi la risposta**: 1, 3, 5 o 10 minuti, quanto il bot aspetta la risposta del provider.
- **Limite di token per risposta**: da 1000 a 16.000, 8000 per impostazione predefinita. Il ragionamento del modello e la risposta condividono questo limite. Se una risposta non ci sta, il bot lo dice: aumenta il limite. Un limite più alto può costare di più sulla tua chiave.

Le impostazioni valgono per tutti i bot e si salvano subito.

## Quanto costa

Il provider fa pagare ogni richiesta, con le sue tariffe, dall'account a cui è collegata la tua chiave. Per conversare con un assistente si tratta di solito di piccole somme; alcuni provider hanno un livello gratuito con dei limiti. Tariffe e limiti li trovi sul sito del provider; lì puoi anche impostare un tetto di spesa per la chiave, così non spenderai mai più di quanto hai deciso.

## Chi vede la tua conversazione con un bot IA

Qui c'è la differenza rispetto a una conversazione normale.

- **La tua chiave** è salvata solo sul tuo telefono. A ogni messaggio va al bot cifrata; il bot la usa per una richiesta al provider e non la conserva.
- **I tuoi messaggi al bot** li decifra il nodo su cui gira il bot e li passa al provider scelto, altrimenti l'IA non potrebbe rispondere. **Il provider (Anthropic, OpenAI o Google) vede la tua conversazione con il bot** e la tratta secondo le proprie regole.
- **Foto, messaggi vocali e video** il bot li tiene in un file temporaneo solo fino alla risposta. Per Gemini il video viene caricato per quel tempo nello spazio di archiviazione di Google ed eliminato dopo la risposta. L'ultima foto il bot la tiene in memoria fino a 10 minuti e non la scrive mai su disco.
- Insieme alla chiave, l'app comunica al bot la lingua dell'app, perché risponda in quella lingua.
- Tra persone non cambia nulla: le conversazioni tra persone non le vedono né i nodi né i provider IA.

Perciò non mandare ai bot IA niente che non vuoi mostrare al provider: password, numeri di carta, dati personali di altri. Di più nell'[Informativa sulla privacy](../../privacy/), sezione 5.

> Le risposte dell'IA possono essere imprecise. Verifica ciò che è importante, soprattutto traduzioni di documenti e questioni mediche, legali e finanziarie.
