"""The window's words for drawn lettering re-lettered as a text object, in the region editor's formatting bar
(`taslation.drawn_lettering`): how the original lettering is erased (Automatic is the window's own word), Wider,
Narrower and Erase again; the lettering effects, their presets by name, Adjust... with its rims, shadow (Depth),
fill, arc, wave and bulge, the letters' skew, width and size ramp, the dry brush, the tremble and the cracks, and one
letter moved alone (Letter:, Reset this letter, Reset all letters), and Another variation; and their tips.

Machine-translated; no native review."""

L = ("ja", "es", "pt", "fr", "de", "it", "nl", "pl", "ru", "tr", "id", "vi", "zh", "zh-tw", "ko", "th")


def _row(*words: str) -> dict[str, str]:
    return dict(zip(L, words, strict=True))


TEXTS: dict[str, dict[str, str]] = {
    # the erase
    "Erase:": _row("消字:", "Borrar:", "Apagar:", "Effacer :", "Entfernen:", "Cancella:", "Wissen:", "Usuń:", "Стереть:",
                   "Sil:", "Hapus:", "Xóa:", "擦除：", "擦除：", "지우기:", "ลบ:"),
    "Fill with a colour": _row("色で塗りつぶす", "Rellenar con un color", "Preencher com uma cor", "Remplir d'une couleur",
                               "Mit einer Farbe füllen", "Riempi con un colore", "Vullen met een kleur",
                               "Wypełnij kolorem", "Залить цветом", "Bir renkle doldur", "Isi dengan warna",
                               "Tô một màu", "用颜色填充", "用顏色填滿", "색으로 채우기", "เติมด้วยสี"),
    # the line under the Erase row (`drawn_lettering.ERASED_BY`, `AUTO_WAY_WORDS`, `OWN_WAY_WORDS`)
    "Erased by: {way}": _row("今回の消し方: {way}", "Cómo se borró: {way}", "Como foi apagado: {way}", "Effacement : {way}",
                             "Entfernt durch: {way}", "Cancellato con: {way}", "Gewist door: {way}",
                             "Usunięto przez: {way}", "Стёрто: {way}", "Silme yolu: {way}", "Dihapus dengan: {way}",
                             "Đã xóa bằng: {way}", "本次去除方式：{way}", "本次去除方式：{way}", "이번에 지운 방법: {way}",
                             "ลบด้วย: {way}"),
    "filling with the ground's colour": _row(
        "地の色で塗りつぶし", "relleno con el color del fondo", "preenchimento com a cor do fundo",
        "remplissage de la couleur du fond", "Füllen mit der Farbe des Grunds",
        "riempimento con il colore dello sfondo", "vullen met de kleur van de ondergrond", "wypełnienie kolorem tła",
        "заливка цветом фона", "zeminin rengiyle doldurma", "mengisi dengan warna latar", "tô màu nền", "用底色填充",
        "用底色填滿", "바탕색으로 채우기", "เติมด้วยสีพื้น"),
    "redrawing the picture": _row("絵を描き直し", "redibujo de la imagen", "redesenho da imagem", "redessin de l'image",
                                  "Neuzeichnen des Bildes", "ridisegno dell'immagine", "afbeelding opnieuw tekenen",
                                  "odrysowanie obrazu", "дорисовка рисунка", "resmi yeniden çizme",
                                  "menggambar ulang", "vẽ lại hình", "重绘画面", "重繪畫面", "그림 다시 그리기", "วาดภาพใหม่"),
    "redrawing the picture (in progress)": _row(
        "絵を描き直し（処理中）", "redibujo de la imagen (en curso)", "redesenho da imagem (em andamento)",
        "redessin de l'image (en cours)", "Neuzeichnen des Bildes (läuft)", "ridisegno dell'immagine (in corso)",
        "afbeelding opnieuw tekenen (bezig)", "odrysowanie obrazu (w toku)", "дорисовка рисунка (идёт)",
        "resmi yeniden çizme (sürüyor)", "menggambar ulang (sedang berjalan)", "vẽ lại hình (đang xử lý)",
        "重绘画面（进行中）", "重繪畫面（進行中）", "그림 다시 그리기(진행 중)", "วาดภาพใหม่ (กำลังทำ)"),
    "the ground's pattern": _row("地の模様で塗り", "el motivo del fondo", "o padrão do fundo", "le motif du fond",
                                 "Muster des Grunds", "il motivo dello sfondo", "het patroon van de ondergrond",
                                 "wzór tła", "узор фона", "zeminin deseni", "pola latar", "họa tiết nền", "底纹图案",
                                 "底紋圖案", "바탕 무늬", "ลายพื้น"),
    "lettering kept (translation on a plate beside it)": _row(
        "描き文字を残す（訳は横の札に）", "rotulado conservado (la traducción en una placa al lado)",
        "letreiramento mantido (tradução numa placa ao lado)", "lettrage conservé (traduction sur une plaque à côté)",
        "Beschriftung belassen (Übersetzung auf einem Schild daneben)",
        "lettering mantenuto (traduzione su una targa accanto)",
        "belettering behouden (vertaling op een plaatje ernaast)", "napis zachowany (tłumaczenie na tabliczce obok)",
        "надпись оставлена (перевод на табличке рядом)", "yazı bırakıldı (çeviri yanındaki levhada)",
        "tulisan dibiarkan (terjemahan di papan di sampingnya)", "giữ chữ gốc (bản dịch trên tấm bên cạnh)",
        "保留原文字（译文在旁边的小牌上）", "保留原文字（譯文在旁邊的小牌上）", "글자 남김(번역은 옆의 판에)", "คงตัวอักษรไว้ (คำแปลอยู่บนป้ายข้าง ๆ)"),
    "the translation file's erase": _row("翻訳ファイルの消字", "el borrado del archivo de traducción",
                                         "o apagamento do arquivo de tradução",
                                         "l'effacement du fichier de traduction",
                                         "Entfernen aus der Übersetzungsdatei",
                                         "la cancellatura del file di traduzione",
                                         "het wissen uit het vertaalbestand", "usunięcie z pliku tłumaczenia",
                                         "стирание из файла перевода", "çeviri dosyasının silmesi",
                                         "penghapusan dari berkas terjemahan", "cách xóa của tệp bản dịch",
                                         "翻译文件中的擦除", "翻譯檔案中的擦除", "번역 파일의 지우기", "การลบจากไฟล์คำแปล"),
    "not known until it is erased again": _row(
        "もう一度消すまで不明", "no se sabe hasta que se borre de nuevo", "não se sabe até ser apagado de novo",
        "inconnu jusqu'à un nouvel effacement", "unbekannt, bis es erneut entfernt wird",
        "non noto finché non viene cancellato di nuovo", "onbekend tot het opnieuw gewist wordt",
        "nieznane do ponownego usunięcia", "неизвестно, пока не стереть снова", "yeniden silinene kadar bilinmiyor",
        "belum diketahui sampai dihapus lagi", "chưa rõ cho đến khi xóa lại", "再次擦除前未知", "再次擦除前未知",
        "다시 지울 때까지 알 수 없음", "ไม่ทราบจนกว่าจะลบอีกครั้ง"),
    "filling with a colour (your choice)": _row(
        "色で塗りつぶし（手動指定）", "relleno con un color (elegido por usted)", "preenchimento com uma cor (sua escolha)",
        "remplissage d'une couleur (votre choix)", "Füllen mit einer Farbe (Ihre Wahl)",
        "riempimento con un colore (scelto da te)", "vullen met een kleur (uw keuze)",
        "wypełnienie kolorem (twój wybór)", "заливка цветом (ваш выбор)", "bir renkle doldurma (sizin seçiminiz)",
        "mengisi dengan warna (pilihan Anda)", "tô một màu (bạn chọn)", "用颜色填充（手动选择）", "用顏色填滿（手動選擇）",
        "색으로 채우기(직접 선택)", "เติมด้วยสี (คุณเลือก)"),
    "redrawing the picture (your choice)": _row(
        "絵を描き直し（手動指定）", "redibujo de la imagen (elegido por usted)", "redesenho da imagem (sua escolha)",
        "redessin de l'image (votre choix)", "Neuzeichnen des Bildes (Ihre Wahl)",
        "ridisegno dell'immagine (scelto da te)", "afbeelding opnieuw tekenen (uw keuze)",
        "odrysowanie obrazu (twój wybór)", "дорисовка рисунка (ваш выбор)", "resmi yeniden çizme (sizin seçiminiz)",
        "menggambar ulang (pilihan Anda)", "vẽ lại hình (bạn chọn)", "重绘画面（手动选择）", "重繪畫面（手動選擇）", "그림 다시 그리기(직접 선택)",
        "วาดภาพใหม่ (คุณเลือก)"),
    "lettering kept (your choice)": _row("描き文字を残す（手動指定）", "rotulado conservado (elegido por usted)",
                                         "letreiramento mantido (sua escolha)", "lettrage conservé (votre choix)",
                                         "Beschriftung belassen (Ihre Wahl)", "lettering mantenuto (scelto da te)",
                                         "belettering behouden (uw keuze)", "napis zachowany (twój wybór)",
                                         "надпись оставлена (ваш выбор)", "yazı bırakıldı (sizin seçiminiz)",
                                         "tulisan dibiarkan (pilihan Anda)", "giữ chữ gốc (bạn chọn)", "保留原文字（手动选择）",
                                         "保留原文字（手動選擇）", "글자 남김(직접 선택)", "คงตัวอักษรไว้ (คุณเลือก)"),
    "Redraw the picture": _row("絵を描き直す", "Redibujar la imagen", "Redesenhar a imagem", "Redessiner l'image",
                               "Bild neu zeichnen", "Ridisegna l'immagine", "Afbeelding opnieuw tekenen",
                               "Odrysuj obraz", "Дорисовать рисунок", "Resmi yeniden çiz", "Gambar ulang",
                               "Vẽ lại hình", "重绘画面", "重繪畫面", "그림 다시 그리기", "วาดภาพใหม่"),
    "Leave as drawn": _row("描き文字を残す", "Dejar como está dibujado", "Deixar como desenhado", "Laisser tel quel",
                           "Wie gezeichnet lassen", "Lascia com'è disegnato", "Laten zoals getekend",
                           "Zostaw narysowane", "Оставить как нарисовано", "Çizildiği gibi bırak",
                           "Biarkan seperti digambar", "Giữ nguyên nét vẽ", "保留原画", "保留原畫", "그려진 대로 두기",
                           "คงไว้ตามที่วาด"),
    "How the original lettering is taken off. Automatic: as the program judges, the line under it says how. "
    "Fill with a colour: painted over in one colour (Auto: the colour round it). Redraw the picture: the "
    "drawing drawn again from what is round it. Leave as drawn: it stays, and the translation goes on a small "
    "plate beside it.": _row(
        "元の文字の消し方です。自動: プログラムが判断し、下の行に今回の消し方が出ます。色で塗りつぶす: 1色で塗りつぶします(自動: 周りの色)。絵を描き直す: 周りから絵を描き直します。描き文字を残す: "
        "元の文字を残し、訳文はそばの小さな札に入れます。",
        "Cómo se quita el rotulado original. Automático: como juzgue el programa; la línea de debajo dice "
        "cómo. Rellenar con un color: se pinta encima de un solo color (Auto: el color de alrededor). "
        "Redibujar la imagen: el dibujo se rehace a partir de lo que lo rodea. Dejar como está dibujado: se "
        "queda, y la traducción va en una pequeña placa al lado.",
        "Como o letreiramento original é removido. Automático: como o programa julgar; a linha abaixo diz "
        "como. Preencher com uma cor: pintado por cima com uma só cor (Auto: a cor ao redor). Redesenhar a "
        "imagem: o desenho é refeito a partir do que está ao redor. Deixar como desenhado: ele fica, e a "
        "tradução vai numa pequena placa ao lado.",
        "Comment le lettrage original est retiré. Automatique : selon le jugement du programme ; la ligne en "
        "dessous dit comment. Remplir d'une couleur : recouvert d'une seule couleur (Auto : la couleur "
        "autour). Redessiner l'image : le dessin est refait à partir de ce qui l'entoure. Laisser tel quel : "
        "il reste, et la traduction va sur une petite plaque à côté.",
        "Wie die Originalbeschriftung entfernt wird. Automatisch: wie das Programm es beurteilt; die Zeile "
        "darunter sagt, wie. Mit einer Farbe füllen: mit einer Farbe übermalt (Auto: die Farbe ringsum). Bild "
        "neu zeichnen: die Zeichnung aus der Umgebung neu gezeichnet. Wie gezeichnet lassen: sie bleibt, und "
        "die Übersetzung kommt auf ein kleines Schild daneben.",
        "Come viene tolto il lettering originale. Automatico: come giudica il programma; la riga sotto dice "
        "come. Riempi con un colore: coperto con un solo colore (Auto: il colore intorno). Ridisegna "
        "l'immagine: il disegno rifatto da ciò che lo circonda. Lascia com'è disegnato: resta, e la traduzione "
        "va su una piccola targa accanto.",
        "Hoe de originele belettering wordt verwijderd. Automatisch: zoals het programma oordeelt; de regel "
        "eronder zegt hoe. Vullen met een kleur: overgeschilderd in één kleur (Auto: de kleur eromheen). "
        "Afbeelding opnieuw tekenen: de tekening opnieuw getekend vanuit wat eromheen ligt. Laten zoals "
        "getekend: het blijft, en de vertaling komt op een klein plaatje ernaast.",
        "Jak usuwany jest oryginalny napis. Automatycznie: jak oceni program; wiersz poniżej mówi jak. "
        "Wypełnij kolorem: zamalowany jednym kolorem (Auto: kolor wokół). Odrysuj obraz: rysunek odtworzony z "
        "tego, co go otacza. Zostaw narysowane: napis zostaje, a tłumaczenie trafia na małą tabliczkę obok.",
        "Как убирается исходная надпись. Автоматически: как решит программа; строка ниже говорит, как именно. "
        "Залить цветом: закрашивается одним цветом (Авто: цвет вокруг). Дорисовать рисунок: рисунок "
        "восстанавливается по тому, что вокруг. Оставить как нарисовано: надпись остаётся, а перевод ставится "
        "на небольшую табличку рядом.",
        "Özgün yazının nasıl kaldırılacağı. Otomatik: programın değerlendirdiği gibi; alttaki satır nasıl "
        "olduğunu söyler. Bir renkle doldur: tek renkle üstü boyanır (Otomatik: çevresindeki renk). Resmi "
        "yeniden çiz: çizim çevresinden yeniden çizilir. Çizildiği gibi bırak: yazı kalır, çeviri yanındaki "
        "küçük bir levhaya konur.",
        "Cara tulisan asli dihapus. Otomatis: sesuai penilaian program; baris di bawahnya menyebutkan caranya. "
        "Isi dengan warna: ditutup dengan satu warna (Auto: warna di sekitarnya). Gambar ulang: gambar dibuat "
        "ulang dari sekitarnya. Biarkan seperti digambar: tulisan tetap, dan terjemahan diletakkan di papan "
        "kecil di sampingnya.",
        "Cách xóa chữ gốc. Tự động: theo đánh giá của chương trình; dòng bên dưới cho biết cách đã dùng. Tô "
        "một màu: tô đè bằng một màu (Tự động: màu xung quanh). Vẽ lại hình: vẽ lại hình từ phần xung quanh. "
        "Giữ nguyên nét vẽ: chữ gốc được giữ, bản dịch đặt trên một tấm nhỏ bên cạnh.",
        "原有文字的去除方式。自动：由程序判断，下面一行会说明这次的方式。用颜色填充：用一种颜色覆盖（自动：周围的颜色）。重绘画面：根据周围重新画出画面。保留原画：原文字保留，译文放在旁边的小牌上。",
        "原有文字的去除方式。自動：由程式判斷，下面一行會說明這次的方式。用顏色填滿：用一種顏色覆蓋（自動：周圍的顏色）。重繪畫面：根據周圍重新畫出畫面。保留原畫：原文字保留，譯文放在旁邊的小牌上。",
        "원래 글자를 지우는 방법입니다. 자동: 프로그램이 판단하며, 아래 줄에 이번에 지운 방법이 나옵니다. 색으로 채우기: 한 가지 색으로 덮습니다(자동: 주변 색). 그림 다시 그리기: "
        "주변을 바탕으로 그림을 다시 그립니다. 그려진 대로 두기: 글자를 남기고 번역은 옆의 작은 판에 넣습니다.",
        "วิธีลบตัวอักษรเดิม อัตโนมัติ: ตามที่โปรแกรมตัดสิน บรรทัดด้านล่างบอกว่าลบด้วยวิธีใด เติมด้วยสี: "
        "ทาทับด้วยสีเดียว (อัตโนมัติ: สีรอบ ๆ) วาดภาพใหม่: วาดภาพขึ้นใหม่จากสิ่งที่อยู่รอบ ๆ คงไว้ตามที่วาด: "
        "ตัวอักษรเดิมยังอยู่ และคำแปลจะอยู่บนป้ายเล็กข้าง ๆ"),
    "Wider": _row("広く", "Más ancho", "Mais largo", "Plus large", "Weiter", "Più largo", "Breder", "Szerzej", "Шире",
                  "Daha geniş", "Lebih lebar", "Rộng hơn", "加宽", "加寬", "넓게", "กว้างขึ้น"),
    "Narrower": _row("狭く", "Más estrecho", "Mais estreito", "Plus étroit", "Enger", "Più stretto", "Smaller",
                     "Węziej", "Уже", "Daha dar", "Lebih sempit", "Hẹp hơn", "收窄", "收窄", "좁게", "แคบลง"),
    "Erase again": _row("もう一度消す", "Borrar de nuevo", "Apagar de novo", "Effacer à nouveau", "Erneut entfernen",
                        "Cancella di nuovo", "Opnieuw wissen", "Usuń ponownie", "Стереть снова", "Yeniden sil",
                        "Hapus lagi", "Xóa lại", "重新擦除", "重新擦除", "다시 지우기", "ลบอีกครั้ง"),
    "Erase a little further round the lettering, or a little less (never less than its letters). For Fill with "
    "a colour and Redraw the picture.": _row(
        "文字の周りを少し広く、または少し狭く消します(文字そのものより狭くはなりません)。色で塗りつぶす・絵を描き直すのときに使えます。",
        "Borra un poco más alrededor del rotulado, o un poco menos (nunca menos que sus letras). Para Rellenar "
        "con un color y Redibujar la imagen.",
        "Apaga um pouco mais ao redor do letreiramento, ou um pouco menos (nunca menos que suas letras). Para "
        "Preencher com uma cor e Redesenhar a imagem.",
        "Efface un peu plus autour du lettrage, ou un peu moins (jamais moins que ses lettres). Pour Remplir "
        "d'une couleur et Redessiner l'image.",
        "Etwas weiter um die Beschriftung entfernen oder etwas weniger (nie weniger als ihre Buchstaben). Für "
        "Mit einer Farbe füllen und Bild neu zeichnen.",
        "Cancella un po' più in là intorno al lettering, o un po' meno (mai meno delle sue lettere). Per "
        "Riempi con un colore e Ridisegna l'immagine.",
        "Wis iets verder rond de belettering, of iets minder (nooit minder dan de letters). Voor Vullen met "
        "een kleur en Afbeelding opnieuw tekenen.",
        "Usuń trochę dalej wokół napisu albo trochę mniej (nigdy mniej niż same litery). Dla Wypełnij kolorem "
        "i Odrysuj obraz.",
        "Стереть чуть шире вокруг надписи или чуть уже (но не меньше самих букв). Для «Залить цветом» и "
        "«Дорисовать рисунок».",
        "Yazının çevresini biraz daha geniş ya da biraz daha az sil (harflerden az değil). Bir renkle doldur "
        "ve Resmi yeniden çiz için.",
        "Hapus sedikit lebih jauh di sekitar tulisan, atau sedikit kurang (tidak pernah kurang dari hurufnya). "
        "Untuk Isi dengan warna dan Gambar ulang.",
        "Xóa rộng thêm một chút quanh chữ, hoặc hẹp lại một chút (không bao giờ hẹp hơn chính các chữ). Dùng "
        "cho Tô một màu và Vẽ lại hình.",
        "在文字周围多擦一点或少擦一点（不会少于文字本身）。用于“用颜色填充”和“重绘画面”。",
        "在文字周圍多擦一點或少擦一點（不會少於文字本身）。用於「用顏色填滿」和「重繪畫面」。",
        "글자 주변을 조금 더 넓게 또는 조금 좁게 지웁니다(글자 자체보다 좁아지지는 않습니다). 색으로 채우기와 그림 다시 그리기에 쓰입니다.",
        "ลบรอบตัวอักษรกว้างขึ้นเล็กน้อย หรือน้อยลงเล็กน้อย (ไม่น้อยกว่าตัวอักษรเอง) "
        "ใช้กับเติมด้วยสีและวาดภาพใหม่"),
    "Take the original lettering off once more from the page as it is now.": _row(
        "今のページから元の文字をもう一度消します。",
        "Quita de nuevo el rotulado original de la página tal como está ahora.",
        "Remove de novo o letreiramento original da página como está agora.",
        "Retire à nouveau le lettrage original de la page telle qu'elle est maintenant.",
        "Die Originalbeschriftung noch einmal von der Seite entfernen, wie sie jetzt ist.",
        "Toglie di nuovo il lettering originale dalla pagina com'è ora.",
        "Verwijder de originele belettering nog eens van de pagina zoals die nu is.",
        "Usuń oryginalny napis jeszcze raz ze strony w obecnym stanie.",
        "Ещё раз убрать исходную надпись со страницы в её нынешнем виде.",
        "Özgün yazıyı sayfanın şimdiki hâlinden bir kez daha kaldır.",
        "Hapus tulisan asli sekali lagi dari halaman seperti sekarang.",
        "Xóa chữ gốc thêm một lần nữa khỏi trang như hiện tại.",
        "从当前页面再擦除一次原有文字。",
        "從目前頁面再擦除一次原有文字。",
        "지금의 페이지에서 원래 글자를 한 번 더 지웁니다.",
        "ลบตัวอักษรเดิมออกจากหน้าตามสภาพปัจจุบันอีกครั้ง"),
    # the effects
    "Effects:": _row("効果:", "Efectos:", "Efeitos:", "Effets :", "Effekte:", "Effetti:", "Effecten:", "Efekty:",
                     "Эффекты:", "Efektler:", "Efek:", "Hiệu ứng:", "效果：", "效果：", "효과:", "เอฟเฟกต์:"),
    "None": _row("なし", "Ninguno", "Nenhum", "Aucun", "Keine", "Nessuno", "Geen", "Brak", "Нет", "Yok", "Tidak ada",
                 "Không", "无", "無", "없음", "ไม่มี"),
    "Custom": _row("カスタム", "Personalizado", "Personalizado", "Personnalisé", "Eigene", "Personalizzato", "Aangepast",
                   "Własny", "Свой", "Özel", "Kustom", "Tùy chỉnh", "自定义", "自訂", "사용자 지정", "กำหนดเอง"),
    "Brush": _row("筆", "Pincel", "Pincel", "Pinceau", "Pinsel", "Pennello", "Penseel", "Pędzel", "Кисть", "Fırça",
                  "Kuas", "Cọ", "毛笔", "毛筆", "붓", "พู่กัน"),
    "Screentone": _row("スクリーントーン", "Trama", "Retícula", "Trame", "Raster", "Retino", "Raster", "Raster",
                       "Скринтон", "Tram", "Screentone", "Tram", "网点", "網點", "스크린톤", "สกรีนโทน"),
    "Hatching": _row("ハッチング", "Sombreado", "Hachura", "Hachures", "Schraffur", "Tratteggio", "Arcering",
                     "Kreskowanie", "Штриховка", "Tarama", "Arsiran", "Gạch bóng", "排线", "排線", "해칭", "แรเงาเส้น"),
    "Arch": _row("アーチ", "Arco", "Arco", "Arche", "Bogen", "Arco", "Boog", "Łuk", "Арка", "Kemer", "Lengkung", "Vòm",
                 "拱形", "拱形", "아치", "โค้ง"),
    "White outline": _row(
        "白フチ", "Contorno blanco", "Contorno branco", "Contour blanc", "Weiße Kontur", "Contorno bianco",
        "Witte rand", "Biały kontur", "Белая обводка", "Beyaz kontur", "Garis tepi putih", "Viền trắng", "白色描边",
        "白色描邊", "흰 테두리", "ขอบขาว"),
    "Hollow": _row(
        "袋文字", "Hueco", "Vazado", "Évidé", "Hohl", "Vuoto", "Hol", "Puste", "Полые", "Oyuk", "Berongga", "Chữ rỗng",
        "空心字", "空心字", "속빈 글자", "ตัวกลวง"),
    "Double outline": _row(
        "二重フチ", "Contorno doble", "Contorno duplo", "Double contour", "Doppelte Kontur", "Doppio contorno",
        "Dubbele rand", "Podwójny kontur", "Двойная обводка", "Çift kontur", "Garis tepi ganda", "Viền đôi", "双重描边",
        "雙重描邊", "이중 테두리", "ขอบสองชั้น"),
    "Slanted": _row(
        "斜め", "Inclinado", "Inclinado", "Penché", "Schräg", "Inclinato", "Schuin", "Pochylony", "Наклонный", "Eğik",
        "Miring", "Nghiêng", "倾斜", "傾斜", "기울임", "เอียง"),
    "Bulge": _row(
        "膨らみ", "Abombado", "Abaulado", "Bombé", "Wölbung", "Rigonfio", "Bolling", "Wybrzuszenie", "Выпуклость",
        "Şişkin", "Gembung", "Phồng", "鼓起", "鼓起", "볼록", "โป่ง"),
    "Tremble": _row(
        "震え", "Temblor", "Tremor", "Tremblement", "Zittern", "Tremolio", "Trilling", "Drżenie", "Дрожь", "Titreme",
        "Gemetar", "Run rẩy", "颤抖", "顫抖", "떨림", "สั่น"),
    "Cracked": _row(
        "ひび割れ", "Agrietado", "Rachado", "Fissuré", "Rissig", "Crepato", "Gebarsten", "Popękany", "Потрескавшийся",
        "Çatlamış", "Retak", "Nứt nẻ", "龟裂", "龜裂", "갈라짐", "แตกร้าว"),
    "How the new lettering looks: plain, or a starting point that looks drawn. Adjust... changes its main parts.": _row(
        "新しい文字の見た目です。そのまま、または手描き風の出発点を選びます。調整...で主な部分を変えられます。",
        "Cómo se ve el nuevo rotulado: sencillo, o un punto de partida que parece dibujado. Ajustar... cambia sus "
        "partes principales.",
        "Como o novo letreiramento fica: simples, ou um ponto de partida que parece desenhado. Ajustar... muda suas "
        "partes principais.",
        "L'aspect du nouveau lettrage : simple, ou un point de départ qui semble dessiné. Ajuster... en change les "
        "parties principales.",
        "Wie die neue Beschriftung aussieht: schlicht oder ein Ausgangspunkt, der gezeichnet wirkt. Anpassen... ändert "
        "ihre wichtigsten Teile.",
        "L'aspetto del nuovo lettering: semplice, o un punto di partenza che sembra disegnato. Regola... ne cambia le "
        "parti principali.",
        "Hoe de nieuwe belettering eruitziet: eenvoudig, of een uitgangspunt dat getekend lijkt. Aanpassen... wijzigt "
        "de belangrijkste onderdelen.",
        "Wygląd nowego napisu: zwykły albo punkt wyjścia, który wygląda na rysowany. Dostosuj... zmienia jego główne "
        "części.",
        "Как выглядит новая надпись: просто или от заготовки, похожей на рисованную. «Настроить...» меняет её главные "
        "части.",
        "Yeni yazının görünümü: sade ya da çizilmiş gibi görünen bir başlangıç noktası. Ayarla... ana kısımlarını "
        "değiştirir.",
        "Tampilan tulisan baru: polos, atau titik awal yang tampak digambar. Sesuaikan... mengubah bagian utamanya.",
        "Giao diện chữ mới: đơn giản, hoặc một điểm khởi đầu trông như vẽ tay. Điều chỉnh... thay đổi các phần chính.",
        "新文字的外观：朴素，或看起来像手绘的起点。调整...可更改其主要部分。",
        "新文字的外觀：樸素，或看起來像手繪的起點。調整...可變更其主要部分。",
        "새 글자의 모양입니다. 그대로 두거나 손으로 그린 듯한 시작점을 고릅니다. 조정...으로 주요 부분을 바꿉니다.",
        "หน้าตาของตัวอักษรใหม่: แบบเรียบ หรือจุดเริ่มต้นที่ดูเหมือนวาดมือ ปรับ... เปลี่ยนส่วนหลักของมัน"),
    "Adjust...": _row("調整...", "Ajustar...", "Ajustar...", "Ajuster...", "Anpassen...", "Regola...", "Aanpassen...",
                      "Dostosuj...", "Настроить...", "Ayarla...", "Sesuaikan...", "Điều chỉnh...", "调整...", "調整...",
                      "조정...", "ปรับ..."),
    "Another variation": _row("別のバリエーション", "Otra variación", "Outra variação", "Autre variante",
                              "Andere Variante", "Altra variante", "Andere variant", "Inna wersja", "Другой вариант",
                              "Başka bir çeşit", "Variasi lain", "Biến thể khác", "换一种变化", "換一種變化",
                              "다른 변형", "แบบอื่น"),
    "The same effects with other random marks.": _row(
        "同じ効果で、ランダムな模様だけを変えます。", "Los mismos efectos con otras marcas al azar.",
        "Os mesmos efeitos com outras marcas aleatórias.", "Les mêmes effets avec d'autres marques au hasard.",
        "Dieselben Effekte mit anderen zufälligen Spuren.", "Gli stessi effetti con altri segni casuali.",
        "Dezelfde effecten met andere willekeurige sporen.", "Te same efekty z innymi losowymi śladami.",
        "Те же эффекты с другими случайными следами.", "Aynı efektler, başka rastgele izlerle.",
        "Efek yang sama dengan tanda acak lain.", "Cùng hiệu ứng với các vết ngẫu nhiên khác.",
        "相同的效果，换一组随机痕迹。", "相同的效果，換一組隨機痕跡。", "같은 효과에 다른 무작위 자국을 씁니다.",
        "เอฟเฟกต์เดิมแต่ใช้รอยสุ่มแบบอื่น"),
    # Adjust...
    "Solid": _row("ベタ", "Sólido", "Sólido", "Uni", "Voll", "Pieno", "Effen", "Pełne", "Сплошная", "Düz", "Padat",
                  "Đặc", "实心", "實心", "단색", "ทึบ"),
    "Gradient": _row("グラデーション", "Degradado", "Gradiente", "Dégradé", "Verlauf", "Sfumatura", "Verloop",
                     "Gradient", "Градиент", "Geçiş", "Gradasi", "Chuyển màu", "渐变", "漸層", "그라데이션", "ไล่สี"),
    "Ruled lines": _row("線", "Líneas", "Linhas", "Lignes", "Linien", "Linee", "Lijnen", "Linie", "Линии", "Çizgiler", "Garis",
                  "Đường kẻ", "线条", "線條", "선", "เส้น"),
    "Dry brush": _row("かすれ", "Pincel seco", "Pincel seco", "Brosse sèche", "Trockener Pinsel", "Pennello secco",
                      "Droge kwast", "Suchy pędzel", "Сухая кисть", "Kuru fırça", "Kuas kering", "Cọ khô", "枯笔",
                      "枯筆", "갈필", "พู่กันแห้ง"),
    "Cracks": _row("ひび", "Grietas", "Rachaduras", "Fissures", "Risse", "Crepe", "Barsten", "Pęknięcia", "Трещины",
                   "Çatlaklar", "Retakan", "Vết nứt", "裂痕", "裂痕", "균열", "รอยแตก"),
    "Rims:": _row("縁取り:", "Bordes:", "Contornos:", "Contours :", "Ränder:", "Bordi:", "Randen:", "Obwódki:",
                  "Обводки:", "Kenarlar:", "Tepian:", "Viền:", "描边：", "描邊：", "테두리:", "ขอบ:"),
    "Shadow": _row("影", "Sombra", "Sombra", "Ombre", "Schatten", "Ombra", "Schaduw", "Cień", "Тень", "Gölge",
                   "Bayangan", "Bóng", "阴影", "陰影", "그림자", "เงา"),
    "Fill:": _row("塗り:", "Relleno:", "Preenchimento:", "Remplissage :", "Füllung:", "Riempimento:", "Vulling:",
                  "Wypełnienie:", "Заливка:", "Dolgu:", "Isian:", "Tô:", "填充：", "填充：", "채우기:", "เติม:"),
    "Arc:": _row("弧:", "Arco:", "Arco:", "Arc :", "Bogen:", "Arco:", "Boog:", "Łuk:", "Дуга:", "Yay:", "Busur:",
                 "Cung:", "弧度：", "弧度：", "호:", "โค้ง:"),
    "Wave:": _row("波:", "Onda:", "Onda:", "Vague :", "Welle:", "Onda:", "Golf:", "Fala:", "Волна:", "Dalga:",
                  "Gelombang:", "Sóng:", "波浪：", "波浪：", "물결:", "คลื่น:"),
    "Up to three rims round the letters, outermost first: a colour and a width each (0: none).": _row(
        "文字の周りの縁取りを外側から最大3本。それぞれ色と太さ(0: なし)。",
        "Hasta tres bordes alrededor de las letras, el exterior primero: un color y un grosor cada uno (0: ninguno).",
        "Até três contornos ao redor das letras, o mais externo primeiro: uma cor e uma largura cada (0: nenhum).",
        "Jusqu'à trois contours autour des lettres, le plus extérieur d'abord : une couleur et une épaisseur chacun "
        "(0 : aucun).",
        "Bis zu drei Ränder um die Buchstaben, der äußerste zuerst: je eine Farbe und eine Breite (0: keiner).",
        "Fino a tre bordi intorno alle lettere, il più esterno per primo: un colore e uno spessore ciascuno (0: "
        "nessuno).",
        "Tot drie randen rond de letters, de buitenste eerst: elk een kleur en een breedte (0: geen).",
        "Do trzech obwódek wokół liter, najpierw zewnętrzna: każda z kolorem i grubością (0: brak).",
        "До трёх обводок вокруг букв, начиная с внешней: у каждой цвет и толщина (0 — нет).",
        "Harflerin çevresinde en dıştan başlayarak en fazla üç kenar: her biri bir renk ve kalınlık (0: yok).",
        "Hingga tiga tepian di sekitar huruf, yang terluar dulu: masing-masing warna dan lebar (0: tidak ada).",
        "Tối đa ba viền quanh chữ, viền ngoài cùng trước: mỗi viền một màu và độ dày (0: không có).",
        "文字周围最多三层描边，由外向内：各有颜色和粗细（0：无）。",
        "文字周圍最多三層描邊，由外向內：各有顏色和粗細（0：無）。",
        "글자 주위의 테두리를 바깥쪽부터 최대 세 개까지: 각각 색과 굵기(0: 없음).",
        "ขอบรอบตัวอักษรได้สูงสุดสามเส้น เริ่มจากเส้นนอกสุด: แต่ละเส้นมีสีและความหนา (0: ไม่มี)"),
    # one letter moved alone: its row of Adjust..., its tip (the marks ◀ ▶ ← → ↑ ↓ ↺ ↻ − + are the buttons' own) and
    # the two buttons that set letters back (as Reset formatting words "reset")
    # Adjust...'s rows: the shadow's depth, the bulge, the letters' shape, and their tips
    "Depth": _row(
        "厚み", "Profundidad", "Profundidade", "Profondeur", "Tiefe", "Profondità", "Diepte", "Głębia", "Объём",
        "Derinlik", "Kedalaman", "Độ dày", "厚度", "厚度", "두께", "ความหนา"),
    "Bulge:": _row(
        "膨らみ:", "Abombado:", "Abaulamento:", "Bombé :", "Wölbung:", "Rigonfiamento:", "Bolling:", "Wybrzuszenie:",
        "Выпуклость:", "Şişkinlik:", "Gembung:", "Độ phồng:", "鼓起：", "鼓起：", "볼록:", "โป่ง:"),
    "Skew:": _row(
        "文字の傾き:", "Inclinación de letras:", "Inclinação das letras:", "Inclinaison des lettres :",
        "Buchstabenneigung:", "Inclinazione lettere:", "Letterhelling:", "Pochylenie liter:", "Наклон букв:",
        "Harf eğimi:", "Kemiringan huruf:", "Độ nghiêng chữ:", "字形倾斜：", "字形傾斜：", "글자 기울기:", "ความเอียงตัวอักษร:"),
    "Letter width:": _row(
        "文字幅:", "Ancho de letra:", "Largura da letra:", "Largeur des lettres :", "Buchstabenbreite:",
        "Larghezza lettere:", "Letterbreedte:", "Szerokość liter:", "Ширина букв:", "Harf genişliği:",
        "Lebar huruf:", "Độ rộng chữ:", "字宽：", "字寬：", "글자 너비:", "ความกว้างตัวอักษร:"),
    "Size ramp:": _row(
        "大きさの変化:", "Cambio de tamaño:", "Variação de tamanho:", "Variation de taille :", "Größenverlauf:",
        "Variazione di dimensione:", "Grootteverloop:", "Zmiana rozmiaru:", "Изменение размера:", "Boyut değişimi:",
        "Perubahan ukuran:", "Thay đổi cỡ:", "大小渐变：", "大小漸變：", "크기 변화:", "การเปลี่ยนขนาด:"),
    "A copy of the letters behind them, moved right (→) and down (↓) by this much, in its colour. Depth: the "
    "space between filled, as if the letters stood out of the page.": _row(
        "文字の後ろに置く文字の複製です。右(→)と下(↓)にこれだけずらし、選んだ色で描きます。厚み: 間を埋めて、文字がページから浮き出たように見せます。",
        "Una copia de las letras detrás de ellas, movida a la derecha (→) y hacia abajo (↓) esta cantidad, en "
        "su color. Profundidad: el espacio entre ambas relleno, como si las letras sobresalieran de la "
        "página.",
        "Uma cópia das letras atrás delas, deslocada para a direita (→) e para baixo (↓) nesta medida, na sua "
        "cor. Profundidade: o espaço entre elas preenchido, como se as letras saltassem da página.",
        "Une copie des lettres derrière elles, décalée vers la droite (→) et vers le bas (↓) de cette valeur, "
        "dans sa couleur. Profondeur : l'espace entre les deux rempli, comme si les lettres sortaient de la "
        "page.",
        "Eine Kopie der Buchstaben hinter ihnen, um so viel nach rechts (→) und unten (↓) verschoben, in "
        "ihrer Farbe. Tiefe: der Raum dazwischen gefüllt, als ragten die Buchstaben aus der Seite.",
        "Una copia delle lettere dietro di esse, spostata a destra (→) e in basso (↓) di tanto, nel suo "
        "colore. Profondità: lo spazio in mezzo riempito, come se le lettere uscissero dalla pagina.",
        "Een kopie van de letters erachter, zoveel naar rechts (→) en omlaag (↓) verschoven, in haar kleur. "
        "Diepte: de ruimte ertussen gevuld, alsof de letters uit de pagina steken.",
        "Kopia liter za nimi, przesunięta o tyle w prawo (→) i w dół (↓), w swoim kolorze. Głębia: przestrzeń "
        "między nimi wypełniona, jakby litery wystawały ze strony.",
        "Копия букв позади них, сдвинутая на столько вправо (→) и вниз (↓), в своём цвете. Объём: промежуток "
        "между ними заполнен, будто буквы выступают из страницы.",
        "Harflerin arkasında, bu kadar sağa (→) ve aşağı (↓) kaydırılmış, kendi renginde bir kopyası. "
        "Derinlik: aradaki boşluk doldurulur, harfler sayfadan çıkıyormuş gibi.",
        "Salinan huruf di belakangnya, digeser ke kanan (→) dan ke bawah (↓) sejauh ini, dengan warnanya. "
        "Kedalaman: ruang di antaranya diisi, seolah huruf menonjol dari halaman.",
        "Một bản sao của chữ nằm phía sau, dịch sang phải (→) và xuống dưới (↓) chừng này, theo màu của nó. "
        "Độ dày: lấp khoảng giữa, như thể chữ nổi lên khỏi trang.",
        "文字后方的一份文字副本，向右（→）和向下（↓）移动这么多，使用其颜色。厚度：填满两者之间的空间，像文"
        "字从页面上凸起一样。",
        "文字後方的一份文字副本，向右（→）和向下（↓）移動這麼多，使用其顏色。厚度：填滿兩者之間的空間，像文"
        "字從頁面上凸起一樣。",
        "글자 뒤에 놓이는 글자의 복사본으로, 오른쪽(→)과 아래(↓)로 이만큼 옮기고 그 색으로 그립니다. 두께: 사이를 채워 글자가 페이지에서 튀어나온 것처럼 보이게 합니다.",
        "สำเนาของตัวอักษรที่อยู่ด้านหลัง เลื่อนไปทางขวา (→) และลง (↓) ตามค่านี้ ด้วยสีของมัน ความหนา: "
        "เติมช่องว่างระหว่างกัน ให้ดูเหมือนตัวอักษรนูนออกจากหน้า"),
    "What fills the letters. Gradient: from the first colour to the second, down the letters.": _row(
        "文字の中の塗りです。グラデーション: 文字の上から下へ、1つ目の色から2つ目の色に変わります。",
        "Lo que rellena las letras. Degradado: del primer color al segundo, de arriba abajo de las letras.",
        "O que preenche as letras. Gradiente: da primeira cor para a segunda, de cima para baixo nas letras.",
        "Ce qui remplit les lettres. Dégradé : de la première couleur à la seconde, du haut vers le bas des "
        "lettres.",
        "Womit die Buchstaben gefüllt sind. Verlauf: von der ersten Farbe zur zweiten, von oben nach unten.",
        "Ciò che riempie le lettere. Sfumatura: dal primo colore al secondo, dall'alto in basso delle "
        "lettere.",
        "Waarmee de letters gevuld zijn. Verloop: van de eerste kleur naar de tweede, van boven naar beneden.",
        "Czym wypełnione są litery. Gradient: od pierwszego koloru do drugiego, z góry na dół liter.",
        "Чем залиты буквы. Градиент: от первого цвета ко второму, сверху вниз по буквам.",
        "Harflerin içini dolduran. Geçiş: harflerin yukarısından aşağısına, ilk renkten ikinciye.",
        "Isi huruf. Gradasi: dari warna pertama ke warna kedua, dari atas ke bawah huruf.",
        "Phần tô bên trong chữ. Chuyển màu: từ màu thứ nhất sang màu thứ hai, từ trên xuống dưới chữ.",
        "文字的填充。渐变：从文字的上方到下方，由第一种颜色变为第二种颜色。",
        "文字的填充。漸層：從文字的上方到下方，由第一種顏色變為第二種顏色。",
        "글자 안을 채우는 방식입니다. 그라데이션: 글자 위에서 아래로, 첫 번째 색에서 두 번째 색으로 바뀝니다.",
        "สิ่งที่เติมในตัวอักษร ไล่สี: จากสีแรกไปสีที่สอง จากบนลงล่างของตัวอักษร"),
    "Arc: bend the word through this many degrees (below 0: sagging). Wave: make it wave up and down. Bulge: "
    "swell its middle (below 0: pinch it).": _row(
        "弧: 語をこの角度だけ曲げます(0未満: 下向き)。波: 上下に波打たせます。膨らみ: 中央を膨らませます(0未満: すぼめます)。",
        "Arco: curva la palabra estos grados (menos de 0: hacia abajo). Onda: la hace ondular arriba y abajo. "
        "Abombado: hincha su centro (menos de 0: lo estrecha).",
        "Arco: curva a palavra estes graus (abaixo de 0: para baixo). Onda: faz ela ondular para cima e para "
        "baixo. Abaulamento: incha o meio (abaixo de 0: aperta-o).",
        "Arc : courbe le mot de ce nombre de degrés (sous 0 : vers le bas). Vague : le fait onduler de haut "
        "en bas. Bombé : gonfle son milieu (sous 0 : le pince).",
        "Bogen: biegt das Wort um so viele Grad (unter 0: nach unten). Welle: lässt es auf und ab wogen. "
        "Wölbung: bläht seine Mitte auf (unter 0: schnürt sie ein).",
        "Arco: piega la parola di questi gradi (sotto 0: verso il basso). Onda: la fa ondeggiare su e giù. "
        "Rigonfiamento: gonfia il centro (sotto 0: lo stringe).",
        "Boog: buigt het woord zoveel graden (onder 0: naar beneden). Golf: laat het op en neer golven. "
        "Bolling: laat het midden opzwellen (onder 0: knijpt het in).",
        "Łuk: wygina słowo o tyle stopni (poniżej 0: w dół). Fala: sprawia, że faluje w górę i w dół. "
        "Wybrzuszenie: wydyma środek (poniżej 0: ściska go).",
        "Дуга: изгибает слово на столько градусов (меньше 0 — вниз). Волна: заставляет его волнообразно "
        "колебаться. Выпуклость: раздувает середину (меньше 0 — сжимает её).",
        "Yay: kelimeyi bu kadar derece büker (0'ın altı: aşağı doğru). Dalga: aşağı yukarı dalgalandırır. "
        "Şişkinlik: ortasını şişirir (0'ın altı: sıkıştırır).",
        "Busur: melengkungkan kata sebanyak derajat ini (di bawah 0: ke bawah). Gelombang: membuatnya "
        "bergelombang. Gembung: menggembungkan bagian tengahnya (di bawah 0: menjepitnya).",
        "Cung: uốn cong từ theo số độ này (dưới 0: cong xuống). Sóng: làm nó lượn sóng lên xuống. Độ phồng: "
        "làm phồng phần giữa (dưới 0: bóp lại).",
        "弧度：将词弯曲这么多度（小于0：向下弯）。波浪：使其上下起伏。鼓起：使中间鼓起（小于0：向内收缩）。",
        "弧度：將詞彎曲這麼多度（小於0：向下彎）。波浪：使其上下起伏。鼓起：使中間鼓起（小於0：向內收縮）。",
        "호: 단어를 이 각도만큼 휘게 합니다(0 미만: 아래로). 물결: 위아래로 물결치게 합니다. 볼록: 가운데를 부풀립니다(0 미만: 오므립니다).",
        "โค้ง: ดัดคำให้โค้งตามจำนวนองศานี้ (ต่ำกว่า 0: โค้งลง) คลื่น: ทำให้คำเป็นลอนขึ้นลง โป่ง: "
        "ทำให้ตรงกลางโป่งออก (ต่ำกว่า 0: บีบเข้า)"),
    "Skew: lean the letters by this many degrees. Letter width: make them wider or narrower (%). Size ramp: the "
    "last letter's size against the first's (%).": _row(
        "文字の傾き: 文字をこの角度だけ傾けます。文字幅: 文字を広く、または狭くします(%)。大きさの変化: 最初の文字に対する最後の文字の大きさです(%)。",
        "Inclinación de letras: inclina las letras estos grados. Ancho de letra: las hace más anchas o más "
        "estrechas (%). Cambio de tamaño: el tamaño de la última letra frente al de la primera (%).",
        "Inclinação das letras: inclina as letras estes graus. Largura da letra: torna-as mais largas ou mais "
        "estreitas (%). Variação de tamanho: o tamanho da última letra em relação ao da primeira (%).",
        "Inclinaison des lettres : penche les lettres de ce nombre de degrés. Largeur des lettres : les rend "
        "plus larges ou plus étroites (%). Variation de taille : la taille de la dernière lettre par rapport "
        "à la première (%).",
        "Buchstabenneigung: neigt die Buchstaben um so viele Grad. Buchstabenbreite: macht sie breiter oder "
        "schmaler (%). Größenverlauf: die Größe des letzten Buchstabens gegenüber dem ersten (%).",
        "Inclinazione lettere: inclina le lettere di questi gradi. Larghezza lettere: le rende più larghe o "
        "più strette (%). Variazione di dimensione: la dimensione dell'ultima lettera rispetto alla prima "
        "(%).",
        "Letterhelling: laat de letters zoveel graden hellen. Letterbreedte: maakt ze breder of smaller (%). "
        "Grootteverloop: de grootte van de laatste letter tegenover de eerste (%).",
        "Pochylenie liter: pochyla litery o tyle stopni. Szerokość liter: czyni je szerszymi lub węższymi "
        "(%). Zmiana rozmiaru: rozmiar ostatniej litery względem pierwszej (%).",
        "Наклон букв: наклоняет буквы на столько градусов. Ширина букв: делает их шире или уже (%). Изменение "
        "размера: размер последней буквы относительно первой (%).",
        "Harf eğimi: harfleri bu kadar derece eğer. Harf genişliği: onları genişletir ya da daraltır (%). "
        "Boyut değişimi: son harfin boyutunun ilk harfinkine oranı (%).",
        "Kemiringan huruf: memiringkan huruf sebanyak derajat ini. Lebar huruf: membuatnya lebih lebar atau "
        "lebih sempit (%). Perubahan ukuran: ukuran huruf terakhir dibandingkan huruf pertama (%).",
        "Độ nghiêng chữ: nghiêng các chữ theo số độ này. Độ rộng chữ: làm chữ rộng hơn hoặc hẹp hơn (%). Thay "
        "đổi cỡ: cỡ của chữ cuối so với chữ đầu (%).",
        "字形倾斜：将文字倾斜这么多度。字宽：使文字变宽或变窄（%）。大小渐变：最后一个字相对于第一个字的大小"
        "（%）。",
        "字形傾斜：將文字傾斜這麼多度。字寬：使文字變寬或變窄（%）。大小漸變：最後一個字相對於第一個字的大小"
        "（%）。",
        "글자 기울기: 글자를 이 각도만큼 기울입니다. 글자 너비: 글자를 넓게 또는 좁게 합니다(%). 크기 변화: 첫 글자에 대한 마지막 글자의 크기입니다(%).",
        "ความเอียงตัวอักษร: เอียงตัวอักษรตามจำนวนองศานี้ ความกว้างตัวอักษร: ทำให้ตัวอักษรกว้างขึ้นหรือแคบลง "
        "(%) การเปลี่ยนขนาด: ขนาดของตัวอักษรตัวสุดท้ายเทียบกับตัวแรก (%)"),
    "Marks on the letters' strokes, each as strong as its percent (0: none).": _row(
        "文字の線に付ける跡です。それぞれの強さを%で指定します(0: なし)。",
        "Marcas en los trazos de las letras, cada una tan fuerte como su porcentaje (0: ninguna).",
        "Marcas nos traços das letras, cada uma tão forte quanto a sua percentagem (0: nenhuma).",
        "Des marques sur les traits des lettres, chacune aussi forte que son pourcentage (0 : aucune).",
        "Spuren auf den Strichen der Buchstaben, jede so stark wie ihr Prozentwert (0: keine).",
        "Segni sui tratti delle lettere, ciascuno forte quanto la sua percentuale (0: nessuno).",
        "Sporen op de lijnen van de letters, elk zo sterk als zijn percentage (0: geen).",
        "Ślady na kreskach liter, każdy tak silny jak jego procent (0: brak).",
        "Следы на штрихах букв, каждый такой силы, как его процент (0 — нет).",
        "Harflerin çizgilerindeki izler, her biri yüzdesi kadar güçlü (0: yok).",
        "Tanda pada goresan huruf, masing-masing sekuat persentasenya (0: tidak ada).",
        "Vết trên nét chữ, mỗi loại mạnh theo phần trăm của nó (0: không có).",
        "文字笔画上的痕迹，各自的强度按百分比设定（0：无）。",
        "文字筆畫上的痕跡，各自的強度按百分比設定（0：無）。",
        "글자 획에 남기는 자국으로, 각각 퍼센트만큼 강하게 합니다(0: 없음).",
        "รอยบนเส้นของตัวอักษร แต่ละแบบแรงตามเปอร์เซ็นต์ของมัน (0: ไม่มี)"),
    "Letter:": _row("文字:", "Letra:", "Letra:", "Lettre :", "Buchstabe:", "Lettera:", "Letter:", "Litera:", "Буква:",
                    "Harf:", "Huruf:", "Chữ:", "字母：", "字母：", "글자:", "ตัวอักษร:"),
    "One letter moved, turned or sized alone: ◀ ▶ choose it, the arrows move it, ↺ ↻ turn it, − + make it smaller or "
    "larger; with Shift, five steps at once.": _row(
        "1文字だけをずらす・回す・大きさを変える: ◀ ▶ で文字を選び、矢印で動かし、↺ ↻ で回し、− + で小さく・大きく"
        "します。Shift を押しながらだと5段階ずつ。",
        "Una sola letra movida, girada o redimensionada: ◀ ▶ la eligen, las flechas la mueven, ↺ ↻ la giran, − + la "
        "hacen más pequeña o más grande; con Mayús, cinco pasos a la vez.",
        "Uma só letra movida, girada ou redimensionada: ◀ ▶ a escolhem, as setas a movem, ↺ ↻ a giram, − + a deixam "
        "menor ou maior; com Shift, cinco passos de uma vez.",
        "Une seule lettre déplacée, tournée ou redimensionnée : ◀ ▶ la choisissent, les flèches la déplacent, ↺ ↻ la "
        "tournent, − + la rendent plus petite ou plus grande ; avec Maj, cinq pas à la fois.",
        "Ein einzelner Buchstabe verschoben, gedreht oder skaliert: ◀ ▶ wählen ihn, die Pfeile verschieben ihn, ↺ ↻ "
        "drehen ihn, − + machen ihn kleiner oder größer; mit Umschalt fünf Schritte auf einmal.",
        "Una sola lettera spostata, ruotata o ridimensionata: ◀ ▶ la scelgono, le frecce la spostano, ↺ ↻ la ruotano, "
        "− + la rimpiccioliscono o la ingrandiscono; con Maiusc, cinque passi alla volta.",
        "Eén letter apart verschoven, gedraaid of geschaald: ◀ ▶ kiezen hem, de pijlen verschuiven hem, ↺ ↻ draaien "
        "hem, − + maken hem kleiner of groter; met Shift vijf stappen tegelijk.",
        "Jedna litera osobno przesuwana, obracana lub skalowana: ◀ ▶ ją wybierają, strzałki ją przesuwają, ↺ ↻ "
        "obracają, − + zmniejszają lub powiększają; z Shift pięć kroków naraz.",
        "Одна буква отдельно сдвигается, поворачивается или меняет размер: ◀ ▶ выбирают её, стрелки сдвигают, ↺ ↻ "
        "поворачивают, − + уменьшают или увеличивают; с Shift — пять шагов сразу.",
        "Tek bir harf ayrı olarak kaydırılır, döndürülür ya da boyutlandırılır: ◀ ▶ onu seçer, oklar kaydırır, ↺ ↻ "
        "döndürür, − + küçültür ya da büyütür; Shift ile beş adım birden.",
        "Satu huruf digeser, diputar, atau diubah ukurannya sendiri: ◀ ▶ memilihnya, panah menggesernya, ↺ ↻ "
        "memutarnya, − + mengecilkan atau membesarkannya; dengan Shift, lima langkah sekaligus.",
        "Một chữ được dịch, xoay hoặc đổi cỡ riêng: ◀ ▶ chọn chữ, các mũi tên dịch nó, ↺ ↻ xoay nó, − + làm nó nhỏ "
        "hơn hoặc lớn hơn; giữ Shift thì năm bước một lần.",
        "单独移动、旋转或缩放一个字母：◀ ▶ 选择它，箭头移动它，↺ ↻ 旋转它，− + 使它变小或变大；按住 Shift 一次五步。",
        "單獨移動、旋轉或縮放一個字母：◀ ▶ 選擇它，箭頭移動它，↺ ↻ 旋轉它，− + 使它變小或變大；按住 Shift 一次五步。",
        "글자 하나만 따로 옮기고 돌리고 크기를 바꿉니다: ◀ ▶로 고르고, 화살표로 옮기고, ↺ ↻로 돌리고, − +로 작게 또는 "
        "크게 합니다. Shift를 누르면 다섯 단계씩.",
        "เลื่อน หมุน หรือปรับขนาดตัวอักษรตัวเดียว: ◀ ▶ เลือกตัว ลูกศรเลื่อน ↺ ↻ หมุน − + ทำให้เล็กลงหรือใหญ่ขึ้น "
        "กด Shift ค้างไว้เพื่อทีละห้าขั้น"),
    "Reset this letter": _row("この文字をリセット", "Restablecer esta letra", "Redefinir esta letra",
                              "Réinitialiser cette lettre", "Diesen Buchstaben zurücksetzen",
                              "Reimposta questa lettera", "Deze letter herstellen", "Resetuj tę literę",
                              "Сбросить эту букву", "Bu harfi sıfırla", "Atur ulang huruf ini", "Đặt lại chữ này",
                              "重置此字母", "重設此字母", "이 글자 초기화", "รีเซ็ตตัวอักษรนี้"),
    "Reset all letters": _row("すべての文字をリセット", "Restablecer todas las letras", "Redefinir todas as letras",
                              "Réinitialiser toutes les lettres", "Alle Buchstaben zurücksetzen",
                              "Reimposta tutte le lettere", "Alle letters herstellen", "Resetuj wszystkie litery",
                              "Сбросить все буквы", "Tüm harfleri sıfırla", "Atur ulang semua huruf",
                              "Đặt lại mọi chữ", "重置所有字母", "重設所有字母", "모든 글자 초기화",
                              "รีเซ็ตตัวอักษรทั้งหมด"),
    # Help > How to use..., Editing (`ui.dialogs.help.TOPICS`)
    "For lettering drawn on the picture, as a sound effect or a sign, the region editor's Erase row sets how "
    "the original is taken off (Automatic, Fill with a colour, Redraw the picture or Leave as drawn, then "
    "Wider or Narrower; the line under it says how it was taken off), and its Formatting how the new lettering "
    "looks (Effects, with Adjust... for its rims, shadow, bend and marks, and Another variation).": _row(
        "効果音や看板など絵に描かれた文字では、領域エディターの「消字」の行で元の文字の消し方(自動、色で塗りつぶす、"
        "絵を描き直す、描き文字を残す、さらに広く・狭く。下の行に今回の消し方が出ます)を、「書式」で新しい文字の見た目(効果、"
        "縁取り・影・曲げ・模様を変える調整...、別のバリエーション)を設定できます。",
        "Para el rotulado dibujado en la imagen, como un efecto de sonido o un letrero, la fila Borrar del "
        "editor de regiones fija cómo se quita el original (Automático, Rellenar con un color, Redibujar la "
        "imagen o Dejar como está dibujado, y luego Más ancho o Más estrecho; la línea de debajo dice cómo se "
        "quitó), y su Formato cómo se ve el nuevo rotulado (Efectos, con Ajustar... para sus bordes, sombra, "
        "curvatura y marcas, y Otra variación).",
        "Para letreiramento desenhado na imagem, como um efeito sonoro ou uma placa, a linha Apagar do editor "
        "de regiões define como o original é removido (Automático, Preencher com uma cor, Redesenhar a imagem "
        "ou Deixar como desenhado, depois Mais largo ou Mais estreito; a linha abaixo diz como foi removido), "
        "e a Formatação como o novo letreiramento fica (Efeitos, com Ajustar... para contornos, sombra, "
        "curvatura e marcas, e Outra variação).",
        "Pour un lettrage dessiné sur l'image, comme une onomatopée ou un panneau, la ligne Effacer de "
        "l'éditeur de région règle comment l'original est retiré (Automatique, Remplir d'une couleur, "
        "Redessiner l'image ou Laisser tel quel, puis Plus large ou Plus étroit ; la ligne en dessous dit "
        "comment il a été retiré), et sa Mise en forme l'aspect du nouveau lettrage (Effets, avec Ajuster... "
        "pour ses contours, son ombre, sa courbure et ses marques, et Autre variante).",
        "Bei Beschriftung, die ins Bild gezeichnet ist, etwa ein Soundeffekt oder ein Schild, legt die Zeile "
        "Entfernen des Bereichseditors fest, wie das Original entfernt wird (Automatisch, Mit einer Farbe "
        "füllen, Bild neu zeichnen oder Wie gezeichnet lassen, dann Weiter oder Enger; die Zeile darunter "
        "sagt, wie es entfernt wurde), und seine Formatierung, wie die neue Beschriftung aussieht (Effekte, "
        "mit Anpassen... für Ränder, Schatten, Biegung und Spuren, und Andere Variante).",
        "Per il lettering disegnato sull'immagine, come un effetto sonoro o un cartello, la riga Cancella "
        "dell'editor di regione imposta come viene tolto l'originale (Automatico, Riempi con un colore, "
        "Ridisegna l'immagine o Lascia com'è disegnato, poi Più largo o Più stretto; la riga sotto dice come è "
        "stato tolto), e la sua Formattazione l'aspetto del nuovo lettering (Effetti, con Regola... per bordi, "
        "ombra, curvatura e segni, e Altra variante).",
        "Voor belettering die in de afbeelding is getekend, zoals een geluidseffect of een bord, stelt de rij "
        "Wissen van de regio-editor in hoe het origineel wordt verwijderd (Automatisch, Vullen met een kleur, "
        "Afbeelding opnieuw tekenen of Laten zoals getekend, dan Breder of Smaller; de regel eronder zegt hoe "
        "het werd verwijderd), en de Opmaak hoe de nieuwe belettering eruitziet (Effecten, met Aanpassen... "
        "voor randen, schaduw, buiging en sporen, en Andere variant).",
        "Dla napisów narysowanych na obrazie, jak efekt dźwiękowy czy szyld, wiersz Usuń w edytorze obszaru "
        "ustala, jak usuwany jest oryginał (Automatycznie, Wypełnij kolorem, Odrysuj obraz lub Zostaw "
        "narysowane, potem Szerzej lub Węziej; wiersz poniżej mówi, jak został usunięty), a Formatowanie, jak "
        "wygląda nowy napis (Efekty, z Dostosuj... dla obwódek, cienia, wygięcia i śladów, oraz Inna wersja).",
        "Для надписей, нарисованных на картинке, — звукового эффекта или вывески — строка «Стереть» в "
        "редакторе области задаёт, как убирается оригинал (Автоматически, Залить цветом, Дорисовать рисунок "
        "или Оставить как нарисовано, затем Шире или Уже; строка ниже говорит, как он был убран), а "
        "«Форматирование» — как выглядит новая надпись (Эффекты, с «Настроить...» для обводок, тени, изгиба и "
        "следов, и Другой вариант).",
        "Resmin üzerine çizilmiş yazılarda, bir ses efekti ya da tabela gibi, bölge düzenleyicisinin Sil "
        "satırı özgün yazının nasıl kaldırılacağını (Otomatik, Bir renkle doldur, Resmi yeniden çiz ya da "
        "Çizildiği gibi bırak, ardından Daha geniş ya da Daha dar; alttaki satır nasıl kaldırıldığını söyler), "
        "Biçimlendirme'si de yeni yazının görünümünü (Efektler; kenarlar, gölge, bükülme ve izler için "
        "Ayarla..., ve Başka bir çeşit) belirler.",
        "Untuk tulisan yang digambar pada gambar, seperti efek suara atau papan, baris Hapus di editor wilayah "
        "mengatur cara tulisan asli dihapus (Otomatis, Isi dengan warna, Gambar ulang, atau Biarkan seperti "
        "digambar, lalu Lebih lebar atau Lebih sempit; baris di bawahnya menyebutkan caranya), dan Format "
        "mengatur tampilan tulisan baru (Efek, dengan Sesuaikan... untuk tepian, bayangan, lengkungan, dan "
        "tanda, serta Variasi lain).",
        "Với chữ vẽ trên hình, như hiệu ứng âm thanh hay biển hiệu, hàng Xóa của trình sửa vùng đặt cách xóa "
        "chữ gốc (Tự động, Tô một màu, Vẽ lại hình hoặc Giữ nguyên nét vẽ, rồi Rộng hơn hoặc Hẹp hơn; dòng bên "
        "dưới cho biết đã xóa bằng cách nào), còn phần Định dạng đặt giao diện chữ mới (Hiệu ứng, với Điều "
        "chỉnh... cho viền, bóng, độ uốn và vết, cùng Biến thể khác).",
        "对于画在画面上的文字（如拟声词或招牌），区域编辑器的“擦除”行设置原文字的去除方式（自动、用颜色填充、"
        "重绘画面或保留原画，然后加宽或收窄；下面一行说明这次的去除方式），“格式”则设置新文字的外观（效果，"
        "用调整...更改描边、阴影、弯曲和痕迹，以及换一种变化）。",
        "對於畫在畫面上的文字（如狀聲詞或招牌），區域編輯器的「擦除」列設定原文字的去除方式（自動、用顏色填滿、"
        "重繪畫面或保留原畫，然後加寬或收窄；下面一行說明這次的去除方式），「格式」則設定新文字的外觀（效果，"
        "用調整...變更描邊、陰影、彎曲和痕跡，以及換一種變化）。",
        "효과음이나 간판처럼 그림에 그려진 글자는 영역 편집기의 지우기 줄에서 원래 글자를 지우는 방법(자동, 색으로 채우기, 그림 다시 그리기, 그려진 대로 두기, 그리고 넓게·좁게. 아래 "
        "줄에 이번에 지운 방법이 나옵니다)을, 서식에서 새 글자의 모양(효과, 테두리·그림자·휘기·자국을 바꾸는 조정..., 다른 변형)을 정할 수 있습니다.",
        "สำหรับตัวอักษรที่วาดอยู่บนภาพ เช่น เสียงประกอบหรือป้าย แถวลบในตัวแก้ไขพื้นที่กำหนดวิธีลบตัวอักษรเดิม "
        "(อัตโนมัติ เติมด้วยสี วาดภาพใหม่ หรือคงไว้ตามที่วาด แล้วกว้างขึ้นหรือแคบลง "
        "บรรทัดด้านล่างบอกว่าลบด้วยวิธีใด) และรูปแบบกำหนดหน้าตาของตัวอักษรใหม่ (เอฟเฟกต์ พร้อมปรับ... "
        "สำหรับขอบ เงา การโค้ง และรอย และแบบอื่น)"),
}
