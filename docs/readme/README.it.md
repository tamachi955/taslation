# TASlation

[English](../../README.md) · [日本語](../../README.ja.md) · [Español](README.es.md) · [Português (Brasil)](README.pt.md) · [Français](README.fr.md) · [Deutsch](README.de.md) · [Italiano](README.it.md) · [Nederlands](README.nl.md) · [Polski](README.pl.md) · [Русский](README.ru.md) · [Türkçe](README.tr.md) · [Bahasa Indonesia](README.id.md) · [Tiếng Việt](README.vi.md) · [简体中文](README.zh.md) · [繁體中文](README.zh-tw.md) · [한국어](README.ko.md) · [ไทย](README.th.md)

Questa è una traduzione automatica, senza revisione di un madrelingua (Machine-translated; no native review.). Il testo giapponese, [README.ja.md](../../README.ja.md), è l'originale e prevale dove i due differiscono. Il manuale, l'installazione e la posizione legale a cui rimanda questo testo sono in inglese.

**Uno strumento per leggere i tuoi manga sul tuo computer, traducendoli mentre leggi**

TASlation (Tool Assisting Self-translation of manga) legge la pagina di manga che il tuo visualizzatore sta mostrando, la traduce su questo computer e mostra la traduzione sovrapposta alla pagina nel visualizzatore. TASlation non ha una finestra propria: un livello trasparente sopra il visualizzatore e due pannelli accanto alla pagina sono tutto.

* **Nessun limite**: nessun limite di pagine né di volte, e nessun account.
* **Niente esce dal computer**: né le pagine, né le battute, né ciò che hai letto escono da questo computer.
* **Leggi come sempre**: nel tuo solito visualizzatore, girando le pagine con i suoi soliti tasti.

https://github.com/user-attachments/assets/5c046a79-19c0-4df8-aae2-bd92cf994990

Le pagine nel video qui sopra vengono da バルーンドリーム di Mitsuki Kuchitaka (朽鷹みつき), contenuto nel [dataset OpenMantra](https://github.com/mantra-inc/open-mantra-dataset) (pubblicato da Mantra Inc.; Hinami, Ishiwatari, Yasuda, Matsui, "Towards Fully Automated Manga Translation", AAAI 2021). Il dataset è fornito con licenza [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/) (attribuzione, non commerciale); le pagine nel video sono modificate.

## Funzionalità

* **Traduzione in tempo reale**: quando giri una pagina nel visualizzatore, i suoi balloon vengono sostituiti all'istante dalla traduzione, nell'ordine di lettura (a partire dal balloon in alto a destra). Sul computer consigliato il primo balloon arriva circa 0,8 secondi dopo aver girato la pagina (su uno schermo con una o due pagine), e da lì in poi la traduzione procede in genere più velocemente di quanto tu legga.
* **Sopra il visualizzatore**: le traduzioni compaiono su un livello trasparente sopra la pagina che il visualizzatore mostra. I tasti continuano ad arrivare al visualizzatore, quindi le pagine si girano come nel visualizzatore (TASlation prende solo pochi tasti: F2 mostra o nasconde la traduzione, Maiusc+F2 traduce la pagina, Ctrl+F2 apre il menu e, durante la modifica, Ins aggiunge un punto da tradurre, Canc elimina le aree scelte, Ctrl+Z e Ctrl+Y annullano e ripetono. Si cambiano in Strumenti → "Scorciatoie da tastiera..."). Se spunti "Modalità lettore" nel pannello sinistro, anche i clic e la rotellina arrivano al visualizzatore. In modalità lettore, se metti il puntatore su una traduzione, solo quel balloon mostra l'originale, e il pannello accanto mostra l'originale e la traduzione, per copiarli o tradurre di nuovo.
* **Traduzione in background**: una pagina che giri prima che la sua traduzione sia finita continua a essere letta e tradotta in background (una pagina che il visualizzatore ha mostrato per 0,8 secondi o più). Quando ci torni, la traduzione è pronta. Il pannello destro mostra l'avanzamento.
* **Nessun limite**: è gratuito per quante pagine leggi e per quante volte ritraduci. Nessun account e nessuna quota.
* **Completamente locale**: la lettura e la traduzione avvengono su questo computer, e né le pagine né le traduzioni vengono inviate all'esterno. La traccia di ciò che leggi esiste solo su questo computer. Non viene fatto nemmeno alcun addestramento aggiuntivo di IA.
* **Qualsiasi visualizzatore**: la finestra del visualizzatore viene letta con una cattura dello schermo. Funziona con ogni visualizzatore di cui si possa fare uno screenshot. TASlation non invia tasti né clic al visualizzatore e non ne sposta la finestra.
* **Molte lingue**: traduce in 20 lingue (inglese, spagnolo, portoghese (Brasile), francese, tedesco, italiano, russo, polacco, olandese, turco, indonesiano, vietnamita, tailandese, cinese (semplificato), cinese (tradizionale), coreano, arabo, ebraico, hindi, bengalese). I pannelli e le finestre di dialogo sono in 17 lingue.
* **Traduzione accurata**: il testo viene letto da 3 modelli OCR e, quando le letture non concordano, si prende quella più vicina alle altre due. Il testo viene cancellato in due modi (un balloon bianco viene riempito con il colore della sua carta; sotto il testo sul disegno, il modello di ricostruzione dell'immagine LaMa completa il disegno). La traduzione è fatta da PLaMo 3 Translate 2B, un modello pensato solo per tradurre, che riceve il contesto delle pagine precedenti e il dizionario di nomi e termini. Quando una traduzione non entra in orizzontale in un balloon alto e stretto, le sue righe vengono ruotate di 90 gradi e disposte lungo il balloon. La traduzione non viene mai accorciata per farla entrare. Le onomatopee scritte a mano che vengono riconosciute sono composte come onomatopee.
* **Strumenti per modificare la traduzione**: TASlation si avvia in modifica, e correggi direttamente sopra il visualizzatore (quando leggi soltanto, passa alla "Modalità lettore"). Un clic seleziona un'area, trascinandola la sposti o la ridimensioni, un doppio clic la apre nell'editor dell'area, Canc la elimina, e il puntatore fermo sopra mostra l'originale. Puoi aggiungere aree, cambiare l'ordine di lettura, riscrivere una traduzione, scegliere carattere, grassetto e corsivo, scegliere come viene cancellato il lettering disegnato sull'immagine e gli effetti del nuovo lettering, tenere un dizionario di nomi e termini (il dizionario della serie) e trovare e sostituire. Le traduzioni e il dizionario della serie si possono esportare in file `.mangamod` e importare da essi. Modifica → "Annulla" (Ctrl+Z) annulla una modifica.
* **Gratuito**: l'autore non ricava alcun profitto da questo programma. È gratuito, senza pubblicità, senza accettare donazioni e senza versione a pagamento.
* **Funziona su computer modesti**: basta una GPU NVIDIA con 6 GB di memoria. Con una GPU da 4 GB, tutto tranne il terzo modello OCR gira sulla GPU (non provato su una GPU da 4 GB). Funziona anche senza GPU, ma uno schermo con due pagine richiede circa 4 volte il tempo.

## Cosa non fa

TASlation non ha nessuna di queste funzioni:

* salvare le immagini delle pagine
* azionare il visualizzatore da solo
* aggirare la protezione dalla cattura

## Installazione

1. [Scarica lo ZIP](https://github.com/tamachi955/taslation/archive/refs/heads/main.zip) ed estrai tutto.
2. Fai doppio clic su `install.cmd`.
3. Apri il tuo libro nel visualizzatore e avvia "TASlation" dal menu Start. Per uscire usa File → "Esci" nel pannello sinistro, oppure il pulsante di TASlation sulla barra delle applicazioni.

Le domande (la lingua in cui tradurre, l'accettazione delle licenze dei modelli e così via) vengono poste tutte all'inizio. Dopo, l'installazione termina in circa 15-60 minuti.

### Aggiornamento

Nel pannello sinistro scegli Aiuto → "Cerca aggiornamenti..." e premi "Aggiorna ora". Oppure scarica il nuovo ZIP, chiudi TASlation e fai doppio clic su `update.cmd`. Un TASlation della versione 0.8.1 o precedente va aggiornato una volta con lo ZIP.

L'aggiornamento da TASlation 1.x a 2.0.0 o successiva non può essere annullato. Poiché 2.0.0 non usa Ollama, questo aggiornamento rimuove da Ollama i modelli di TASlation. Per questo chiede conferma una volta prima di cambiare qualsiasi cosa.

### Disinstallazione

Fai doppio clic su `uninstall.cmd` e, quando ha finito, elimina la cartella.

### Linux e macOS (sperimentale)

TASlation per Linux e macOS è sperimentale nella 2.8.0. È stato verificato solo sulle macchine ospitate di GitHub, solo sul processore: l'intera serie di test e il programma dall'inizio alla fine con un visualizzatore sostitutivo su Linux con X11, su Linux con Wayland (GNOME, con la finestra del visualizzatore in qualsiasi stato) e su macOS. Non è ancora stato eseguito su un vero PC Linux né su un vero Mac, né sulle loro GPU. Il sistema su cui TASlation è verificato è Windows.

1. Scarica lo ZIP, estrai tutto, vai in quella cartella in un terminale ed esegui `bash install.sh` (parla solo inglese, non installa nulla nel sistema e dice come procurarsi ciò che manca).
2. Su Linux avvia "TASlation" dal menu delle applicazioni o con `./TASlation.sh` (serve una sessione X11 o Wayland). Su macOS fai doppio clic su `TASlation.command` dopo aver dato al programma che il programma di installazione nomina alla fine i due permessi che vi nomina (registrazione dello schermo e accessibilità). Su un Mac i tasti sulla pagina sono ⌃⌥ con una lettera (⌃⌥S mostra o nasconde la traduzione).

Con Wayland, TASlation legge il visualizzatore tramite la finestra di condivisione dello schermo del desktop. Su un desktop che non invia alcuna immagine dello schermo condiviso funziona solo con il visualizzatore che occupa tutto lo schermo, e su KDE Plasma non è stato possibile verificare un visualizzatore in una finestra normale.

Aggiorna con Aiuto → "Cerca aggiornamenti..." o con `./update.sh`. Le altre differenze, e ciò che non è stato verificato, sono in [docs/INSTALL.md](../INSTALL.md).

## Requisiti

| Voce | Cosa serve |
|---|---|
| Sistema operativo | Windows 10 (versione 1903 o successiva) / 11 (64 bit). Sperimentale: Linux (x86-64, una sessione X11 o Wayland) e macOS 14 o successivo (Apple silicon) |
| GPU | Consigliata una GPU NVIDIA (6 GB di memoria). Funziona anche con 4 GB e senza GPU |
| Driver grafico | Con una GPU NVIDIA, il driver NVIDIA più recente (verificato con il 621.47 di dicembre 2026). Con un driver più vecchio la traduzione gira sul processore finché il driver non viene aggiornato |
| Schermo | Consigliato 1920×1080 o superiore. Va bene anche uno schermo più piccolo o in 16:10; dove accanto alla pagina c'è poco spazio, i pannelli si restringono |
| RAM | Consigliati 16 GB |
| Spazio libero su disco | Circa 4,6 GB (compreso il modello di traduzione, di circa 1,8 GB). Su un computer con GPU NVIDIA, circa 3,7 GB in più |
| Rete | Usata solo per l'installazione e gli aggiornamenti |
| Visualizzatore | Un'app o un browser che mostri il libro |

Il programma di traduzione che TASlation avvia risponde solo a TASlation, su questo computer, e si ferma quando TASlation si chiude.

Con una GPU di un produttore diverso da NVIDIA, la traduzione gira su quella GPU tramite Vulkan, con il driver più recente del produttore. Su Windows anche la lettura della pagina (l'OCR e la cancellazione del testo) gira su quella GPU tramite Vulkan se supera il controllo di TASlation all'avvio, altrimenti sul processore. Su un computer con una GPU Intel Arc, oppure con alcune Radeon RX 7000 / RX 9000 o alcune GPU integrate dei processori Ryzen AI, `install.cmd` propone una build sperimentale che esegue anche la lettura della pagina su quella GPU (l'elenco di queste GPU è in [docs/INSTALL.md](../INSTALL.md)). Il progetto non ha fatto alcuna misurazione su questo tipo di hardware. Con `translator_device = "cpu"` nel file delle impostazioni (Strumenti → "Apri il file delle impostazioni"), la traduzione gira sul processore.

Quando nemmeno i pannelli ristretti trovano posto (per esempio, con due pagine a schermo intero su uno schermo 16:10 con ridimensionamento al 200 %), il tasto di "Apri il menu" apre il menu. Il tasto è indicato in Strumenti → "Scorciatoie da tastiera..." (Ctrl+F2 se non l'hai cambiato).

Per tradurre in portoghese (Brasile) e in turco si usa un altro modello di traduzione (circa 2,7 GB), quindi servono circa 5,5 GB di spazio libero su disco.

| Operazione | Con GPU | Senza GPU |
|---|---|---|
| Uno schermo con una pagina (circa 7 righe) | circa 2 s | circa 8 s |
| Uno schermo con due pagine (circa 17 righe) | circa 4 s | circa 18 s |

Misurato su un Intel Core i7-9700F con 48 GB di RAM e una GeForce GTX 1660 Ti (6 GB).

## Documentazione

* [Manuale](../MANUAL.md): come si usa, le impostazioni, i limiti
* [Installazione e requisiti in dettaglio](../INSTALL.md)
* [Posizione legale](../LEGAL.md): paese per paese
* [Privacy](../../PRIVACY.md): cosa resta sul computer e quando si usa la rete (in inglese)
* [Registro delle modifiche](../../CHANGELOG.md)

## Licenza

Il codice di TASlation è sotto licenza MIT (`LICENSE`). I progetti e i modelli che usa, e le loro licenze, sono elencati in [docs/THIRD_PARTY.md](../THIRD_PARTY.md). I pesi dei 3 modelli OCR sono sotto CC BY-NC-SA 4.0, e ciascuno li accetta e li scarica al momento dell'installazione. Il programma di traduzione è il server di llama.cpp (licenza MIT), che il programma di installazione scarica dalle release ufficiali di llama.cpp.

Built with PLaMo: per la traduzione si usa PLaMo 3 Translate 2B di Preferred Networks (PLaMo Community License, rivista il 17 novembre 2026). Per il portoghese (Brasile) e il turco si usa Qwen3.5 4B (Apache-2.0).
