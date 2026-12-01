"""The window's strings for the seven groups of the left side pane and of the taskbar button's menu (`ui.groups`:
File, Edit, Format, View, Review, Tools, Help - Help is worded elsewhere already) and for the three parts of the
settings dialog they open (`ui.dialogs.settings.PARTS`: Format > Lettering settings..., View > Appearance...,
Tools > System... - the dialog's title is the entry's name without its dots; "System" is the System page's name,
worded elsewhere already). The groups are worded as the menus of a Windows program in that language are (ja
「ファイル」「編集」「書式」「表示」「ツール」, de „Datei“ „Bearbeiten“ „Format“ „Ansicht“ „Extras“); Review as the
window's former entry Review... was (ja 「レビュー」, de „Durchsehen“), Lettering as the Settings dialog's frame of that
name (ja 「写植」, de „Beschriftung“). View and Appearance differ wherever one word would serve both (tr, id).
The two switches of the left pane (Auto-translate: each new page translated as it is turned; Show translation: the
translation over the page, or the page as the viewer has it) are named so that they cannot be taken for each other,
and short enough that the left pane stays within some 150 px at 100 % in every language (de the widest; the ground
beside a spread on a full 1920 x 1080 screen is some 198 px). File's Set the reading area by hand... (the capture
area set by hand, ja 「読み取る範囲を手動で設定...」) and Translation bookshelf... (the saved translations of every
book, ja 「翻訳本棚...」; its dialog's title is the entry's name without its dots) are the owner's names, and so
are Review's Check translations (page)... (the page on show, ja 「訳文確認（ページ）...」) and Series dictionary... (the
series sheet, ja 「シリーズ辞書...」), each dialog titled as its entry; Review's other renamed entries are worded with
their dialogs (`lines_to_review`, `corrections`, `names_helper`).

Machine-translated; no native review."""

TEXTS: dict[str, dict[str, str]] = {
    # ------------------------------------------------------------------ the groups (ui.groups.GROUPS)
    "File": {
        "ja": "ファイル", "es": "Archivo", "pt": "Arquivo", "fr": "Fichier", "de": "Datei", "it": "File",
        "nl": "Bestand", "pl": "Plik", "ru": "Файл", "tr": "Dosya", "id": "Berkas", "vi": "Tệp", "zh": "文件",
        "zh-tw": "檔案", "ko": "파일", "th": "ไฟล์",
    },
    "Edit": {
        "ja": "編集", "es": "Edición", "pt": "Editar", "fr": "Édition", "de": "Bearbeiten", "it": "Modifica",
        "nl": "Bewerken", "pl": "Edycja", "ru": "Правка", "tr": "Düzen", "id": "Edit", "vi": "Chỉnh sửa",
        "zh": "编辑", "zh-tw": "編輯", "ko": "편집", "th": "แก้ไข",
    },
    "Format": {
        "ja": "書式", "es": "Formato", "pt": "Formatar", "fr": "Format", "de": "Format", "it": "Formato",
        "nl": "Opmaak", "pl": "Format", "ru": "Формат", "tr": "Biçim", "id": "Format", "vi": "Định dạng",
        "zh": "格式", "zh-tw": "格式", "ko": "서식", "th": "รูปแบบ",
    },
    "View": {
        "ja": "表示", "es": "Ver", "pt": "Exibir", "fr": "Affichage", "de": "Ansicht", "it": "Visualizza",
        "nl": "Beeld", "pl": "Widok", "ru": "Вид", "tr": "Görünüm", "id": "Lihat", "vi": "Xem", "zh": "查看",
        "zh-tw": "檢視", "ko": "보기", "th": "มุมมอง",
    },
    "Review": {
        "ja": "レビュー", "es": "Revisar", "pt": "Revisar", "fr": "Relire", "de": "Durchsehen", "it": "Rivedi",
        "nl": "Nakijken", "pl": "Przegląd", "ru": "Проверка", "tr": "Gözden geçir", "id": "Tinjau", "vi": "Rà soát",
        "zh": "检查", "zh-tw": "檢查", "ko": "검토", "th": "ตรวจทาน",
    },
    "Tools": {
        "ja": "ツール", "es": "Herramientas", "pt": "Ferramentas", "fr": "Outils", "de": "Extras", "it": "Strumenti",
        "nl": "Extra", "pl": "Narzędzia", "ru": "Сервис", "tr": "Araçlar", "id": "Alat", "vi": "Công cụ",
        "zh": "工具", "zh-tw": "工具", "ko": "도구", "th": "เครื่องมือ",
    },
    # ------------------------------------------------------------------ the two switches (ui.groups)
    "Auto-translate": {
        "ja": "自動翻訳", "es": "Autotraducir", "pt": "Autotraduzir", "fr": "Traduction auto", "de": "Auto-Übersetzen",
        "it": "Traduzione auto", "nl": "Auto-vertalen", "pl": "Autotłumaczenie", "ru": "Автоперевод",
        "tr": "Otomatik çeviri", "id": "Terjemah otomatis", "vi": "Tự động dịch", "zh": "自动翻译", "zh-tw": "自動翻譯",
        "ko": "자동 번역", "th": "แปลอัตโนมัติ",
    },
    "Show translation": {
        "ja": "訳文を表示", "es": "Mostrar traducción", "pt": "Mostrar tradução", "fr": "Voir la traduction",
        "de": "Übersetzung zeigen", "it": "Mostra traduzione", "nl": "Vertaling tonen", "pl": "Pokaż tłumaczenie",
        "ru": "Показать перевод", "tr": "Çeviriyi göster", "id": "Lihat terjemahan", "vi": "Hiện bản dịch",
        "zh": "显示译文", "zh-tw": "顯示譯文", "ko": "번역 표시", "th": "แสดงคำแปล",
    },
    # ------------------------------------------------------------------ the settings' parts (ui.dialogs.settings)
    "Lettering settings": {
        "ja": "写植の設定", "es": "Ajustes de rotulado", "pt": "Configurações de letreiramento",
        "fr": "Réglages du lettrage", "de": "Beschriftungseinstellungen", "it": "Impostazioni del lettering",
        "nl": "Instellingen voor belettering", "pl": "Ustawienia liternictwa", "ru": "Настройки надписей",
        "tr": "Yazı ayarları", "id": "Pengaturan huruf", "vi": "Cài đặt chữ", "zh": "文字排版设置",
        "zh-tw": "文字排版設定", "ko": "글자 설정", "th": "การตั้งค่าการลงตัวอักษร",
    },
    "Lettering settings...": {
        "ja": "写植の設定...", "es": "Ajustes de rotulado...", "pt": "Configurações de letreiramento...",
        "fr": "Réglages du lettrage...", "de": "Beschriftungseinstellungen...", "it": "Impostazioni del lettering...",
        "nl": "Instellingen voor belettering...", "pl": "Ustawienia liternictwa...", "ru": "Настройки надписей...",
        "tr": "Yazı ayarları...", "id": "Pengaturan huruf...", "vi": "Cài đặt chữ...", "zh": "文字排版设置...",
        "zh-tw": "文字排版設定...", "ko": "글자 설정...", "th": "การตั้งค่าการลงตัวอักษร...",
    },
    "Appearance": {
        "ja": "外観", "es": "Apariencia", "pt": "Aparência", "fr": "Apparence", "de": "Darstellung", "it": "Aspetto",
        "nl": "Weergave", "pl": "Wygląd", "ru": "Внешний вид", "tr": "Dış görünüş", "id": "Tampilan",
        "vi": "Giao diện", "zh": "外观", "zh-tw": "外觀", "ko": "모양", "th": "ลักษณะที่ปรากฏ",
    },
    "Appearance...": {
        "ja": "外観...", "es": "Apariencia...", "pt": "Aparência...", "fr": "Apparence...", "de": "Darstellung...",
        "it": "Aspetto...", "nl": "Weergave...", "pl": "Wygląd...", "ru": "Внешний вид...", "tr": "Dış görünüş...",
        "id": "Tampilan...", "vi": "Giao diện...", "zh": "外观...", "zh-tw": "外觀...", "ko": "모양...",
        "th": "ลักษณะที่ปรากฏ...",
    },
    "System...": {
        "ja": "システム...", "es": "Sistema...", "pt": "Sistema...", "fr": "Système...", "de": "System...",
        "it": "Sistema...", "nl": "Systeem...", "pl": "System...", "ru": "Система...", "tr": "Sistem...",
        "id": "Sistem...", "vi": "Hệ thống...", "zh": "系统...", "zh-tw": "系統...", "ko": "시스템...",
        "th": "ระบบ...",
    },
    # ------------------------------------------------------------------ File's entries renamed (the owner's words)
    "Set the reading area by hand...": {
        "ja": "読み取る範囲を手動で設定...", "es": "Establecer a mano el área de lectura...",
        "pt": "Definir manualmente a área de leitura...", "fr": "Définir à la main la zone de lecture...",
        "de": "Lesebereich von Hand festlegen...", "it": "Imposta a mano la zona di lettura...",
        "nl": "Leesgebied handmatig instellen...", "pl": "Ustaw ręcznie obszar odczytu...",
        "ru": "Задать область чтения вручную...", "tr": "Okuma alanını elle ayarla...",
        "id": "Atur area baca secara manual...", "vi": "Đặt vùng đọc thủ công...", "zh": "手动设置读取区域...",
        "zh-tw": "手動設定讀取區域...", "ko": "읽을 영역 직접 설정...", "th": "กำหนดพื้นที่อ่านด้วยตนเอง...",
    },
    "Translation bookshelf...": {
        "ja": "翻訳本棚...", "es": "Estantería de traducciones...", "pt": "Estante de traduções...",
        "fr": "Bibliothèque de traductions...", "de": "Übersetzungsregal...", "it": "Scaffale delle traduzioni...",
        "nl": "Boekenkast met vertalingen...", "pl": "Półka z tłumaczeniami...", "ru": "Полка переводов...",
        "tr": "Çeviri kitaplığı...", "id": "Rak terjemahan...", "vi": "Kệ sách bản dịch...", "zh": "翻译书架...",
        "zh-tw": "翻譯書架...", "ko": "번역 책장...", "th": "ชั้นหนังสือคำแปล...",
    },
    # ------------------------------------------------------------------ Review's entries renamed (the owner's names)
    "Check translations (page)...": {
        "ja": "訳文確認（ページ）...", "es": "Revisar traducciones (página)...", "pt": "Verificar traduções (página)...",
        "fr": "Vérifier les traductions (page)...", "de": "Übersetzungen prüfen (Seite)...",
        "it": "Controlla traduzioni (pagina)...", "nl": "Vertalingen controleren (pagina)...",
        "pl": "Sprawdź tłumaczenia (strona)...", "ru": "Проверить переводы (страница)...",
        "tr": "Çevirileri denetle (sayfa)...", "id": "Periksa terjemahan (halaman)...",
        "vi": "Kiểm tra bản dịch (trang)...", "zh": "检查译文（页面）...", "zh-tw": "檢查譯文（頁面）...", "ko": "번역 확인(페이지)...",
        "th": "ตรวจคำแปล (หน้า)...",
    },
    "Check translations (page)": {
        "ja": "訳文確認（ページ）", "es": "Revisar traducciones (página)", "pt": "Verificar traduções (página)",
        "fr": "Vérifier les traductions (page)", "de": "Übersetzungen prüfen (Seite)",
        "it": "Controlla traduzioni (pagina)", "nl": "Vertalingen controleren (pagina)",
        "pl": "Sprawdź tłumaczenia (strona)", "ru": "Проверить переводы (страница)",
        "tr": "Çevirileri denetle (sayfa)", "id": "Periksa terjemahan (halaman)", "vi": "Kiểm tra bản dịch (trang)",
        "zh": "检查译文（页面）", "zh-tw": "檢查譯文（頁面）", "ko": "번역 확인(페이지)", "th": "ตรวจคำแปล (หน้า)",
    },
    "Series dictionary...": {
        "ja": "シリーズ辞書...", "es": "Diccionario de la serie...", "pt": "Dicionário da série...",
        "fr": "Dictionnaire de la série...", "de": "Serienwörterbuch...", "it": "Dizionario della serie...",
        "nl": "Woordenboek van de serie...", "pl": "Słownik serii...", "ru": "Словарь серии...",
        "tr": "Seri sözlüğü...", "id": "Kamus seri...", "vi": "Từ điển bộ truyện...", "zh": "系列词典...",
        "zh-tw": "系列辭典...", "ko": "시리즈 사전...", "th": "พจนานุกรมของชุด...",
    },
    "Series dictionary - {series} [{language}]": {
        "ja": "シリーズ辞書 - {series} [{language}]", "es": "Diccionario de la serie - {series} [{language}]",
        "pt": "Dicionário da série - {series} [{language}]", "fr": "Dictionnaire de la série - {series} [{language}]",
        "de": "Serienwörterbuch - {series} [{language}]", "it": "Dizionario della serie - {series} [{language}]",
        "nl": "Woordenboek van de serie - {series} [{language}]", "pl": "Słownik serii - {series} [{language}]",
        "ru": "Словарь серии - {series} [{language}]", "tr": "Seri sözlüğü - {series} [{language}]",
        "id": "Kamus seri - {series} [{language}]", "vi": "Từ điển bộ truyện - {series} [{language}]",
        "zh": "系列词典 - {series} [{language}]", "zh-tw": "系列辭典 - {series} [{language}]",
        "ko": "시리즈 사전 - {series} [{language}]", "th": "พจนานุกรมของชุด - {series} [{language}]",
    },
}
