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
    "viewer.wayland_full_screen": "Fai occupare al visualizzatore tutto lo schermo: con Wayland TASlation lo legge solo mentre occupa lo schermo.",
    "viewer.wayland_asking": "Scegli la finestra del visualizzatore nella finestra di condivisione del desktop.",
    "viewer.wayland_stopped": "La finestra del visualizzatore non è più condivisa. Scegli di nuovo il visualizzatore in TASlation per condividerla.",
    "viewer.wayland_not_shared": "Nessuna finestra è stata condivisa. Scegli di nuovo il visualizzatore in TASlation per condividerla.",
    "viewer.wayland_no_portal": "Questo desktop non ha un portale di condivisione dello schermo, che a TASlation serve con Wayland.",
    "viewer.wayland_no_window_source": "Questo desktop condivide solo schermi interi, non una finestra, che è ciò che serve a TASlation con Wayland.",
    "viewer.wayland_share_failed": "Il desktop non ha condiviso la finestra. Scegli di nuovo il visualizzatore in TASlation per riprovare.",
    "viewer.wayland_asking_both": "Scegli la finestra del visualizzatore nella finestra di condivisione del desktop e anche lo schermo su cui si trova, a meno che il visualizzatore non debba occupare tutto lo schermo.",
    "viewer.wayland_asking_screen": "Scegli nella finestra di condivisione del desktop lo schermo su cui si trova il visualizzatore: TASlation vi cerca solo dove si trova la sua finestra.",
    "viewer.wayland_fill_or_share": "Fai occupare al visualizzatore tutto lo schermo, oppure scegli di nuovo il visualizzatore in TASlation per condividere anche lo schermo su cui si trova: TASlation vi troverà la sua finestra.",
    "viewer.wayland_not_found": "TASlation non trova la finestra del visualizzatore sullo schermo condiviso. Controlla che sia su quello schermo e che nulla la copra.",
    "viewer.wayland_screen_only": "È stato condiviso solo uno schermo, non la finestra del visualizzatore. Scegli di nuovo il visualizzatore in TASlation e scegli la sua finestra nella finestra di condivisione.",
    "viewer.wayland_screen_unseen": "TASlation non riceve alcuna immagine dello schermo condiviso, quindi non vi trova la finestra del visualizzatore. Fai occupare al visualizzatore tutto lo schermo: TASlation lo leggerà allora senza lo schermo.",
    "pipeline.stage_finding": "Ricerca delle nuvolette...",
    "pipeline.stage_reading": "Lettura del testo {done}/{total}...",
    "pipeline.stage_translating": "Traduzione di {bubbles:nuvoletta|nuvolette} con {translator}...",
    "pipeline.stage_rendering": "Disegno della pagina...",
    "pipeline.no_translator": "nessun traduttore configurato",
    "pipeline.cancelled": "annullato",
    "pipeline.from_cache": "{bubbles:riga mostrata|righe mostrate} da traduzioni precedenti.",
    "pipeline.translated": "{bubbles:riga tradotta|righe tradotte} in {seconds:.0f} s.",
    "pipeline.to_review": "{review:riga merita|righe meritano} un'occhiata: Rivedi > Controlla traduzioni (pagina)...",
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
    "ollama.not_loopback": "l'indirizzo del programma di traduzione deve essere un indirizzo http di loopback (questo computer); ricevuto «{url}»",
    "ollama.slow": "Il programma di traduzione è lento a rispondere (forse sta ancora caricando). Ferma annulla questa pagina.",
    "ollama.no_answer": "Il programma di traduzione non ha risposto per {seconds:.0f} s, quindi TASlation glielo chiede di nuovo.",
    "ollama.restarting": "Il programma di traduzione continua a non rispondere, quindi TASlation lo riavvia...",
    "ollama.not_answering": ("Il programma di traduzione su questo computer non risponde. Riavvialo (o riavvia "
                             "TASlation), poi premi Traduci."),
    "ollama.loaded": "Traduttore pronto.",
    "ollama.loading": "Preparazione del traduttore...",
    "ollama.gpu_unusable": "La traduzione funziona sul processore, perché il programma di traduzione non ha potuto usare la scheda grafica (il suo driver potrebbe essere troppo vecchio). Tradurre è più lento.",
    "translator.failed": "{detail}",
    "ocr.model_missing": ("Manca la parte che legge il giapponese. Fai doppio clic su install.cmd nella cartella di TASlation. Le pagine già tradotte restano visibili."),
    "ocr.error": "{detail}",
    "ocr.one_reader": "La lettura del giapponese funziona in forma di base. Fai doppio clic su install.cmd per migliorarla.",
    "layout.classical": "Il testo sul disegno viene cercato in modo base. Fai doppio clic su install.cmd per trovarne di più.",
    "health.ollama_not_installed": "Il programma di traduzione non è installato. Fai doppio clic su install.cmd nella cartella di TASlation.",
    "health.ollama_no_answer": ("Il programma di traduzione non si è avviato. Riavvia il PC, poi riapri TASlation. Le pagine già tradotte si possono ancora leggere."),
    "health.engine_library_missing": "Il programma di traduzione non può avviarsi: manca la libreria di sistema {library}. Installala con il gestore di pacchetti del tuo sistema, poi riapri TASlation. Le pagine già tradotte si possono ancora leggere.",
    "health.ocr_missing": ("Manca la parte che legge il giapponese. Fai doppio clic su install.cmd nella cartella di TASlation. Le pagine già tradotte restano visibili."),
    "pipeline.no_text": "Nessun testo in questa pagina.",
    "rename.unreadable": "{path} non si può leggere. Spostalo fuori da {folder}, poi riprova.",
    "rename.busy": "{path} non si può aprire ora. Chiudi il programma che lo tiene, poi riprova.",
    "rename.in_way": "{path} è d'intralcio. Spostalo fuori da {folder}, poi riprova.",
    "rename.no_name": "Quel nome non indica nessun libro; dai al libro un nome suo.",
    "rename.same_name": "Il libro si chiama già {book}.",
    "store.protected": "Protetti {files:file salvato|file salvati}: d'ora in poi solo questo utente di Windows può aprirli, su questo computer.",
    "store.not_protected": "Non ancora protetti: {files:file salvato|file salvati}, aperti da un altro programma. TASlation riproverà al prossimo avvio.",
    "store.not_here": "Questo utente di Windows non può aprire su questo computer {files:file salvato|file salvati}: salvati da un altro utente di Windows o su un altro computer, oppure danneggiati. TASlation non li sovrascrive mai: un libro così riparte da zero, e il suo file resta accanto con un nuovo nome. Per portare qui le traduzioni di un libro, esportale dove sono state salvate (File > Scaffale delle traduzioni... > Esporta traduzioni...) e importa qui quel file (Importa...).",
    "store.set_aside": "Questo utente di Windows non può aprire su questo computer un file salvato di questo libro: è stato salvato da un altro utente di Windows o su un altro computer, oppure è danneggiato. Resta come {path}, e il libro qui riparte da zero. Per portare qui le sue traduzioni, esportale dove sono state salvate (File > Scaffale delle traduzioni... > Esporta traduzioni...) e importa qui quel file (Importa...).",
    # the translation model the target language chooses (translate/models.py, translate/plamo.py)
    "translator.model_missing": "Il modello di traduzione per questa lingua, {name}, non è installato. Esegui di nuovo install.cmd per installarlo.",
    "translator.other_model": "Il modello di traduzione per questa lingua, {name}, non è installato; per ora si traduce con {used}. Esegui di nuovo install.cmd per installare {name}.",
    "plamo.cannot_write": "Il modello scelto nelle impostazioni non può tradurre in questa lingua. Togli translator_model dal file delle impostazioni e TASlation sceglierà da solo il modello giusto.",
}

# Linux and macOS: the codes whose text above names install.cmd, as said where TASlation is installed again with
# install.sh, run in a terminal in its folder (`taslation.messages.TEMPLATES_ELSEWHERE`, `taslation.systemtexts`)
TEMPLATES_ELSEWHERE: dict[str, str] = {
    "ollama.model_missing": "Il modello di traduzione {model} non è installato. Per installarlo, apri un terminale nella cartella di TASlation ed esegui di nuovo ./install.sh.",
    "translator.model_missing": "Il modello di traduzione per questa lingua, {name}, non è installato. Per installarlo, apri un terminale nella cartella di TASlation ed esegui di nuovo ./install.sh.",
    "translator.other_model": "Il modello di traduzione per questa lingua, {name}, non è installato; per ora si traduce con {used}. Per installare {name}, apri un terminale nella cartella di TASlation ed esegui di nuovo ./install.sh.",
    "ocr.model_missing": "Manca la parte che legge il giapponese. Apri un terminale nella cartella di TASlation ed esegui ./install.sh. Le pagine già tradotte restano visibili.",
    "ocr.one_reader": "La lettura del giapponese funziona in forma di base. Per migliorarla, apri un terminale nella cartella di TASlation ed esegui ./install.sh.",
    "layout.classical": "Il testo sul disegno viene cercato in modo base. Per trovarne di più, apri un terminale nella cartella di TASlation ed esegui ./install.sh.",
    "health.ollama_not_installed": "Il programma di traduzione non è installato. Apri un terminale nella cartella di TASlation ed esegui ./install.sh.",
    "health.ocr_missing": "Manca la parte che legge il giapponese. Apri un terminale nella cartella di TASlation ed esegui ./install.sh. Le pagine già tradotte restano visibili.",
}

# Linux and macOS: the codes whose text above names a part of Windows (the PC, a Windows user), as said there
# (`taslation.messages.TEMPLATES_WORDS`, `taslation.systemtexts`); macOS's own words after them
TEMPLATES_WORDS: dict[str, str] = {
    "ollama.http_error": "Il programma di traduzione ha rifiutato ({status}). Premi Traduci per riprovare; se si ripete, riavvia il computer.",
    "health.ollama_no_answer": "Il programma di traduzione non si è avviato. Riavvia il computer, poi riapri TASlation. Le pagine già tradotte si possono ancora leggere.",
    "store.protected": "Protetti {files:file salvato|file salvati}: d'ora in poi solo questo utente può aprirli, su questo computer.",
    "store.not_here": "Questo utente non può aprire su questo computer {files:file salvato|file salvati}: salvati da un altro utente o su un altro computer, oppure danneggiati. TASlation non li sovrascrive mai: un libro così riparte da zero, e il suo file resta accanto con un nuovo nome. Per portare qui le traduzioni di un libro, esportale dove sono state salvate (File > Scaffale delle traduzioni... > Esporta traduzioni...) e importa qui quel file (Importa...).",
    "store.set_aside": "Questo utente non può aprire su questo computer un file salvato di questo libro: è stato salvato da un altro utente o su un altro computer, oppure è danneggiato. Resta come {path}, e il libro qui riparte da zero. Per portare qui le sue traduzioni, esportale dove sono state salvate (File > Scaffale delle traduzioni... > Esporta traduzioni...) e importa qui quel file (Importa...).",
}
TEMPLATES_MAC_WORDS: dict[str, str] = {
    "ollama.http_error": "Il programma di traduzione ha rifiutato ({status}). Premi Traduci per riprovare; se si ripete, riavvia il Mac.",
    "health.ollama_no_answer": "Il programma di traduzione non si è avviato. Riavvia il Mac, poi riapri TASlation. Le pagine già tradotte si possono ancora leggere.",
}

# in an installed package (`taslation.messages.TEMPLATES_PACKAGED`): no install.cmd there
TEMPLATES_PACKAGED: dict[str, str] = {
    "ollama.model_missing": "Il modello di traduzione {model} non è installato. Chiudi TASlation e riaprilo: allora propone di scaricarlo.",
    "translator.model_missing": "Il modello di traduzione per questa lingua, {name}, non è installato. File > Scarica il modello lo installa.",
    "translator.other_model": "Il modello di traduzione per questa lingua, {name}, non è installato; per ora si traduce con {used}. File > Scarica il modello installa {name}.",
    "ocr.model_missing": "Manca la parte che legge il giapponese. Chiudi TASlation e riaprilo: allora propone di scaricarla. Le pagine già tradotte restano visibili.",
    "ocr.one_reader": "La lettura del giapponese funziona in forma di base. Chiudi TASlation e riaprilo: allora propone di scaricare ciò che manca.",
    "layout.classical": "Il testo sul disegno viene cercato in modo base.",
    "health.ollama_not_installed": "Il programma di traduzione manca tra i file di TASlation. Ripara o reinstalla TASlation in Impostazioni > App.",
    "health.ocr_missing": "Manca la parte che legge il giapponese. Chiudi TASlation e riaprilo: allora propone di scaricarla. Le pagine già tradotte restano visibili.",
}
