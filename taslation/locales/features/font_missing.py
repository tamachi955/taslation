"""The banner's line for a language whose letters no font on the computer has (`ui.status.font_lines`, Linux and macOS
alone: Windows' fonts have them all): the lettering of the target language would come out as empty boxes. The
language is said in the window's language; the fonts are named by their family names, as the systems' packages
call them.

Machine-translated; no native review."""

TEXTS: dict[str, dict[str, str]] = {
    "No font on this computer has the letters of {language}, so they show as empty boxes: install one that has them (such as Noto Sans CJK or Noto Sans Thai), then start TASlation again.": {
        "ja": "このコンピューターには{language}の文字を持つフォントがないため、文字が空の四角で表示されます。その文字を持つフォント（Noto Sans CJK や Noto Sans Thai など）をインストールしてから、TASlation をもう一度起動してください。",
        "es": "Ninguna fuente de este equipo tiene las letras de {language}, así que se ven como cuadros vacíos: instala una que las tenga (como Noto Sans CJK o Noto Sans Thai) y vuelve a iniciar TASlation.",
        "pt": "Nenhuma fonte deste computador tem as letras de {language}, por isso elas aparecem como caixas vazias: instale uma que as tenha (como Noto Sans CJK ou Noto Sans Thai) e abra o TASlation de novo.",
        "fr": "Aucune police de cet ordinateur n'a les lettres de {language} : elles s'affichent en carrés vides. Installez-en une qui les a (comme Noto Sans CJK ou Noto Sans Thai), puis relancez TASlation.",
        "de": "Keine Schrift auf diesem Computer hat die Zeichen von {language}, daher erscheinen sie als leere Kästchen: Installieren Sie eine, die sie hat (etwa Noto Sans CJK oder Noto Sans Thai), und starten Sie TASlation dann neu.",
        "it": "Nessun font di questo computer ha le lettere di {language}, quindi appaiono come riquadri vuoti: installane uno che le abbia (come Noto Sans CJK o Noto Sans Thai), poi riavvia TASlation.",
        "nl": "Geen lettertype op deze computer heeft de tekens van {language}, dus ze verschijnen als lege vakjes: installeer er een dat ze heeft (zoals Noto Sans CJK of Noto Sans Thai) en start TASlation daarna opnieuw.",
        "pl": "Żadna czcionka na tym komputerze nie ma znaków języka {language}, więc wyświetlają się jako puste kwadraty: zainstaluj czcionkę, która je ma (np. Noto Sans CJK lub Noto Sans Thai), a potem uruchom TASlation ponownie.",
        "ru": "Ни в одном шрифте на этом компьютере нет букв языка «{language}», поэтому они показываются пустыми квадратами: установите шрифт с ними (например, Noto Sans CJK или Noto Sans Thai), затем снова запустите TASlation.",
        "tr": "Bu bilgisayardaki hiçbir yazı tipinde {language} harfleri yok, bu yüzden boş kutular olarak görünüyorlar: bu harfleri içeren bir yazı tipi kurun (Noto Sans CJK ya da Noto Sans Thai gibi), sonra TASlation'ı yeniden başlatın.",
        "id": "Tidak ada font di komputer ini yang memiliki huruf {language}, jadi huruf itu tampil sebagai kotak kosong: pasang font yang memilikinya (seperti Noto Sans CJK atau Noto Sans Thai), lalu mulai TASlation lagi.",
        "vi": "Không phông chữ nào trên máy tính này có chữ của {language}, nên chúng hiện thành ô trống: hãy cài một phông có các chữ đó (như Noto Sans CJK hoặc Noto Sans Thai), rồi khởi động lại TASlation.",
        "zh": "这台电脑上没有字体包含{language}的文字，因此它们显示为空白方框：请安装包含这些文字的字体（例如 Noto Sans CJK 或 Noto Sans Thai），然后重新启动 TASlation。",
        "zh-tw": "這台電腦上沒有字型包含{language}的文字，因此它們顯示為空白方框：請安裝包含這些文字的字型（例如 Noto Sans CJK 或 Noto Sans Thai），然後重新啟動 TASlation。",
        "ko": "이 컴퓨터에는 {language} 문자가 있는 글꼴이 없어 빈 네모로 표시됩니다. 그 문자가 있는 글꼴(Noto Sans CJK나 Noto Sans Thai 등)을 설치한 뒤 TASlation을 다시 시작하세요.",
        "th": "ไม่มีฟอนต์ใดในคอมพิวเตอร์เครื่องนี้ที่มีตัวอักษรของ{language} ตัวอักษรจึงแสดงเป็นกล่องว่าง ให้ติดตั้งฟอนต์ที่มีตัวอักษรเหล่านั้น (เช่น Noto Sans CJK หรือ Noto Sans Thai) แล้วเริ่ม TASlation ใหม่",
    },
}
