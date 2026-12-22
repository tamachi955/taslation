# TASlation

[English](../../README.md) · [日本語](../../README.ja.md) · [Español](README.es.md) · [Português (Brasil)](README.pt.md) · [Français](README.fr.md) · [Deutsch](README.de.md) · [Italiano](README.it.md) · [Nederlands](README.nl.md) · [Polski](README.pl.md) · [Русский](README.ru.md) · [Türkçe](README.tr.md) · [Bahasa Indonesia](README.id.md) · [Tiếng Việt](README.vi.md) · [简体中文](README.zh.md) · [繁體中文](README.zh-tw.md) · [한국어](README.ko.md) · [ไทย](README.th.md)

Dies ist eine maschinelle Übersetzung ohne Durchsicht durch Muttersprachler (Machine-translated; no native review.). Der japanische Text, [README.ja.md](../../README.ja.md), ist das Original und hat Vorrang, wo die beiden voneinander abweichen. Das Handbuch, die Installation und die Rechtslage, auf die dieser Text verweist, sind auf Englisch.

**Ein Werkzeug, um Ihre eigenen Mangas auf Ihrem eigenen Computer zu lesen und dabei zu übersetzen**

TASlation (Tool Assisting Self-translation of manga) liest die Mangaseite, die Ihr Viewer anzeigt, übersetzt sie auf diesem Computer und zeigt die Übersetzung über der Seite im Viewer an. TASlation hat kein eigenes Fenster: Eine durchsichtige Ebene über dem Viewer und zwei Bereiche neben der Seite sind alles.

* **Keine Grenzen**: Keine Grenze für die Zahl der Seiten oder dafür, wie oft Sie übersetzen lassen, und kein Konto.
* **Nichts verlässt den Computer**: Weder die Seiten noch die Dialoge noch das, was Sie gelesen haben, verlassen diesen Computer.
* **Lesen wie gewohnt**: Im gewohnten Viewer, mit seinen gewohnten Tasten zum Blättern.

https://github.com/user-attachments/assets/5c046a79-19c0-4df8-aae2-bd92cf994990

Die Seiten im Video oben stammen aus バルーンドリーム von Mitsuki Kuchitaka (朽鷹みつき), enthalten im [OpenMantra-Datensatz](https://github.com/mantra-inc/open-mantra-dataset) (veröffentlicht von Mantra Inc.; Hinami, Ishiwatari, Yasuda, Matsui, „Towards Fully Automated Manga Translation“, AAAI 2021). Der Datensatz steht unter [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/) (Namensnennung, nicht kommerziell); die Seiten im Video sind verändert.

## Funktionen

* **Echtzeit-Übersetzung**: Wenn Sie im Viewer umblättern, werden die Sprechblasen der Seite sofort durch ihre Übersetzung ersetzt, in Lesereihenfolge (ab der Sprechblase oben rechts). Auf dem empfohlenen Computer kommt die erste Sprechblase etwa 0,8 Sekunden nach dem Umblättern (auf einem Bildschirm mit einer oder zwei Seiten), und danach kommt die Übersetzung im Allgemeinen schneller voran, als Sie lesen.
* **Über dem Viewer**: Die Übersetzungen erscheinen als durchsichtige Ebene über der Seite, die der Viewer anzeigt. Die Tasten gehen weiter an den Viewer, sodass Sie wie im Viewer umblättern (TASlation nimmt nur wenige Tasten selbst: F2 blendet die Übersetzung ein oder aus, Umschalt+F2 übersetzt die Seite, Strg+F2 öffnet das Menü, und beim Bearbeiten fügt Einfg eine Stelle zum Übersetzen hinzu, Entf verwirft die gewählten Textbereiche, Strg+Z und Strg+Y machen rückgängig und wiederholen. Unter Extras → „Tastenkürzel...“ lassen sie sich ändern). Wenn Sie im linken Bereich „Lesermodus“ anhaken, gehen auch alle Klicks und das Mausrad an den Viewer. Wenn Sie im Lesermodus den Zeiger auf eine Übersetzung setzen, zeigt nur diese Sprechblase das Original, und der Bereich neben der Seite zeigt Original und Übersetzung, zum Kopieren oder zum erneuten Übersetzen.
* **Übersetzung im Hintergrund**: Eine Seite, die Sie umblättern, bevor ihre Übersetzung fertig ist, wird im Hintergrund weiter gelesen und übersetzt (eine Seite, die der Viewer 0,8 Sekunden oder länger angezeigt hat). Wenn Sie zu ihr zurückblättern, ist die Übersetzung da. Der rechte Bereich zeigt den Fortschritt.
* **Keine Grenzen**: Kostenlos, egal wie viele Seiten Sie lesen und wie oft Sie neu übersetzen lassen. Kein Konto und kein Kontingent.
* **Vollständig lokal**: Lesen und Übersetzen geschehen auf diesem Computer, und weder Seiten noch Übersetzungen werden nach außen gesendet. Die Aufzeichnung dessen, was Sie lesen, gibt es nur auf diesem Computer. Es findet auch kein zusätzliches Training einer KI statt.
* **Jeder Viewer**: Das Fenster des Viewers wird per Bildschirmaufnahme gelesen. Es funktioniert mit jedem Viewer, von dem sich ein Screenshot machen lässt. TASlation sendet dem Viewer keine Tasten und keine Klicks und verschiebt sein Fenster nicht.
* **Viele Sprachen**: Übersetzung in 20 Sprachen (Englisch, Spanisch, Portugiesisch (Brasilien), Französisch, Deutsch, Italienisch, Russisch, Polnisch, Niederländisch, Türkisch, Indonesisch, Vietnamesisch, Thailändisch, Chinesisch (vereinfacht), Chinesisch (traditionell), Koreanisch, Arabisch, Hebräisch, Hindi, Bengalisch). Die Bereiche und Dialoge gibt es in 17 Sprachen.
* **Genaue Übersetzung**: Der Text wird von 3 OCR-Modellen gelesen, und wo ihre Lesungen voneinander abweichen, wird die genommen, die den beiden anderen am nächsten ist. Die Schrift wird auf zwei Arten entfernt (eine weiße Sprechblase wird mit der Farbe ihres Papiers gefüllt; unter Schrift auf der Zeichnung ergänzt das Bildergänzungsmodell LaMa die Zeichnung). Übersetzt wird mit PLaMo 3 Translate 2B, einem Modell nur für Übersetzung, das den Kontext der vorigen Seiten und das Wörterbuch der Namen und Begriffe erhält. Passt eine Übersetzung in einer hohen, schmalen Sprechblase nicht waagerecht hinein, werden ihre Zeilen um 90 Grad gedreht und entlang der Sprechblase gesetzt. Die Übersetzung wird nie gekürzt, damit sie passt. Erkannte handgezeichnete Soundwörter werden als Soundwörter gesetzt.
* **Werkzeuge zum Bearbeiten der Übersetzung**: TASlation startet beim Bearbeiten, und Sie korrigieren direkt über dem Viewer (wenn Sie nur lesen, schalten Sie den „Lesermodus“ ein). Ein Klick wählt einen Textbereich aus, Ziehen verschiebt ihn oder ändert seine Größe, ein Doppelklick öffnet ihn im Bereichseditor, Entf verwirft ihn, und der darauf ruhende Zeiger zeigt das Original. Sie können Textbereiche hinzufügen, die Lesereihenfolge ändern, eine Übersetzung umschreiben, Schrift, Fett und Kursiv wählen, festlegen, wie ins Bild gezeichnete Schrift entfernt wird und welche Effekte die neue Beschriftung hat, ein Wörterbuch der Namen und Begriffe führen (das Serienwörterbuch) sowie suchen und ersetzen. Übersetzungen und das Serienwörterbuch lassen sich in `.mangamod`-Dateien exportieren und aus ihnen importieren. Bearbeiten → „Rückgängig“ (Strg+Z) nimmt eine Änderung zurück.
* **Kostenlos**: Der Autor erzielt mit diesem Programm keinen Gewinn. Es ist kostenlos, ohne Werbung, ohne Annahme von Spenden und ohne kostenpflichtige Version.
* **Läuft auf einem bescheidenen Computer**: Eine NVIDIA-GPU mit 6 GB Speicher genügt. Mit einer GPU mit 4 GB läuft alles außer dem dritten OCR-Modell auf der GPU (mit einer 4-GB-GPU nicht ausprobiert). Es läuft auch ohne GPU; ein Bildschirm mit zwei Seiten braucht dann etwa 4-mal so lange.

## Was es nicht tut

TASlation hat keine dieser Funktionen:

* Speichern von Seitenbildern
* automatisches Bedienen des Viewers
* Umgehen eines Aufnahmeschutzes

## Installation

1. [Laden Sie das ZIP herunter](https://github.com/tamachi955/taslation/archive/refs/heads/main.zip) und entpacken Sie alles.
2. Doppelklicken Sie auf `install.cmd`.
3. Öffnen Sie Ihr Buch im Viewer und starten Sie „TASlation“ aus dem Startmenü. Beenden Sie es mit Datei → „Beenden“ im linken Bereich oder über die Schaltfläche von TASlation in der Taskleiste.

Die Fragen (die Sprache, in die übersetzt wird, die Zustimmung zu den Lizenzen der Modelle usw.) werden alle am Anfang gestellt. Danach dauert es etwa 15 bis 60 Minuten.

### Aktualisieren

Wählen Sie im linken Bereich Hilfe → „Nach Updates suchen...“ und klicken Sie auf „Jetzt aktualisieren“. Oder laden Sie das neue ZIP herunter, schließen Sie TASlation und doppelklicken Sie auf `update.cmd`. Ein TASlation der Version 0.8.1 oder älter wird einmal mit dem ZIP aktualisiert.

Ein Update von TASlation 1.x auf 2.0.0 oder neuer lässt sich nicht rückgängig machen. Da 2.0.0 Ollama nicht verwendet, entfernt dieses Update die Modelle von TASlation aus Ollama. Deshalb fragt es einmal nach, bevor etwas geändert wird.

### Deinstallieren

Doppelklicken Sie auf `uninstall.cmd` und löschen Sie den Ordner, wenn es fertig ist.

### Linux und macOS (experimentell)

TASlation für Linux und macOS ist in 2.8.0 experimentell. Es wurde nur auf den gehosteten Maschinen von GitHub geprüft, nur auf dem Prozessor: die gesamte Testsuite und das Programm von Anfang bis Ende mit einem Ersatz-Viewer unter Linux mit X11, unter Linux mit Wayland (GNOME, mit dem Fenster des Viewers in jedem Zustand) und unter macOS. Auf einem echten Linux-PC oder einem echten Mac lief es noch nicht, auch nicht auf deren GPUs. Geprüft ist TASlation unter Windows.

1. Laden Sie das ZIP herunter, entpacken Sie alles, wechseln Sie in einem Terminal in diesen Ordner und führen Sie `bash install.sh` aus (es spricht nur Englisch, installiert nichts ins System und sagt, wie Sie bekommen, was fehlt).
2. Unter Linux starten Sie „TASlation“ aus dem Anwendungsmenü oder mit `./TASlation.sh` (es braucht eine X11- oder Wayland-Sitzung). Unter macOS doppelklicken Sie auf `TASlation.command`, nachdem Sie dem Programm, das das Installationsprogramm am Ende nennt, die beiden dort genannten Berechtigungen gegeben haben (Bildschirmaufnahme und Bedienungshilfen). Auf einem Mac sind die Tasten auf der Seite ⌃⌥ mit einem Buchstaben (⌃⌥S blendet die Übersetzung ein oder aus).

Unter Wayland liest TASlation den Viewer über den Dialog des Desktops zur Bildschirmfreigabe. Auf einem Desktop, der kein Bild des freigegebenen Bildschirms sendet, funktioniert es nur, wenn der Viewer den ganzen Bildschirm füllt, und unter KDE Plasma konnte ein Viewer in einem gewöhnlichen Fenster nicht geprüft werden.

Aktualisieren Sie mit Hilfe → „Nach Updates suchen...“ oder `./update.sh`. Was sich sonst unterscheidet und was nicht geprüft wurde, steht in [docs/INSTALL.md](../INSTALL.md).

## Systemanforderungen

| Punkt | Was nötig ist |
|---|---|
| Betriebssystem | Windows 10 (Version 1903 oder neuer) / 11 (64 Bit). Experimentell: Linux (x86-64, eine X11- oder Wayland-Sitzung) und macOS 14 oder neuer (Apple Silicon) |
| GPU | Eine NVIDIA-GPU (6 GB Speicher) empfohlen. Läuft auch mit 4 GB und ohne GPU |
| Grafiktreiber | Mit einer NVIDIA-GPU der aktuelle NVIDIA-Treiber (geprüft mit 621.47 vom Dezember 2026). Mit einem älteren Treiber läuft die Übersetzung auf dem Prozessor, bis der Treiber aktualisiert ist |
| Bildschirm | 1920×1080 oder größer empfohlen. Ein kleinerer Bildschirm oder einer im Format 16:10 geht auch; wo neben der Seite wenig Platz ist, werden die Bereiche schmaler |
| RAM | 16 GB empfohlen |
| Freier Speicherplatz | Etwa 4,6 GB (einschließlich des Übersetzungsmodells mit etwa 1,8 GB). Auf einem Computer mit NVIDIA-GPU etwa 3,7 GB mehr |
| Netzwerk | Nur beim Installieren und Aktualisieren verwendet |
| Viewer | Eine App oder ein Browser zum Anzeigen des Buchs |

Das Übersetzungsprogramm, das TASlation startet, antwortet nur TASlation, auf diesem Computer, und wird beendet, wenn TASlation geschlossen wird.

Mit einer GPU eines anderen Herstellers als NVIDIA läuft die Übersetzung über Vulkan auf dieser GPU, mit dem aktuellen Treiber des Herstellers. Unter Windows läuft auch das Lesen der Seite (die OCR und das Entfernen der Schrift) über Vulkan auf dieser GPU, wenn die Prüfung von TASlation beim Start bestanden ist, sonst auf dem Prozessor. Auf einem Computer mit einer Intel-Arc-GPU oder mit einigen Radeon RX 7000 / RX 9000 oder einigen integrierten GPUs von Ryzen-AI-Prozessoren bietet `install.cmd` einen experimentellen Build an, der auch das Lesen der Seite auf dieser GPU erledigt (die Liste dieser GPUs steht in [docs/INSTALL.md](../INSTALL.md)). Das Projekt hat auf solcher Hardware nichts davon gemessen. Mit `translator_device = "cpu"` in der Einstellungsdatei (Extras → „Einstellungsdatei öffnen“) läuft die Übersetzung auf dem Prozessor.

Wo auch schmalere Bereiche keinen Platz finden (zum Beispiel bei einer Doppelseite im Vollbild auf einem 16:10-Bildschirm mit 200 % Anzeigeskalierung), öffnet die Taste von „Menü öffnen“ das Menü. Welche Taste das ist, steht unter Extras → „Tastenkürzel...“ (Strg+F2, wenn Sie sie nicht geändert haben).

Für Übersetzungen ins Portugiesische (Brasilien) und ins Türkische wird ein anderes Übersetzungsmodell (etwa 2,7 GB) verwendet; dann werden etwa 5,5 GB freier Speicherplatz benötigt.

| Vorgang | Mit GPU | Ohne GPU |
|---|---|---|
| Ein Bildschirm mit einer Seite (etwa 7 Zeilen) | etwa 2 s | etwa 8 s |
| Ein Bildschirm mit zwei Seiten (etwa 17 Zeilen) | etwa 4 s | etwa 18 s |

Gemessen auf einem Intel Core i7-9700F mit 48 GB RAM und einer GeForce GTX 1660 Ti (6 GB).

## Dokumentation

* [Handbuch](../MANUAL.md): Bedienung, Einstellungen, Einschränkungen
* [Installation und Systemanforderungen im Detail](../INSTALL.md)
* [Rechtliche Einordnung](../LEGAL.md): Land für Land
* [Datenschutz](../../PRIVACY.md): was auf dem Computer bleibt und wann das Netzwerk genutzt wird (Englisch)
* [Änderungsprotokoll](../../CHANGELOG.md)

## Lizenz

Der Code von TASlation steht unter der MIT-Lizenz (`LICENSE`). Die Projekte und Modelle, die es verwendet, und ihre Lizenzen sind in [docs/THIRD_PARTY.md](../THIRD_PARTY.md) aufgeführt. Die Gewichte der 3 OCR-Modelle stehen unter CC BY-NC-SA 4.0; jede Person stimmt ihnen bei der Installation selbst zu und lädt sie dabei herunter. Das Übersetzungsprogramm ist der Server von llama.cpp (MIT-Lizenz), den das Installationsprogramm von den offiziellen Releases von llama.cpp herunterlädt.

Built with PLaMo: Für die Übersetzung wird PLaMo 3 Translate 2B von Preferred Networks verwendet (PLaMo Community License, geändert am 17. November 2026). Für Portugiesisch (Brasilien) und Türkisch wird Qwen3.5 4B (Apache-2.0) verwendet.
