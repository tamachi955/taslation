"""Italian (Italiano) templates for `taslation.messages` (see `taslation.message_texts`): tu, as the window; its
buttons as the window names them (Ferma).

Machine-translated; no native review."""

TEMPLATES: dict[str, str] = {
    "batch.reply_unusable": "la risposta del modello non è utilizzabile",
    "batch.note_gave_up": "rinuncia dopo errori ripetuti per {units} unità di pagina; vengono tradotte durante la lettura della pagina",
    "batch.note_retry_failed": "la richiesta per {bubbles:riga|righe} non è riuscita ({error}); nuovo tentativo in due metà",
    "batch.note_retry_unusable": "la richiesta per {bubbles:riga|righe} è tornata inutilizzabile; nuovo tentativo in due metà",
    "batch.note_unit_failed": "unità di pagina {unit}: {error}; verrà tradotta durante la lettura della pagina",
    "batch.note_incomplete": "unità di pagina incomplete: {incomplete} su {units}; nuova richiesta per quelle",
    "batch.note_unit_incomplete": ("unità di pagina {unit}: traduzione incompleta; ciò che manca verrà tradotto "
                                   "durante la lettura della pagina"),
    "viewer.gone": "TASlation non vede la finestra del visualizzatore. Controlla che sia aperta e non ridotta a icona.",
    "viewer.no_area": "TASlation non vede la finestra del visualizzatore. Controlla che sia aperta e non ridotta a icona.",
    "viewer.windows_only": "la cattura delle finestre è disponibile solo su Windows",
    "viewer.api_failed": "TASlation non vede la finestra del visualizzatore. Controlla che sia aperta e non ridotta a icona.",
    "viewer.window_api_failed": "TASlation non vede la finestra del visualizzatore. Controlla che sia aperta e non ridotta a icona.",
    "viewer.empty_rect": "TASlation non vede la finestra del visualizzatore. Controlla che sia aperta e non ridotta a icona.",
    "viewer.error": "{detail}",
    "pipeline.stage_finding": "Ricerca delle nuvolette...",
    "pipeline.stage_reading": "Lettura del testo {done}/{total}...",
    "pipeline.stage_translating": "Traduzione di {bubbles:nuvoletta|nuvolette} con {translator}...",
    "pipeline.stage_rendering": "Disegno della pagina...",
    "pipeline.no_translator": "nessun traduttore configurato",
    "pipeline.cancelled": "annullato",
    "pipeline.from_cache": "{bubbles:riga mostrata|righe mostrate} da traduzioni precedenti.",
    "pipeline.translated": "{bubbles:riga tradotta|righe tradotte} in {seconds:.0f} s.",
    "pipeline.to_review": "{review:riga merita|righe meritano} un'occhiata (con Modalità lettore disattivata, Rivedi > Controlla traduzioni (pagina)...).",
    "pipeline.page_error": "{error}",
    "pipeline.no_content": "Nessuna pagina trovata nel visualizzatore. Controlla che il libro sia aperto, oppure usa File > Imposta a mano la zona di lettura...",
    "ollama.unreachable": "TASlation non è riuscito a raggiungere il programma di traduzione. Premi Traduci tra un momento; si avvia da solo.",
    "ollama.model_missing": "Il modello di traduzione {model} non è installato. Esegui di nuovo install.cmd per "
                             "installarlo.",
    "ollama.http_error": "Il programma di traduzione ha rifiutato ({status}). Premi Traduci per riprovare; se si ripete, riavvia il PC.",
    "ollama.timeout": "La traduzione ha richiesto troppo tempo. Premi Traduci per riprovare.",
    "ollama.connection_failed": "Il programma di traduzione ha smesso di rispondere. Premi Traduci per riprovare.",
    "ollama.bad_json": "Il programma di traduzione ha dato una risposta che TASlation non ha potuto usare. Premi Traduci per riprovare.",
    "ollama.reported_error": "Il programma di traduzione ha dato una risposta che TASlation non ha potuto usare. Premi Traduci per riprovare.",
    "ollama.broke_off": "Il programma di traduzione ha dato una risposta che TASlation non ha potuto usare. Premi Traduci per riprovare.",
    "ollama.bad_answer": ("Il programma di traduzione ha dato una risposta che TASlation non ha potuto usare. Premi Traduci per riprovare."),
    "ollama.not_loopback": ("l'URL di Ollama deve essere un indirizzo http(s) di loopback (questo computer); ricevuto "
                            "«{url}»"),
    "ollama.slow": "Il programma di traduzione è lento a rispondere (forse sta ancora caricando). Ferma annulla questa pagina.",
    "ollama.no_answer": "Il programma di traduzione non ha risposto per {seconds:.0f} s, quindi TASlation glielo chiede di nuovo.",
    "ollama.restarting": "Il programma di traduzione continua a non rispondere, quindi TASlation lo riavvia...",
    "ollama.not_answering": ("Il programma di traduzione su questo computer non risponde. Riavvialo (o riavvia "
                             "TASlation), poi premi Traduci."),
    "ollama.loaded": "Traduttore pronto.",
    "ollama.loading": "Preparazione del traduttore...",
    "ollama.partly_on_gpu": "Solo il {percent}% del traduttore entra nella scheda grafica, quindi la traduzione sarà lenta. Chiudi gli altri programmi che usano la scheda grafica.",
    "translator.failed": "{detail}",
    "ocr.model_missing": ("Manca la parte che legge il giapponese. Fai doppio clic su install.cmd nella cartella di TASlation. Le pagine già tradotte restano visibili."),
    "ocr.error": "{detail}",
    "ocr.one_reader": "La lettura del giapponese funziona in forma di base. Fai doppio clic su install.cmd per migliorarla.",
    "layout.classical": "Il testo sul disegno viene cercato in modo base. Fai doppio clic su install.cmd per trovarne di più.",
    "health.ollama_down": ("Il programma di traduzione non è in esecuzione, quindi le pagine nuove non si possono tradurre. TASlation prova ad avviarlo alla pagina successiva; se questo resta, riavvia il PC. Le pagine già tradotte si possono ancora leggere."),
    "health.ollama_not_installed": "Il programma di traduzione non è installato. Fai doppio clic su install.cmd nella cartella di TASlation.",
    "health.ollama_no_answer": ("Il programma di traduzione non si è avviato. Riavvia il PC, poi riapri TASlation. Le pagine già tradotte si possono ancora leggere."),
    "health.model_missing": ("Il modello di traduzione {model} non è installato. Esegui di nuovo install.cmd per "
                             "installarlo."),
    "health.chosen_model_missing": ("Il modello {model} scelto nelle impostazioni non è installato in Ollama. Esegui "
                                    "in un terminale: {command}"),
    "health.ocr_missing": ("Manca la parte che legge il giapponese. Fai doppio clic su install.cmd nella cartella di TASlation. Le pagine già tradotte restano visibili."),
    "health.other_model": ("{wanted} non è installato in Ollama; per ora si traduce con {used}. Esegui di nuovo "
                           "install.cmd per installare {wanted}."),
    "health.chosen_other_model": ("{wanted}, scelto nelle impostazioni, non è installato in Ollama; per ora si "
                                  "traduce con {used}. Per installare {wanted}, esegui in un terminale: {command}"),
    "pipeline.no_text": "Nessun testo in questa pagina.",
    "rename.unreadable": "{path} non si può leggere. Spostalo fuori da {folder}, poi riprova.",
    "rename.busy": "{path} non si può aprire ora. Chiudi il programma che lo tiene, poi riprova.",
    "rename.in_way": "{path} è d'intralcio. Spostalo fuori da {folder}, poi riprova.",
    "rename.no_name": "Quel nome non indica nessun libro; dai al libro un nome suo.",
    "rename.same_name": "Il libro si chiama già {book}.",
    "store.protected": "Protetti {files:file salvato|file salvati}: d'ora in poi solo questo utente di Windows può aprirli, su questo computer.",
    "store.not_protected": "Non ancora protetti: {files:file salvato|file salvati}, aperti da un altro programma. TASlation riproverà al prossimo avvio.",
    "store.not_here": "Questo utente di Windows non può aprire su questo computer {files:file salvato|file salvati}: salvati da un altro utente di Windows o su un altro computer, oppure danneggiati. TASlation non li sovrascrive mai: un libro così riparte da zero, e il suo file resta accanto con un nuovo nome. Per portare qui le traduzioni di un libro, esportale dove sono state salvate (File > Scaffale delle traduzioni... > Esporta (cifrato)...) e importa qui quel file (Importa...).",
    "store.set_aside": "Questo utente di Windows non può aprire su questo computer un file salvato di questo libro: è stato salvato da un altro utente di Windows o su un altro computer, oppure è danneggiato. Resta come {path}, e il libro qui riparte da zero. Per portare qui le sue traduzioni, esportale dove sono state salvate (File > Scaffale delle traduzioni... > Esporta (cifrato)...) e importa qui quel file (Importa...).",
    # the translation model the target language chooses (translate/models.py, translate/plamo.py)
    "translator.model_missing": "Il modello di traduzione per questa lingua, {name}, non è installato. Esegui di nuovo install.cmd per installarlo.",
    "translator.other_model": "Il modello di traduzione per questa lingua, {name}, non è installato; per ora si traduce con {used}. Esegui di nuovo install.cmd per installare {name}.",
    "plamo.cannot_write": "Il modello scelto nelle impostazioni non può tradurre in questa lingua. Togli translator_model dal file delle impostazioni e TASlation sceglierà da solo il modello giusto.",
}
