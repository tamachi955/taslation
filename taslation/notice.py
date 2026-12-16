"""The legal notice shown when the window starts, in the window's language, until the reader ticks "do not show
this again": a general part (here) and a part for the reader's country (``jurisdictions``).

What it says is summed up in docs/LEGAL.md (the README links to it). The general text says the same thing in every
language, written in each language's own register rather than translated word for word. The first paragraph's
sentences on what is saved and when the network is used (notice versions 7 and 8), and the sentences of version 9
(what is allowed depends on the country; the book shown as published; where the country-by-country notes are), and
the PLaMo sentence's words for the licence's revision of November 17, 2026 (given or made public for training or in a
form usable for training), are machine-translated in every language but English; no native review. The reader's
choices are remembered in ``~/.taslation/notice.json`` (the country, the notice version dismissed, the time, the
language it was shown in); raising ``NOTICE_VERSION`` shows it again. The command line prints the notice once, the
first time a command reads a book, and remembers that separately.
"""

from __future__ import annotations

import re

import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import TextIO

from . import jurisdictions
from .atomic import write_atomic

# 6: PLaMo's licence on published translations (article 5). Its sentence follows the licence as revised on November 9,
# 2026 without a 7: the revision asks less of a published translation, and its new duty (whoever is given a
# translation is told that models trained on it fall under the licence) arises only from sharing, which the notice of
# that time already told everyone not to do. It follows the revision of November 17, 2026 without a 10 as well: that
# revision asks the same duty only when a translation is given or made public for training or in a form usable for
# training, which asks less again.
# 7: the first paragraph says what is saved and when the network is used. 6 said that only translated text was kept
# and that nothing was sent anywhere but to the translation program; it left out the colophon's details, the line
# codes, the corrections, notes and series sheets, the book's name in file names and in unprotected settings, the
# viewer window's title and program, and the installer's and the model download's use of the network. A person who
# dismissed 6 holds that account of their own data, so the notice is shown once more.
# 8: the network sentence names updating, and looking for a new version (check_update.py, a program of its own) only
# when the person turns the look at the start on or asks for it in the Help menu. 7 said the network was used only by
# the installer and the model download; a person who dismissed 7 is shown the new sentence once.
# 9: the general part says what TASlation does and leaves the law to the country's part: the first paragraph ends with
# one sentence that what is allowed depends on the country (the country's part follows it), then one sentence that
# the book is shown as published and that some countries restrict certain content even for private reading, the
# translations that can be wrong with PLaMo's licence sentence (article 5, as the licence asks), the disclaimer and
# how to read it again, whose first sentence names docs/LEGAL.md (LEGAL.ja.md in Japanese), where the README was
# named before. 8's paragraphs on Japan's articles, on not sharing translations and on the order of the risks
# are gone, and so is "do not rely on them"; the country parts lost their sentences on sharing translations. A
# person who dismissed 8 is shown the shorter notice once.
NOTICE_VERSION = 9
DEFAULT = "en"

TITLES: dict[str, str] = {
    "en": "Before you start", "ja": "ご利用の前に", "es": "Antes de empezar", "pt": "Antes de começar",
    "fr": "Avant de commencer", "de": "Bevor Sie beginnen", "it": "Prima di iniziare", "nl": "Voordat u begint",
    "pl": "Zanim zaczniesz", "ru": "Прежде чем начать", "tr": "Başlamadan önce", "id": "Sebelum memulai",
    "vi": "Trước khi bắt đầu", "zh": "开始之前", "zh-tw": "開始之前", "ko": "시작하기 전에",
    "th": "ก่อนเริ่มใช้งาน",
}

# (acknowledge, quit)
BUTTONS: dict[str, tuple[str, str]] = {
    "en": ("I understand", "Quit"), "ja": ("理解しました", "終了"), "es": ("Entendido", "Salir"),
    "pt": ("Entendi", "Sair"), "fr": ("J'ai compris", "Quitter"), "de": ("Verstanden", "Beenden"),
    "it": ("Ho capito", "Esci"), "nl": ("Begrepen", "Afsluiten"), "pl": ("Rozumiem", "Zakończ"),
    "ru": ("Понятно", "Выход"), "tr": ("Anladım", "Çık"), "id": ("Saya mengerti", "Keluar"),
    "vi": ("Tôi đã hiểu", "Thoát"), "zh": ("我已了解", "退出"), "zh-tw": ("我已了解", "結束"),
    "ko": ("이해했습니다", "종료"), "th": ("ฉันเข้าใจแล้ว", "ออก"),
}

# the "do not show this again" box
CHECKBOX: dict[str, str] = {
    "en": "Do not show this again", "ja": "次回以降表示しない", "es": "No volver a mostrar",
    "pt": "Não mostrar novamente", "fr": "Ne plus afficher", "de": "Nicht mehr anzeigen", "it": "Non mostrare più",
    "nl": "Niet meer tonen", "pl": "Nie pokazuj ponownie", "ru": "Больше не показывать", "tr": "Bir daha gösterme",
    "id": "Jangan tampilkan lagi", "vi": "Không hiển thị lại", "zh": "不再显示", "zh-tw": "不再顯示",
    "ko": "다시 표시하지 않음", "th": "ไม่ต้องแสดงอีก",
}

# the labels of the two choosers at the top of the dialog
COUNTRY_LABEL: dict[str, str] = {
    "en": "Where you read:", "ja": "読む場所（国・地域）:", "es": "Dónde lees:", "pt": "Onde você lê:", "fr": "Où vous lisez :",
    "de": "Wo Sie lesen:", "it": "Dove leggi:", "nl": "Waar u leest:", "pl": "Gdzie czytasz:", "ru": "Где вы читаете:",
    "tr": "Okuduğunuz yer:", "id": "Tempat Anda membaca:", "vi": "Nơi bạn đọc:", "zh": "您阅读所在的国家或地区：",
    "zh-tw": "您閱讀所在的國家或地區：", "ko": "읽는 국가·지역:", "th": "สถานที่ที่คุณอ่าน:",
}
LANGUAGE_LABEL: dict[str, str] = {
    "en": "Language:", "ja": "言語:", "es": "Idioma:", "pt": "Idioma:", "fr": "Langue :", "de": "Sprache:",
    "it": "Lingua:", "nl": "Taal:", "pl": "Język:", "ru": "Язык:", "tr": "Dil:", "id": "Bahasa:", "vi": "Ngôn ngữ:",
    "zh": "语言：", "zh-tw": "語言：", "ko": "언어:", "th": "ภาษา:",
}

TEXTS: dict[str, str] = {
    "en": """TASlation shows the pages of a book that you have opened in your own viewer, with the Japanese lettering replaced by a machine translation, on this computer only. It saves no page image. What it keeps of a book (the translations with each bubble's place, the book's name and its colophon's details, your corrections and notes) stays in files on this computer, and Help > How to use... > Your data lists everything it keeps. While you read, it sends nothing anywhere but to the translation program on this computer. The network is used only when you install or update TASlation, when you agree to download a translation model, and, only if you turn it on or ask for it in Help, to look for a new version. What is allowed depends on the country where you read; the part for your country follows.

TASlation shows the book as published, without filtering it, and some countries restrict certain content even for private reading.

Translations come from a local AI model and can be wrong, including names, numbers and the sense of a line. The translation model PLaMo, which TASlation uses for most languages, has a licence of its own: if a translation made with it is ever published as all or a large part of a book or another long publication, it must say that PLaMo was used; and when a translation is given to anyone or made public for training or in a form usable for training, they must be told that models trained on it fall under that licence (PLaMo Community License, article 5).

TASlation is provided as is, without any warranty, under the MIT licence. To the extent the law allows, its author accepts no liability for any damage or legal consequence arising from its use, from the books you read with it or from this notice, which summarises laws that change and is not legal advice. By continuing you accept this.

The country-by-country notes are in docs/LEGAL.md. This notice appears at every start until you tick the box below. To read it again at any time, use Legal notice... in Help.""",
    "ja": """TASlation は、お使いのビューアで開いている本のページを、日本語の文字を機械翻訳に置き換えて、このパソコンの画面上にだけ表示します。ページ画像は保存しません。本について保存するもの（吹き出しの位置を添えた訳文、本の名前と奥付の書誌、ご自身の修正やノート）はこのパソコンのファイルにとどまり、保存するものはすべて「ヘルプ」の「使い方...」の「データについて」に挙げています。読んでいる間は、このパソコン内の翻訳プログラム以外にはどこにも何も送りません。ネットワークを使うのは、TASlation のインストールと更新、翻訳モデルのダウンロードに同意したとき、そして、オンにした場合か「ヘルプ」から求めた場合に限り、新しいバージョンを確認するときだけです。何が認められるかは読む場所の国や地域によって異なり、選んだ国の項目を次に示します。

TASlation は本をフィルタリングせず出版されたままの形で表示しますが、国によっては、私的に読むだけでも特定の内容が規制されています。

翻訳はこのパソコン上の AI モデルによるもので、名前・数字・文の意味を含めて誤ることがあります。TASlation がほとんどの言語で使う翻訳モデル PLaMo には独自のライセンスがあり、これで作った翻訳を書籍などの長い公表物の全部または大部分として公表する場合は、PLaMo を翻訳に使ったことを明示しなければなりません。また、学習を目的として、または学習に使える形式で翻訳を人に渡したり公開したりする場合は、それで学習したモデルにもこのライセンスが適用されることを、相手にわかるように示さなければなりません（PLaMo Community License 第5条）。

TASlation は MIT ライセンスのもと、現状のまま、いかなる保証もなく提供されます。法令が許す限りにおいて、作者は、本ソフトウェアの使用、本ソフトウェアで読んだ本、およびこの案内（変わり得る法律の要約であり、法的助言ではありません）から生じるいかなる損害や法的な結果についても責任を負いません。続行することで、これに同意したものとします。

国別の概要は docs/LEGAL.ja.md にあります。この案内は、下のチェックを入れるまで起動のたびに表示されます。読み直すには、「ヘルプ」の「法的な注意事項...」を使ってください。""",
    "es": """TASlation muestra, solo en este ordenador, las páginas del libro que tienes abierto en tu propio visor, con el texto japonés sustituido por una traducción automática. No guarda ninguna imagen de página. Lo que conserva de un libro (las traducciones con el lugar de cada bocadillo, el nombre del libro y los datos de su colofón, tus correcciones y notas) se queda en archivos de este ordenador, y Ayuda > Cómo se usa... > Tus datos enumera todo lo que conserva. Mientras lees, no envía nada a ningún sitio salvo al programa de traducción de este ordenador. La red solo se usa al instalar o actualizar TASlation, cuando aceptas descargar un modelo de traducción y, solo si lo activas o lo pides en Ayuda, para buscar una versión nueva. Lo que está permitido depende del país donde lees; a continuación figura la parte dedicada a tu país.

TASlation muestra el libro tal como se publicó, sin filtrarlo, y algunos países restringen ciertos contenidos incluso para la lectura privada.

Las traducciones proceden de un modelo de IA local y pueden ser erróneas, incluso en nombres, números y el sentido de una frase. El modelo de traducción PLaMo, que TASlation usa para la mayoría de los idiomas, tiene su propia licencia: si alguna vez se publica una traducción hecha con él como la totalidad o una parte sustancial de un libro u otra publicación extensa, debe indicar que se usó PLaMo; y si una traducción se entrega a alguien o se publica con fines de entrenamiento o en un formato que sirva para entrenar, quien la reciba o la vea publicada debe ser informado de que los modelos entrenados con ella quedan sujetos a esa licencia (PLaMo Community License, artículo 5).

TASlation se ofrece tal cual, sin garantía alguna, bajo la licencia MIT. En la medida en que la ley lo permita, su autor declina toda responsabilidad por cualquier daño o consecuencia jurídica que se derive de su uso, de los libros que leas con él o de este aviso, que resume leyes cambiantes y no constituye asesoramiento jurídico. Al continuar, lo aceptas.

El resumen por países está en docs/LEGAL.md. Este aviso aparece cada vez que se inicia el programa hasta que marques la casilla de abajo. Para volver a leerlo en cualquier momento, usa Aviso legal... en Ayuda.""",
    "pt": """O TASlation mostra, somente neste computador, as páginas do livro que você abriu no seu próprio leitor, com o texto em japonês substituído por uma tradução automática. Ele não salva nenhuma imagem de página. O que ele guarda de um livro (as traduções com o lugar de cada balão, o nome do livro e os dados do colofão, as suas correções e notas) fica em arquivos deste computador, e Ajuda > Como usar... > Seus dados lista tudo o que ele guarda. Enquanto você lê, nada é enviado a lugar algum além do programa de tradução deste computador. A rede só é usada ao instalar ou atualizar o TASlation, quando você aceita baixar um modelo de tradução e, só se você ativar isso ou pedir em Ajuda, para procurar uma versão nova. O que é permitido depende do país onde você lê; a parte sobre o seu país vem a seguir.

O TASlation mostra o livro como foi publicado, sem filtrá-lo, e alguns países restringem certos conteúdos mesmo para leitura privada.

As traduções vêm de um modelo de IA local e podem estar erradas, inclusive em nomes, números e no sentido de uma frase. O modelo de tradução PLaMo, que o TASlation usa para a maioria dos idiomas, tem uma licença própria: se uma tradução feita com ele for publicada como o todo ou uma parte substancial de um livro ou de outra publicação longa, ela deve informar que o PLaMo foi usado; e, se uma tradução for entregue a alguém ou publicada para fins de treinamento ou em um formato que sirva para treinamento, quem a receber ou a vir publicada deve ser informado de que modelos treinados com ela ficam sujeitos a essa licença (PLaMo Community License, artigo 5).

O TASlation é fornecido como está, sem garantia alguma, sob a licença MIT. Na medida em que a lei permitir, o autor não assume responsabilidade por qualquer dano ou consequência jurídica decorrente do seu uso, dos livros que você ler com ele ou deste aviso, que resume leis que mudam e não constitui aconselhamento jurídico. Ao continuar, você aceita isso.

O resumo por país está em docs/LEGAL.md. Este aviso aparece sempre que o programa é iniciado, até você marcar a caixa abaixo. Para lê-lo de novo a qualquer momento, use Aviso legal... em Ajuda.""",
    "fr": """TASlation affiche, sur cet ordinateur seulement, les pages du livre que vous avez ouvert dans votre propre lecteur, le texte japonais étant remplacé par une traduction automatique. Il n'enregistre aucune image de page. Ce qu'il conserve d'un livre (les traductions avec la place de chaque bulle, le nom du livre et les indications de son colophon, vos corrections et notes) reste dans des fichiers de cet ordinateur, et Aide > Mode d'emploi... > Vos données liste tout ce qu'il conserve. Pendant que vous lisez, rien n'est envoyé ailleurs qu'au programme de traduction de cet ordinateur. Le réseau n'est utilisé que pour installer ou mettre à jour TASlation, lorsque vous acceptez de télécharger un modèle de traduction et, seulement si vous l'activez ou le demandez dans Aide, pour rechercher une nouvelle version. Ce qui est permis dépend du pays où vous lisez ; la partie consacrée à votre pays suit.

TASlation affiche le livre tel qu'il a été publié, sans le filtrer, et certains pays restreignent des contenus déterminés, même pour une lecture privée.

Les traductions proviennent d'un modèle d'IA local et peuvent être erronées, y compris dans les noms, les chiffres et le sens d'une réplique. Le modèle de traduction PLaMo, que TASlation utilise pour la plupart des langues, a sa propre licence : si une traduction faite avec lui est un jour publiée comme tout ou partie substantielle d'un livre ou d'une autre publication longue, elle doit indiquer que PLaMo a été utilisé ; et si une traduction est remise à quelqu'un ou rendue publique à des fins d'entraînement ou sous une forme utilisable pour l'entraînement, quiconque la reçoit ou la voit rendue publique doit être informé que les modèles entraînés avec elle relèvent de cette licence (PLaMo Community License, article 5).

TASlation est fourni tel quel, sans aucune garantie, sous licence MIT. Dans la mesure permise par la loi, son auteur décline toute responsabilité pour tout dommage ou toute conséquence juridique découlant de son utilisation, des livres que vous lisez avec lui ou du présent avis, qui résume des lois susceptibles de changer et ne constitue pas un conseil juridique. En continuant, vous l'acceptez.

Le résumé pays par pays se trouve dans docs/LEGAL.md. Cet avis s'affiche à chaque démarrage tant que la case ci-dessous n'est pas cochée. Pour le relire à tout moment, utilisez Avis juridique... dans Aide.""",
    "de": """TASlation zeigt die Seiten des Buches, das Sie in Ihrem eigenen Viewer geöffnet haben, nur auf diesem Rechner an, wobei der japanische Text durch eine maschinelle Übersetzung ersetzt wird. Es speichert kein Seitenbild. Was es von einem Buch behält (die Übersetzungen mit dem Platz jeder Sprechblase, den Namen des Buches und die Angaben seines Impressums, Ihre Korrekturen und Notizen), bleibt in Dateien auf diesem Computer; Hilfe > Bedienung... > Ihre Daten führt alles auf, was es behält. Während Sie lesen, wird nichts irgendwohin gesendet außer an das Übersetzungsprogramm auf diesem Computer. Das Netzwerk wird nur beim Installieren und Aktualisieren von TASlation genutzt, wenn Sie dem Herunterladen eines Übersetzungsmodells zustimmen, und, nur wenn Sie es einschalten oder unter Hilfe danach fragen, um nach einer neuen Version zu suchen. Was erlaubt ist, hängt vom Land ab, in dem Sie lesen; der Abschnitt zu Ihrem Land folgt.

TASlation zeigt das Buch ungefiltert so, wie es veröffentlicht wurde, und manche Länder beschränken bestimmte Inhalte auch beim privaten Lesen.

Die Übersetzungen stammen von einem lokalen KI-Modell und können fehlerhaft sein, auch bei Namen, Zahlen und dem Sinn eines Satzes. Das Übersetzungsmodell PLaMo, das TASlation für die meisten Sprachen verwendet, hat eine eigene Lizenz: Wird eine damit gemachte Übersetzung jemals als Ganzes oder wesentlicher Teil eines Buchs oder einer anderen langen Veröffentlichung veröffentlicht, muss sie angeben, dass PLaMo verwendet wurde; und wird eine Übersetzung zu Trainingszwecken oder in einer zum Training nutzbaren Form weitergegeben oder veröffentlicht, muss, wer sie bekommt oder veröffentlicht sieht, darauf hingewiesen werden, dass damit trainierte Modelle unter diese Lizenz fallen (PLaMo Community License, Artikel 5).

TASlation wird unter der MIT-Lizenz so bereitgestellt, wie es ist, ohne jede Gewährleistung. Soweit gesetzlich zulässig, übernimmt der Autor keine Haftung für Schäden oder rechtliche Folgen, die aus der Nutzung, aus den damit gelesenen Büchern oder aus diesem Hinweis entstehen, der sich ändernde Gesetze zusammenfasst und keine Rechtsberatung ist. Indem Sie fortfahren, akzeptieren Sie dies.

Die Übersicht Land für Land steht in docs/LEGAL.md. Dieser Hinweis erscheint bei jedem Start, bis Sie das Kästchen unten ankreuzen. Um ihn jederzeit erneut zu lesen, wählen Sie Hilfe > Rechtlicher Hinweis...""",
    "it": """TASlation mostra, solo su questo computer, le pagine del libro che hai aperto nel tuo lettore, con il testo giapponese sostituito da una traduzione automatica. Non salva alcuna immagine di pagina. Ciò che conserva di un libro (le traduzioni con il posto di ogni nuvoletta, il nome del libro e i dati del suo colophon, le tue correzioni e note) resta in file su questo computer, e Aiuto > Come si usa... > I tuoi dati elenca tutto ciò che conserva. Mentre leggi, nulla viene inviato altrove se non al programma di traduzione di questo computer. La rete è usata solo per installare o aggiornare TASlation, quando accetti di scaricare un modello di traduzione e, solo se lo attivi o lo chiedi da Aiuto, per cercare una nuova versione. Ciò che è consentito dipende dal paese in cui leggi; segue la parte dedicata al tuo paese.

TASlation mostra il libro così come è stato pubblicato, senza filtrarlo, e alcuni paesi limitano determinati contenuti anche per la lettura privata.

Le traduzioni provengono da un modello di IA locale e possono contenere errori, anche nei nomi, nei numeri e nel senso di una battuta. Il modello di traduzione PLaMo, che TASlation usa per la maggior parte delle lingue, ha una licenza propria: se una traduzione fatta con esso venisse pubblicata come tutto o parte sostanziale di un libro o di un'altra pubblicazione lunga, dovrebbe dire che è stato usato PLaMo; e se una traduzione viene data a qualcuno o resa pubblica a fini di addestramento o in una forma utilizzabile per l'addestramento, chi la riceve o la vede resa pubblica deve essere informato che i modelli addestrati su di essa ricadono sotto questa licenza (PLaMo Community License, articolo 5).

TASlation è fornito così com'è, senza alcuna garanzia, con licenza MIT. Nei limiti consentiti dalla legge, l'autore non risponde di alcun danno o conseguenza legale derivante dal suo uso, dai libri che leggi con esso o da questo avviso, che riassume leggi soggette a cambiamenti e non è una consulenza legale. Proseguendo accetti tutto ciò.

Il riepilogo paese per paese è in docs/LEGAL.md. Questo avviso compare a ogni avvio finché non spunti la casella qui sotto. Per rileggerlo in qualsiasi momento, usa Avviso legale... in Aiuto.""",
    "nl": """TASlation toont, alleen op deze computer, de pagina's van het boek dat u in uw eigen viewer hebt geopend, waarbij de Japanse tekst is vervangen door een machinevertaling. Het slaat geen pagina-afbeelding op. Wat het van een boek bewaart (de vertalingen met de plaats van elke tekstballon, de naam van het boek en de gegevens uit het colofon, uw correcties en notities) blijft in bestanden op deze computer, en Help > Hoe werkt het... > Uw gegevens noemt alles wat het bewaart. Terwijl u leest, wordt er niets verstuurd behalve naar het vertaalprogramma op deze computer. Het netwerk wordt alleen gebruikt bij het installeren of bijwerken van TASlation, wanneer u ermee instemt een vertaalmodel te downloaden en, alleen als u het inschakelt of erom vraagt in Help, om naar een nieuwe versie te zoeken. Wat is toegestaan, hangt af van het land waar u leest; het deel over uw land volgt hieronder.

TASlation toont het boek ongefilterd zoals het is uitgegeven, en sommige landen beperken bepaalde inhoud ook als u die alleen voor uzelf leest.

De vertalingen komen van een lokaal AI-model en kunnen fouten bevatten, ook in namen, getallen en de betekenis van een zin. Het vertaalmodel PLaMo, dat TASlation voor de meeste talen gebruikt, heeft een eigen licentie: wordt een vertaling die ermee is gemaakt ooit gepubliceerd als geheel of groot deel van een boek of een andere lange publicatie, dan moet die vermelden dat PLaMo is gebruikt; en wordt een vertaling voor training of in een vorm die voor training bruikbaar is aan iemand gegeven of openbaar gemaakt, dan moet wie haar krijgt of openbaar gemaakt ziet, worden verteld dat modellen die ermee worden getraind onder die licentie vallen (PLaMo Community License, artikel 5).

TASlation wordt geleverd zoals het is, zonder enige garantie, onder de MIT-licentie. Voor zover de wet het toestaat, aanvaardt de auteur geen aansprakelijkheid voor schade of juridische gevolgen die voortvloeien uit het gebruik, uit de boeken die u ermee leest of uit deze kennisgeving, die veranderende wetten samenvat en geen juridisch advies is. Door verder te gaan aanvaardt u dit.

Het overzicht per land staat in docs/LEGAL.md. Deze kennisgeving verschijnt bij elke start totdat u het vakje hieronder aanvinkt. Om hem op elk moment opnieuw te lezen, gebruikt u Juridische kennisgeving... in Help.""",
    "pl": """TASlation wyświetla tylko na tym komputerze strony książki otwartej w Twoim własnym czytniku, zastępując japoński tekst tłumaczeniem maszynowym. Nie zapisuje żadnego obrazu strony. To, co zachowuje z książki (tłumaczenia z miejscem każdego dymka, nazwa książki i dane ze stopki redakcyjnej, Twoje poprawki i notatki), zostaje w plikach na tym komputerze, a pełną listę tego, co zachowuje, podaje Pomoc > Jak używać... > Twoje dane. Gdy czytasz, nic nie jest wysyłane nigdzie indziej niż do programu tłumaczącego na tym komputerze. Z sieci korzysta tylko instalacja i aktualizacja TASlation, pobieranie modelu tłumaczenia, na które się zgodzisz, oraz – tylko jeśli to włączysz lub poprosisz o to w menu Pomoc – sprawdzanie nowej wersji. To, co jest dozwolone, zależy od kraju, w którym czytasz; poniżej znajduje się część poświęcona Twojemu krajowi.

TASlation pokazuje książkę bez filtrowania, taką, jaką wydano, a niektóre kraje ograniczają określone treści nawet przy prywatnej lekturze.

Tłumaczenia pochodzą z lokalnego modelu AI i mogą zawierać błędy, także w imionach, liczbach i sensie wypowiedzi. Model tłumaczenia PLaMo, którego TASlation używa dla większości języków, ma własną licencję: jeśli wykonane nim tłumaczenie zostanie kiedykolwiek opublikowane jako całość lub istotna część książki albo innej długiej publikacji, musi podawać, że użyto PLaMo; a gdy tłumaczenie zostaje komuś przekazane lub opublikowane w celu trenowania albo w postaci nadającej się do trenowania, każdy, kto je otrzyma lub zobaczy opublikowane, musi zostać poinformowany, że modele na nim trenowane podlegają tej licencji (PLaMo Community License, artykuł 5).

TASlation jest dostarczany w stanie, w jakim się znajduje, bez jakiejkolwiek gwarancji, na licencji MIT. W zakresie dozwolonym przez prawo jego autor nie ponosi odpowiedzialności za żadne szkody ani skutki prawne wynikające z korzystania z programu, z książek, które za jego pomocą czytasz, ani z tej informacji, która streszcza zmieniające się przepisy i nie jest poradą prawną. Kontynuując, akceptujesz to.

Omówienie kraj po kraju znajduje się w pliku docs/LEGAL.md. Ta informacja pojawia się przy każdym uruchomieniu, dopóki nie zaznaczysz pola poniżej. Aby przeczytać ją ponownie w dowolnej chwili, użyj pozycji Informacja prawna... w menu Pomoc.""",
    "ru": """TASlation показывает только на этом компьютере страницы книги, открытой в вашей собственной программе просмотра, заменяя японский текст машинным переводом. TASlation не сохраняет изображений страниц. То, что он хранит о книге (переводы с местом каждого облачка, название книги и сведения из её выходных данных, ваши исправления и заметки), остаётся в файлах на этом компьютере, а полный список того, что он хранит, приведён в разделе Справка > Как пользоваться... > Ваши данные. Пока вы читаете, ничего никуда не отправляется, кроме как в программу перевода на этом компьютере. Сеть используется только при установке и обновлении TASlation, при загрузке модели перевода, на которую вы согласились, и — только если вы это включили или запросили в меню «Справка» — для проверки новой версии. Что разрешено, зависит от страны, в которой вы читаете; ниже приведён раздел о вашей стране.

TASlation показывает книгу без фильтрации, такой, какой она была издана, а в некоторых странах определённое содержимое ограничено даже для чтения в частном порядке.

Переводы делает локальная ИИ-модель, и они могут содержать ошибки, в том числе в именах, числах и смысле реплики. У модели перевода PLaMo, которую TASlation использует для большинства языков, своя лицензия: если сделанный с её помощью перевод когда-либо публикуется как вся книга или другая длинная публикация либо как их существенная часть, в нём должно быть указано, что использовалась PLaMo; а если перевод передаётся кому-либо или публикуется для обучения или в форме, пригодной для обучения, тому, кто его получает или видит опубликованным, нужно сообщить, что на модели, обученные на нём, распространяется эта лицензия (PLaMo Community License, статья 5).

TASlation предоставляется «как есть», без каких-либо гарантий, по лицензии MIT. В той мере, в какой это допускает закон, его автор не несёт ответственности за любой ущерб или правовые последствия, возникшие в связи с его использованием, с книгами, которые вы с его помощью читаете, или с этим уведомлением, которое кратко излагает меняющиеся законы и не является юридической консультацией. Продолжая, вы соглашаетесь с этим.

Обзор по странам находится в docs/LEGAL.md. Это уведомление показывается при каждом запуске, пока вы не отметите флажок ниже. Чтобы прочитать его снова в любое время, выберите Справка > Правовое уведомление...""",
    "tr": """TASlation, kendi görüntüleyicinizde açtığınız kitabın sayfalarını, Japonca metnin yerine makine çevirisi koyarak yalnızca bu bilgisayarda gösterir. Hiçbir sayfa görüntüsünü kaydetmez. Bir kitaptan sakladıkları (her balonun yeriyle birlikte çeviriler, kitabın adı ve künyesindeki bilgiler, düzeltmeleriniz ve notlarınız) bu bilgisayardaki dosyalarda kalır; sakladığı her şeyin listesi Yardım > Nasıl kullanılır... > Verileriniz bölümündedir. Siz okurken bu bilgisayardaki çeviri programı dışında hiçbir yere hiçbir şey gönderilmez. Ağ yalnızca TASlation kurulurken ve güncellenirken, onayladığınız bir çeviri modeli indirilirken ve — yalnızca siz açtıysanız ya da Yardım altından istediyseniz — yeni bir sürüme bakılırken kullanılır. Neyin serbest olduğu okuduğunuz ülkeye bağlıdır; ülkenize ait bölüm aşağıdadır.

TASlation kitabı filtrelemeden, yayımlandığı hâliyle gösterir ve bazı ülkeler belirli içerikleri yalnızca kişisel okuma için bile kısıtlar.

Çeviriler yerel bir yapay zekâ modelinden gelir ve adlar, sayılar ile bir cümlenin anlamı da dâhil olmak üzere yanlış olabilir. TASlation'ın çoğu dil için kullandığı çeviri modeli PLaMo'nun kendi lisansı vardır: onunla yapılan bir çeviri bir gün bir kitabın veya başka uzun bir yayının tamamı ya da büyük bir kısmı olarak yayımlanırsa PLaMo'nun kullanıldığını belirtmelidir; bir çeviri eğitim amacıyla veya eğitimde kullanılabilecek bir biçimde birine verilir ya da yayımlanırsa, onu alan ya da yayımlanmış hâlini gören herkese, onunla eğitilen modellerin bu lisansa tabi olduğu bildirilmelidir (PLaMo Community License, madde 5).

TASlation, MIT lisansı altında, olduğu gibi ve hiçbir garanti olmaksızın sunulur. Yasanın izin verdiği ölçüde yazar, kullanımından, onunla okuduğunuz kitaplardan ya da değişen yasaları özetleyen ve hukuki tavsiye olmayan bu bildirimden doğan hiçbir zarar veya hukuki sonuçtan sorumlu değildir. Devam ederek bunu kabul etmiş olursunuz.

Ülke ülke özet docs/LEGAL.md dosyasındadır. Bu bildirim, aşağıdaki kutuyu işaretleyene kadar her açılışta gösterilir. İstediğiniz zaman yeniden okumak için Yardım > Yasal bildirim... seçeneğini kullanın.""",
    "id": """TASlation menampilkan, hanya di komputer ini, halaman buku yang Anda buka di penampil Anda sendiri, dengan teks berbahasa Jepang digantikan oleh terjemahan mesin. TASlation tidak menyimpan gambar halaman apa pun. Yang disimpannya dari sebuah buku (terjemahan beserta tempat tiap balon, nama buku dan data kolofonnya, koreksi dan catatan Anda) tetap berada di berkas di komputer ini, dan daftar lengkap semua yang disimpannya ada di Bantuan > Cara memakai... > Data Anda. Selama Anda membaca, tidak ada yang dikirim ke mana pun selain ke program penerjemah di komputer ini. Jaringan hanya dipakai saat memasang atau memperbarui TASlation, saat Anda setuju mengunduh model terjemahan, dan, hanya jika Anda menyalakannya atau memintanya di Bantuan, untuk mencari versi baru. Apa yang diizinkan bergantung pada negara tempat Anda membaca; bagian untuk negara Anda ada di bawah ini.

TASlation menampilkan buku sebagaimana diterbitkan, tanpa menyaringnya, dan beberapa negara membatasi konten tertentu bahkan untuk dibaca secara pribadi.

Terjemahan dihasilkan oleh model AI lokal dan bisa salah, termasuk nama, angka, dan makna sebuah kalimat. Model terjemahan PLaMo, yang dipakai TASlation untuk sebagian besar bahasa, memiliki lisensi sendiri: jika terjemahan yang dibuat dengannya dipublikasikan sebagai seluruh atau sebagian besar sebuah buku atau publikasi panjang lainnya, terjemahan itu harus menyebutkan bahwa PLaMo digunakan; dan jika terjemahan diberikan kepada seseorang atau dipublikasikan untuk pelatihan atau dalam bentuk yang dapat dipakai untuk pelatihan, siapa pun yang menerimanya atau melihatnya dipublikasikan harus diberi tahu bahwa model yang dilatih dengannya tunduk pada lisensi itu (PLaMo Community License, pasal 5).

TASlation disediakan apa adanya, tanpa jaminan apa pun, di bawah lisensi MIT. Sejauh diizinkan oleh hukum, pembuatnya tidak bertanggung jawab atas kerugian atau akibat hukum apa pun yang timbul dari penggunaannya, dari buku yang Anda baca dengannya, atau dari pemberitahuan ini, yang merangkum hukum yang dapat berubah dan bukan merupakan nasihat hukum. Dengan melanjutkan, Anda menerima hal ini.

Ringkasan per negara ada di docs/LEGAL.md. Pemberitahuan ini muncul setiap kali program dimulai sampai Anda mencentang kotak di bawah. Untuk membacanya lagi kapan saja, gunakan Pemberitahuan hukum... di Bantuan.""",
    "vi": """TASlation hiển thị, chỉ trên máy tính này, các trang của cuốn sách bạn đã mở trong trình xem của chính bạn, với phần chữ tiếng Nhật được thay bằng bản dịch máy. TASlation không lưu ảnh trang nào. Những gì nó giữ về một cuốn sách (các bản dịch cùng vị trí từng bong bóng, tên sách và thông tin trên trang thông tin xuất bản, các chỉnh sửa và ghi chú của bạn) nằm trong các tệp trên máy tính này, và Trợ giúp > Cách sử dụng... > Dữ liệu của bạn liệt kê mọi thứ nó giữ. Trong khi bạn đọc, không có gì được gửi đi đâu ngoài chương trình dịch trên máy tính này. Mạng chỉ được dùng khi cài đặt hoặc cập nhật TASlation, khi bạn đồng ý tải xuống một mô hình dịch, và, chỉ khi bạn bật tính năng này hoặc yêu cầu trong Trợ giúp, để tìm phiên bản mới. Điều gì được phép tùy thuộc vào quốc gia nơi bạn đọc; phần về quốc gia của bạn ở ngay bên dưới.

TASlation hiển thị cuốn sách đúng như khi được xuất bản, không lọc nội dung, và một số quốc gia hạn chế một số nội dung nhất định ngay cả khi chỉ đọc riêng.

Bản dịch do một mô hình AI cục bộ tạo ra và có thể sai, kể cả về tên, con số và ý nghĩa của một câu thoại. Mô hình dịch PLaMo, mà TASlation dùng cho hầu hết các ngôn ngữ, có giấy phép riêng: nếu một bản dịch tạo bằng nó được công bố như toàn bộ hoặc phần lớn một cuốn sách hay một ấn phẩm dài khác, bản dịch đó phải ghi rõ đã dùng PLaMo; và khi một bản dịch được đưa cho người khác hoặc được công khai nhằm mục đích huấn luyện hoặc ở dạng có thể dùng để huấn luyện, ai nhận được hoặc thấy nó được công khai đều phải được cho biết rằng các mô hình huấn luyện bằng nó cũng thuộc giấy phép đó (PLaMo Community License, điều 5).

TASlation được cung cấp nguyên trạng, không có bất kỳ bảo đảm nào, theo giấy phép MIT. Trong phạm vi pháp luật cho phép, tác giả không chịu trách nhiệm về bất kỳ thiệt hại hay hậu quả pháp lý nào phát sinh từ việc sử dụng nó, từ những cuốn sách bạn đọc bằng nó, hoặc từ thông báo này, vốn chỉ tóm tắt các luật có thể thay đổi và không phải là tư vấn pháp lý. Bằng việc tiếp tục, bạn chấp nhận điều này.

Phần tóm tắt theo từng nước có trong docs/LEGAL.md. Thông báo này xuất hiện mỗi lần khởi động cho đến khi bạn đánh dấu ô bên dưới. Để đọc lại bất cứ lúc nào, dùng Thông báo pháp lý... trong Trợ giúp.""",
    "zh": """TASlation 只在这台电脑上显示您在自己的阅读器中打开的图书页面，并把日文文字替换为机器翻译。TASlation 不保存任何页面图像。它为一本书保存的内容（译文及每个气泡的位置、书名和版权页上的信息、您的修改和笔记）都留在这台电脑上的文件中，它保存的全部内容列在「帮助 > 使用方法... > 你的数据」中。您阅读时，除了本机上的翻译程序，不会向任何地方发送任何数据。只有在安装或更新 TASlation、您同意下载翻译模型时，以及（仅在您开启或在「帮助」中要求时）检查新版本时，才会使用网络。允许做什么取决于您阅读所在的国家或地区；下面是您所选国家或地区的部分。

TASlation 不做任何过滤，按出版时的原样显示图书，而有些国家即使是私下阅读也会限制某些内容。

译文由本机的 AI 模型生成，可能出错，包括人名、数字和一句话的意思。TASlation 在大多数语言中使用的翻译模型 PLaMo 有其自身的许可：用它生成的译文如作为书籍或其他长篇出版物的全部或主要部分公开，必须注明使用了 PLaMo；以训练为目的或以可用于训练的形式把译文交给他人或公开时，须让对方知道用它训练的模型也适用该许可（PLaMo Community License 第 5 条）。

TASlation 依 MIT 许可证按现状提供，不附带任何保证。在法律允许的范围内，作者对因使用本软件、因您用它阅读的图书或因本提示而产生的任何损害或法律后果不承担责任；本提示只是对可能变化的法律的概括，不构成法律意见。继续使用即表示您接受这一点。

各国概况见 docs/LEGAL.md。在您勾选下方的复选框之前，每次启动都会显示本提示。如需随时再次查看，请使用「帮助 > 法律提示...」。""",
    "zh-tw": """TASlation 只在這台電腦上顯示您在自己的閱讀器中開啟的書籍頁面，並將日文文字換成機器翻譯。TASlation 不儲存任何頁面影像。它為一本書保存的內容（譯文及每個氣泡的位置、書名和版權頁上的資訊、您的修改和筆記）都留在這台電腦上的檔案中，它保存的全部內容列在「說明 > 使用方法... > 你的資料」中。您閱讀時，除了本機上的翻譯程式，不會向任何地方傳送任何資料。只有在安裝或更新 TASlation、您同意下載翻譯模型時，以及（僅在您開啟或在「說明」中要求時）檢查新版本時，才會使用網路。允許做什麼取決於您閱讀所在的國家或地區；下面是您所選國家或地區的部分。

TASlation 不做任何過濾，按出版時的原樣顯示書籍，而有些國家即使是私下閱讀也會限制某些內容。

譯文由本機的 AI 模型產生，可能出錯，包括人名、數字和一句話的意思。TASlation 在大多數語言中使用的翻譯模型 PLaMo 有其自身的授權：用它產生的譯文如作為書籍或其他長篇出版物的全部或主要部分公開，必須註明使用了 PLaMo；以訓練為目的或以可用於訓練的形式把譯文交給他人或公開時，須讓對方知道用它訓練的模型也適用該授權（PLaMo Community License 第 5 條）。

TASlation 依 MIT 授權按現狀提供，不附帶任何保證。在法律允許的範圍內，作者對因使用本軟體、因您用它閱讀的書籍或因本提示而產生的任何損害或法律後果不負任何責任；本提示只是對可能變動的法律的概括，不構成法律意見。繼續使用即表示您接受這一點。

各國概況見 docs/LEGAL.md。在您勾選下方的核取方塊之前，每次啟動都會顯示本提示。如需隨時再次查看，請使用「說明 > 法律提示...」。""",
    "ko": """TASlation은 사용자가 자신의 뷰어에서 연 책의 페이지를, 일본어 글자를 기계 번역으로 바꾸어 이 컴퓨터에서만 보여 줍니다. 페이지 이미지는 저장하지 않습니다. 책에 대해 보관하는 것(말풍선 위치와 함께 저장하는 번역문, 책 이름과 판권면의 정보, 사용자의 수정과 노트)은 이 컴퓨터의 파일에 남으며, 보관하는 것의 전체 목록은 도움말 > 사용 방법... > 내 데이터에 있습니다. 읽는 동안에는 이 컴퓨터의 번역 프로그램 외에는 어디에도 아무것도 보내지 않습니다. 네트워크는 TASlation을 설치하거나 업데이트할 때, 번역 모델 다운로드에 동의했을 때, 그리고 사용자가 켜 두었거나 도움말에서 요청한 경우에만 새 버전을 확인할 때 사용합니다. 무엇이 허용되는지는 읽는 나라에 따라 다르며, 선택한 나라에 대한 부분이 아래에 이어집니다.

TASlation은 책을 걸러 내지 않고 출판된 그대로 보여 주며, 일부 나라에서는 개인적으로 읽는 경우에도 특정 내용을 제한합니다.

번역은 이 컴퓨터의 AI 모델이 만든 것으로, 이름·숫자·대사의 뜻을 포함해 틀릴 수 있습니다. TASlation이 대부분의 언어에 사용하는 번역 모델 PLaMo에는 별도의 라이선스가 있습니다. 이 모델로 만든 번역을 책이나 그 밖의 긴 출판물의 전부 또는 상당 부분으로 공개하는 경우에는 PLaMo를 사용했음을 밝혀야 하고, 학습을 목적으로 하거나 학습에 쓸 수 있는 형식으로 번역을 다른 사람에게 주거나 공개할 때는 그것으로 학습한 모델에도 이 라이선스가 적용된다는 것을 상대가 알 수 있게 표시해야 합니다(PLaMo Community License 제5조).

TASlation는 MIT 라이선스에 따라 있는 그대로, 어떠한 보증도 없이 제공됩니다. 법이 허용하는 범위에서 작성자는 이 소프트웨어의 사용, 이것으로 읽은 책, 또는 변할 수 있는 법을 요약한 것일 뿐 법률 자문이 아닌 이 안내로부터 생기는 어떠한 손해나 법적 결과에 대해서도 책임지지 않습니다. 계속 진행하면 이에 동의한 것으로 봅니다.

나라별 개요는 docs/LEGAL.md에 있습니다. 이 안내는 아래 확인란에 표시하기 전까지는 시작할 때마다 표시됩니다. 언제든 다시 보려면 도움말 > 법적 안내...를 사용하세요.""",
    "th": """TASlation แสดงหน้าหนังสือที่คุณเปิดในโปรแกรมอ่านของคุณเอง โดยแทนที่ตัวอักษรภาษาญี่ปุ่นด้วยคำแปลจากเครื่อง บนคอมพิวเตอร์เครื่องนี้เท่านั้น ไม่บันทึกภาพหน้าใด ๆ สิ่งที่เก็บไว้ของหนังสือ (คำแปลพร้อมตำแหน่งของแต่ละบอลลูน ชื่อหนังสือและข้อมูลจากหน้าลิขสิทธิ์ การแก้ไขและบันทึกของคุณ) อยู่ในไฟล์บนคอมพิวเตอร์เครื่องนี้ และรายการทั้งหมดที่เก็บไว้อยู่ใน ความช่วยเหลือ > วิธีใช้... > ข้อมูลของคุณ ระหว่างที่คุณอ่าน จะไม่ส่งสิ่งใดไปที่ใดนอกจากโปรแกรมแปลบนคอมพิวเตอร์เครื่องนี้ และใช้เครือข่ายเฉพาะตอนติดตั้งหรืออัปเดต TASlation เมื่อคุณยอมให้ดาวน์โหลดโมเดลแปลภาษา และเพื่อตรวจหาเวอร์ชันใหม่เมื่อคุณเปิดใช้หรือสั่งจาก ความช่วยเหลือ เท่านั้น สิ่งที่ทำได้ขึ้นอยู่กับประเทศที่คุณอ่าน ส่วนของประเทศคุณอยู่ถัดไปด้านล่าง

TASlation แสดงหนังสือตามที่ตีพิมพ์โดยไม่กรองเนื้อหา และบางประเทศจำกัดเนื้อหาบางประเภทแม้จะอ่านเป็นการส่วนตัวก็ตาม

คำแปลมาจากโมเดล AI ในเครื่อง และอาจผิดพลาดได้ รวมถึงชื่อ ตัวเลข และความหมายของบทพูด โมเดลแปลภาษา PLaMo ซึ่ง TASlation ใช้กับภาษาส่วนใหญ่ มีสัญญาอนุญาตของตนเอง หากเผยแพร่คำแปลที่สร้างด้วยโมเดลนี้เป็นหนังสือหรือสิ่งพิมพ์ขนาดยาวอื่นทั้งเล่มหรือเป็นส่วนสำคัญของสิ่งพิมพ์นั้น ต้องระบุว่าใช้ PLaMo และเมื่อมอบคำแปลให้ผู้อื่นหรือเผยแพร่เพื่อการฝึกโมเดลหรือในรูปแบบที่ใช้ฝึกโมเดลได้ ต้องแจ้งให้ผู้รับทราบว่าโมเดลที่ฝึกด้วยคำแปลนั้นอยู่ภายใต้สัญญาอนุญาตนี้ด้วย (PLaMo Community License ข้อ 5)

TASlation จัดให้ตามสภาพที่เป็นอยู่ โดยไม่มีการรับประกันใด ๆ ภายใต้สัญญาอนุญาต MIT เท่าที่กฎหมายอนุญาต ผู้สร้างจะไม่รับผิดต่อความเสียหายหรือผลทางกฎหมายใด ๆ ที่เกิดจากการใช้งาน จากหนังสือที่คุณอ่านด้วยโปรแกรมนี้ หรือจากประกาศนี้ ซึ่งเป็นการสรุปกฎหมายที่เปลี่ยนแปลงได้และไม่ใช่คำแนะนำทางกฎหมาย การดำเนินการต่อถือว่าคุณยอมรับเงื่อนไขนี้

ภาพรวมรายประเทศอยู่ใน docs/LEGAL.md ประกาศนี้จะปรากฏทุกครั้งที่เริ่มโปรแกรมจนกว่าคุณจะทำเครื่องหมายในช่องด้านล่าง หากต้องการอ่านอีกครั้งเมื่อใดก็ได้ ให้ใช้ ความช่วยเหลือ > ประกาศทางกฎหมาย...""",
}


# An installed package (TRIAL, `packaged.packaged`) looks for no new version, and downloads the models and fonts it
# needs itself, at its first start (`package_setup`): its sentence on the network in place of the general part's, by
# language (the sentence of `TEXTS` it replaces, its own). Without the package's marker the notice is as it always was.
PACKAGE_NETWORK: dict[str, tuple[str, str]] = {
    "en": ("The network is used only when you install or update TASlation, when you agree to download a translation "
           "model, and, only if you turn it on or ask for it in Help, to look for a new version.",
           "The network is used only when you install or update TASlation, and when you agree to download the models "
           "and fonts it needs."),
    "ja": ("ネットワークを使うのは、TASlation のインストールと更新、翻訳モデルのダウンロードに同意したとき、そして、オンにした場合か"
           "「ヘルプ」から求めた場合に限り、新しいバージョンを確認するときだけです。",
           "ネットワークを使うのは、TASlation のインストールと更新、そして必要なモデルとフォントのダウンロードに同意したときだけです。"),
    "es": ("La red solo se usa al instalar o actualizar TASlation, cuando aceptas descargar un modelo de traducción y, "
           "solo si lo activas o lo pides en Ayuda, para buscar una versión nueva.",
           "La red solo se usa al instalar o actualizar TASlation y cuando aceptas descargar los modelos y las fuentes "
           "que necesita."),
    "pt": ("A rede só é usada ao instalar ou atualizar o TASlation, quando você aceita baixar um modelo de tradução e, "
           "só se você ativar isso ou pedir em Ajuda, para procurar uma versão nova.",
           "A rede só é usada ao instalar ou atualizar o TASlation e quando você aceita baixar os modelos e as fontes "
           "de que ele precisa."),
    "fr": ("Le réseau n'est utilisé que pour installer ou mettre à jour TASlation, lorsque vous acceptez de télécharger "
           "un modèle de traduction et, seulement si vous l'activez ou le demandez dans Aide, pour rechercher une "
           "nouvelle version.",
           "Le réseau n'est utilisé que pour installer ou mettre à jour TASlation et lorsque vous acceptez de "
           "télécharger les modèles et les polices dont il a besoin."),
    "de": ("Das Netzwerk wird nur beim Installieren und Aktualisieren von TASlation genutzt, wenn Sie dem Herunterladen "
           "eines Übersetzungsmodells zustimmen, und, nur wenn Sie es einschalten oder unter Hilfe danach fragen, um "
           "nach einer neuen Version zu suchen.",
           "Das Netzwerk wird nur beim Installieren und Aktualisieren von TASlation genutzt und wenn Sie dem "
           "Herunterladen der Modelle und Schriften zustimmen, die es braucht."),
    "it": ("La rete è usata solo per installare o aggiornare TASlation, quando accetti di scaricare un modello di "
           "traduzione e, solo se lo attivi o lo chiedi da Aiuto, per cercare una nuova versione.",
           "La rete è usata solo per installare o aggiornare TASlation e quando accetti di scaricare i modelli e i font "
           "di cui ha bisogno."),
    "nl": ("Het netwerk wordt alleen gebruikt bij het installeren of bijwerken van TASlation, wanneer u ermee instemt "
           "een vertaalmodel te downloaden en, alleen als u het inschakelt of erom vraagt in Help, om naar een nieuwe "
           "versie te zoeken.",
           "Het netwerk wordt alleen gebruikt bij het installeren of bijwerken van TASlation en wanneer u ermee "
           "instemt de modellen en lettertypen te downloaden die het nodig heeft."),
    "pl": ("Z sieci korzysta tylko instalacja i aktualizacja TASlation, pobieranie modelu tłumaczenia, na które się "
           "zgodzisz, oraz – tylko jeśli to włączysz lub poprosisz o to w menu Pomoc – sprawdzanie nowej wersji.",
           "Z sieci korzysta tylko instalacja i aktualizacja TASlation oraz pobieranie potrzebnych mu modeli i "
           "czcionek, na które się zgodzisz."),
    "ru": ("Сеть используется только при установке и обновлении TASlation, при загрузке модели перевода, на которую вы "
           "согласились, и — только если вы это включили или запросили в меню «Справка» — для проверки новой версии.",
           "Сеть используется только при установке и обновлении TASlation и при загрузке нужных ему моделей и "
           "шрифтов, на которую вы согласились."),
    "tr": ("Ağ yalnızca TASlation kurulurken ve güncellenirken, onayladığınız bir çeviri modeli indirilirken ve — "
           "yalnızca siz açtıysanız ya da Yardım altından istediyseniz — yeni bir sürüme bakılırken kullanılır.",
           "Ağ yalnızca TASlation kurulurken ve güncellenirken ve onayladığınız, gereken modeller ile yazı tipleri "
           "indirilirken kullanılır."),
    "id": ("Jaringan hanya dipakai saat memasang atau memperbarui TASlation, saat Anda setuju mengunduh model "
           "terjemahan, dan, hanya jika Anda menyalakannya atau memintanya di Bantuan, untuk mencari versi baru.",
           "Jaringan hanya dipakai saat memasang atau memperbarui TASlation dan saat Anda setuju mengunduh model dan "
           "fon yang diperlukannya."),
    "vi": ("Mạng chỉ được dùng khi cài đặt hoặc cập nhật TASlation, khi bạn đồng ý tải xuống một mô hình dịch, và, chỉ "
           "khi bạn bật tính năng này hoặc yêu cầu trong Trợ giúp, để tìm phiên bản mới.",
           "Mạng chỉ được dùng khi cài đặt hoặc cập nhật TASlation và khi bạn đồng ý tải xuống các mô hình và phông "
           "chữ mà nó cần."),
    "zh": ("只有在安装或更新 TASlation、您同意下载翻译模型时，以及（仅在您开启或在「帮助」中要求时）检查新版本时，才会使用网络。",
           "只有在安装或更新 TASlation，以及您同意下载它所需的模型和字体时，才会使用网络。"),
    "zh-tw": ("只有在安裝或更新 TASlation、您同意下載翻譯模型時，以及（僅在您開啟或在「說明」中要求時）檢查新版本時，才會使用網路。",
              "只有在安裝或更新 TASlation，以及您同意下載它所需的模型和字型時，才會使用網路。"),
    "ko": ("네트워크는 TASlation을 설치하거나 업데이트할 때, 번역 모델 다운로드에 동의했을 때, 그리고 사용자가 켜 두었거나 "
           "도움말에서 요청한 경우에만 새 버전을 확인할 때 사용합니다.",
           "네트워크는 TASlation을 설치하거나 업데이트할 때, 그리고 필요한 모델과 글꼴의 다운로드에 동의했을 때만 사용합니다."),
    "th": ("และใช้เครือข่ายเฉพาะตอนติดตั้งหรืออัปเดต TASlation เมื่อคุณยอมให้ดาวน์โหลดโมเดลแปลภาษา "
           "และเพื่อตรวจหาเวอร์ชันใหม่เมื่อคุณเปิดใช้หรือสั่งจาก ความช่วยเหลือ เท่านั้น",
           "และใช้เครือข่ายเฉพาะตอนติดตั้งหรืออัปเดต TASlation และเมื่อคุณยอมให้ดาวน์โหลดโมเดลและฟอนต์ที่จำเป็นเท่านั้น"),
}


def text(code: str | None) -> str:
    """The general part, in the window's language (in an installed package with its own sentence on the network:
    `PACKAGE_NETWORK`)."""
    lang = code if code and code in TEXTS else DEFAULT
    general = TEXTS[lang]
    from .packaged import packaged

    if packaged():
        old, new = PACKAGE_NETWORK.get(lang, ("", ""))
        if old:
            general = general.replace(old, new)
    return general


_LEAD = re.compile(r"^([^.。:：\n]{1,40})[.。]\s*")  # "Japan. Copyright: ..." / "日本。著作権: ..."


def _own_section(country: str | None, lang: str) -> tuple[str, str] | None:
    """The name a country's part begins with and the rest of it, for a country in the list whose part exists in
    *lang* itself (not the English stand-in under a note); None otherwise."""
    j = jurisdictions.JURISDICTIONS.get((country or "").upper())
    own = j.sections.get(lang) if j is not None else None
    match = _LEAD.match(own) if own else None
    if match is None:
        return None
    return match.group(1).strip(), own[match.end():]


def country_heading(country: str | None, code: str | None) -> str:
    """The line that heads the country part: the country's name in the window's language, as its part begins with
    it, or the "not in the list" entry."""
    lang = code or DEFAULT
    own = _own_section(country, lang)
    if own is not None:
        return own[0]
    j = jurisdictions.JURISDICTIONS.get((country or "").upper())
    return j.name if j is not None else other_name(lang)


def full_text(code: str | None, country: str | None) -> str:
    """The notice as shown: the first paragraph of the general part, then the part for *country* under a heading
    with its name (the "not in the list" text for an unknown one), then the rest of the general part. The reader's
    own country comes first because it is the part that decides anything for them; the name the part begins with
    becomes its heading rather than being said twice."""
    lang = code or DEFAULT
    first, _, rest = text(lang).partition("\n\n")
    own = _own_section(country, lang)
    body = own[1] if own is not None else jurisdictions.section(country, lang)
    section = country_heading(country, lang) + "\n" + body
    return "\n\n".join(part for part in (first, section, rest) if part)


def title(code: str | None) -> str:
    return TITLES.get(code or DEFAULT, TITLES[DEFAULT])


def buttons(code: str | None) -> tuple[str, str]:
    return BUTTONS.get(code or DEFAULT, BUTTONS[DEFAULT])


def checkbox(code: str | None) -> str:
    return CHECKBOX.get(code or DEFAULT, CHECKBOX[DEFAULT])


def country_label(code: str | None) -> str:
    return COUNTRY_LABEL.get(code or DEFAULT, COUNTRY_LABEL[DEFAULT])


def language_label(code: str | None) -> str:
    return LANGUAGE_LABEL.get(code or DEFAULT, LANGUAGE_LABEL[DEFAULT])


def other_name(code: str | None) -> str:
    """The "not in the list" entry of the country chooser."""
    return jurisdictions.OTHER_NAMES.get(code or DEFAULT, jurisdictions.OTHER_NAMES[DEFAULT])


def wraps_by_character(code: str | None) -> bool:
    """Scripts without spaces between words wrap by character."""
    return (code or DEFAULT) in ("ja", "zh", "zh-tw", "ko", "th")


def default_country() -> str | None:
    """The country of the user's region setting (Windows) or locale, when it is one of the listed ones."""
    code = ""
    try:
        import ctypes

        buf = ctypes.create_unicode_buffer(16)
        if ctypes.windll.kernel32.GetUserDefaultGeoName(buf, 16) > 1:  # "JP"; a number for an unknown region
            code = buf.value
        if not code.isalpha():
            buf = ctypes.create_unicode_buffer(85)
            if ctypes.windll.kernel32.GetUserDefaultLocaleName(buf, 85) > 1:  # "ja-JP"
                code = buf.value.split("-")[-1]
    except (AttributeError, OSError, ValueError):
        pass
    if not code.isalpha():
        try:
            import locale

            code = (locale.getlocale()[0] or "").replace("-", "_").split("_")[-1]  # "en_GB" -> "GB"
        except (ValueError, TypeError):
            code = ""
    code = code.upper()
    return code if code in jurisdictions.JURISDICTIONS else None


def notice_path(state_dir: Path) -> Path:
    return Path(state_dir) / "notice.json"


def _load(state_dir: Path) -> dict:
    try:
        with open(notice_path(state_dir), "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _save(state_dir: Path, data: dict) -> None:
    path = notice_path(state_dir)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        write_atomic(path, json.dumps(data, ensure_ascii=False, indent=1).encode("utf-8"))
    except OSError:
        pass


def country(state_dir: Path) -> str | None:
    """The country the reader chose (None before the first choice; "other" for one not in the list)."""
    code = _load(state_dir).get("country")
    if code == jurisdictions.OTHER:
        return code
    return code.upper() if isinstance(code, str) and code.upper() in jurisdictions.JURISDICTIONS else None


def save_country(state_dir: Path, code: str | None) -> None:
    data = _load(state_dir)
    data["country"] = code or jurisdictions.OTHER
    _save(state_dir, data)


def dismissed(state_dir: Path) -> bool:
    """Whether the reader ticked "do not show this again" for this version of the notice, in the window."""
    try:
        return int(_load(state_dir).get("dismissed", 0)) >= NOTICE_VERSION
    except (TypeError, ValueError):
        return False


def dismiss(state_dir: Path, code: str | None) -> None:
    """Remember the reader's choice not to see this version of the notice again."""
    data = _load(state_dir)
    data.update({"dismissed": NOTICE_VERSION, "when": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                 "language": code or DEFAULT})
    _save(state_dir, data)


def printed(state_dir: Path) -> bool:
    """Whether the command line has printed this version of the notice."""
    try:
        return int(_load(state_dir).get("printed", 0)) >= NOTICE_VERSION
    except (TypeError, ValueError):
        return False


def reset(state_dir: Path) -> bool:
    """Forget the dismissal and the printing (the country stays): the notice shows and prints again."""
    data = _load(state_dir)
    if "dismissed" not in data and "printed" not in data:
        return False
    data.pop("dismissed", None)
    data.pop("printed", None)
    data.pop("when", None)
    _save(state_dir, data)
    return True


def console_text(code: str | None, country_code: str | None = None) -> str:
    bar = "=" * 72
    return f"{bar}\n{title(code)}\n{bar}\n{full_text(code, country_code)}\n{bar}"


def print_once(state_dir: Path, code: str | None, country_code: str | None = None, stream: TextIO | None = None) -> bool:
    """On the command line: print the notice the first time any command reads a book, and remember that."""
    if printed(state_dir):
        return False
    print(console_text(code, country_code), file=stream or sys.stderr, flush=True)
    data = _load(state_dir)
    data.update({"printed": NOTICE_VERSION, "printed_language": code or DEFAULT})
    _save(state_dir, data)
    return True


__all__ = ["NOTICE_VERSION", "TEXTS", "TITLES", "BUTTONS", "CHECKBOX", "COUNTRY_LABEL", "LANGUAGE_LABEL", "text",
           "full_text", "country_heading", "title", "buttons", "checkbox", "country_label", "language_label", "other_name",
           "wraps_by_character", "default_country", "notice_path", "country", "save_country", "dismissed", "dismiss",
           "printed", "reset", "console_text", "print_once"]
