"""Dutch (Nederlands) templates for `taslation.messages` (see `taslation.message_texts`): u, as the window; its
buttons as the window names them (Stop).

Machine-translated; no native review."""

TEMPLATES: dict[str, str] = {
    "batch.reply_unusable": "het antwoord van het model was onbruikbaar",
    "batch.note_gave_up": "opgegeven na herhaalde fouten: {units:pagina-eenheid|pagina-eenheden}; ze worden vertaald wanneer hun pagina wordt gelezen",
    "batch.note_retry_failed": "verzoek voor {bubbles:regel|regels} mislukt ({error}); nieuwe poging in twee helften",
    "batch.note_retry_unusable": "verzoek voor {bubbles:regel|regels} kwam onbruikbaar terug; nieuwe poging in twee helften",
    "batch.note_unit_failed": "pagina-eenheid {unit}: {error}; wordt vertaald wanneer de pagina wordt gelezen",
    "batch.note_incomplete": ("onvolledig teruggekomen: {incomplete} van {units:pagina-eenheid|pagina-eenheden}; nieuwe "
                              "aanvraag daarvoor"),
    "batch.note_unit_incomplete": ("pagina-eenheid {unit}: onvolledige vertaling; wat ontbreekt wordt vertaald "
                                   "wanneer de pagina wordt gelezen"),
    "viewer.gone": "TASlation kan het venster van de viewer niet zien. Controleer of het open is en niet geminimaliseerd.",
    "viewer.no_area": "TASlation kan het venster van de viewer niet zien. Controleer of het open is en niet geminimaliseerd.",
    "viewer.windows_only": "vensteropname is alleen beschikbaar op Windows",
    "viewer.api_failed": "TASlation kan het venster van de viewer niet zien. Controleer of het open is en niet geminimaliseerd.",
    "viewer.window_api_failed": "TASlation kan het venster van de viewer niet zien. Controleer of het open is en niet geminimaliseerd.",
    "viewer.empty_rect": "TASlation kan het venster van de viewer niet zien. Controleer of het open is en niet geminimaliseerd.",
    "viewer.error": "{detail}",
    "viewer.wayland_full_screen": "Laat de viewer het hele scherm vullen: onder Wayland leest TASlation hem alleen zolang hij het scherm vult.",
    "viewer.wayland_asking": "Kies het venster van de viewer in het deelvenster van het bureaublad.",
    "viewer.wayland_stopped": "Het venster van de viewer wordt niet meer gedeeld. Kies de viewer opnieuw in TASlation om het te delen.",
    "viewer.wayland_not_shared": "Er is geen venster gedeeld. Kies de viewer opnieuw in TASlation om het te delen.",
    "viewer.wayland_no_portal": "Dit bureaublad heeft geen portaal voor schermdelen, dat TASlation onder Wayland nodig heeft.",
    "viewer.wayland_no_window_source": "Dit bureaublad deelt alleen hele schermen, geen afzonderlijk venster, wat TASlation onder Wayland nodig heeft.",
    "viewer.wayland_share_failed": "Het bureaublad heeft het venster niet gedeeld. Kies de viewer opnieuw in TASlation om het nog eens te proberen.",
    "viewer.wayland_asking_both": "Kies het venster van de viewer in het deelvenster van het bureaublad, en ook het scherm waarop het staat, tenzij de viewer het hele scherm moet vullen.",
    "viewer.wayland_asking_screen": "Kies in het deelvenster van het bureaublad het scherm waarop de viewer staat: TASlation zoekt daar alleen waar zijn venster is.",
    "viewer.wayland_fill_or_share": "Laat de viewer het hele scherm vullen, of kies de viewer opnieuw in TASlation om ook het scherm te delen waarop hij staat: TASlation vindt zijn venster dan daar.",
    "viewer.wayland_not_found": "TASlation vindt het venster van de viewer niet op het gedeelde scherm. Controleer of het op dat scherm staat en of niets het bedekt.",
    "viewer.wayland_screen_only": "Er is alleen een scherm gedeeld, niet het venster van de viewer. Kies de viewer opnieuw in TASlation en kies zijn venster in het deelvenster.",
    "viewer.wayland_screen_unseen": "TASlation ontvangt geen beeld van het gedeelde scherm en vindt het venster van de viewer daar dus niet. Laat de viewer het hele scherm vullen: TASlation leest hem dan zonder het scherm.",
    "pipeline.stage_finding": "Tekstballonnen zoeken...",
    "pipeline.stage_reading": "Tekst lezen {done}/{total}...",
    "pipeline.stage_translating": "{bubbles:tekstballon|tekstballonnen} vertalen met {translator}...",
    "pipeline.stage_rendering": "Pagina tekenen...",
    "pipeline.no_translator": "geen vertaler ingesteld",
    "pipeline.cancelled": "geannuleerd",
    "pipeline.from_cache": "{bubbles:regel|regels} getoond uit eerdere vertalingen.",
    "pipeline.translated": "{bubbles:regel|regels} vertaald in {seconds:.0f} s.",
    "pipeline.to_review": "{review:regel is|regels zijn} een blik waard: Nakijken > Vertalingen controleren (pagina)...",
    "pipeline.page_error": "{error}",
    "pipeline.no_content": "Geen pagina gevonden in de viewer. Controleer of het boek open is, of gebruik Bestand > Leesgebied handmatig instellen...",
    "ollama.unreachable": "TASlation kon het vertaalprogramma niet bereiken. Druk zo meteen op Vertalen; het start vanzelf.",
    "ollama.model_missing": ("Het vertaalmodel {model} is niet geïnstalleerd. Voer install.cmd opnieuw uit om het te "
                             "installeren."),
    "ollama.http_error": "Het vertaalprogramma weigerde ({status}). Druk op Vertalen om het opnieuw te proberen; gebeurt het weer, start uw pc dan opnieuw op.",
    "ollama.timeout": "De vertaling duurde te lang. Druk op Vertalen om het opnieuw te proberen.",
    "ollama.connection_failed": ("Het vertaalprogramma reageert niet meer. Druk op Vertalen om het opnieuw te proberen."),
    "ollama.bad_json": "Het vertaalprogramma gaf een antwoord waar TASlation niets mee kon. Druk op Vertalen om het opnieuw te proberen.",
    "ollama.reported_error": "Het vertaalprogramma gaf een antwoord waar TASlation niets mee kon. Druk op Vertalen om het opnieuw te proberen.",
    "ollama.broke_off": "Het vertaalprogramma gaf een antwoord waar TASlation niets mee kon. Druk op Vertalen om het opnieuw te proberen.",
    "ollama.bad_answer": "Het vertaalprogramma gaf een antwoord waar TASlation niets mee kon. Druk op Vertalen om het opnieuw te proberen.",
    "ollama.not_loopback": "het adres van het vertaalprogramma moet een loopback-adres (deze computer) met http zijn, gekregen: '{url}'",
    "ollama.slow": "Het vertaalprogramma reageert traag (het is misschien nog aan het laden). Stop annuleert deze pagina.",
    "ollama.no_answer": "Het vertaalprogramma heeft {seconds:.0f} s niet gereageerd, dus TASlation vraagt het opnieuw.",
    "ollama.restarting": "Het vertaalprogramma reageert nog steeds niet, dus TASlation start het opnieuw...",
    "ollama.not_answering": ("Het vertaalprogramma op deze computer reageert niet. Start het opnieuw (of start "
                             "TASlation opnieuw) en druk daarna op Vertalen."),
    "ollama.loaded": "Vertaler klaar.",
    "ollama.loading": "Vertaler wordt klaargezet...",
    "ollama.gpu_unusable": "De vertaling draait op de processor, omdat het vertaalprogramma de videokaart niet kon gebruiken (het stuurprogramma is misschien te oud). Vertalen gaat trager.",
    "translator.failed": "{detail}",
    "ocr.model_missing": ("Het deel dat Japans leest ontbreekt. Dubbelklik op install.cmd in de TASlation-map. Al vertaalde pagina's blijven zichtbaar."),
    "ocr.error": "{detail}",
    "ocr.one_reader": "Het lezen van Japans draait in de basisvorm. Dubbelklik op install.cmd om het te verbeteren.",
    "layout.classical": "Tekst op de tekening wordt op de basismanier gezocht. Dubbelklik op install.cmd om er meer te vinden.",
    "health.ollama_not_installed": "Het vertaalprogramma is niet geïnstalleerd. Dubbelklik op install.cmd in de TASlation-map.",
    "health.ollama_no_answer": ("Het vertaalprogramma is niet gestart. Start uw pc opnieuw op en open TASlation daarna weer. Al vertaalde pagina's kunnen nog worden gelezen."),
    "health.engine_library_missing": "Het vertaalprogramma kan niet starten: de systeembibliotheek {library} ontbreekt. Installeer die met het pakketbeheer van uw systeem en open TASlation daarna weer. Al vertaalde pagina's kunnen nog worden gelezen.",
    "health.ocr_missing": ("Het deel dat Japans leest ontbreekt. Dubbelklik op install.cmd in de TASlation-map. Al vertaalde pagina's blijven zichtbaar."),
    "pipeline.no_text": "Geen tekst op deze pagina.",
    "rename.unreadable": "{path} kan niet worden gelezen. Haal het uit {folder} en probeer het opnieuw.",
    "rename.busy": "{path} kan nu niet worden geopend. Sluit het programma dat het vasthoudt en probeer het opnieuw.",
    "rename.in_way": "{path} staat in de weg. Haal het uit {folder} en probeer het opnieuw.",
    "rename.no_name": "Die naam noemt geen boek; geef het boek een eigen naam.",
    "rename.same_name": "Het boek heet al {book}.",
    "store.protected": "{files:bewaard bestand|bewaarde bestanden} beveiligd: voortaan kan alleen deze Windows-gebruiker ze openen, op deze computer.",
    "store.not_protected": "Nog niet beveiligd: {files:bewaard bestand|bewaarde bestanden}, geopend door een ander programma. TASlation probeert het bij de volgende start opnieuw.",
    "store.not_here": "Deze Windows-gebruiker kan {files:bewaard bestand|bewaarde bestanden} op deze computer niet openen: bewaard door een andere Windows-gebruiker of op een andere computer, of beschadigd. TASlation overschrijft ze nooit: zo'n boek begint opnieuw, en het bestand blijft ernaast staan onder een nieuwe naam. Om de vertalingen van een boek hierheen te halen, exporteert u ze waar ze bewaard zijn (Bestand > Boekenkast met vertalingen... > Vertalingen exporteren...) en importeert u dat bestand hier (Importeren...).",
    "store.set_aside": "Deze Windows-gebruiker kan een bewaard bestand van dit boek op deze computer niet openen: het is bewaard door een andere Windows-gebruiker of op een andere computer, of het is beschadigd. Het blijft bewaard als {path}, en het boek begint hier opnieuw. Om de vertalingen hierheen te halen, exporteert u ze waar ze bewaard zijn (Bestand > Boekenkast met vertalingen... > Vertalingen exporteren...) en importeert u dat bestand hier (Importeren...).",
    # the translation model the target language chooses (translate/models.py, translate/plamo.py)
    "translator.model_missing": "Het vertaalmodel voor deze taal, {name}, is niet geïnstalleerd. Voer install.cmd opnieuw uit om het te installeren.",
    "translator.other_model": "Het vertaalmodel voor deze taal, {name}, is niet geïnstalleerd; voorlopig wordt met {used} vertaald. Voer install.cmd opnieuw uit om {name} te installeren.",
    "plamo.cannot_write": "Het model dat in de instellingen is gekozen, kan niet naar deze taal vertalen. Haal translator_model uit het instellingenbestand, dan kiest TASlation zelf het juiste model.",
}

# Linux and macOS: the codes whose text above names install.cmd, as said where TASlation is installed again with
# install.sh, run in a terminal in its folder (`taslation.messages.TEMPLATES_ELSEWHERE`, `taslation.systemtexts`)
TEMPLATES_ELSEWHERE: dict[str, str] = {
    "ollama.model_missing": "Het vertaalmodel {model} is niet geïnstalleerd. Open om het te installeren een terminal in de TASlation-map en voer ./install.sh opnieuw uit.",
    "translator.model_missing": "Het vertaalmodel voor deze taal, {name}, is niet geïnstalleerd. Open om het te installeren een terminal in de TASlation-map en voer ./install.sh opnieuw uit.",
    "translator.other_model": "Het vertaalmodel voor deze taal, {name}, is niet geïnstalleerd; voorlopig wordt met {used} vertaald. Open om {name} te installeren een terminal in de TASlation-map en voer ./install.sh opnieuw uit.",
    "ocr.model_missing": "Het deel dat Japans leest ontbreekt. Open een terminal in de TASlation-map en voer ./install.sh uit. Al vertaalde pagina's blijven zichtbaar.",
    "ocr.one_reader": "Het lezen van Japans draait in de basisvorm. Open om het te verbeteren een terminal in de TASlation-map en voer ./install.sh uit.",
    "layout.classical": "Tekst op de tekening wordt op de basismanier gezocht. Open om er meer te vinden een terminal in de TASlation-map en voer ./install.sh uit.",
    "health.ollama_not_installed": "Het vertaalprogramma is niet geïnstalleerd. Open een terminal in de TASlation-map en voer ./install.sh uit.",
    "health.ocr_missing": "Het deel dat Japans leest ontbreekt. Open een terminal in de TASlation-map en voer ./install.sh uit. Al vertaalde pagina's blijven zichtbaar.",
}

# Linux and macOS: the codes whose text above names a part of Windows (the PC, a Windows user), as said there
# (`taslation.messages.TEMPLATES_WORDS`, `taslation.systemtexts`); macOS's own words after them
TEMPLATES_WORDS: dict[str, str] = {
    "ollama.http_error": "Het vertaalprogramma weigerde ({status}). Druk op Vertalen om het opnieuw te proberen; gebeurt het weer, start uw computer dan opnieuw op.",
    "health.ollama_no_answer": "Het vertaalprogramma is niet gestart. Start uw computer opnieuw op en open TASlation daarna weer. Al vertaalde pagina's kunnen nog worden gelezen.",
    "store.protected": "{files:bewaard bestand|bewaarde bestanden} beveiligd: voortaan kan alleen deze gebruiker ze openen, op deze computer.",
    "store.not_here": "Deze gebruiker kan {files:bewaard bestand|bewaarde bestanden} op deze computer niet openen: bewaard door een andere gebruiker of op een andere computer, of beschadigd. TASlation overschrijft ze nooit: zo'n boek begint opnieuw, en het bestand blijft ernaast staan onder een nieuwe naam. Om de vertalingen van een boek hierheen te halen, exporteert u ze waar ze bewaard zijn (Bestand > Boekenkast met vertalingen... > Vertalingen exporteren...) en importeert u dat bestand hier (Importeren...).",
    "store.set_aside": "Deze gebruiker kan een bewaard bestand van dit boek op deze computer niet openen: het is bewaard door een andere gebruiker of op een andere computer, of het is beschadigd. Het blijft bewaard als {path}, en het boek begint hier opnieuw. Om de vertalingen hierheen te halen, exporteert u ze waar ze bewaard zijn (Bestand > Boekenkast met vertalingen... > Vertalingen exporteren...) en importeert u dat bestand hier (Importeren...).",
}
TEMPLATES_MAC_WORDS: dict[str, str] = {
    "ollama.http_error": "Het vertaalprogramma weigerde ({status}). Druk op Vertalen om het opnieuw te proberen; gebeurt het weer, start uw Mac dan opnieuw op.",
    "health.ollama_no_answer": "Het vertaalprogramma is niet gestart. Start uw Mac opnieuw op en open TASlation daarna weer. Al vertaalde pagina's kunnen nog worden gelezen.",
}

# in an installed package (`taslation.messages.TEMPLATES_PACKAGED`): no install.cmd there
TEMPLATES_PACKAGED: dict[str, str] = {
    "ollama.model_missing": "Het vertaalmodel {model} is niet geïnstalleerd. Sluit TASlation en start het opnieuw: het biedt dan aan het te downloaden.",
    "translator.model_missing": "Het vertaalmodel voor deze taal, {name}, is niet geïnstalleerd. Bestand > Model downloaden installeert het.",
    "translator.other_model": "Het vertaalmodel voor deze taal, {name}, is niet geïnstalleerd; voorlopig wordt met {used} vertaald. Bestand > Model downloaden installeert {name}.",
    "ocr.model_missing": "Het deel dat Japans leest ontbreekt. Sluit TASlation en start het opnieuw: het biedt dan aan het te downloaden. Al vertaalde pagina's blijven zichtbaar.",
    "ocr.one_reader": "Het lezen van Japans draait in de basisvorm. Sluit TASlation en start het opnieuw: het biedt dan aan te downloaden wat ontbreekt.",
    "layout.classical": "Tekst op de tekening wordt op de basismanier gezocht.",
    "health.ollama_not_installed": "Het vertaalprogramma ontbreekt in de bestanden van TASlation. Herstel TASlation in Instellingen > Apps of installeer het opnieuw.",
    "health.ocr_missing": "Het deel dat Japans leest ontbreekt. Sluit TASlation en start het opnieuw: het biedt dan aan het te downloaden. Al vertaalde pagina's blijven zichtbaar.",
}
