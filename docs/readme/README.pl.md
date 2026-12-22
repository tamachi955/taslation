# TASlation

[English](../../README.md) · [日本語](../../README.ja.md) · [Español](README.es.md) · [Português (Brasil)](README.pt.md) · [Français](README.fr.md) · [Deutsch](README.de.md) · [Italiano](README.it.md) · [Nederlands](README.nl.md) · [Polski](README.pl.md) · [Русский](README.ru.md) · [Türkçe](README.tr.md) · [Bahasa Indonesia](README.id.md) · [Tiếng Việt](README.vi.md) · [简体中文](README.zh.md) · [繁體中文](README.zh-tw.md) · [한국어](README.ko.md) · [ไทย](README.th.md)

To jest tłumaczenie maszynowe, bez sprawdzenia przez rodzimego użytkownika języka (Machine-translated; no native review.). Tekst japoński, [README.ja.md](../../README.ja.md), jest oryginałem i rozstrzyga tam, gdzie oba teksty się różnią. Podręcznik, instalacja i sytuacja prawna, do których odsyła ten tekst, są po angielsku.

**Narzędzie do czytania własnej mangi na własnym komputerze i tłumaczenia jej w trakcie lektury**

TASlation (Tool Assisting Self-translation of manga) odczytuje stronę mangi, którą pokazuje twój czytnik, tłumaczy ją na tym komputerze i wyświetla tłumaczenie nałożone na stronę w czytniku. TASlation nie ma własnego okna: przezroczysta warstwa nad czytnikiem i dwa panele obok strony to wszystko.

* **Bez limitów**: bez limitu stron i liczby tłumaczeń, bez konta.
* **Nic nie opuszcza komputera**: ani strony, ani kwestie postaci, ani to, co czytasz, nie wychodzą poza ten komputer.
* **Czytasz jak zwykle**: w zwykłym czytniku, przewracając strony jego zwykłymi klawiszami.

https://github.com/user-attachments/assets/5c046a79-19c0-4df8-aae2-bd92cf994990

Strony na powyższym filmie pochodzą z mangi バルーンドリーム (Mitsuki Kuchitaka, 朽鷹みつき) ze [zbioru danych OpenMantra](https://github.com/mantra-inc/open-mantra-dataset) (opublikowanego przez Mantra Inc.; Hinami, Ishiwatari, Yasuda, Matsui, „Towards Fully Automated Manga Translation”, AAAI 2021). Zbiór danych jest udostępniony na licencji [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/) (uznanie autorstwa, użycie niekomercyjne); strony na filmie są zmienione.

## Funkcje

* **Tłumaczenie w czasie rzeczywistym**: gdy przewracasz stronę w czytniku, jej dymki są od razu zastępowane tłumaczeniem, w kolejności czytania (od dymka w prawym górnym rogu). Na zalecanym komputerze pierwszy dymek pojawia się około 0,8 sekundy po przewróceniu strony (na ekranie z jedną lub dwiema stronami), a potem tłumaczenie postępuje zwykle szybciej, niż czytasz.
* **Nad czytnikiem**: tłumaczenia pojawiają się na przezroczystej warstwie nad stroną, którą pokazuje czytnik. Klawisze nadal trafiają do czytnika, więc strony przewraca się tak jak w czytniku (TASlation bierze tylko kilka klawiszy dla siebie: F2 pokazuje lub ukrywa tłumaczenie, Shift+F2 tłumaczy stronę, Ctrl+F2 otwiera menu, a podczas edycji Insert dodaje miejsce do przetłumaczenia, Delete usuwa wybrane obszary, a Ctrl+Z i Ctrl+Y cofają i ponawiają. Można je zmienić w Narzędzia → „Skróty klawiszowe...”). Po zaznaczeniu „Tryb czytelnika” w lewym panelu także kliknięcia i kółko myszy trafiają do czytnika. W trybie czytelnika po najechaniu wskaźnikiem na tłumaczenie tylko ten dymek pokazuje oryginał, a panel obok pokazuje oryginał i tłumaczenie, do skopiowania lub ponownego przetłumaczenia.
* **Tłumaczenie w tle**: strona, którą przewrócisz, zanim jej tłumaczenie będzie gotowe, jest dalej odczytywana i tłumaczona w tle (strona, którą czytnik pokazywał przez 0,8 sekundy lub dłużej). Gdy do niej wrócisz, tłumaczenie już jest. Prawy panel pokazuje postęp.
* **Bez limitów**: za darmo, bez względu na to, ile stron przeczytasz i ile razy przetłumaczysz ponownie. Bez konta i bez limitu użyć.
* **W pełni lokalnie**: odczyt i tłumaczenie odbywają się na tym komputerze, a ani strony, ani tłumaczenia nie są wysyłane na zewnątrz. Zapis tego, co czytasz, istnieje tylko na tym komputerze. Nie odbywa się też żadne dodatkowe trenowanie AI.
* **Dowolny czytnik**: okno czytnika jest odczytywane przez przechwytywanie ekranu. Działa z każdym czytnikiem, z którego da się zrobić zrzut ekranu. TASlation nie wysyła do czytnika klawiszy ani kliknięć i nie przesuwa jego okna.
* **Wiele języków**: tłumaczenie na 20 języków (angielski, hiszpański, portugalski (Brazylia), francuski, niemiecki, włoski, rosyjski, polski, niderlandzki, turecki, indonezyjski, wietnamski, tajski, chiński (uproszczony), chiński (tradycyjny), koreański, arabski, hebrajski, hindi, bengalski). Panele i okna dialogowe są dostępne w 17 językach.
* **Dokładne tłumaczenie**: tekst odczytują 3 modele OCR, a gdy ich odczyty się różnią, wybierany jest ten najbliższy dwóm pozostałym. Napisy są usuwane na dwa sposoby (biały dymek jest wypełniany kolorem papieru; pod napisami na rysunku model uzupełniania obrazu LaMa uzupełnia rysunek). Tłumaczy PLaMo 3 Translate 2B, model przeznaczony wyłącznie do tłumaczenia, który dostaje kontekst poprzednich stron oraz słownik imion i terminów. Gdy tłumaczenie nie mieści się poziomo w wysokim, wąskim dymku, jego wiersze są obracane o 90 stopni i układane wzdłuż dymka. Tłumaczenie nigdy nie jest skracane, żeby się zmieściło. Rozpoznane ręcznie rysowane onomatopeje są składane jako onomatopeje.
* **Narzędzia do edycji tłumaczenia**: TASlation uruchamia się w edycji, a poprawki robisz bezpośrednio nad czytnikiem (gdy tylko czytasz, włącz „Tryb czytelnika”). Kliknięcie zaznacza obszar, przeciąganie go przesuwa lub zmienia jego rozmiar, dwukrotne kliknięcie otwiera go w edytorze obszaru, Delete go usuwa, a wskaźnik zatrzymany nad nim pokazuje oryginał. Możesz dodawać obszary, zmieniać kolejność czytania, przepisywać tłumaczenie, wybierać czcionkę, pogrubienie i kursywę, wybierać sposób usuwania napisów narysowanych na obrazie i efekty nowego napisu, prowadzić słownik imion i terminów (słownik serii) oraz znajdować i zamieniać. Tłumaczenia i słownik serii można eksportować do plików `.mangamod` i importować z nich. Edycja → „Cofnij” (Ctrl+Z) cofa zmianę.
* **Za darmo**: autor nie czerpie z tego programu żadnych korzyści. Jest bezpłatny, bez reklam, bez przyjmowania darowizn i bez płatnej wersji.
* **Działa na skromnym komputerze**: wystarczy GPU NVIDIA z 6 GB pamięci. Z GPU z 4 GB wszystko oprócz trzeciego modelu OCR działa na GPU (nie wypróbowano na GPU z 4 GB). Działa też bez GPU, ale ekran z dwiema stronami zajmuje wtedy około 4 razy więcej czasu.

## Czego nie robi

TASlation nie ma żadnej z tych funkcji:

* zapisywania obrazów stron
* samodzielnego sterowania czytnikiem
* obchodzenia ochrony przed przechwytywaniem

## Instalacja

1. [Pobierz plik ZIP](https://github.com/tamachi955/taslation/archive/refs/heads/main.zip) i wypakuj całą zawartość.
2. Kliknij dwukrotnie `install.cmd`.
3. Otwórz książkę w czytniku i uruchom „TASlation” z menu Start. Aby zakończyć, użyj Plik → „Zakończ” w lewym panelu albo przycisku TASlation na pasku zadań.

Pytania (język, na który tłumaczyć, zgoda na licencje modeli itp.) są zadawane wszystkie na początku. Potem instalacja trwa około 15–60 minut.

### Aktualizacja

W lewym panelu wybierz Pomoc → „Sprawdź aktualizacje...” i naciśnij „Aktualizuj teraz”. Albo pobierz nowy plik ZIP, zamknij TASlation i kliknij dwukrotnie `update.cmd`. TASlation w wersji 0.8.1 lub starszej trzeba raz zaktualizować za pomocą pliku ZIP.

Aktualizacji z TASlation 1.x do wersji 2.0.0 lub nowszej nie można cofnąć. Ponieważ 2.0.0 nie używa Ollamy, ta aktualizacja usuwa modele TASlation z Ollamy. Dlatego raz o to pyta, zanim cokolwiek zmieni.

### Odinstalowanie

Kliknij dwukrotnie `uninstall.cmd`, a po zakończeniu usuń folder.

### Linux i macOS (wersja eksperymentalna)

TASlation dla Linuksa i macOS jest w wersji 2.8.0 eksperymentalny. Sprawdzono go tylko na maszynach hostowanych przez GitHub, wyłącznie na procesorze: cały zestaw testów oraz program od początku do końca z zastępczym czytnikiem w Linuksie z X11, w Linuksie z Waylandem (GNOME, z oknem czytnika w dowolnym stanie) i w macOS. Nie uruchomiono go jeszcze na prawdziwym komputerze z Linuksem ani na prawdziwym Macu, ani na ich GPU. Systemem, na którym TASlation jest sprawdzony, jest Windows.

1. Pobierz plik ZIP, wypakuj całą zawartość, przejdź do tego folderu w terminalu i uruchom `bash install.sh` (mówi tylko po angielsku, niczego nie instaluje w systemie i podaje, jak zdobyć to, czego brakuje).
2. W Linuksie uruchom „TASlation” z menu aplikacji albo poleceniem `./TASlation.sh` (potrzebna jest sesja X11 albo Wayland). W macOS kliknij dwukrotnie `TASlation.command`, gdy już dasz programowi, który instalator wskazuje na końcu, dwa wymienione tam uprawnienia (nagrywanie ekranu i dostępność). Na Macu klawisze na stronie to ⌃⌥ z literą (⌃⌥S pokazuje lub ukrywa tłumaczenie).

W Waylandzie TASlation odczytuje czytnik przez okno udostępniania ekranu pulpitu. Na pulpicie, który nie wysyła obrazu udostępnionego ekranu, działa tylko wtedy, gdy czytnik wypełnia cały ekran, a w KDE Plasma nie udało się sprawdzić czytnika w zwykłym oknie.

Aktualizuj przez Pomoc → „Sprawdź aktualizacje...” albo poleceniem `./update.sh`. Pozostałe różnice i to, czego nie sprawdzono, opisuje [docs/INSTALL.md](../INSTALL.md).

## Wymagania

| Element | Co jest potrzebne |
|---|---|
| System operacyjny | Windows 10 (wersja 1903 lub nowsza) / 11 (64-bitowy). Eksperymentalnie: Linux (x86-64, sesja X11 albo Wayland) i macOS 14 lub nowszy (Apple silicon) |
| GPU | Zalecany GPU NVIDIA (6 GB pamięci). Działa też z 4 GB i bez GPU |
| Sterownik graficzny | Przy GPU NVIDIA najnowszy sterownik NVIDIA (sprawdzono z 621.47 z grudnia 2026). Ze starszym sterownikiem tłumaczenie działa na procesorze, dopóki sterownik nie zostanie zaktualizowany |
| Ekran | Zalecane 1920×1080 lub więcej. Mniejszy ekran albo ekran 16:10 też się nadaje; tam, gdzie obok strony jest mało miejsca, panele są węższe |
| RAM | Zalecane 16 GB |
| Wolne miejsce na dysku | Około 4,6 GB (w tym model tłumaczenia, około 1,8 GB). Na komputerze z GPU NVIDIA dodatkowo około 3,7 GB |
| Sieć | Używana tylko podczas instalacji i aktualizacji |
| Czytnik | Aplikacja lub przeglądarka, która wyświetla książkę |

Program tłumaczący uruchamiany przez TASlation odpowiada tylko TASlation, na tym komputerze, i zatrzymuje się po zamknięciu TASlation.

Z GPU innego producenta niż NVIDIA tłumaczenie działa na tym GPU przez Vulkan, z najnowszym sterownikiem tego producenta. W systemie Windows odczyt strony (OCR i usuwanie napisów) także działa na tym GPU przez Vulkan, jeśli sprawdzenie TASlation przy uruchomieniu się powiedzie; w przeciwnym razie na procesorze. Na komputerze z GPU Intel Arc albo z niektórymi kartami Radeon RX 7000 / RX 9000 lub niektórymi zintegrowanymi GPU procesorów Ryzen AI `install.cmd` proponuje eksperymentalną wersję, która także odczyt strony wykonuje na tym GPU (lista tych GPU jest w [docs/INSTALL.md](../INSTALL.md)). Projekt nie wykonał żadnych pomiarów na takim sprzęcie. Z `translator_device = "cpu"` w pliku ustawień (Narzędzia → „Otwórz plik ustawień”) tłumaczenie działa na procesorze.

Gdy nawet węższe panele się nie mieszczą (na przykład przy rozkładówce na pełnym ekranie na ekranie 16:10 ze skalowaniem 200 %), menu otwiera klawisz „Otwórz menu”. Jaki to klawisz, widać w Narzędzia → „Skróty klawiszowe...” (Ctrl+F2, jeśli go nie zmieniono).

Tłumaczenie na portugalski (Brazylia) i turecki korzysta z innego modelu tłumaczenia (około 2,7 GB), więc potrzeba wtedy około 5,5 GB wolnego miejsca na dysku.

| Czynność | Z GPU | Bez GPU |
|---|---|---|
| Jeden ekran z jedną stroną (około 7 wierszy) | około 2 s | około 8 s |
| Jeden ekran z dwiema stronami (około 17 wierszy) | około 4 s | około 18 s |

Zmierzono na procesorze Intel Core i7-9700F z 48 GB RAM i karcie GeForce GTX 1660 Ti (6 GB).

## Dokumentacja

* [Podręcznik](../MANUAL.md): obsługa, ustawienia, ograniczenia
* [Instalacja i wymagania szczegółowo](../INSTALL.md)
* [Sytuacja prawna](../LEGAL.md): kraj po kraju
* [Prywatność](../../PRIVACY.md): co zostaje na komputerze i kiedy używana jest sieć (po angielsku)
* [Historia zmian](../../CHANGELOG.md)

## Licencja

Kod TASlation jest na licencji MIT (`LICENSE`). Projekty i modele, z których korzysta, oraz ich licencje są wymienione w [docs/THIRD_PARTY.md](../THIRD_PARTY.md). Wagi 3 modeli OCR są na licencji CC BY-NC-SA 4.0; każdy sam akceptuje je i pobiera podczas instalacji. Program tłumaczący to serwer llama.cpp (licencja MIT), który instalator pobiera z oficjalnych wydań llama.cpp.

Built with PLaMo: do tłumaczenia służy PLaMo 3 Translate 2B firmy Preferred Networks (PLaMo Community License, zmieniona 17 listopada 2026). Portugalski (Brazylia) i turecki korzystają z Qwen3.5 4B (Apache-2.0).
