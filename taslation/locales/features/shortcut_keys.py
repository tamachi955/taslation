"""Tools > Shortcut keys... (`ui.dialogs.shortcut_keys`, `ui.shortcuts`): the entry, the dialog's title, its list
of the actions with their keys and where each key works (On the page: while the viewer is in front; Find and replace;
the Region editor), its buttons and their tips, the line while a new key is awaited, why a key is refused, a key on
the page that another program holds ("(not available)", in the list and beside the menu entries), a key the settings
file keeps the viewer's ("(off in the settings file)" and its row's line naming the setting), the note under the
list and a save that failed. The columns, the buttons and most lines about a key are worded as on the former Shortcuts
page of the settings; Region editor as in the region editor's actions ("Region editor: save and go to the next
region"), Find as the Find: box of Find and replace, the viewer and the browsers as everywhere else; keys are named as
the keyboards print them (de Strg, Umschalt, Einfg, Entf; fr Maj, Inser, Suppr; es Mayús, Supr; it Maiusc, Ins, Canc).
And the paragraph of Help > How to use... (Editing) that sends the reader to Tools > Shortcut keys..., the menus named
as they are.

Machine-translated; no native review."""

TEXTS: dict[str, dict[str, str]] = {
    # ---------------------------------------------------- the entry, the dialog and its list (ui.dialogs.shortcut_keys)
    "Shortcut keys...": {
        "ja": "ショートカットキー...", "es": "Atajos de teclado...", "pt": "Teclas de atalho...",
        "fr": "Raccourcis clavier...", "de": "Tastenkürzel...", "it": "Scorciatoie da tastiera...",
        "nl": "Sneltoetsen...", "pl": "Skróty klawiszowe...", "ru": "Сочетания клавиш...",
        "tr": "Klavye kısayolları...", "id": "Tombol pintasan...", "vi": "Phím tắt...", "zh": "快捷键...",
        "zh-tw": "快速鍵...", "ko": "바로 가기 키...", "th": "ปุ่มลัด...",
    },
    "Shortcut keys": {
        "ja": "ショートカットキー", "es": "Atajos de teclado", "pt": "Teclas de atalho", "fr": "Raccourcis clavier",
        "de": "Tastenkürzel", "it": "Scorciatoie da tastiera", "nl": "Sneltoetsen", "pl": "Skróty klawiszowe",
        "ru": "Сочетания клавиш", "tr": "Klavye kısayolları", "id": "Tombol pintasan", "vi": "Phím tắt", "zh": "快捷键",
        "zh-tw": "快速鍵", "ko": "바로 가기 키", "th": "ปุ่มลัด",
    },
    "Action": {
        "ja": "操作", "es": "Acción", "pt": "Ação", "fr": "Action", "de": "Aktion", "it": "Azione", "nl": "Actie",
        "pl": "Czynność", "ru": "Действие", "tr": "Eylem", "id": "Tindakan", "vi": "Thao tác", "zh": "操作",
        "zh-tw": "操作", "ko": "동작", "th": "การทำงาน",
    },
    "Key": {
        "ja": "キー", "es": "Tecla", "pt": "Tecla", "fr": "Touche", "de": "Taste", "it": "Tasto", "nl": "Toets",
        "pl": "Klawisz", "ru": "Клавиша", "tr": "Tuş", "id": "Tombol", "vi": "Phím", "zh": "按键", "zh-tw": "按鍵",
        "ko": "키", "th": "ปุ่ม",
    },
    "Works in": {
        "ja": "使える場所", "es": "Funciona en", "pt": "Funciona em", "fr": "Fonctionne dans", "de": "Gilt in",
        "it": "Funziona in", "nl": "Werkt in", "pl": "Działa w", "ru": "Где действует", "tr": "Çalıştığı yer",
        "id": "Berlaku di", "vi": "Dùng ở", "zh": "使用位置", "zh-tw": "使用位置", "ko": "사용 위치", "th": "ใช้ได้ใน",
    },
    "On the page": {
        "ja": "ページ上", "es": "En la página", "pt": "Na página", "fr": "Sur la page", "de": "Auf der Seite",
        "it": "Sulla pagina", "nl": "Op de pagina", "pl": "Na stronie", "ru": "На странице", "tr": "Sayfada",
        "id": "Di halaman", "vi": "Trên trang", "zh": "页面上", "zh-tw": "頁面上", "ko": "페이지 위", "th": "บนหน้า",
    },
    "Region editor": {
        "ja": "領域の編集画面", "es": "Editor de la región", "pt": "Editor da região", "fr": "Éditeur de zone",
        "de": "Bereichseditor", "it": "Editor della regione", "nl": "Gebiedseditor", "pl": "Edytor obszaru",
        "ru": "Редактор области", "tr": "Bölge düzenleyicisi", "id": "Penyunting wilayah", "vi": "Trình sửa vùng",
        "zh": "区域编辑器", "zh-tw": "區域編輯器", "ko": "영역 편집기", "th": "ตัวแก้ไขบริเวณ",
    },
    # -------------------------------------------------------------- the actions named here first (ui.shortcuts.ACTIONS)
    "Open the menu": {
        "ja": "メニューを開く", "es": "Abrir el menú", "pt": "Abrir o menu", "fr": "Ouvrir le menu",
        "de": "Menü öffnen", "it": "Apri il menu", "nl": "Menu openen", "pl": "Otwórz menu", "ru": "Открыть меню",
        "tr": "Menüyü aç", "id": "Buka menu", "vi": "Mở menu", "zh": "打开菜单", "zh-tw": "開啟選單", "ko": "메뉴 열기",
        "th": "เปิดเมนู",
    },
    "Find": {
        "ja": "検索", "es": "Buscar", "pt": "Localizar", "fr": "Rechercher", "de": "Suchen", "it": "Trova",
        "nl": "Zoeken", "pl": "Znajdź", "ru": "Найти", "tr": "Bul", "id": "Cari", "vi": "Tìm", "zh": "查找",
        "zh-tw": "尋找", "ko": "찾기", "th": "ค้นหา",
    },
    # ------------------------------------------------------ the buttons, their tips and the line while a key is awaited
    "Change key...": {
        "ja": "キーを変更...", "es": "Cambiar tecla...", "pt": "Alterar tecla...", "fr": "Changer la touche...",
        "de": "Taste ändern...", "it": "Cambia tasto...", "nl": "Toets wijzigen...", "pl": "Zmień klawisz...",
        "ru": "Изменить клавишу...", "tr": "Tuşu değiştir...", "id": "Ubah tombol...", "vi": "Đổi phím...",
        "zh": "更改按键...", "zh-tw": "變更按鍵...", "ko": "키 변경...", "th": "เปลี่ยนปุ่ม...",
    },
    "No key": {
        "ja": "キーなし", "es": "Sin tecla", "pt": "Sem tecla", "fr": "Aucune touche", "de": "Keine Taste",
        "it": "Nessun tasto", "nl": "Geen toets", "pl": "Bez klawisza", "ru": "Без клавиши", "tr": "Tuş yok",
        "id": "Tanpa tombol", "vi": "Không có phím", "zh": "无按键", "zh-tw": "無按鍵", "ko": "키 없음",
        "th": "ไม่มีปุ่ม",
    },
    "Default": {
        "ja": "既定値", "es": "Predeterminada", "pt": "Padrão", "fr": "Par défaut", "de": "Standard",
        "it": "Predefinito", "nl": "Standaard", "pl": "Domyślny", "ru": "По умолчанию", "tr": "Varsayılan",
        "id": "Bawaan", "vi": "Mặc định", "zh": "默认", "zh-tw": "預設", "ko": "기본값", "th": "ค่าเริ่มต้น",
    },
    "Reset all": {
        "ja": "すべて既定値に", "es": "Restablecer todo", "pt": "Restaurar tudo", "fr": "Tout réinitialiser",
        "de": "Alle zurücksetzen", "it": "Ripristina tutto", "nl": "Alles herstellen", "pl": "Przywróć wszystkie",
        "ru": "Сбросить всё", "tr": "Tümünü sıfırla", "id": "Atur ulang semua", "vi": "Đặt lại tất cả",
        "zh": "全部重置", "zh-tw": "全部重設", "ko": "모두 초기화", "th": "รีเซ็ตทั้งหมด",
    },
    "Choose an action in the list, then press its new key.": {
        "ja": "一覧で操作を選び、新しいキーを押してください。",
        "es": "Elige una acción en la lista y pulsa su nueva tecla.",
        "pt": "Escolha uma ação na lista e pressione a nova tecla.",
        "fr": "Choisissez une action dans la liste, puis appuyez sur sa nouvelle touche.",
        "de": "Wählen Sie eine Aktion in der Liste und drücken Sie dann ihre neue Taste.",
        "it": "Scegli un'azione nell'elenco, poi premi il suo nuovo tasto.",
        "nl": "Kies een actie in de lijst en druk dan op de nieuwe toets.",
        "pl": "Wybierz czynność z listy, a potem naciśnij jej nowy klawisz.",
        "ru": "Выберите действие в списке, затем нажмите новую клавишу.",
        "tr": "Listeden bir eylem seçin, sonra yeni tuşuna basın.",
        "id": "Pilih tindakan di daftar, lalu tekan tombol barunya.",
        "vi": "Chọn một thao tác trong danh sách, rồi nhấn phím mới cho nó.",
        "zh": "在列表中选择一个操作，然后按下新的按键。",
        "zh-tw": "在清單中選擇一個操作，然後按下新的按鍵。",
        "ko": "목록에서 동작을 고른 다음 새 키를 누르세요.",
        "th": "เลือกการทำงานในรายการ แล้วกดปุ่มใหม่",
    },
    "The chosen action has no key.": {
        "ja": "選んだ操作のキーをなくします。",
        "es": "La acción elegida se queda sin tecla.",
        "pt": "A ação escolhida fica sem tecla.",
        "fr": "L'action choisie n'a plus de touche.",
        "de": "Die gewählte Aktion hat keine Taste mehr.",
        "it": "L'azione scelta resta senza tasto.",
        "nl": "De gekozen actie krijgt geen toets.",
        "pl": "Wybrana czynność nie ma klawisza.",
        "ru": "У выбранного действия не будет клавиши.",
        "tr": "Seçili eylemin tuşu olmaz.",
        "id": "Tindakan yang dipilih tidak punya tombol.",
        "vi": "Thao tác đã chọn không có phím.",
        "zh": "所选操作不使用按键。",
        "zh-tw": "所選操作不使用按鍵。",
        "ko": "선택한 동작에 키를 두지 않습니다.",
        "th": "การทำงานที่เลือกจะไม่มีปุ่ม",
    },
    "The chosen action's key as it was at first.": {
        "ja": "選んだ操作のキーを最初のものに戻します。",
        "es": "La tecla de la acción elegida, como era al principio.",
        "pt": "A tecla da ação escolhida, como era no início.",
        "fr": "La touche de l'action choisie, comme au départ.",
        "de": "Die Taste der gewählten Aktion wie zu Anfang.",
        "it": "Il tasto dell'azione scelta, com'era all'inizio.",
        "nl": "De toets van de gekozen actie zoals die eerst was.",
        "pl": "Klawisz wybranej czynności taki jak na początku.",
        "ru": "Клавиша выбранного действия, как была сначала.",
        "tr": "Seçili eylemin tuşu, ilk hâline döner.",
        "id": "Tombol tindakan yang dipilih seperti semula.",
        "vi": "Phím của thao tác đã chọn như lúc đầu.",
        "zh": "所选操作的按键恢复为最初的设置。",
        "zh-tw": "所選操作的按鍵恢復為最初的設定。",
        "ko": "선택한 동작의 키를 처음 상태로 돌립니다.",
        "th": "ปุ่มของการทำงานที่เลือกกลับเป็นแบบเดิม",
    },
    "Every key as it was at first.": {
        "ja": "すべてのキーを最初のものに戻します。",
        "es": "Todas las teclas como eran al principio.",
        "pt": "Todas as teclas como eram no início.",
        "fr": "Toutes les touches comme au départ.",
        "de": "Alle Tasten wie zu Anfang.",
        "it": "Tutti i tasti come all'inizio.",
        "nl": "Alle toetsen zoals ze eerst waren.",
        "pl": "Wszystkie klawisze takie jak na początku.",
        "ru": "Все клавиши, как были сначала.",
        "tr": "Tüm tuşlar ilk hâline döner.",
        "id": "Semua tombol seperti semula.",
        "vi": "Tất cả các phím như lúc đầu.",
        "zh": "所有按键恢复为最初的设置。",
        "zh-tw": "所有按鍵恢復為最初的設定。",
        "ko": "모든 키를 처음 상태로 돌립니다.",
        "th": "ปุ่มทั้งหมดกลับเป็นแบบเดิม",
    },
    "Choose an action in the list first.": {
        "ja": "先に一覧で操作を選んでください。",
        "es": "Primero elige una acción en la lista.",
        "pt": "Escolha primeiro uma ação na lista.",
        "fr": "Choisissez d'abord une action dans la liste.",
        "de": "Wählen Sie zuerst eine Aktion in der Liste.",
        "it": "Scegli prima un'azione nell'elenco.",
        "nl": "Kies eerst een actie in de lijst.",
        "pl": "Najpierw wybierz czynność z listy.",
        "ru": "Сначала выберите действие в списке.",
        "tr": "Önce listeden bir eylem seçin.",
        "id": "Pilih dulu tindakan di daftar.",
        "vi": "Hãy chọn một thao tác trong danh sách trước.",
        "zh": "请先在列表中选择一个操作。",
        "zh-tw": "請先在清單中選擇一個操作。",
        "ko": "먼저 목록에서 동작을 고르세요.",
        "th": "เลือกการทำงานในรายการก่อน",
    },
    "Press the new key for {action} (Esc: cancel).": {
        "ja": "{action} の新しいキーを押してください（Esc: 取り消し）。",
        "es": "Pulsa la nueva tecla para {action} (Esc: cancelar).",
        "pt": "Pressione a nova tecla para {action} (Esc: cancelar).",
        "fr": "Appuyez sur la nouvelle touche pour {action} (Échap : annuler).",
        "de": "Drücken Sie die neue Taste für {action} (Esc: abbrechen).",
        "it": "Premi il nuovo tasto per {action} (Esc: annulla).",
        "nl": "Druk op de nieuwe toets voor {action} (Esc: annuleren).",
        "pl": "Naciśnij nowy klawisz dla: {action} (Esc: anuluj).",
        "ru": "Нажмите новую клавишу для «{action}» (Esc: отмена).",
        "tr": "{action} için yeni tuşa basın (Esc: iptal).",
        "id": "Tekan tombol baru untuk {action} (Esc: batal).",
        "vi": "Nhấn phím mới cho {action} (Esc: hủy).",
        "zh": "请按下“{action}”的新按键（Esc：取消）。",
        "zh-tw": "請按下「{action}」的新按鍵（Esc：取消）。",
        "ko": "{action}의 새 키를 누르세요(Esc: 취소).",
        "th": "กดปุ่มใหม่สำหรับ {action} (Esc: ยกเลิก)",
    },
    # ------------------------------------------------------------------ why a key is refused (ui.shortcuts.REASONS)
    "Esc is fixed: it closes the dialogs.": {
        "ja": "Esc は変えられません。ダイアログを閉じるキーです。",
        "es": "Esc es fija: cierra los diálogos.",
        "pt": "Esc é fixa: fecha as caixas de diálogo.",
        "fr": "Échap est fixe : elle ferme les boîtes de dialogue.",
        "de": "Esc ist fest: Es schließt die Dialoge.",
        "it": "Esc è fisso: chiude le finestre di dialogo.",
        "nl": "Esc ligt vast: het sluit de dialoogvensters.",
        "pl": "Esc jest stały: zamyka okna dialogowe.",
        "ru": "Esc закреплена: она закрывает диалоги.",
        "tr": "Esc sabittir: iletişim kutularını kapatır.",
        "id": "Esc tetap: tombol ini menutup dialog.",
        "vi": "Esc là cố định: phím này đóng các hộp thoại.",
        "zh": "Esc 不能更改：它用于关闭对话框。",
        "zh-tw": "Esc 不能變更：它用於關閉對話框。",
        "ko": "Esc는 바꿀 수 없습니다. 대화 상자를 닫는 키입니다.",
        "th": "Esc เปลี่ยนไม่ได้ ใช้ปิดกล่องโต้ตอบ",
    },
    "{key} is a key of Windows.": {
        "ja": "{key} は Windows が使うキーです。", "es": "{key} es una tecla de Windows.",
        "pt": "{key} é uma tecla do Windows.", "fr": "{key} est une touche de Windows.",
        "de": "{key} ist eine Taste von Windows.", "it": "{key} è un tasto di Windows.",
        "nl": "{key} is een toets van Windows.", "pl": "{key} to klawisz systemu Windows.",
        "ru": "{key} — клавиша Windows.", "tr": "{key}, Windows'un bir tuşudur.",
        "id": "{key} adalah tombol milik Windows.", "vi": "{key} là phím của Windows.",
        "zh": "{key} 是 Windows 使用的按键。", "zh-tw": "{key} 是 Windows 使用的按鍵。",
        "ko": "{key}는 Windows가 쓰는 키입니다.", "th": "{key} เป็นปุ่มของ Windows",
    },
    "{key} alone would be taken from the boxes you type in: a key in a dialog needs Ctrl or Alt, or is an F key.": {
        "ja": ("{key} だけのキーにすると、文字を入力する欄で使えなくなります。ダイアログで使うキーは、Ctrl か Alt "
               "と組み合わせるか、F キーにしてください。"),
        "es": ("{key} sola se quitaría a los cuadros donde escribes: una tecla de un diálogo necesita Ctrl o Alt, o "
               "ser una tecla F."),
        "pt": ("{key} sozinha seria tirada das caixas em que você digita: uma tecla numa caixa de diálogo precisa de "
               "Ctrl ou Alt, ou ser uma tecla F."),
        "fr": ("{key} seule serait prise aux champs où vous tapez : une touche de boîte de dialogue doit avoir Ctrl ou "
               "Alt, ou être une touche F."),
        "de": ("{key} allein würde den Feldern weggenommen, in die Sie tippen: Eine Taste in einem Dialog braucht Strg "
               "oder Alt oder ist eine F-Taste."),
        "it": ("{key} da solo verrebbe tolto alle caselle in cui scrivi: un tasto in una finestra di dialogo richiede "
               "Ctrl o Alt, oppure è un tasto F."),
        "nl": ("{key} alleen zou worden afgenomen van de vakken waarin u typt: een toets in een dialoogvenster heeft "
               "Ctrl of Alt nodig, of is een F-toets."),
        "pl": ("Sam klawisz {key} zostałby odebrany polom, w których piszesz: klawisz w oknie dialogowym wymaga Ctrl "
               "lub Alt albo jest klawiszem F."),
        "ru": ("Клавиша {key} без модификаторов была бы отнята у полей ввода: клавише в диалоге нужен Ctrl или Alt, "
               "либо это клавиша F."),
        "tr": ("Tek başına {key}, yazı yazdığınız kutulardan alınırdı: iletişim kutusundaki bir tuş Ctrl ya da Alt "
               "ister ya da bir F tuşu olur."),
        "id": ("{key} saja akan diambil dari kotak tempat Anda mengetik: tombol di dialog perlu Ctrl atau Alt, atau "
               "berupa tombol F."),
        "vi": ("Riêng {key} sẽ bị lấy mất khỏi các ô bạn gõ chữ: phím trong hộp thoại cần Ctrl hoặc Alt, hoặc là phím "
               "F."),
        "zh": "单独的 {key} 会妨碍在输入框中打字：对话框中的按键需要配合 Ctrl 或 Alt，或者使用 F 键。",
        "zh-tw": "單獨的 {key} 會妨礙在輸入框中打字：對話框中的按鍵需要搭配 Ctrl 或 Alt，或者使用 F 鍵。",
        "ko": ("{key}만 단독으로 쓰면 입력란에서 그 키를 쓸 수 없게 됩니다. 대화 상자의 키는 Ctrl이나 Alt와 함께 "
               "쓰거나 F 키여야 합니다."),
        "th": ("{key} เพียงปุ่มเดียวจะไปแย่งการพิมพ์ในช่องข้อความ ปุ่มในกล่องโต้ตอบต้องใช้ร่วมกับ Ctrl หรือ Alt "
               "หรือเป็นปุ่ม F"),
    },
    "{key} is for editing the text in a box.": {
        "ja": "{key} は入力欄の文字の編集に使うキーです。",
        "es": "{key} sirve para editar el texto de un cuadro.",
        "pt": "{key} serve para editar o texto de uma caixa.",
        "fr": "{key} sert à modifier le texte d'un champ.",
        "de": "{key} dient zum Bearbeiten des Textes in einem Feld.",
        "it": "{key} serve a modificare il testo di una casella.",
        "nl": "{key} dient om de tekst in een vak te bewerken.",
        "pl": "{key} służy do edycji tekstu w polu.",
        "ru": "{key} нужна для правки текста в поле.",
        "tr": "{key}, bir kutudaki metni düzenlemek içindir.",
        "id": "{key} dipakai untuk menyunting teks di kotak.",
        "vi": "{key} dùng để sửa chữ trong một ô.",
        "zh": "{key} 用于编辑输入框中的文字。",
        "zh-tw": "{key} 用於編輯輸入框中的文字。",
        "ko": "{key}는 입력란의 글자를 편집하는 키입니다.",
        "th": "{key} ใช้แก้ไขข้อความในช่อง",
    },
    "{key} types characters on many keyboards: Ctrl+Alt is AltGr there.": {
        "ja": ("{key} は多くのキーボードで文字を入力するキーです。そうしたキーボードでは Ctrl+Alt が AltGr "
               "にあたります。"),
        "es": "{key} escribe caracteres en muchos teclados: allí Ctrl+Alt es AltGr.",
        "pt": "{key} digita caracteres em muitos teclados: neles, Ctrl+Alt é o AltGr.",
        "fr": "{key} tape des caractères sur de nombreux claviers : Ctrl+Alt y est AltGr.",
        "de": "{key} gibt auf vielen Tastaturen Zeichen ein: Strg+Alt ist dort AltGr.",
        "it": "{key} digita caratteri su molte tastiere: lì Ctrl+Alt equivale ad AltGr.",
        "nl": "{key} typt tekens op veel toetsenborden: Ctrl+Alt is daar AltGr.",
        "pl": "{key} wpisuje znaki na wielu klawiaturach: Ctrl+Alt to tam AltGr.",
        "ru": "{key} на многих клавиатурах вводит символы: там Ctrl+Alt — это AltGr.",
        "tr": "{key} birçok klavyede karakter yazar: o klavyelerde Ctrl+Alt, AltGr'dir.",
        "id": "{key} mengetik karakter di banyak papan ketik: di sana Ctrl+Alt adalah AltGr.",
        "vi": "{key} gõ ký tự trên nhiều bàn phím: ở đó Ctrl+Alt là AltGr.",
        "zh": "在许多键盘上 {key} 用于输入字符：在这些键盘上 Ctrl+Alt 就是 AltGr。",
        "zh-tw": "在許多鍵盤上 {key} 用於輸入字元：在這些鍵盤上 Ctrl+Alt 就是 AltGr。",
        "ko": "{key}는 많은 키보드에서 문자를 입력하는 키입니다. 그런 키보드에서는 Ctrl+Alt가 AltGr입니다.",
        "th": "{key} ใช้พิมพ์อักขระบนแป้นพิมพ์หลายแบบ บนแป้นพิมพ์เหล่านั้น Ctrl+Alt คือ AltGr",
    },
    ("{key} is the viewer's or the browsers'. On the page, choose F2, F4, F8, F9 or F13 to F24, Insert or Delete, "
     "alone or with Ctrl, Shift or Alt."): {
        "ja": ("{key} はビューアかブラウザーが使うキーです。ページ上のキーには、F2、F4、F8、F9、F13～F24、Insert、"
               "Delete のどれかを、単独で、または Ctrl、Shift、Alt と組み合わせて選んでください。"),
        "es": ("{key} es del visor o de los navegadores. En la página, elige F2, F4, F8, F9 o de F13 a F24, Insert o "
               "Supr, solas o con Ctrl, Mayús o Alt."),
        "pt": ("{key} é do visualizador ou dos navegadores. Na página, escolha F2, F4, F8, F9 ou de F13 a F24, Insert "
               "ou Delete, sozinhas ou com Ctrl, Shift ou Alt."),
        "fr": ("{key} appartient à la visionneuse ou aux navigateurs. Sur la page, choisissez F2, F4, F8, F9 ou F13 à "
               "F24, Inser ou Suppr, seules ou avec Ctrl, Maj ou Alt."),
        "de": ("{key} gehört dem Viewer oder den Browsern. Wählen Sie auf der Seite F2, F4, F8, F9 oder F13 bis F24, "
               "Einfg oder Entf, allein oder mit Strg, Umschalt oder Alt."),
        "it": ("{key} è del visualizzatore o dei browser. Sulla pagina, scegli F2, F4, F8, F9 o da F13 a F24, Ins o "
               "Canc, da soli o con Ctrl, Maiusc o Alt."),
        "nl": ("{key} is van de viewer of van de browsers. Kies op de pagina F2, F4, F8, F9 of F13 tot F24, Insert of "
               "Delete, los of met Ctrl, Shift of Alt."),
        "pl": ("{key} należy do czytnika lub przeglądarek. Na stronie wybierz F2, F4, F8, F9 albo od F13 do F24, "
               "Insert lub Delete, same albo z Ctrl, Shift lub Alt."),
        "ru": ("{key} занята просмотрщиком или браузерами. На странице выберите F2, F4, F8, F9 или F13–F24, Insert или "
               "Delete, отдельно или с Ctrl, Shift или Alt."),
        "tr": ("{key} görüntüleyicinin ya da tarayıcıların tuşudur. Sayfada F2, F4, F8, F9 ya da F13 ile F24 arası, "
               "Insert ya da Delete tuşlarından birini, tek başına ya da Ctrl, Shift veya Alt ile seçin."),
        "id": ("{key} milik penampil atau peramban. Di halaman, pilih F2, F4, F8, F9, atau F13 sampai F24, Insert atau "
               "Delete, sendiri atau dengan Ctrl, Shift, atau Alt."),
        "vi": ("{key} là phím của trình xem hoặc của trình duyệt. Trên trang, hãy chọn F2, F4, F8, F9 hoặc từ F13 đến "
               "F24, Insert hoặc Delete, riêng lẻ hoặc cùng Ctrl, Shift hay Alt."),
        "zh": ("{key} 是查看器或浏览器使用的按键。在页面上，请选择 F2、F4、F8、F9 或 F13 至 F24、Insert 或 Delete，"
               "单独使用或配合 Ctrl、Shift 或 Alt。"),
        "zh-tw": ("{key} 是檢視器或瀏覽器使用的按鍵。在頁面上，請選擇 F2、F4、F8、F9 或 F13 至 F24、Insert 或 Delete，"
                  "單獨使用或搭配 Ctrl、Shift 或 Alt。"),
        "ko": ("{key}는 뷰어나 브라우저가 쓰는 키입니다. 페이지 위에서는 F2, F4, F8, F9 또는 F13~F24, Insert 또는 "
               "Delete를 단독으로 또는 Ctrl, Shift, Alt와 함께 고르세요."),
        "th": ("{key} เป็นปุ่มของโปรแกรมอ่านหรือเบราว์เซอร์ บนหน้า ให้เลือก F2, F4, F8, F9 หรือ F13 ถึง F24, Insert "
               "หรือ Delete โดยกดเดี่ยว ๆ หรือร่วมกับ Ctrl, Shift หรือ Alt"),
    },
    "{key} is a key of the browsers.": {
        "ja": "{key} はブラウザーが使うキーです。",
        "es": "{key} es una tecla de los navegadores.",
        "pt": "{key} é uma tecla dos navegadores.",
        "fr": "{key} est une touche des navigateurs.",
        "de": "{key} ist eine Taste der Browser.",
        "it": "{key} è un tasto dei browser.",
        "nl": "{key} is een toets van de browsers.",
        "pl": "{key} to klawisz przeglądarek internetowych.",
        "ru": "{key} — клавиша браузеров.",
        "tr": "{key}, tarayıcıların bir tuşudur.",
        "id": "{key} adalah tombol milik peramban.",
        "vi": "{key} là phím của trình duyệt.",
        "zh": "{key} 是浏览器使用的按键。",
        "zh-tw": "{key} 是瀏覽器使用的按鍵。",
        "ko": "{key}는 브라우저가 쓰는 키입니다.",
        "th": "{key} เป็นปุ่มของเบราว์เซอร์",
    },
    "{key} is already the key of {action}.": {
        "ja": "{key} はすでに「{action}」のキーです。",
        "es": "{key} ya es la tecla de {action}.",
        "pt": "{key} já é a tecla de {action}.",
        "fr": "{key} est déjà la touche de {action}.",
        "de": "{key} ist schon die Taste von {action}.",
        "it": "{key} è già il tasto di {action}.",
        "nl": "{key} is al de toets van {action}.",
        "pl": "{key} to już klawisz czynności: {action}.",
        "ru": "{key} уже назначена для «{action}».",
        "tr": "{key} zaten {action} tuşu.",
        "id": "{key} sudah menjadi tombol {action}.",
        "vi": "{key} đã là phím của {action}.",
        "zh": "{key} 已经是“{action}”的按键。",
        "zh-tw": "{key} 已經是「{action}」的按鍵。",
        "ko": "{key}는 이미 {action}의 키입니다.",
        "th": "{key} เป็นปุ่มของ {action} อยู่แล้ว",
    },
    # ----------------------------- a key on the page another program holds, the note under the list, a save that failed
    "{key} (not available)": {
        "ja": "{key}（使用不可）", "es": "{key} (no disponible)", "pt": "{key} (indisponível)",
        "fr": "{key} (indisponible)", "de": "{key} (nicht verfügbar)", "it": "{key} (non disponibile)",
        "nl": "{key} (niet beschikbaar)", "pl": "{key} (niedostępny)", "ru": "{key} (недоступна)",
        "tr": "{key} (kullanılamıyor)", "id": "{key} (tidak tersedia)", "vi": "{key} (không dùng được)",
        "zh": "{key}（不可用）", "zh-tw": "{key}（無法使用）", "ko": "{key} (사용할 수 없음)",
        "th": "{key} (ใช้ไม่ได้)",
    },
    ("Another program holds {key}: it does nothing in TASlation until that program lets it go. Choose another key, or "
     "close that program."): {
        "ja": ("別のプログラムが {key} を使っています。そのプログラムが手放すまで、TASlation "
               "ではこのキーを押しても何も起きません。別のキーを選ぶか、そのプログラムを閉じてください。"),
        "es": ("Otro programa tiene {key}: no hace nada en TASlation hasta que ese programa la suelte. Elige otra "
               "tecla o cierra ese programa."),
        "pt": ("Outro programa está usando {key}: ela não faz nada no TASlation até que esse programa a libere. "
               "Escolha outra tecla ou feche esse programa."),
        "fr": ("Un autre programme tient {key} : elle ne fait rien dans TASlation tant que ce programme ne la libère "
               "pas. Choisissez une autre touche, ou fermez ce programme."),
        "de": ("Ein anderes Programm belegt {key}: Sie bewirkt in TASlation nichts, bis dieses Programm sie freigibt. "
               "Wählen Sie eine andere Taste oder schließen Sie dieses Programm."),
        "it": ("Un altro programma tiene {key}: non fa nulla in TASlation finché quel programma non lo rilascia. "
               "Scegli un altro tasto o chiudi quel programma."),
        "nl": ("Een ander programma houdt {key} vast: die doet niets in TASlation tot dat programma hem loslaat. Kies "
               "een andere toets of sluit dat programma."),
        "pl": ("Inny program zajmuje {key}: klawisz nic nie robi w TASlation, dopóki tamten program go nie zwolni. "
               "Wybierz inny klawisz albo zamknij tamten program."),
        "ru": ("Другая программа заняла {key}: в TASlation эта клавиша ничего не делает, пока та программа её не "
               "освободит. Выберите другую клавишу или закройте ту программу."),
        "tr": ("{key} tuşunu başka bir program tutuyor: o program bırakana kadar TASlation'da hiçbir şey yapmaz. Başka "
               "bir tuş seçin ya da o programı kapatın."),
        "id": ("Program lain memegang {key}: tombol itu tidak berbuat apa-apa di TASlation sampai program tersebut "
               "melepasnya. Pilih tombol lain, atau tutup program itu."),
        "vi": ("Một chương trình khác đang giữ {key}: phím này không làm gì trong TASlation cho đến khi chương trình "
               "đó nhả nó ra. Hãy chọn phím khác, hoặc đóng chương trình đó."),
        "zh": "另一个程序占用了 {key}：在该程序释放它之前，它在 TASlation 中不起作用。请选择其他按键，或关闭那个程序。",
        "zh-tw": ("另一個程式佔用了 {key}：在該程式釋放它之前，它在 TASlation 中不起作用。請選擇其他按鍵，"
                  "或關閉那個程式。"),
        "ko": ("다른 프로그램이 {key}를 쓰고 있습니다. 그 프로그램이 놓아줄 때까지 TASlation에서는 아무 동작도 하지 "
               "않습니다. 다른 키를 고르거나 그 프로그램을 닫으세요."),
        "th": ("โปรแกรมอื่นจับปุ่ม {key} ไว้ ปุ่มนี้จะไม่ทำอะไรใน TASlation จนกว่าโปรแกรมนั้นจะปล่อย เลือกปุ่มอื่น "
               "หรือปิดโปรแกรมนั้น"),
    },
    ("The keys on the page are TASlation's only while the viewer is in front; every other key stays the viewer's. The "
     "other keys work in the dialog named. A change applies at once."): {
        "ja": ("ページ上のキーは、ビューアが前面にあるあいだだけ TASlation が受け取り、"
               "それ以外のキーはすべてビューアに届きます。ほかのキーは「使える場所」に示したダイアログの中で使えます。"
               "変更はすぐに反映されます。"),
        "es": ("Las teclas en la página son de TASlation solo mientras el visor está delante; todas las demás teclas "
               "siguen siendo del visor. Las otras teclas funcionan en el diálogo indicado. Un cambio se aplica al "
               "momento."),
        "pt": ("As teclas na página são do TASlation só enquanto o visualizador está à frente; todas as outras teclas "
               "continuam sendo do visualizador. As demais teclas funcionam na caixa de diálogo indicada. Uma "
               "alteração vale na hora."),
        "fr": ("Les touches sur la page ne sont à TASlation que tant que la visionneuse est au premier plan ; toutes "
               "les autres touches restent à la visionneuse. Les autres touches fonctionnent dans la boîte de dialogue "
               "indiquée. Une modification s'applique aussitôt."),
        "de": ("Die Tasten auf der Seite gehören TASlation nur, solange der Viewer vorn ist; jede andere Taste bleibt "
               "beim Viewer. Die übrigen Tasten wirken in dem genannten Dialog. Eine Änderung gilt sofort."),
        "it": ("I tasti sulla pagina sono di TASlation solo mentre il visualizzatore è in primo piano; ogni altro "
               "tasto resta del visualizzatore. Gli altri tasti funzionano nella finestra di dialogo indicata. Una "
               "modifica vale subito."),
        "nl": ("De toetsen op de pagina zijn alleen van TASlation zolang de viewer vooraan staat; elke andere toets "
               "blijft van de viewer. De overige toetsen werken in het genoemde dialoogvenster. Een wijziging geldt "
               "meteen."),
        "pl": ("Klawisze na stronie należą do TASlation tylko wtedy, gdy czytnik jest na wierzchu; każdy inny klawisz "
               "zostaje przy czytniku. Pozostałe klawisze działają we wskazanym oknie dialogowym. Zmiana działa od "
               "razu."),
        "ru": ("Клавиши на странице принадлежат TASlation, только пока просмотрщик впереди; все остальные клавиши "
               "остаются за просмотрщиком. Прочие клавиши действуют в указанном диалоге. Изменение действует сразу."),
        "tr": ("Sayfadaki tuşlar yalnızca görüntüleyici öndeyken TASlation'ındır; diğer tüm tuşlar görüntüleyicide "
               "kalır. Diğer tuşlar adı geçen iletişim kutusunda çalışır. Bir değişiklik hemen geçerli olur."),
        "id": ("Tombol di halaman menjadi milik TASlation hanya selama penampil berada di depan; semua tombol lain "
               "tetap milik penampil. Tombol lainnya berfungsi di dialog yang disebutkan. Perubahan langsung berlaku."),
        "vi": ("Các phím trên trang chỉ thuộc về TASlation khi trình xem ở phía trước; mọi phím khác vẫn thuộc về "
               "trình xem. Các phím còn lại dùng được trong hộp thoại được nêu. Thay đổi có hiệu lực ngay."),
        "zh": ("页面上的按键仅在查看器位于前台时归 TASlation 使用；其他按键仍归查看器。其余按键在所列的对话框中使用。"
               "更改立即生效。"),
        "zh-tw": ("頁面上的按鍵僅在檢視器位於前景時歸 TASlation 使用；其他按鍵仍歸檢視器。"
                  "其餘按鍵在所列的對話框中使用。變更立即生效。"),
        "ko": ("페이지 위의 키는 뷰어가 앞에 있는 동안에만 TASlation이 받고, 그 밖의 키는 모두 뷰어의 것으로 남습니다. "
               "나머지 키는 표시된 대화 상자 안에서 작동합니다. 변경은 바로 적용됩니다."),
        "th": ("ปุ่มบนหน้าจะเป็นของ TASlation เฉพาะขณะที่โปรแกรมอ่านอยู่ด้านหน้า ปุ่มอื่นทั้งหมดยังเป็นของโปรแกรมอ่าน "
               "ปุ่มที่เหลือใช้ได้ในกล่องโต้ตอบที่ระบุไว้ การเปลี่ยนแปลงมีผลทันที"),
    },
    # (a key on the page the settings file keeps the viewer's: `OFF_IN_FILE`, `OFF_LINE`; add_area_key, the setting,
    # as the file has it)
    "{key} (off in the settings file)": {
        "ja": "{key}（設定ファイルでオフ）", "es": "{key} (desactivada en el archivo de ajustes)",
        "pt": "{key} (desligada no arquivo de configurações)", "fr": "{key} (désactivée dans le fichier de réglages)",
        "de": "{key} (in der Einstellungsdatei aus)", "it": "{key} (disattivato nel file delle impostazioni)",
        "nl": "{key} (uit in het instellingenbestand)", "pl": "{key} (wyłączony w pliku ustawień)",
        "ru": "{key} (отключена в файле настроек)", "tr": "{key} (ayar dosyasında kapalı)",
        "id": "{key} (mati di berkas pengaturan)", "vi": "{key} (tắt trong tệp cài đặt)",
        "zh": "{key}（已在设置文件中关闭）", "zh-tw": "{key}（已在設定檔中關閉）", "ko": "{key} (설정 파일에서 꺼짐)",
        "th": "{key} (ปิดไว้ในไฟล์การตั้งค่า)",
    },
    ("The settings file has {setting} = false: this key stays the viewer's. Without that line it is TASlation's again "
     "from the next start (Tools > Open settings file)."): {
        "ja": ("設定ファイルに {setting} = false があるため、このキーはビューアのキーのままです。この行がなければ、次の起動から "
               "TASlation のキーに戻ります（「ツール」>「設定ファイルを開く」）。"),
        "es": ("El archivo de ajustes tiene {setting} = false: esta tecla sigue siendo del visor. Sin esa línea vuelve a "
               "ser de TASlation desde el próximo inicio (Herramientas > Abrir el archivo de ajustes)."),
        "pt": ("O arquivo de configurações tem {setting} = false: esta tecla continua sendo do visualizador. Sem essa "
               "linha ela volta a ser do TASlation a partir do próximo início (Ferramentas > Abrir o arquivo de "
               "configurações)."),
        "fr": ("Le fichier de réglages contient {setting} = false : cette touche reste celle de la visionneuse. Sans "
               "cette ligne, elle redevient celle de TASlation au prochain démarrage (Outils > Ouvrir le fichier de "
               "réglages)."),
        "de": ("Die Einstellungsdatei enthält {setting} = false: Diese Taste bleibt die des Viewers. Ohne diese Zeile "
               "gehört sie ab dem nächsten Start wieder TASlation (Extras > Einstellungsdatei öffnen)."),
        "it": ("Il file delle impostazioni contiene {setting} = false: questo tasto resta del visualizzatore. Senza "
               "quella riga torna a TASlation dal prossimo avvio (Strumenti > Apri il file delle impostazioni)."),
        "nl": ("Het instellingenbestand bevat {setting} = false: deze toets blijft van de viewer. Zonder die regel is "
               "hij vanaf de volgende start weer van TASlation (Extra > Instellingenbestand openen)."),
        "pl": ("Plik ustawień zawiera {setting} = false: ten klawisz pozostaje klawiszem czytnika. Bez tego wiersza od "
               "następnego uruchomienia znów należy do TASlation (Narzędzia > Otwórz plik ustawień)."),
        "ru": ("В файле настроек есть {setting} = false: эта клавиша остаётся за просмотрщиком. Без этой строки она "
               "снова станет клавишей TASlation со следующего запуска («Сервис» > «Открыть файл настроек»)."),
        "tr": ("Ayar dosyasında {setting} = false var: bu tuş görüntüleyicinin olarak kalır. Bu satır olmadan bir "
               "sonraki başlatmadan itibaren yeniden TASlation'ın olur (Araçlar > Ayar dosyasını aç)."),
        "id": ("Berkas pengaturan berisi {setting} = false: tombol ini tetap milik penampil. Tanpa baris itu, tombol ini "
               "kembali milik TASlation mulai saat dijalankan berikutnya (Alat > Buka berkas pengaturan)."),
        "vi": ("Tệp cài đặt có {setting} = false: phím này vẫn thuộc về trình xem. Không có dòng đó, phím sẽ lại thuộc "
               "về TASlation từ lần khởi động sau (Công cụ > Mở tệp cài đặt)."),
        "zh": "设置文件中有 {setting} = false：此键仍归查看器使用。没有这一行时，从下次启动起它重新归 TASlation 使用（“工具 > 打开设置文件”）。",
        "zh-tw": "設定檔中有 {setting} = false：此鍵仍歸檢視器使用。沒有這一行時，從下次啟動起它重新歸 TASlation 使用（「工具 > 開啟設定檔」）。",
        "ko": ("설정 파일에 {setting} = false가 있어 이 키는 뷰어의 키로 남습니다. 그 줄이 없으면 다음 시작부터 다시 "
               "TASlation의 키가 됩니다(도구 > 설정 파일 열기)."),
        "th": ("ไฟล์การตั้งค่ามี {setting} = false ปุ่มนี้จึงยังเป็นของโปรแกรมอ่าน หากไม่มีบรรทัดนั้น ปุ่มจะกลับเป็นของ "
               "TASlation ตั้งแต่การเริ่มครั้งถัดไป (เครื่องมือ > เปิดไฟล์การตั้งค่า)"),
    },
    "The keys apply until TASlation closes: they could not be saved ({error}).": {
        "ja": "キーは TASlation を閉じるまで有効です。保存できませんでした（{error}）。",
        "es": "Las teclas valen hasta que se cierre TASlation: no se pudieron guardar ({error}).",
        "pt": "As teclas valem até o TASlation ser fechado: não foi possível salvá-las ({error}).",
        "fr": ("Les touches s'appliquent jusqu'à la fermeture de TASlation : elles n'ont pas pu être enregistrées "
               "({error})."),
        "de": "Die Tasten gelten, bis TASlation geschlossen wird: Sie konnten nicht gespeichert werden ({error}).",
        "it": "I tasti valgono fino alla chiusura di TASlation: non è stato possibile salvarli ({error}).",
        "nl": "De toetsen gelden tot TASlation sluit: ze konden niet worden opgeslagen ({error}).",
        "pl": "Klawisze działają do zamknięcia TASlation: nie udało się ich zapisać ({error}).",
        "ru": "Клавиши действуют до закрытия TASlation: сохранить их не удалось ({error}).",
        "tr": "Tuşlar TASlation kapanana kadar geçerlidir: kaydedilemediler ({error}).",
        "id": "Tombol berlaku sampai TASlation ditutup: tombol tidak dapat disimpan ({error}).",
        "vi": "Các phím có hiệu lực đến khi đóng TASlation: không lưu được ({error}).",
        "zh": "这些按键在 TASlation 关闭前有效：无法保存（{error}）。",
        "zh-tw": "這些按鍵在 TASlation 關閉前有效：無法儲存（{error}）。",
        "ko": "키는 TASlation을 닫을 때까지 적용됩니다. 저장하지 못했습니다({error}).",
        "th": "ปุ่มจะมีผลจนกว่าจะปิด TASlation เพราะบันทึกไม่ได้ ({error})",
    },
    # ------------------------------------------ Help > How to use..., the Editing topic (`ui.dialogs.help.TOPICS`)
    ("TASlation takes only a few keys from the viewer, and only while it is in front: Tools > Shortcut keys... lists "
     "them, with the keys of its dialogs, and changes them. Every other key is the viewer's."): {
        "ja": ("TASlation がビューアから受け取るキーはわずかで、それもビューアが前面にあるあいだだけです。"
               "「ツール」>「ショートカットキー...」で、ダイアログのキーとともに一覧し、変えられます。"
               "ほかのキーはすべてビューアのものです。"),
        "es": ("TASlation toma solo unas pocas teclas del visor, y solo mientras está delante: Herramientas > Atajos "
               "de teclado... las muestra, junto con las teclas de sus cuadros de diálogo, y las cambia. Todas las "
               "demás teclas son del visor."),
        "pt": ("O TASlation usa só algumas teclas do visualizador, e só enquanto ele está à frente: Ferramentas > "
               "Teclas de atalho... mostra essas teclas, com as das suas caixas de diálogo, e as altera. Todas as "
               "outras teclas são do visualizador."),
        "fr": ("TASlation ne prend que quelques touches à la visionneuse, et seulement quand elle est au premier "
               "plan : Outils > Raccourcis clavier... les liste, avec les touches de ses boîtes de dialogue, et les "
               "modifie. Toutes les autres touches restent à la visionneuse."),
        "de": ("TASlation nimmt dem Viewer nur wenige Tasten ab, und nur, während er vorn ist: Extras > "
               "Tastenkürzel... listet sie mit den Tasten seiner Dialoge auf und ändert sie. Alle anderen Tasten "
               "gehören dem Viewer."),
        "it": ("TASlation prende solo pochi tasti al visualizzatore, e solo mentre è in primo piano: Strumenti > "
               "Scorciatoie da tastiera... li elenca, con i tasti delle sue finestre di dialogo, e li cambia. Tutti "
               "gli altri tasti restano al visualizzatore."),
        "nl": ("TASlation neemt maar een paar toetsen van de viewer over, en alleen terwijl die vooraan staat: Extra "
               "> Sneltoetsen... toont ze, met de toetsen van de dialoogvensters, en wijzigt ze. Alle andere toetsen "
               "zijn van de viewer."),
        "pl": ("TASlation przejmuje od czytnika tylko kilka klawiszy i tylko wtedy, gdy czytnik jest na wierzchu: "
               "Narzędzia > Skróty klawiszowe... wyświetla je razem z klawiszami okien dialogowych i pozwala je "
               "zmienić. Wszystkie inne klawisze należą do czytnika."),
        "ru": ("TASlation берёт у просмотрщика лишь несколько клавиш, и только пока он впереди: «Сервис» > "
               "«Сочетания клавиш...» показывает их вместе с клавишами диалоговых окон и позволяет их изменить. Все "
               "остальные клавиши принадлежат просмотрщику."),
        "tr": ("TASlation görüntüleyiciden yalnızca birkaç tuş alır, o da yalnızca görüntüleyici öndeyken: Araçlar > "
               "Klavye kısayolları... bunları iletişim kutularının tuşlarıyla birlikte listeler ve değiştirir. Diğer "
               "tüm tuşlar görüntüleyicinindir."),
        "id": ("TASlation hanya mengambil beberapa tombol dari penampil, dan hanya selama penampil berada di depan: "
               "Alat > Tombol pintasan... menampilkannya bersama tombol-tombol dialognya, dan mengubahnya. Semua "
               "tombol lain milik penampil."),
        "vi": ("TASlation chỉ nhận vài phím của trình xem, và chỉ khi trình xem ở phía trước: Công cụ > Phím tắt... "
               "liệt kê các phím đó cùng phím của các hộp thoại, và cho đổi chúng. Mọi phím khác thuộc về trình xem."),
        "zh": ("TASlation 只从查看器接收少数几个按键，而且只在查看器位于前台时：“工具 > 快捷键...”"
               "会列出这些按键及其对话框的按键，并可更改。其他所有按键都属于查看器。"),
        "zh-tw": ("TASlation 只從檢視器接收少數幾個按鍵，而且只在檢視器位於前景時：「工具 > 快速鍵...」"
                  "會列出這些按鍵及其對話方塊的按鍵，並可變更。其他所有按鍵都屬於檢視器。"),
        "ko": ("TASlation이 뷰어에서 받는 키는 몇 개뿐이며, 그것도 뷰어가 앞에 있을 때만입니다. 도구 > 바로 가기 "
               "키...에서 대화 상자의 키와 함께 목록으로 보고 바꿀 수 있습니다. 다른 키는 모두 뷰어의 것입니다."),
        "th": ("TASlation รับปุ่มจากโปรแกรมอ่านเพียงไม่กี่ปุ่ม และเฉพาะขณะที่โปรแกรมอ่านอยู่ด้านหน้า: เครื่องมือ > "
               "ปุ่มลัด... แสดงรายการปุ่มเหล่านั้นพร้อมปุ่มของกล่องโต้ตอบ และเปลี่ยนได้ ปุ่มอื่นทั้งหมดเป็นของโปรแกรมอ่าน"),
    },
}
