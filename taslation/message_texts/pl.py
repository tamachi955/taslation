"""Polish (Polski) templates for `taslation.messages` (see `taslation.message_texts`): the informal imperative, as the
window; its buttons as the window names them (Stop).

Polish has several plural forms: a count is written as a label ("dymków: 5", "stron: 21") or with a word that does
not change ("{minutes} min"), so that it reads right for every number.

Machine-translated; no native review.
"""

TEMPLATES: dict[str, str] = {
    "batch.reply_unusable": "nie udało się użyć odpowiedzi modelu",
    "batch.note_gave_up": "jednostek stron porzuconych po powtarzających się błędach: {units}; zostaną przetłumaczone podczas czytania ich strony",
    "batch.note_retry_failed": "żądanie (wierszy: {bubbles}) nie powiodło się ({error}); ponowna próba w dwóch połowach",
    "batch.note_retry_unusable": "żądanie (wierszy: {bubbles}) wróciło bezużyteczne; ponowna próba w dwóch połowach",
    "batch.note_unit_failed": "jednostka strony {unit}: {error}; zostanie przetłumaczona podczas czytania strony",
    "batch.note_incomplete": "niekompletnych jednostek stron: {incomplete} z {units}; ponowne żądanie dla nich",
    "batch.note_unit_incomplete": ("jednostka strony {unit}: niekompletne tłumaczenie; brakująca część zostanie "
                                   "przetłumaczona podczas czytania strony"),
    "viewer.gone": "TASlation nie widzi okna czytnika. Sprawdź, czy jest otwarte i niezminimalizowane.",
    "viewer.no_area": "TASlation nie widzi okna czytnika. Sprawdź, czy jest otwarte i niezminimalizowane.",
    "viewer.windows_only": "przechwytywanie okien działa tylko w systemie Windows",
    "viewer.api_failed": "TASlation nie widzi okna czytnika. Sprawdź, czy jest otwarte i niezminimalizowane.",
    "viewer.window_api_failed": "TASlation nie widzi okna czytnika. Sprawdź, czy jest otwarte i niezminimalizowane.",
    "viewer.empty_rect": "TASlation nie widzi okna czytnika. Sprawdź, czy jest otwarte i niezminimalizowane.",
    "viewer.error": "{detail}",
    "viewer.wayland_full_screen": "Niech czytnik wypełni cały ekran: w Waylandzie TASlation odczytuje go tylko wtedy, gdy wypełnia ekran.",
    "viewer.wayland_asking": "Wybierz okno czytnika w oknie udostępniania pulpitu.",
    "viewer.wayland_stopped": "Okno czytnika nie jest już udostępniane. Wybierz ponownie czytnik w TASlation, aby je udostępnić.",
    "viewer.wayland_not_shared": "Nie udostępniono żadnego okna. Wybierz ponownie czytnik w TASlation, aby je udostępnić.",
    "viewer.wayland_no_portal": "Ten pulpit nie ma portalu udostępniania ekranu, którego TASlation potrzebuje w Waylandzie.",
    "viewer.wayland_no_window_source": "Ten pulpit udostępnia tylko całe ekrany, a nie pojedyncze okno, którego TASlation potrzebuje w Waylandzie.",
    "viewer.wayland_share_failed": "Pulpit nie udostępnił okna. Wybierz ponownie czytnik w TASlation, aby spróbować jeszcze raz.",
    "viewer.wayland_asking_both": "Wybierz okno czytnika w oknie udostępniania pulpitu, a także ekran, na którym się znajduje, chyba że czytnik ma wypełniać cały ekran.",
    "viewer.wayland_asking_screen": "Wybierz w oknie udostępniania pulpitu ekran, na którym jest czytnik: TASlation szuka tam tylko położenia jego okna.",
    "viewer.wayland_fill_or_share": "Niech czytnik wypełni cały ekran albo wybierz ponownie czytnik w TASlation, aby udostępnić także ekran, na którym się znajduje: TASlation znajdzie tam jego okno.",
    "viewer.wayland_not_found": "TASlation nie może znaleźć okna czytnika na udostępnionym ekranie. Sprawdź, czy jest na tym ekranie i czy nic go nie zasłania.",
    "viewer.wayland_screen_only": "Udostępniono tylko ekran, a nie okno czytnika. Wybierz ponownie czytnik w TASlation i wybierz jego okno w oknie udostępniania.",
    "viewer.wayland_screen_unseen": "TASlation nie otrzymuje obrazu udostępnionego ekranu, więc nie znajduje na nim okna czytnika. Niech czytnik wypełni cały ekran: TASlation odczyta go wtedy bez ekranu.",
    "pipeline.stage_finding": "Szukanie dymków...",
    "pipeline.stage_reading": "Odczytywanie tekstu {done}/{total}...",
    "pipeline.stage_translating": "Tłumaczenie przez {translator} (dymków: {bubbles})...",
    "pipeline.stage_rendering": "Rysowanie strony...",
    "pipeline.no_translator": "nie skonfigurowano tłumacza",
    "pipeline.cancelled": "anulowano",
    "pipeline.from_cache": "Wiersze pokazane z wcześniejszych tłumaczeń: {bubbles}.",
    "pipeline.translated": "Przetłumaczone wiersze: {bubbles} ({seconds:.0f} s).",
    "pipeline.to_review": "Warto spojrzeć ({review}): Przegląd > Sprawdź tłumaczenia (strona)...",
    "pipeline.page_error": "{error}",
    "pipeline.no_content": "Nie znaleziono strony w czytniku. Sprawdź, czy książka jest otwarta, albo użyj Plik > Ustaw ręcznie obszar odczytu...",
    "ollama.unreachable": "TASlation nie może połączyć się z programem tłumaczącym. Naciśnij Przetłumacz za chwilę; uruchamia się sam.",
    "ollama.model_missing": "Model tłumaczenia {model} nie jest zainstalowany. Uruchom ponownie install.cmd, aby go "
                             "zainstalować.",
    "ollama.http_error": "Program tłumaczący odmówił ({status}). Naciśnij Przetłumacz, aby spróbować ponownie; jeśli to się powtórzy, uruchom komputer ponownie.",
    "ollama.timeout": "Tłumaczenie trwało zbyt długo. Naciśnij Przetłumacz, aby spróbować ponownie.",
    "ollama.connection_failed": ("Program tłumaczący przestał odpowiadać. Naciśnij Przetłumacz, aby spróbować ponownie."),
    "ollama.bad_json": "Program tłumaczący dał odpowiedź, której TASlation nie mógł użyć. Naciśnij Przetłumacz, aby spróbować ponownie.",
    "ollama.reported_error": "Program tłumaczący dał odpowiedź, której TASlation nie mógł użyć. Naciśnij Przetłumacz, aby spróbować ponownie.",
    "ollama.broke_off": "Program tłumaczący dał odpowiedź, której TASlation nie mógł użyć. Naciśnij Przetłumacz, aby spróbować ponownie.",
    "ollama.bad_answer": "Program tłumaczący dał odpowiedź, której TASlation nie mógł użyć. Naciśnij Przetłumacz, aby spróbować ponownie.",
    "ollama.not_loopback": "adres programu tłumaczącego musi być adresem http pętli zwrotnej (ten komputer); podano: „{url}”",
    "ollama.slow": "Program tłumaczący wolno odpowiada (może jeszcze się wczytuje). Stop anuluje tę stronę.",
    "ollama.no_answer": "Program tłumaczący nie odpowiadał przez {seconds:.0f} s, więc TASlation pyta go ponownie.",
    "ollama.restarting": "Program tłumaczący nadal nie odpowiada, więc TASlation uruchamia go ponownie...",
    "ollama.not_answering": ("Program tłumaczący na tym komputerze nie odpowiada. Uruchom go ponownie (lub uruchom "
                             "ponownie TASlation), a potem naciśnij Przetłumacz."),
    "ollama.loaded": "Tłumacz gotowy.",
    "ollama.loading": "Przygotowywanie tłumacza...",
    "ollama.gpu_unusable": "Tłumaczenie działa na procesorze, ponieważ program tłumaczący nie mógł użyć karty graficznej (jej sterownik może być zbyt stary). Tłumaczenie trwa dłużej.",
    "translator.failed": "{detail}",
    "ocr.model_missing": ("Brakuje części czytającej japoński. Kliknij dwukrotnie install.cmd w folderze TASlation. Strony już przetłumaczone nadal się wyświetlają."),
    "ocr.error": "{detail}",
    "ocr.one_reader": "Odczyt japońskiego działa w wersji podstawowej. Kliknij dwukrotnie install.cmd, aby go ulepszyć.",
    "layout.classical": "Tekst na rysunku jest wyszukiwany w sposób podstawowy. Kliknij dwukrotnie install.cmd, aby znaleźć go więcej.",
    "health.ollama_not_installed": "Program tłumaczący nie jest zainstalowany. Kliknij dwukrotnie install.cmd w folderze TASlation.",
    "health.ollama_no_answer": ("Program tłumaczący się nie uruchomił. Uruchom komputer ponownie, a potem znów otwórz TASlation. Strony już przetłumaczone można nadal czytać."),
    "health.engine_library_missing": "Program tłumaczący nie może się uruchomić: brakuje biblioteki systemowej {library}. Zainstaluj ją menedżerem pakietów swojego systemu, a potem znów otwórz TASlation. Strony już przetłumaczone można nadal czytać.",
    "health.ocr_missing": ("Brakuje części czytającej japoński. Kliknij dwukrotnie install.cmd w folderze TASlation. Strony już przetłumaczone nadal się wyświetlają."),
    "pipeline.no_text": "Na tej stronie nie ma tekstu.",
    "rename.unreadable": "Nie można odczytać {path}. Przenieś plik poza {folder} i spróbuj ponownie.",
    "rename.busy": "Nie można teraz otworzyć {path}. Zamknij program, który go trzyma, i spróbuj ponownie.",
    "rename.in_way": "{path} przeszkadza. Przenieś plik poza {folder} i spróbuj ponownie.",
    "rename.no_name": "Ta nazwa nie oznacza żadnej książki; nadaj książce własną nazwę.",
    "rename.same_name": "Książka już nazywa się {book}.",
    "store.protected": "Zabezpieczone zapisane pliki: {files}. Od teraz może je otworzyć tylko ten użytkownik systemu Windows, na tym komputerze.",
    "store.not_protected": "Jeszcze niezabezpieczone zapisane pliki: {files} (używa ich inny program). TASlation spróbuje ponownie przy następnym uruchomieniu.",
    "store.not_here": "Zapisane pliki, których ten użytkownik systemu Windows nie może otworzyć na tym komputerze: {files}. Zapisał je inny użytkownik systemu Windows lub inny komputer albo są uszkodzone. TASlation nigdy ich nie nadpisuje: taka książka zaczyna się od nowa, a jej plik zostaje obok pod nową nazwą. Aby przenieść tutaj tłumaczenia książki, wyeksportuj je tam, gdzie zostały zapisane (Plik > Półka z tłumaczeniami... > Eksportuj tłumaczenia...), i zaimportuj ten plik tutaj (Importuj...).",
    "store.set_aside": "Ten użytkownik systemu Windows nie może otworzyć na tym komputerze zapisanego pliku tej książki: zapisał go inny użytkownik systemu Windows lub inny komputer albo plik jest uszkodzony. Zostaje zachowany jako {path}, a książka zaczyna się tutaj od nowa. Aby przenieść tutaj jej tłumaczenia, wyeksportuj je tam, gdzie zostały zapisane (Plik > Półka z tłumaczeniami... > Eksportuj tłumaczenia...), i zaimportuj ten plik tutaj (Importuj...).",
    # the translation model the target language chooses (translate/models.py, translate/plamo.py)
    "translator.model_missing": "Model tłumaczenia dla tego języka, {name}, nie jest zainstalowany. Uruchom ponownie install.cmd, aby go zainstalować.",
    "translator.other_model": "Model tłumaczenia dla tego języka, {name}, nie jest zainstalowany; na razie tłumaczenie odbywa się modelem {used}. Uruchom ponownie install.cmd, aby zainstalować {name}.",
    "plamo.cannot_write": "Model wybrany w ustawieniach nie potrafi tłumaczyć na ten język. Usuń translator_model z pliku ustawień, a TASlation sam wybierze właściwy model.",
}

# Linux and macOS: the codes whose text above names install.cmd, as said where TASlation is installed again with
# install.sh, run in a terminal in its folder (`taslation.messages.TEMPLATES_ELSEWHERE`, `taslation.systemtexts`)
TEMPLATES_ELSEWHERE: dict[str, str] = {
    "ollama.model_missing": "Model tłumaczenia {model} nie jest zainstalowany. Aby go zainstalować, otwórz terminal w folderze TASlation i uruchom ponownie ./install.sh.",
    "translator.model_missing": "Model tłumaczenia dla tego języka, {name}, nie jest zainstalowany. Aby go zainstalować, otwórz terminal w folderze TASlation i uruchom ponownie ./install.sh.",
    "translator.other_model": "Model tłumaczenia dla tego języka, {name}, nie jest zainstalowany; na razie tłumaczenie odbywa się modelem {used}. Aby zainstalować {name}, otwórz terminal w folderze TASlation i uruchom ponownie ./install.sh.",
    "ocr.model_missing": "Brakuje części czytającej japoński. Otwórz terminal w folderze TASlation i uruchom ./install.sh. Strony już przetłumaczone nadal się wyświetlają.",
    "ocr.one_reader": "Odczyt japońskiego działa w wersji podstawowej. Aby go ulepszyć, otwórz terminal w folderze TASlation i uruchom ./install.sh.",
    "layout.classical": "Tekst na rysunku jest wyszukiwany w sposób podstawowy. Aby znaleźć go więcej, otwórz terminal w folderze TASlation i uruchom ./install.sh.",
    "health.ollama_not_installed": "Program tłumaczący nie jest zainstalowany. Otwórz terminal w folderze TASlation i uruchom ./install.sh.",
    "health.ocr_missing": "Brakuje części czytającej japoński. Otwórz terminal w folderze TASlation i uruchom ./install.sh. Strony już przetłumaczone nadal się wyświetlają.",
}

# Linux and macOS: the codes whose text above names a part of Windows (the PC, a Windows user), as said there
# (`taslation.messages.TEMPLATES_WORDS`, `taslation.systemtexts`); macOS's own words after them
TEMPLATES_WORDS: dict[str, str] = {
    "ollama.http_error": "Program tłumaczący odmówił ({status}). Naciśnij Przetłumacz, aby spróbować ponownie; jeśli to się powtórzy, uruchom komputer ponownie.",
    "health.ollama_no_answer": "Program tłumaczący się nie uruchomił. Uruchom komputer ponownie, a potem znów otwórz TASlation. Strony już przetłumaczone można nadal czytać.",
    "store.protected": "Zabezpieczone zapisane pliki: {files}. Od teraz może je otworzyć tylko ten użytkownik, na tym komputerze.",
    "store.not_here": "Zapisane pliki, których ten użytkownik nie może otworzyć na tym komputerze: {files}. Zapisał je inny użytkownik lub inny komputer albo są uszkodzone. TASlation nigdy ich nie nadpisuje: taka książka zaczyna się od nowa, a jej plik zostaje obok pod nową nazwą. Aby przenieść tutaj tłumaczenia książki, wyeksportuj je tam, gdzie zostały zapisane (Plik > Półka z tłumaczeniami... > Eksportuj tłumaczenia...), i zaimportuj ten plik tutaj (Importuj...).",
    "store.set_aside": "Ten użytkownik nie może otworzyć na tym komputerze zapisanego pliku tej książki: zapisał go inny użytkownik lub inny komputer albo plik jest uszkodzony. Zostaje zachowany jako {path}, a książka zaczyna się tutaj od nowa. Aby przenieść tutaj jej tłumaczenia, wyeksportuj je tam, gdzie zostały zapisane (Plik > Półka z tłumaczeniami... > Eksportuj tłumaczenia...), i zaimportuj ten plik tutaj (Importuj...).",
}
TEMPLATES_MAC_WORDS: dict[str, str] = {
    "ollama.http_error": "Program tłumaczący odmówił ({status}). Naciśnij Przetłumacz, aby spróbować ponownie; jeśli to się powtórzy, uruchom ponownie Maca.",
    "health.ollama_no_answer": "Program tłumaczący się nie uruchomił. Uruchom ponownie Maca, a potem znów otwórz TASlation. Strony już przetłumaczone można nadal czytać.",
}

# in an installed package (`taslation.messages.TEMPLATES_PACKAGED`): no install.cmd there
TEMPLATES_PACKAGED: dict[str, str] = {
    "ollama.model_missing": "Model tłumaczenia {model} nie jest zainstalowany. Zamknij TASlation i uruchom go ponownie: wtedy zaproponuje jego pobranie.",
    "translator.model_missing": "Model tłumaczenia dla tego języka, {name}, nie jest zainstalowany. Plik > Pobierz model go instaluje.",
    "translator.other_model": "Model tłumaczenia dla tego języka, {name}, nie jest zainstalowany; na razie tłumaczenie odbywa się modelem {used}. Plik > Pobierz model instaluje {name}.",
    "ocr.model_missing": "Brakuje części czytającej japoński. Zamknij TASlation i uruchom go ponownie: wtedy zaproponuje jej pobranie. Strony już przetłumaczone nadal się wyświetlają.",
    "ocr.one_reader": "Odczyt japońskiego działa w wersji podstawowej. Zamknij TASlation i uruchom go ponownie: wtedy zaproponuje pobranie tego, czego brakuje.",
    "layout.classical": "Tekst na rysunku jest wyszukiwany w sposób podstawowy.",
    "health.ollama_not_installed": "W plikach TASlation brakuje programu tłumaczącego. Napraw TASlation w Ustawienia > Aplikacje albo zainstaluj go ponownie.",
    "health.ocr_missing": "Brakuje części czytającej japoński. Zamknij TASlation i uruchom go ponownie: wtedy zaproponuje jej pobranie. Strony już przetłumaczone nadal się wyświetlają.",
}
