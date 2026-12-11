"""The window's words for drawn lettering re-lettered as a text object, in the region editor's formatting bar
(`taslation.drawn_lettering`): how the original lettering is erased (Automatic is the window's own word), Wider,
Narrower and Erase again; the lettering effects, their presets by name, Adjust... with its rims, shadow, fill, arc,
wave, jitter and filter and one letter moved alone (Letter:, Reset this letter, Reset all letters), and Another
variation; and their tips.

Machine-translated; no native review."""

L = ("ja", "es", "pt", "fr", "de", "it", "nl", "pl", "ru", "tr", "id", "vi", "zh", "zh-tw", "ko", "th")


def _row(*words: str) -> dict[str, str]:
    return dict(zip(L, words, strict=True))


TEXTS: dict[str, dict[str, str]] = {
    # the erase
    "Erase:": _row("消去:", "Borrar:", "Apagar:", "Effacer :", "Entfernen:", "Cancella:", "Wissen:", "Usuń:", "Стереть:",
                   "Sil:", "Hapus:", "Xóa:", "擦除：", "擦除：", "지우기:", "ลบ:"),
    "Flat colour": _row("単色で塗る", "Color plano", "Cor sólida", "Couleur unie", "Einfarbig", "Colore pieno",
                        "Effen kleur", "Jednolity kolor", "Сплошной цвет", "Düz renk", "Warna rata", "Màu phẳng",
                        "纯色填充", "純色填充", "단색으로 칠하기", "สีเรียบ"),
    "Redraw the picture": _row("絵を描き直す", "Redibujar la imagen", "Redesenhar a imagem", "Redessiner l'image",
                               "Bild neu zeichnen", "Ridisegna l'immagine", "Afbeelding opnieuw tekenen",
                               "Odrysuj obraz", "Дорисовать рисунок", "Resmi yeniden çiz", "Gambar ulang",
                               "Vẽ lại hình", "重绘画面", "重繪畫面", "그림 다시 그리기", "วาดภาพใหม่"),
    "Leave as drawn": _row("描き文字を残す", "Dejar como está dibujado", "Deixar como desenhado", "Laisser tel quel",
                           "Wie gezeichnet lassen", "Lascia com'è disegnato", "Laten zoals getekend",
                           "Zostaw narysowane", "Оставить как нарисовано", "Çizildiği gibi bırak",
                           "Biarkan seperti digambar", "Giữ nguyên nét vẽ", "保留原画", "保留原畫", "그려진 대로 두기",
                           "คงไว้ตามที่วาด"),
    "How the original lettering is taken off. Automatic: as the program judges. Flat colour: painted over in one colour "
    "(Auto: the colour round it). Redraw the picture: the drawing drawn again from what is round it. Leave as drawn: "
    "it stays, and the translation goes on a small plate beside it.": _row(
        "元の文字の消し方です。自動: プログラムが判断します。単色で塗る: 1色で塗りつぶします(自動: 周りの色)。"
        "絵を描き直す: 周りから絵を描き直します。描き文字を残す: 元の文字を残し、訳文はそばの小さな札に入れます。",
        "Cómo se quita el rotulado original. Automático: como juzgue el programa. Color plano: se pinta encima de un "
        "solo color (Auto: el color de alrededor). Redibujar la imagen: el dibujo se rehace a partir de lo que lo "
        "rodea. Dejar como está dibujado: se queda, y la traducción va en una pequeña placa al lado.",
        "Como o letreiramento original é removido. Automático: como o programa julgar. Cor sólida: pintado por cima "
        "com uma só cor (Auto: a cor ao redor). Redesenhar a imagem: o desenho é refeito a partir do que está ao "
        "redor. Deixar como desenhado: ele fica, e a tradução vai numa pequena placa ao lado.",
        "Comment le lettrage original est retiré. Automatique : selon le jugement du programme. Couleur unie : "
        "recouvert d'une seule couleur (Auto : la couleur autour). Redessiner l'image : le dessin est refait à partir "
        "de ce qui l'entoure. Laisser tel quel : il reste, et la traduction va sur une petite plaque à côté.",
        "Wie die Originalbeschriftung entfernt wird. Automatisch: wie das Programm es beurteilt. Einfarbig: mit einer "
        "Farbe übermalt (Auto: die Farbe ringsum). Bild neu zeichnen: die Zeichnung aus der Umgebung neu gezeichnet. "
        "Wie gezeichnet lassen: sie bleibt, und die Übersetzung kommt auf ein kleines Schild daneben.",
        "Come viene tolto il lettering originale. Automatico: come giudica il programma. Colore pieno: coperto con un "
        "solo colore (Auto: il colore intorno). Ridisegna l'immagine: il disegno rifatto da ciò che lo circonda. "
        "Lascia com'è disegnato: resta, e la traduzione va su una piccola targa accanto.",
        "Hoe de originele belettering wordt verwijderd. Automatisch: zoals het programma oordeelt. Effen kleur: "
        "overgeschilderd in één kleur (Auto: de kleur eromheen). Afbeelding opnieuw tekenen: de tekening opnieuw "
        "getekend vanuit wat eromheen ligt. Laten zoals getekend: het blijft, en de vertaling komt op een klein "
        "plaatje ernaast.",
        "Jak usuwany jest oryginalny napis. Automatycznie: jak oceni program. Jednolity kolor: zamalowany jednym "
        "kolorem (Auto: kolor wokół). Odrysuj obraz: rysunek odtworzony z tego, co go otacza. Zostaw narysowane: "
        "napis zostaje, a tłumaczenie trafia na małą tabliczkę obok.",
        "Как убирается исходная надпись. Автоматически: как решит программа. Сплошной цвет: закрашивается одним "
        "цветом (Авто: цвет вокруг). Дорисовать рисунок: рисунок восстанавливается по тому, что вокруг. Оставить как "
        "нарисовано: надпись остаётся, а перевод ставится на небольшую табличку рядом.",
        "Özgün yazının nasıl kaldırılacağı. Otomatik: programın değerlendirdiği gibi. Düz renk: tek renkle üstü "
        "boyanır (Otomatik: çevresindeki renk). Resmi yeniden çiz: çizim çevresinden yeniden çizilir. Çizildiği gibi "
        "bırak: yazı kalır, çeviri yanındaki küçük bir levhaya konur.",
        "Cara tulisan asli dihapus. Otomatis: sesuai penilaian program. Warna rata: ditutup dengan satu warna (Auto: "
        "warna di sekitarnya). Gambar ulang: gambar dibuat ulang dari sekitarnya. Biarkan seperti digambar: tulisan "
        "tetap, dan terjemahan diletakkan di papan kecil di sampingnya.",
        "Cách xóa chữ gốc. Tự động: theo đánh giá của chương trình. Màu phẳng: tô đè bằng một màu (Tự động: màu "
        "xung quanh). Vẽ lại hình: vẽ lại hình từ phần xung quanh. Giữ nguyên nét vẽ: chữ gốc được giữ, bản dịch "
        "đặt trên một tấm nhỏ bên cạnh.",
        "原有文字的去除方式。自动：由程序判断。纯色填充：用一种颜色覆盖（自动：周围的颜色）。重绘画面：根据周围重新画出画面。"
        "保留原画：原文字保留，译文放在旁边的小牌上。",
        "原有文字的去除方式。自動：由程式判斷。純色填充：用一種顏色覆蓋（自動：周圍的顏色）。重繪畫面：根據周圍重新畫出畫面。"
        "保留原畫：原文字保留，譯文放在旁邊的小牌上。",
        "원래 글자를 지우는 방법입니다. 자동: 프로그램이 판단합니다. 단색으로 칠하기: 한 가지 색으로 덮습니다(자동: "
        "주변 색). 그림 다시 그리기: 주변을 바탕으로 그림을 다시 그립니다. 그려진 대로 두기: 글자를 남기고 번역은 옆의 "
        "작은 판에 넣습니다.",
        "วิธีลบตัวอักษรเดิม อัตโนมัติ: ตามที่โปรแกรมตัดสิน สีเรียบ: ทาทับด้วยสีเดียว (อัตโนมัติ: สีรอบ ๆ) "
        "วาดภาพใหม่: วาดภาพขึ้นใหม่จากสิ่งที่อยู่รอบ ๆ คงไว้ตามที่วาด: ตัวอักษรเดิมยังอยู่ "
        "และคำแปลจะอยู่บนป้ายเล็กข้าง ๆ"),
    "Wider": _row("広く", "Más ancho", "Mais largo", "Plus large", "Weiter", "Più largo", "Breder", "Szerzej", "Шире",
                  "Daha geniş", "Lebih lebar", "Rộng hơn", "加宽", "加寬", "넓게", "กว้างขึ้น"),
    "Narrower": _row("狭く", "Más estrecho", "Mais estreito", "Plus étroit", "Enger", "Più stretto", "Smaller",
                     "Węziej", "Уже", "Daha dar", "Lebih sempit", "Hẹp hơn", "收窄", "收窄", "좁게", "แคบลง"),
    "Erase again": _row("もう一度消す", "Borrar de nuevo", "Apagar de novo", "Effacer à nouveau", "Erneut entfernen",
                        "Cancella di nuovo", "Opnieuw wissen", "Usuń ponownie", "Стереть снова", "Yeniden sil",
                        "Hapus lagi", "Xóa lại", "重新擦除", "重新擦除", "다시 지우기", "ลบอีกครั้ง"),
    "Erase a little further round the lettering, or a little less (never less than its letters). For Flat colour and "
    "Redraw the picture.": _row(
        "文字の周りを少し広く、または少し狭く消します(文字そのものより狭くはなりません)。単色で塗る・絵を描き直すのときに使えます。",
        "Borra un poco más alrededor del rotulado, o un poco menos (nunca menos que sus letras). Para Color plano y "
        "Redibujar la imagen.",
        "Apaga um pouco mais ao redor do letreiramento, ou um pouco menos (nunca menos que suas letras). Para Cor "
        "sólida e Redesenhar a imagem.",
        "Efface un peu plus autour du lettrage, ou un peu moins (jamais moins que ses lettres). Pour Couleur unie et "
        "Redessiner l'image.",
        "Etwas weiter um die Beschriftung entfernen oder etwas weniger (nie weniger als ihre Buchstaben). Für "
        "Einfarbig und Bild neu zeichnen.",
        "Cancella un po' più in là intorno al lettering, o un po' meno (mai meno delle sue lettere). Per Colore pieno "
        "e Ridisegna l'immagine.",
        "Wis iets verder rond de belettering, of iets minder (nooit minder dan de letters). Voor Effen kleur en "
        "Afbeelding opnieuw tekenen.",
        "Usuń trochę dalej wokół napisu albo trochę mniej (nigdy mniej niż same litery). Dla Jednolity kolor i "
        "Odrysuj obraz.",
        "Стереть чуть шире вокруг надписи или чуть уже (но не меньше самих букв). Для «Сплошной цвет» и «Дорисовать "
        "рисунок».",
        "Yazının çevresini biraz daha geniş ya da biraz daha az sil (harflerden az değil). Düz renk ve Resmi yeniden "
        "çiz için.",
        "Hapus sedikit lebih jauh di sekitar tulisan, atau sedikit kurang (tidak pernah kurang dari hurufnya). Untuk "
        "Warna rata dan Gambar ulang.",
        "Xóa rộng thêm một chút quanh chữ, hoặc hẹp lại một chút (không bao giờ hẹp hơn chính các chữ). Dùng cho Màu "
        "phẳng và Vẽ lại hình.",
        "在文字周围多擦一点或少擦一点（不会少于文字本身）。用于纯色填充和重绘画面。",
        "在文字周圍多擦一點或少擦一點（不會少於文字本身）。用於純色填充和重繪畫面。",
        "글자 주변을 조금 더 넓게 또는 조금 좁게 지웁니다(글자 자체보다 좁아지지는 않습니다). 단색으로 칠하기와 그림 다시 "
        "그리기에 쓰입니다.",
        "ลบรอบตัวอักษรกว้างขึ้นเล็กน้อย หรือน้อยลงเล็กน้อย (ไม่น้อยกว่าตัวอักษรเอง) ใช้กับสีเรียบและวาดภาพใหม่"),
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
    "Impact": _row("インパクト", "Impacto", "Impacto", "Impact", "Wucht", "Impatto", "Inslag", "Uderzenie", "Удар",
                   "Darbe", "Hantaman", "Va chạm", "冲击", "衝擊", "임팩트", "กระแทก"),
    "Rumble": _row("ゴゴゴ", "Retumbo", "Estrondo", "Grondement", "Grollen", "Rombo", "Gerommel", "Dudnienie", "Гул",
                   "Gümbürtü", "Gemuruh", "Ầm ầm", "轰隆", "轟隆", "우르르", "ครืน"),
    "Whisper": _row("ささやき", "Susurro", "Sussurro", "Murmure", "Flüstern", "Sussurro", "Gefluister", "Szept",
                    "Шёпот", "Fısıltı", "Bisikan", "Thì thầm", "低语", "低語", "속삭임", "กระซิบ"),
    "Crack": _row("ひび割れ", "Grieta", "Rachadura", "Fissure", "Riss", "Crepa", "Barst", "Pęknięcie", "Трещина",
                  "Çatlak", "Retak", "Nứt", "裂纹", "裂紋", "금", "รอยร้าว"),
    "Brush": _row("筆", "Pincel", "Pincel", "Pinceau", "Pinsel", "Pennello", "Penseel", "Pędzel", "Кисть", "Fırça",
                  "Kuas", "Cọ", "毛笔", "毛筆", "붓", "พู่กัน"),
    "Glow": _row("光彩", "Resplandor", "Brilho", "Lueur", "Leuchten", "Bagliore", "Gloed", "Poświata", "Свечение",
                 "Parıltı", "Cahaya", "Phát sáng", "发光", "發光", "광채", "เรืองแสง"),
    "Screentone": _row("スクリーントーン", "Trama", "Retícula", "Trame", "Raster", "Retino", "Raster", "Raster",
                       "Скринтон", "Tram", "Screentone", "Tram", "网点", "網點", "스크린톤", "สกรีนโทน"),
    "Pop": _row("ポップ", "Pop", "Pop", "Pop", "Pop", "Pop", "Pop", "Pop", "Поп", "Pop", "Pop", "Pop", "流行", "流行",
                "팝", "ป๊อป"),
    "Bounce": _row("弾み", "Rebote", "Quique", "Rebond", "Hüpfen", "Rimbalzo", "Stuiter", "Podskok", "Прыжок",
                   "Zıplama", "Pantulan", "Nảy", "弹跳", "彈跳", "통통", "เด้ง"),
    "Slam": _row("バーン", "Golpazo", "Pancada", "Claquement", "Knall", "Schianto", "Klap", "Trzask", "Хлоп", "Çarpma",
                 "Hentakan", "Sầm", "砰", "砰", "쾅", "ปัง"),
    "Wobble": _row("ぐらぐら", "Tambaleo", "Bambo", "Vacillement", "Wackeln", "Traballio", "Wiebel", "Chwianie",
                   "Шатание", "Sallantı", "Goyang", "Lắc lư", "摇晃", "搖晃", "흔들흔들", "โยกเยก"),
    "Shiver": _row("震え", "Escalofrío", "Arrepio", "Frisson", "Zittern", "Brivido", "Rilling", "Dreszcz", "Дрожь",
                   "Titreme", "Gemetar", "Run rẩy", "颤抖", "顫抖", "떨림", "สั่นสะท้าน"),
    "Hatching": _row("ハッチング", "Sombreado", "Hachura", "Hachures", "Schraffur", "Tratteggio", "Arcering",
                     "Kreskowanie", "Штриховка", "Tarama", "Arsiran", "Gạch bóng", "排线", "排線", "해칭", "แรเงาเส้น"),
    "Zoom": _row("ズーム", "Zoom", "Zoom", "Zoom", "Zoom", "Zoom", "Zoom", "Zoom", "Рывок", "Hız", "Zoom", "Vụt",
                 "疾速", "疾速", "슝", "พุ่ง"),
    "Splash": _row("しぶき", "Salpicadura", "Respingo", "Éclaboussure", "Spritzer", "Schizzo", "Spat", "Plusk",
                   "Брызги", "Sıçrama", "Percikan", "Tung tóe", "飞溅", "飛濺", "첨벙", "สาด"),
    "Arch": _row("アーチ", "Arco", "Arco", "Arche", "Bogen", "Arco", "Boog", "Łuk", "Арка", "Kemer", "Lengkung", "Vòm",
                 "拱形", "拱形", "아치", "โค้ง"),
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
    "Rough edge": _row("ギザギザの縁", "Borde áspero", "Borda áspera", "Bord rugueux", "Rauer Rand", "Bordo ruvido",
                       "Ruwe rand", "Szorstka krawędź", "Неровный край", "Pürüzlü kenar", "Tepi kasar", "Viền nhám",
                       "粗糙边缘", "粗糙邊緣", "거친 가장자리", "ขอบหยาบ"),
    "Speed lines": _row("スピード線", "Líneas de velocidad", "Linhas de velocidade", "Traits de vitesse",
                        "Speedlines", "Linee cinetiche", "Snelheidslijnen", "Linie ruchu", "Линии скорости",
                        "Hız çizgileri", "Garis kecepatan", "Đường tốc độ", "速度线", "速度線", "속도선", "เส้นความเร็ว"),
    "Shake": _row("ぶれ", "Temblor", "Tremor", "Tremblement", "Wackler", "Tremolio", "Trilling", "Drżenie",
                  "Дрожание", "Sarsıntı", "Guncangan", "Rung", "抖动", "抖動", "흔들림", "สั่น"),
    "Cracks": _row("ひび", "Grietas", "Rachaduras", "Fissures", "Risse", "Crepe", "Barsten", "Pęknięcia", "Трещины",
                   "Çatlaklar", "Retakan", "Vết nứt", "裂痕", "裂痕", "균열", "รอยแตก"),
    "Thick and thin": _row("入り抜き", "Grueso y fino", "Grosso e fino", "Pleins et déliés", "Dick und dünn",
                           "Pieni e filetti", "Dik en dun", "Grube i cienkie", "Толстые и тонкие", "Kalın ve ince",
                           "Tebal dan tipis", "Đậm nhạt", "粗细变化", "粗細變化", "굵고 가늘게", "หนาบาง"),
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
    "Jitter:": _row("ゆらぎ:", "Vaivén:", "Tremor:", "Agitation :", "Zittern:", "Tremolio:", "Trilling:", "Drgania:",
                    "Разброс:", "Titreşim:", "Getaran:", "Lệch ngẫu nhiên:", "抖动：", "抖動：", "흔들기:", "สั่นไหว:"),
    "Filter:": _row("フィルター:", "Filtro:", "Filtro:", "Filtre :", "Filter:", "Filtro:", "Filter:", "Filtr:",
                    "Фильтр:", "Filtre:", "Filter:", "Bộ lọc:", "滤镜：", "濾鏡：", "필터:", "ฟิลเตอร์:"),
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
    "A shadow behind the letters, moved right and down by this much.": _row(
        "文字の後ろの影。この分だけ右下にずらします。",
        "Una sombra detrás de las letras, desplazada a la derecha y hacia abajo esta cantidad.",
        "Uma sombra atrás das letras, deslocada para a direita e para baixo nesta medida.",
        "Une ombre derrière les lettres, décalée de cette valeur vers la droite et le bas.",
        "Ein Schatten hinter den Buchstaben, um diesen Wert nach rechts unten versetzt.",
        "Un'ombra dietro le lettere, spostata a destra e in basso di questa misura.",
        "Een schaduw achter de letters, zoveel naar rechts en omlaag verschoven.",
        "Cień za literami, przesunięty o tyle w prawo i w dół.",
        "Тень за буквами, сдвинутая на столько вправо и вниз.",
        "Harflerin arkasında, bu kadar sağa ve aşağı kaydırılmış bir gölge.",
        "Bayangan di belakang huruf, digeser ke kanan dan ke bawah sebesar ini.",
        "Bóng phía sau chữ, dịch sang phải và xuống dưới một khoảng này.",
        "文字后面的阴影，向右下方偏移这么多。",
        "文字後面的陰影，向右下方偏移這麼多。",
        "글자 뒤의 그림자를 이만큼 오른쪽 아래로 옮깁니다.",
        "เงาด้านหลังตัวอักษร เลื่อนไปทางขวาและลงล่างตามค่านี้"),
    "Arc: bend the word through this many degrees (below 0: sagging). Wave: make it wave up and down.": _row(
        "弧: 語をこの角度だけ曲げます(0未満: 下向き)。波: 上下に波打たせます。",
        "Arco: curva la palabra estos grados (menos de 0: hacia abajo). Onda: la hace ondular arriba y abajo.",
        "Arco: curva a palavra estes graus (abaixo de 0: para baixo). Onda: faz ela ondular para cima e para baixo.",
        "Arc : courbe le mot de ce nombre de degrés (sous 0 : vers le bas). Vague : le fait onduler de haut en bas.",
        "Bogen: biegt das Wort um so viele Grad (unter 0: nach unten). Welle: lässt es auf und ab wogen.",
        "Arco: piega la parola di questi gradi (sotto 0: verso il basso). Onda: la fa ondeggiare su e giù.",
        "Boog: buigt het woord zoveel graden (onder 0: naar beneden). Golf: laat het op en neer golven.",
        "Łuk: wygina słowo o tyle stopni (poniżej 0: w dół). Fala: sprawia, że faluje w górę i w dół.",
        "Дуга: изгибает слово на столько градусов (меньше 0 — вниз). Волна: заставляет его волнообразно колебаться.",
        "Yay: kelimeyi bu kadar derece büker (0'ın altı: aşağı doğru). Dalga: aşağı yukarı dalgalandırır.",
        "Busur: melengkungkan kata sebanyak derajat ini (di bawah 0: ke bawah). Gelombang: membuatnya bergelombang.",
        "Cung: uốn cong từ theo số độ này (dưới 0: cong xuống). Sóng: làm nó lượn sóng lên xuống.",
        "弧度：将词弯曲这么多度（小于0：向下弯）。波浪：使其上下起伏。",
        "弧度：將詞彎曲這麼多度（小於0：向下彎）。波浪：使其上下起伏。",
        "호: 단어를 이 각도만큼 휘게 합니다(0 미만: 아래로). 물결: 위아래로 물결치게 합니다.",
        "โค้ง: ดัดคำให้โค้งตามจำนวนองศานี้ (ต่ำกว่า 0: โค้งลง) คลื่น: ทำให้คำเป็นลอนขึ้นลง"),
    "Move, turn and size each letter a little at random.": _row(
        "文字を1つずつ、少しずつランダムにずらし、回し、大きさを変えます。",
        "Mueve, gira y cambia el tamaño de cada letra un poco al azar.",
        "Move, gira e muda o tamanho de cada letra um pouco ao acaso.",
        "Déplace, tourne et redimensionne chaque lettre un peu au hasard.",
        "Jeden Buchstaben ein wenig zufällig verschieben, drehen und skalieren.",
        "Sposta, ruota e ridimensiona ogni lettera un poco a caso.",
        "Verschuif, draai en schaal elke letter een beetje willekeurig.",
        "Przesuwa, obraca i zmienia rozmiar każdej litery trochę losowo.",
        "Немного случайно сдвигает, поворачивает и масштабирует каждую букву.",
        "Her harfi rastgele biraz kaydırır, döndürür ve boyutlandırır.",
        "Menggeser, memutar, dan mengubah ukuran setiap huruf sedikit secara acak.",
        "Dịch, xoay và đổi cỡ từng chữ một chút một cách ngẫu nhiên.",
        "随机地稍微移动、旋转并缩放每个字母。",
        "隨機地稍微移動、旋轉並縮放每個字母。",
        "글자마다 조금씩 무작위로 옮기고 돌리고 크기를 바꿉니다.",
        "เลื่อน หมุน และปรับขนาดตัวอักษรแต่ละตัวเล็กน้อยแบบสุ่ม"),
    "Marks on the letters: their kind, strength (%) and direction (degrees, 0: right).": _row(
        "文字につける模様: 種類、強さ(%)、向き(度、0: 右)。",
        "Marcas en las letras: su tipo, fuerza (%) y dirección (grados, 0: derecha).",
        "Marcas nas letras: tipo, força (%) e direção (graus, 0: direita).",
        "Marques sur les lettres : leur type, leur force (%) et leur direction (degrés, 0 : à droite).",
        "Spuren auf den Buchstaben: Art, Stärke (%) und Richtung (Grad, 0: rechts).",
        "Segni sulle lettere: tipo, intensità (%) e direzione (gradi, 0: destra).",
        "Sporen op de letters: soort, sterkte (%) en richting (graden, 0: rechts).",
        "Ślady na literach: rodzaj, siła (%) i kierunek (stopnie, 0: w prawo).",
        "Следы на буквах: вид, сила (%) и направление (градусы, 0 — вправо).",
        "Harflerdeki izler: türü, gücü (%) ve yönü (derece, 0: sağ).",
        "Tanda pada huruf: jenis, kekuatan (%), dan arah (derajat, 0: kanan).",
        "Vết trên chữ: loại, độ mạnh (%) và hướng (độ, 0: sang phải).",
        "字母上的痕迹：种类、强度（%）和方向（度，0：向右）。",
        "字母上的痕跡：種類、強度（%）和方向（度，0：向右）。",
        "글자에 넣는 자국: 종류, 세기(%), 방향(도, 0: 오른쪽).",
        "รอยบนตัวอักษร: ชนิด ความแรง (%) และทิศทาง (องศา 0: ขวา)"),
    # one letter moved alone: its row of Adjust..., its tip (the marks ◀ ▶ ← → ↑ ↓ ↺ ↻ − + are the buttons' own) and
    # the two buttons that set letters back (as Reset formatting words "reset")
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
    "For lettering drawn on the picture, as a sound effect or a sign, the region editor's Formatting also sets how the "
    "original is erased (Erase: Flat colour, Redraw the picture or Leave as drawn, then Wider or Narrower) and how the "
    "new lettering looks (Effects, with Adjust... for its rims, shadow, bend and marks, and Another variation).": _row(
        "効果音や看板など絵に描かれた文字では、領域エディターの「書式」で元の文字の消し方(消去: 単色で塗る、絵を描き直す、"
        "描き文字を残す、さらに広く・狭く)と、新しい文字の見た目(効果、縁取り・影・曲げ・模様を変える調整...、"
        "別のバリエーション)も設定できます。",
        "Para el rotulado dibujado en la imagen, como un efecto de sonido o un letrero, el Formato del editor de "
        "regiones también fija cómo se borra el original (Borrar: Color plano, Redibujar la imagen o Dejar como está "
        "dibujado, y luego Más ancho o Más estrecho) y cómo se ve el nuevo rotulado (Efectos, con Ajustar... para sus "
        "bordes, sombra, curvatura y marcas, y Otra variación).",
        "Para letreiramento desenhado na imagem, como um efeito sonoro ou uma placa, a Formatação do editor de "
        "regiões também define como o original é apagado (Apagar: Cor sólida, Redesenhar a imagem ou Deixar como "
        "desenhado, depois Mais largo ou Mais estreito) e como o novo letreiramento fica (Efeitos, com Ajustar... para "
        "contornos, sombra, curvatura e marcas, e Outra variação).",
        "Pour un lettrage dessiné sur l'image, comme une onomatopée ou un panneau, la Mise en forme de l'éditeur de "
        "région règle aussi comment l'original est effacé (Effacer : Couleur unie, Redessiner l'image ou Laisser tel "
        "quel, puis Plus large ou Plus étroit) et l'aspect du nouveau lettrage (Effets, avec Ajuster... pour ses "
        "contours, son ombre, sa courbure et ses marques, et Autre variante).",
        "Bei Beschriftung, die ins Bild gezeichnet ist, etwa ein Soundeffekt oder ein Schild, legt die Formatierung "
        "des Bereichseditors auch fest, wie das Original entfernt wird (Entfernen: Einfarbig, Bild neu zeichnen oder "
        "Wie gezeichnet lassen, dann Weiter oder Enger), und wie die neue Beschriftung aussieht (Effekte, mit "
        "Anpassen... für Ränder, Schatten, Biegung und Spuren, und Andere Variante).",
        "Per il lettering disegnato sull'immagine, come un effetto sonoro o un cartello, la Formattazione dell'editor "
        "di regione imposta anche come viene cancellato l'originale (Cancella: Colore pieno, Ridisegna l'immagine o "
        "Lascia com'è disegnato, poi Più largo o Più stretto) e l'aspetto del nuovo lettering (Effetti, con Regola... "
        "per bordi, ombra, curvatura e segni, e Altra variante).",
        "Voor belettering die in de afbeelding is getekend, zoals een geluidseffect of een bord, stelt de Opmaak van "
        "de regio-editor ook in hoe het origineel wordt gewist (Wissen: Effen kleur, Afbeelding opnieuw tekenen of "
        "Laten zoals getekend, dan Breder of Smaller) en hoe de nieuwe belettering eruitziet (Effecten, met "
        "Aanpassen... voor randen, schaduw, buiging en sporen, en Andere variant).",
        "Dla napisów narysowanych na obrazie, jak efekt dźwiękowy czy szyld, Formatowanie edytora obszaru ustala też, "
        "jak usuwany jest oryginał (Usuń: Jednolity kolor, Odrysuj obraz lub Zostaw narysowane, potem Szerzej lub "
        "Węziej), i jak wygląda nowy napis (Efekty, z Dostosuj... dla obwódek, cienia, wygięcia i śladów, oraz Inna "
        "wersja).",
        "Для надписей, нарисованных на картинке, — звукового эффекта или вывески — «Форматирование» в редакторе "
        "области также задаёт, как убирается оригинал (Стереть: Сплошной цвет, Дорисовать рисунок или Оставить как "
        "нарисовано, затем Шире или Уже), и как выглядит новая надпись (Эффекты, с «Настроить...» для обводок, тени, "
        "изгиба и следов, и Другой вариант).",
        "Resmin üzerine çizilmiş yazılarda, bir ses efekti ya da tabela gibi, bölge düzenleyicisinin Biçimlendirme'si "
        "özgün yazının nasıl silineceğini (Sil: Düz renk, Resmi yeniden çiz ya da Çizildiği gibi bırak, ardından "
        "Daha geniş ya da Daha dar) ve yeni yazının görünümünü de (Efektler; kenarlar, gölge, bükülme ve izler için "
        "Ayarla..., ve Başka bir çeşit) belirler.",
        "Untuk tulisan yang digambar pada gambar, seperti efek suara atau papan, Format di editor wilayah juga "
        "mengatur cara tulisan asli dihapus (Hapus: Warna rata, Gambar ulang, atau Biarkan seperti digambar, lalu "
        "Lebih lebar atau Lebih sempit) dan tampilan tulisan baru (Efek, dengan Sesuaikan... untuk tepian, bayangan, "
        "lengkungan, dan tanda, serta Variasi lain).",
        "Với chữ vẽ trên hình, như hiệu ứng âm thanh hay biển hiệu, phần Định dạng của trình sửa vùng còn đặt cách "
        "xóa chữ gốc (Xóa: Màu phẳng, Vẽ lại hình hoặc Giữ nguyên nét vẽ, rồi Rộng hơn hoặc Hẹp hơn) và giao diện "
        "chữ mới (Hiệu ứng, với Điều chỉnh... cho viền, bóng, độ uốn và vết, cùng Biến thể khác).",
        "对于画在画面上的文字（如拟声词或招牌），区域编辑器的“格式”还可设置原文字的去除方式（擦除：纯色填充、重绘画面或保留原画，"
        "然后加宽或收窄）以及新文字的外观（效果，用调整...更改描边、阴影、弯曲和痕迹，以及换一种变化）。",
        "對於畫在畫面上的文字（如狀聲詞或招牌），區域編輯器的「格式」還可設定原文字的去除方式（擦除：純色填充、重繪畫面或保留原畫，"
        "然後加寬或收窄）以及新文字的外觀（效果，用調整...變更描邊、陰影、彎曲和痕跡，以及換一種變化）。",
        "효과음이나 간판처럼 그림에 그려진 글자는 영역 편집기의 서식에서 원래 글자를 지우는 방법(지우기: 단색으로 칠하기, "
        "그림 다시 그리기, 그려진 대로 두기, 그리고 넓게·좁게)과 새 글자의 모양(효과, 테두리·그림자·휘기·자국을 바꾸는 "
        "조정..., 다른 변형)도 정할 수 있습니다.",
        "สำหรับตัวอักษรที่วาดอยู่บนภาพ เช่น เสียงประกอบหรือป้าย รูปแบบในตัวแก้ไขพื้นที่ยังกำหนดวิธีลบตัวอักษรเดิม "
        "(ลบ: สีเรียบ วาดภาพใหม่ หรือคงไว้ตามที่วาด แล้วกว้างขึ้นหรือแคบลง) และหน้าตาของตัวอักษรใหม่ "
        "(เอฟเฟกต์ พร้อมปรับ... สำหรับขอบ เงา การโค้ง และรอย และแบบอื่น)"),
}
