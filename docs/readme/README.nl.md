# TASlation

[English](../../README.md) · [日本語](../../README.ja.md) · [Español](README.es.md) · [Português (Brasil)](README.pt.md) · [Français](README.fr.md) · [Deutsch](README.de.md) · [Italiano](README.it.md) · [Nederlands](README.nl.md) · [Polski](README.pl.md) · [Русский](README.ru.md) · [Türkçe](README.tr.md) · [Bahasa Indonesia](README.id.md) · [Tiếng Việt](README.vi.md) · [简体中文](README.zh.md) · [繁體中文](README.zh-tw.md) · [한국어](README.ko.md) · [ไทย](README.th.md)

Dit is een machinevertaling, niet nagekeken door een moedertaalspreker (Machine-translated; no native review.). De Japanse tekst, [README.ja.md](../../README.ja.md), is het origineel en gaat voor waar de twee verschillen. De handleiding, de installatie en de juridische positie waarnaar deze tekst verwijst, zijn in het Engels.

**Een hulpmiddel om uw eigen manga op uw eigen computer te lezen en ze onder het lezen te vertalen**

TASlation (Tool Assisting Self-translation of manga) leest de mangapagina die uw viewer toont, vertaalt die op deze computer en toont de vertaling over de pagina in de viewer. TASlation heeft geen eigen venster: een doorzichtige laag over de viewer en twee panelen naast de pagina zijn alles.

* **Geen grenzen**: geen grens aan het aantal pagina's of het aantal keren, en geen account.
* **Niets verlaat de computer**: de pagina's, de tekst en wat u gelezen hebt, verlaten deze computer niet.
* **Lezen zoals altijd**: in uw gewone viewer, terwijl u de pagina's omslaat met de gewone toetsen.

https://github.com/user-attachments/assets/5c046a79-19c0-4df8-aae2-bd92cf994990

De pagina's in de video hierboven komen uit バルーンドリーム van Mitsuki Kuchitaka (朽鷹みつき), opgenomen in de [OpenMantra-dataset](https://github.com/mantra-inc/open-mantra-dataset) (gepubliceerd door Mantra Inc.; Hinami, Ishiwatari, Yasuda, Matsui, "Towards Fully Automated Manga Translation", AAAI 2021). De dataset wordt aangeboden onder [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/) (naamsvermelding, niet-commercieel); de pagina's in de video zijn bewerkt.

## Functies

* **Realtime vertaling**: wanneer u in de viewer een pagina omslaat, worden de ballonnen ter plekke door hun vertaling vervangen, in leesvolgorde (vanaf de ballon rechtsboven). Op de aanbevolen computer verschijnt de eerste ballon ongeveer 0,8 seconde na het omslaan (op een scherm met één of twee pagina's), en daarna gaat de vertaling over het algemeen sneller dan u leest.
* **Over de viewer**: de vertalingen verschijnen als een doorzichtige laag over de pagina die de viewer toont. De toetsen gaan gewoon naar de viewer, dus u slaat de pagina's om zoals in de viewer (TASlation neemt maar een paar toetsen zelf: F2 toont of verbergt de vertaling, Shift+F2 vertaalt de pagina, Ctrl+F2 opent het menu, en tijdens het bewerken voegt Insert een plek om te vertalen toe, verwijdert Delete de gekozen gebieden, en maken Ctrl+Z en Ctrl+Y ongedaan en opnieuw. Ze zijn te wijzigen via Extra → "Sneltoetsen..."). Als u "Lezersmodus" in het linkerpaneel aanvinkt, gaan ook de klikken en het muiswiel naar de viewer. Als u in de lezersmodus de aanwijzer op een vertaling zet, toont alleen die ballon het origineel, en het paneel ernaast toont het origineel en de vertaling, om te kopiëren of opnieuw te vertalen.
* **Vertaling op de achtergrond**: een pagina die u omslaat voordat de vertaling klaar is, wordt op de achtergrond verder gelezen en vertaald (een pagina die de viewer 0,8 seconde of langer heeft getoond). Als u ernaar terugbladert, is de vertaling er. Het rechterpaneel toont hoe ver het is.
* **Geen grenzen**: gratis, hoeveel pagina's u ook leest en hoe vaak u ook opnieuw laat vertalen. Geen account en geen quotum.
* **Volledig lokaal**: het lezen en het vertalen gebeuren op deze computer, en pagina's en vertalingen worden niet naar buiten gestuurd. Wat u gelezen hebt, staat alleen op deze computer. Er wordt ook geen AI verder getraind.
* **Elke viewer**: het venster van de viewer wordt gelezen via een schermopname. Het werkt met elke viewer waarvan een schermafbeelding kan worden gemaakt. TASlation stuurt de viewer geen toetsen en geen klikken, en verplaatst zijn venster niet.
* **Veel talen**: vertaalt naar 20 talen (Engels, Spaans, Portugees (Brazilië), Frans, Duits, Italiaans, Russisch, Pools, Nederlands, Turks, Indonesisch, Vietnamees, Thai, Chinees (vereenvoudigd), Chinees (traditioneel), Koreaans, Arabisch, Hebreeuws, Hindi, Bengaals). De panelen en dialoogvensters zijn er in 17 talen.
* **Nauwkeurige vertaling**: de tekst wordt gelezen door 3 OCR-modellen, en waar hun lezingen verschillen, wordt de lezing gekozen die het dichtst bij de andere twee ligt. Tekst wordt op twee manieren gewist (een witte ballon wordt gevuld met de kleur van het papier; onder tekst op de tekening vult het beeldaanvullingsmodel LaMa de tekening aan). De vertaling wordt gemaakt door PLaMo 3 Translate 2B, een model dat alleen voor vertalen is gemaakt en dat de context van de vorige pagina's en het woordenboek van namen en termen meekrijgt. Past een vertaling niet horizontaal in een hoge, smalle ballon, dan worden de regels 90 graden gedraaid en langs de ballon gezet. De vertaling wordt nooit ingekort om te passen. Herkende, met de hand getekende geluidseffecten worden als geluidseffecten geletterd.
* **Hulpmiddelen om de vertaling te bewerken**: TASlation start in het bewerken, en u corrigeert direct boven de viewer (zet de "Lezersmodus" aan als u alleen leest). Een klik selecteert een gebied, slepen verplaatst het of wijzigt de grootte, een dubbelklik opent het in de gebiedseditor, Delete verwijdert het, en de aanwijzer erop laat het origineel zien. U kunt gebieden toevoegen, de leesvolgorde wijzigen, een vertaling herschrijven, het lettertype, vet en cursief kiezen, kiezen hoe in de tekening getekende belettering wordt gewist en welke effecten de nieuwe belettering krijgt, een woordenboek van namen en termen bijhouden (het woordenboek van de serie) en zoeken en vervangen. Vertalingen en het woordenboek van de serie kunnen naar `.mangamod`-bestanden worden geëxporteerd en daaruit worden geïmporteerd. Bewerken → "Ongedaan maken" (Ctrl+Z) draait een wijziging terug.
* **Gratis**: de maker verdient niets aan dit programma. Het is gratis, zonder reclame, zonder het aannemen van donaties en zonder betaalde versie.
* **Draait op een bescheiden computer**: een NVIDIA-GPU met 6 GB geheugen is genoeg. Met een GPU van 4 GB draait alles behalve het derde OCR-model op de GPU (niet geprobeerd op een GPU van 4 GB). Het werkt ook zonder GPU; een scherm met twee pagina's duurt dan ongeveer 4 keer zo lang.

## Wat het niet doet

TASlation heeft geen van deze functies:

* pagina-afbeeldingen opslaan
* de viewer zelf bedienen
* opnamebeveiliging omzeilen

## Installatie

1. [Download de ZIP](https://github.com/tamachi955/taslation/archive/refs/heads/main.zip) en pak alles uit.
2. Dubbelklik op `install.cmd`.
3. Open uw boek in de viewer en start "TASlation" vanuit het menu Start. Afsluiten gaat met Bestand → "Afsluiten" in het linkerpaneel, of via de knop van TASlation op de taakbalk.

De vragen (de taal waarnaar vertaald wordt, het akkoord met de licenties van de modellen enzovoort) worden allemaal aan het begin gesteld. Daarna duurt het ongeveer 15 tot 60 minuten.

### Bijwerken

Kies in het linkerpaneel Help → "Controleren op updates..." en klik op "Nu bijwerken". Of download de nieuwe ZIP, sluit TASlation en dubbelklik op `update.cmd`. Een TASlation van versie 0.8.1 of ouder wordt één keer met de ZIP bijgewerkt.

Een update van TASlation 1.x naar 2.0.0 of later kan niet ongedaan worden gemaakt. Omdat 2.0.0 Ollama niet gebruikt, verwijdert deze update de modellen van TASlation uit Ollama. Daarom vraagt hij één keer om bevestiging voordat er iets verandert.

### Verwijderen

Dubbelklik op `uninstall.cmd` en verwijder de map als het klaar is.

### Linux en macOS (experimenteel)

TASlation voor Linux en macOS is experimenteel in 2.8.0. Het is alleen gecontroleerd op de gehoste machines van GitHub, alleen op de processor: de hele testsuite, en het programma van begin tot eind met een vervangende viewer op Linux met X11, op Linux met Wayland (GNOME, met het venster van de viewer in elke toestand) en op macOS. Het heeft nog niet gedraaid op een echte Linux-pc of een echte Mac, en ook niet op hun GPU's. Het systeem waarop TASlation gecontroleerd is, is Windows.

1. Download de ZIP, pak alles uit, ga in een terminal naar die map en voer `bash install.sh` uit (het spreekt alleen Engels, installeert niets in het systeem en zegt hoe u krijgt wat ontbreekt).
2. Start op Linux "TASlation" vanuit het toepassingenmenu of met `./TASlation.sh` (er is een X11- of Wayland-sessie nodig). Dubbelklik op macOS op `TASlation.command`, nadat u het programma dat het installatieprogramma aan het eind noemt de twee toestemmingen hebt gegeven die het daar noemt (schermopname en toegankelijkheid). Op een Mac zijn de toetsen op de pagina ⌃⌥ met een letter (⌃⌥S toont of verbergt de vertaling).

Onder Wayland leest TASlation de viewer via het dialoogvenster van het bureaublad voor schermdelen. Op een bureaublad dat geen beeld van het gedeelde scherm stuurt, werkt het alleen als de viewer het hele scherm vult, en op KDE Plasma kon een viewer in een gewoon venster niet worden gecontroleerd.

Bijwerken gaat met Help → "Controleren op updates..." of met `./update.sh`. Wat verder anders is, en wat niet is gecontroleerd, staat in [docs/INSTALL.md](../INSTALL.md).

## Systeemvereisten

| Onderdeel | Wat nodig is |
|---|---|
| Besturingssysteem | Windows 10 (versie 1903 of later) / 11 (64-bit). Experimenteel: Linux (x86-64, een X11- of Wayland-sessie) en macOS 14 of later (Apple silicon) |
| GPU | Een NVIDIA-GPU (6 GB geheugen) aanbevolen. Werkt ook met 4 GB, en zonder GPU |
| Grafisch stuurprogramma | Met een NVIDIA-GPU het nieuwste NVIDIA-stuurprogramma (gecontroleerd met 621.47 van december 2026). Met een ouder stuurprogramma draait de vertaling op de processor tot het is bijgewerkt |
| Scherm | 1920×1080 of groter aanbevolen. Een kleiner scherm of een 16:10-scherm werkt ook; waar naast de pagina weinig ruimte is, worden de panelen smaller |
| RAM | 16 GB aanbevolen |
| Vrije schijfruimte | Ongeveer 4,6 GB (inclusief het vertaalmodel van ongeveer 1,8 GB). Op een computer met een NVIDIA-GPU ongeveer 3,7 GB meer |
| Netwerk | Alleen gebruikt bij installeren en bijwerken |
| Viewer | Een app of een browser die het boek toont |

Het vertaalprogramma dat TASlation start, antwoordt alleen aan TASlation, op deze computer, en stopt wanneer TASlation wordt gesloten.

Met een GPU van een andere fabrikant dan NVIDIA draait de vertaling via Vulkan op die GPU, met het nieuwste stuurprogramma van die fabrikant. Onder Windows draait ook het lezen van de pagina (de OCR en het wissen van de tekst) via Vulkan op die GPU als de controle van TASlation bij het starten slaagt, anders op de processor. Op een computer met een Intel Arc-GPU, of met sommige Radeon RX 7000 / RX 9000-GPU's of sommige ingebouwde GPU's van Ryzen AI-processors, biedt `install.cmd` een experimentele build aan die ook het lezen van de pagina op die GPU doet (de lijst van die GPU's staat in [docs/INSTALL.md](../INSTALL.md)). Het project heeft op zulke hardware niets hiervan gemeten. Met `translator_device = "cpu"` in het instellingenbestand (Extra → "Instellingenbestand openen") draait de vertaling op de processor.

Waar zelfs smallere panelen geen plaats vinden (bijvoorbeeld een dubbele pagina schermvullend op een 16:10-scherm met 200 % weergaveschaal), opent de toets van "Menu openen" het menu. Welke toets dat is, staat in Extra → "Sneltoetsen..." (Ctrl+F2, tenzij u die hebt gewijzigd).

Voor vertalen naar het Portugees (Brazilië) en het Turks wordt een ander vertaalmodel gebruikt (ongeveer 2,7 GB); dan is ongeveer 5,5 GB vrije schijfruimte nodig.

| Stap | Met GPU | Zonder GPU |
|---|---|---|
| Een scherm met één pagina (ongeveer 7 regels) | ongeveer 2 s | ongeveer 8 s |
| Een scherm met twee pagina's (ongeveer 17 regels) | ongeveer 4 s | ongeveer 18 s |

Gemeten op een Intel Core i7-9700F met 48 GB RAM en een GeForce GTX 1660 Ti (6 GB).

## Documentatie

* [Handleiding](../MANUAL.md): gebruik, instellingen, beperkingen
* [Installatie en systeemvereisten in detail](../INSTALL.md)
* [Juridische positie](../LEGAL.md): per land
* [Privacy](../../PRIVACY.md): wat op de computer blijft en wanneer het netwerk wordt gebruikt (Engels)
* [Wijzigingslogboek](../../CHANGELOG.md)

## Licentie

De code van TASlation valt onder de MIT-licentie (`LICENSE`). De projecten en modellen die het gebruikt, en hun licenties, staan in [docs/THIRD_PARTY.md](../THIRD_PARTY.md). De gewichten van de 3 OCR-modellen vallen onder CC BY-NC-SA 4.0; iedereen gaat er zelf mee akkoord en haalt ze op bij het installeren. Het vertaalprogramma is de server van llama.cpp (MIT-licentie), die het installatieprogramma downloadt van de officiële releases van llama.cpp.

Built with PLaMo: voor de vertaling wordt PLaMo 3 Translate 2B van Preferred Networks gebruikt (PLaMo Community License, herzien op 17 november 2026). Voor Portugees (Brazilië) en Turks wordt Qwen3.5 4B (Apache-2.0) gebruikt.
