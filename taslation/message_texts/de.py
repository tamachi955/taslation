"""German (Deutsch) templates for `taslation.messages` (see `taslation.message_texts`): Sie, as the window; its buttons
as the window names them (Stopp).

Machine-translated; no native review."""

TEMPLATES: dict[str, str] = {
    "batch.reply_unusable": "die Antwort des Modells war nicht verwendbar",
    "batch.note_gave_up": "nach wiederholten Fehlschlägen aufgegeben: {units:Seiteneinheit|Seiteneinheiten}; sie werden beim Lesen ihrer Seite übersetzt",
    "batch.note_retry_failed": "Anfrage für {bubbles:Zeile|Zeilen} fehlgeschlagen ({error}); neuer Versuch in zwei Hälften",
    "batch.note_retry_unusable": "Anfrage für {bubbles:Zeile|Zeilen} kam unbrauchbar zurück; neuer Versuch in zwei Hälften",
    "batch.note_unit_failed": "Seiteneinheit {unit}: {error}; wird beim Lesen ihrer Seite übersetzt",
    "batch.note_incomplete": ("unvollständig zurückgekommen: {incomplete} von {units:Seiteneinheit|Seiteneinheiten}; "
                              "neue Anfrage dafür"),
    "batch.note_unit_incomplete": ("Seiteneinheit {unit}: unvollständige Übersetzung; was fehlt, wird beim Lesen "
                                   "ihrer Seite übersetzt"),
    "viewer.gone": "TASlation kann das Viewer-Fenster nicht sehen. Prüfen Sie, ob es offen und nicht minimiert ist.",
    "viewer.no_area": "TASlation kann das Viewer-Fenster nicht sehen. Prüfen Sie, ob es offen und nicht minimiert ist.",
    "viewer.windows_only": "Fensteraufnahme gibt es nur unter Windows",
    "viewer.api_failed": "TASlation kann das Viewer-Fenster nicht sehen. Prüfen Sie, ob es offen und nicht minimiert ist.",
    "viewer.window_api_failed": "TASlation kann das Viewer-Fenster nicht sehen. Prüfen Sie, ob es offen und nicht minimiert ist.",
    "viewer.empty_rect": "TASlation kann das Viewer-Fenster nicht sehen. Prüfen Sie, ob es offen und nicht minimiert ist.",
    "viewer.error": "{detail}",
    "viewer.wayland_full_screen": "Lassen Sie den Viewer den ganzen Bildschirm füllen: Unter Wayland liest TASlation ihn nur, solange er den Bildschirm füllt.",
    "viewer.wayland_asking": "Wählen Sie das Viewer-Fenster im Freigabedialog des Desktops.",
    "viewer.wayland_stopped": "Das Viewer-Fenster wird nicht mehr freigegeben. Wählen Sie den Viewer in TASlation erneut, um es freizugeben.",
    "viewer.wayland_not_shared": "Es wurde kein Fenster freigegeben. Wählen Sie den Viewer in TASlation erneut, um es freizugeben.",
    "viewer.wayland_no_portal": "Dieser Desktop hat kein Portal zur Bildschirmfreigabe, das TASlation unter Wayland braucht.",
    "viewer.wayland_no_window_source": "Dieser Desktop gibt nur ganze Bildschirme frei, kein einzelnes Fenster, das TASlation unter Wayland braucht.",
    "viewer.wayland_share_failed": "Der Desktop hat das Fenster nicht freigegeben. Wählen Sie den Viewer in TASlation erneut, um es noch einmal zu versuchen.",
    "viewer.wayland_asking_both": "Wählen Sie das Viewer-Fenster im Freigabedialog des Desktops und auch den Bildschirm, auf dem es liegt, sofern der Viewer nicht den ganzen Bildschirm füllen soll.",
    "viewer.wayland_asking_screen": "Wählen Sie im Freigabedialog des Desktops den Bildschirm, auf dem der Viewer liegt: TASlation sucht dort nur, wo sein Fenster ist.",
    "viewer.wayland_fill_or_share": "Lassen Sie den Viewer den ganzen Bildschirm füllen, oder wählen Sie den Viewer in TASlation erneut, um auch den Bildschirm freizugeben, auf dem er liegt: TASlation findet sein Fenster dann dort.",
    "viewer.wayland_not_found": "TASlation findet das Viewer-Fenster auf dem freigegebenen Bildschirm nicht. Prüfen Sie, ob es auf diesem Bildschirm liegt und nichts es verdeckt.",
    "viewer.wayland_screen_only": "Es wurde nur ein Bildschirm freigegeben, nicht das Viewer-Fenster. Wählen Sie den Viewer in TASlation erneut und im Dialog sein Fenster.",
    "viewer.wayland_screen_unseen": "TASlation erhält kein Bild des freigegebenen Bildschirms und findet das Viewer-Fenster darauf daher nicht. Lassen Sie den Viewer den ganzen Bildschirm füllen: TASlation liest ihn dann ohne den Bildschirm.",
    "pipeline.stage_finding": "Sprechblasen werden gesucht...",
    "pipeline.stage_reading": "Text wird gelesen {done}/{total}...",
    "pipeline.stage_translating": "{bubbles:Sprechblase wird|Sprechblasen werden} mit {translator} übersetzt...",
    "pipeline.stage_rendering": "Seite wird gezeichnet...",
    "pipeline.no_translator": "kein Übersetzer eingerichtet",
    "pipeline.cancelled": "abgebrochen",
    "pipeline.from_cache": "{bubbles:Zeile|Zeilen} aus früheren Übersetzungen angezeigt.",
    "pipeline.translated": "{bubbles:Zeile|Zeilen} in {seconds:.0f} s übersetzt.",
    "pipeline.to_review": "{review:Zeile ist|Zeilen sind} einen Blick wert: Durchsehen > Übersetzungen prüfen (Seite)...",
    "pipeline.page_error": "{error}",
    "pipeline.no_content": "Keine Seite im Viewer gefunden. Prüfen Sie, ob das Buch offen ist, oder verwenden Sie Datei > Lesebereich von Hand festlegen...",
    "ollama.unreachable": "TASlation konnte das Übersetzungsprogramm nicht erreichen. Drücken Sie gleich Übersetzen; es startet von selbst.",
    "ollama.model_missing": ("Das Übersetzungsmodell {model} ist nicht installiert. Führen Sie install.cmd erneut "
                             "aus, um es zu installieren."),
    "ollama.http_error": "Das Übersetzungsprogramm hat abgelehnt ({status}). Drücken Sie Übersetzen, um es noch einmal zu versuchen; wiederholt es sich, starten Sie den PC neu.",
    "ollama.timeout": "Die Übersetzung hat zu lange gedauert. Drücken Sie Übersetzen, um es noch einmal zu versuchen.",
    "ollama.connection_failed": ("Das Übersetzungsprogramm antwortet nicht mehr. Drücken Sie Übersetzen, um es noch einmal zu versuchen."),
    "ollama.bad_json": "Das Übersetzungsprogramm gab eine Antwort, die TASlation nicht verwenden konnte. Drücken Sie Übersetzen, um es noch einmal zu versuchen.",
    "ollama.reported_error": "Das Übersetzungsprogramm gab eine Antwort, die TASlation nicht verwenden konnte. Drücken Sie Übersetzen, um es noch einmal zu versuchen.",
    "ollama.broke_off": "Das Übersetzungsprogramm gab eine Antwort, die TASlation nicht verwenden konnte. Drücken Sie Übersetzen, um es noch einmal zu versuchen.",
    "ollama.bad_answer": "Das Übersetzungsprogramm gab eine Antwort, die TASlation nicht verwenden konnte. Drücken Sie Übersetzen, um es noch einmal zu versuchen.",
    "ollama.not_loopback": "die Adresse des Übersetzungsprogramms muss eine Loopback-Adresse (dieser Computer) mit http sein, erhalten: „{url}“",
    "ollama.slow": "Das Übersetzungsprogramm antwortet langsam (es lädt vielleicht noch). Stopp bricht diese Seite ab.",
    "ollama.no_answer": "Das Übersetzungsprogramm hat {seconds:.0f} s lang nicht geantwortet, daher fragt TASlation es noch einmal.",
    "ollama.restarting": "Das Übersetzungsprogramm antwortet immer noch nicht, daher startet TASlation es neu...",
    "ollama.not_answering": ("Das Übersetzungsprogramm auf diesem Computer antwortet nicht. Starten Sie es (oder "
                             "TASlation) neu und drücken Sie dann Übersetzen."),
    "ollama.loaded": "Übersetzer bereit.",
    "ollama.loading": "Übersetzer wird vorbereitet...",
    "ollama.gpu_unusable": "Die Übersetzung läuft auf dem Prozessor, weil das Übersetzungsprogramm die Grafikkarte nicht nutzen konnte (ihr Treiber ist vielleicht zu alt). Das Übersetzen dauert länger.",
    "translator.failed": "{detail}",
    "ocr.model_missing": ("Der Teil, der Japanisch liest, fehlt. Doppelklicken Sie auf install.cmd im TASlation-Ordner. Bereits übersetzte Seiten werden weiter angezeigt."),
    "ocr.error": "{detail}",
    "ocr.one_reader": "Das Lesen des Japanischen läuft in der einfachen Form. Ein Doppelklick auf install.cmd verbessert es.",
    "layout.classical": "Schrift auf der Zeichnung wird auf die einfache Art gesucht. Ein Doppelklick auf install.cmd findet mehr davon.",
    "health.ollama_not_installed": ("Das Übersetzungsprogramm ist nicht installiert. Doppelklicken Sie auf install.cmd im TASlation-Ordner."),
    "health.ollama_no_answer": ("Das Übersetzungsprogramm ist nicht gestartet. Starten Sie den PC neu und öffnen Sie TASlation dann wieder. Bereits übersetzte Seiten können weiter gelesen werden."),
    "health.engine_library_missing": "Das Übersetzungsprogramm kann nicht starten: Die Systembibliothek {library} fehlt. Installieren Sie sie mit der Paketverwaltung Ihres Systems und öffnen Sie TASlation dann wieder. Bereits übersetzte Seiten können weiter gelesen werden.",
    "health.ocr_missing": ("Der Teil, der Japanisch liest, fehlt. Doppelklicken Sie auf install.cmd im TASlation-Ordner. Bereits übersetzte Seiten werden weiter angezeigt."),
    "pipeline.no_text": "Kein Text auf dieser Seite.",
    "rename.unreadable": "{path} kann nicht gelesen werden. Verschieben Sie die Datei aus {folder} und versuchen Sie es noch einmal.",
    "rename.busy": "{path} kann gerade nicht geöffnet werden. Schließen Sie das Programm, das die Datei hält, und versuchen Sie es noch einmal.",
    "rename.in_way": "{path} steht im Weg. Verschieben Sie die Datei aus {folder} und versuchen Sie es noch einmal.",
    "rename.no_name": "Dieser Name bezeichnet kein Buch; geben Sie dem Buch einen eigenen Namen.",
    "rename.same_name": "Das Buch heißt bereits {book}.",
    "store.protected": "{files:gespeicherte Datei|gespeicherte Dateien} geschützt: Ab jetzt kann nur dieser Windows-Benutzer sie öffnen, auf diesem Computer.",
    "store.not_protected": "Noch nicht geschützt: {files:gespeicherte Datei|gespeicherte Dateien}, die ein anderes Programm geöffnet hat. TASlation versucht es beim nächsten Start erneut.",
    "store.not_here": "Dieser Windows-Benutzer kann {files:gespeicherte Datei|gespeicherte Dateien} auf diesem Computer nicht öffnen: gespeichert von einem anderen Windows-Benutzer oder auf einem anderen Computer, oder beschädigt. TASlation überschreibt sie nie: Ein solches Buch beginnt neu, und seine Datei bleibt unter einem neuen Namen daneben liegen. Um die Übersetzungen eines Buchs hierher zu holen, exportieren Sie sie dort, wo sie gespeichert wurden (Datei > Übersetzungsregal... > Übersetzungen exportieren...), und importieren Sie diese Datei hier (Importieren...).",
    "store.set_aside": "Dieser Windows-Benutzer kann eine gespeicherte Datei dieses Buchs auf diesem Computer nicht öffnen: Sie wurde von einem anderen Windows-Benutzer oder auf einem anderen Computer gespeichert, oder sie ist beschädigt. Sie bleibt als {path} erhalten, und das Buch beginnt hier neu. Um seine Übersetzungen hierher zu holen, exportieren Sie sie dort, wo sie gespeichert wurden (Datei > Übersetzungsregal... > Übersetzungen exportieren...), und importieren Sie diese Datei hier (Importieren...).",
    # the translation model the target language chooses (translate/models.py, translate/plamo.py)
    "translator.model_missing": "Das Übersetzungsmodell für diese Sprache, {name}, ist nicht installiert. Führen Sie install.cmd erneut aus, um es zu installieren.",
    "translator.other_model": "Das Übersetzungsmodell für diese Sprache, {name}, ist nicht installiert; vorerst wird mit {used} übersetzt. Führen Sie install.cmd erneut aus, um {name} zu installieren.",
    "plamo.cannot_write": "Das in den Einstellungen gewählte Modell kann nicht in diese Sprache übersetzen. Entfernen Sie translator_model aus der Einstellungsdatei, dann wählt TASlation selbst das passende Modell.",
}

# Linux and macOS: the codes whose text above names install.cmd, as said where TASlation is installed again with
# install.sh, run in a terminal in its folder (`taslation.messages.TEMPLATES_ELSEWHERE`, `taslation.systemtexts`)
TEMPLATES_ELSEWHERE: dict[str, str] = {
    "ollama.model_missing": "Das Übersetzungsmodell {model} ist nicht installiert. Um es zu installieren, öffnen Sie ein Terminal im TASlation-Ordner und führen Sie ./install.sh erneut aus.",
    "translator.model_missing": "Das Übersetzungsmodell für diese Sprache, {name}, ist nicht installiert. Um es zu installieren, öffnen Sie ein Terminal im TASlation-Ordner und führen Sie ./install.sh erneut aus.",
    "translator.other_model": "Das Übersetzungsmodell für diese Sprache, {name}, ist nicht installiert; vorerst wird mit {used} übersetzt. Um {name} zu installieren, öffnen Sie ein Terminal im TASlation-Ordner und führen Sie ./install.sh erneut aus.",
    "ocr.model_missing": "Der Teil, der Japanisch liest, fehlt. Öffnen Sie ein Terminal im TASlation-Ordner und führen Sie ./install.sh aus. Bereits übersetzte Seiten werden weiter angezeigt.",
    "ocr.one_reader": "Das Lesen des Japanischen läuft in der einfachen Form. Um es zu verbessern, öffnen Sie ein Terminal im TASlation-Ordner und führen Sie ./install.sh aus.",
    "layout.classical": "Schrift auf der Zeichnung wird auf die einfache Art gesucht. Um mehr davon zu finden, öffnen Sie ein Terminal im TASlation-Ordner und führen Sie ./install.sh aus.",
    "health.ollama_not_installed": "Das Übersetzungsprogramm ist nicht installiert. Öffnen Sie ein Terminal im TASlation-Ordner und führen Sie ./install.sh aus.",
    "health.ocr_missing": "Der Teil, der Japanisch liest, fehlt. Öffnen Sie ein Terminal im TASlation-Ordner und führen Sie ./install.sh aus. Bereits übersetzte Seiten werden weiter angezeigt.",
}

# Linux and macOS: the codes whose text above names a part of Windows (the PC, a Windows user), as said there
# (`taslation.messages.TEMPLATES_WORDS`, `taslation.systemtexts`); macOS's own words after them
TEMPLATES_WORDS: dict[str, str] = {
    "ollama.http_error": "Das Übersetzungsprogramm hat abgelehnt ({status}). Drücken Sie Übersetzen, um es noch einmal zu versuchen; wiederholt es sich, starten Sie den Computer neu.",
    "health.ollama_no_answer": "Das Übersetzungsprogramm ist nicht gestartet. Starten Sie den Computer neu und öffnen Sie TASlation dann wieder. Bereits übersetzte Seiten können weiter gelesen werden.",
    "store.protected": "{files:gespeicherte Datei|gespeicherte Dateien} geschützt: Ab jetzt kann nur dieser Benutzer sie öffnen, auf diesem Computer.",
    "store.not_here": "Dieser Benutzer kann {files:gespeicherte Datei|gespeicherte Dateien} auf diesem Computer nicht öffnen: gespeichert von einem anderen Benutzer oder auf einem anderen Computer, oder beschädigt. TASlation überschreibt sie nie: Ein solches Buch beginnt neu, und seine Datei bleibt unter einem neuen Namen daneben liegen. Um die Übersetzungen eines Buchs hierher zu holen, exportieren Sie sie dort, wo sie gespeichert wurden (Datei > Übersetzungsregal... > Übersetzungen exportieren...), und importieren Sie diese Datei hier (Importieren...).",
    "store.set_aside": "Dieser Benutzer kann eine gespeicherte Datei dieses Buchs auf diesem Computer nicht öffnen: Sie wurde von einem anderen Benutzer oder auf einem anderen Computer gespeichert, oder sie ist beschädigt. Sie bleibt als {path} erhalten, und das Buch beginnt hier neu. Um seine Übersetzungen hierher zu holen, exportieren Sie sie dort, wo sie gespeichert wurden (Datei > Übersetzungsregal... > Übersetzungen exportieren...), und importieren Sie diese Datei hier (Importieren...).",
}
TEMPLATES_MAC_WORDS: dict[str, str] = {
    "ollama.http_error": "Das Übersetzungsprogramm hat abgelehnt ({status}). Drücken Sie Übersetzen, um es noch einmal zu versuchen; wiederholt es sich, starten Sie den Mac neu.",
    "health.ollama_no_answer": "Das Übersetzungsprogramm ist nicht gestartet. Starten Sie den Mac neu und öffnen Sie TASlation dann wieder. Bereits übersetzte Seiten können weiter gelesen werden.",
}

# in an installed package (`taslation.messages.TEMPLATES_PACKAGED`): no install.cmd there
TEMPLATES_PACKAGED: dict[str, str] = {
    "ollama.model_missing": "Das Übersetzungsmodell {model} ist nicht installiert. Schließen Sie TASlation und starten Sie es erneut: Dann bietet es an, es herunterzuladen.",
    "translator.model_missing": "Das Übersetzungsmodell für diese Sprache, {name}, ist nicht installiert. Datei > Modell herunterladen installiert es.",
    "translator.other_model": "Das Übersetzungsmodell für diese Sprache, {name}, ist nicht installiert; vorerst wird mit {used} übersetzt. Datei > Modell herunterladen installiert {name}.",
    "ocr.model_missing": "Der Teil, der Japanisch liest, fehlt. Schließen Sie TASlation und starten Sie es erneut: Dann bietet es an, ihn herunterzuladen. Bereits übersetzte Seiten werden weiter angezeigt.",
    "ocr.one_reader": "Das Lesen des Japanischen läuft in der einfachen Form. Schließen Sie TASlation und starten Sie es erneut: Dann bietet es an, herunterzuladen, was fehlt.",
    "layout.classical": "Schrift auf der Zeichnung wird auf die einfache Art gesucht.",
    "health.ollama_not_installed": "Das Übersetzungsprogramm fehlt in den Dateien von TASlation. Reparieren Sie TASlation unter Einstellungen > Apps, oder installieren Sie es neu.",
    "health.ocr_missing": "Der Teil, der Japanisch liest, fehlt. Schließen Sie TASlation und starten Sie es erneut: Dann bietet es an, ihn herunterzuladen. Bereits übersetzte Seiten werden weiter angezeigt.",
}
