"""The window's strings for the System page's group on the translation program (`devices.engine_rows`, Tools >
System...): its heading and what each row is - the program, its release, the graphics card, the graphics driver, its
GPU support, this session -, the values (installed or missing, the release installed against the one expected,
unknown, no NVIDIA GPU found, present - with CUDA's version, or Vulkan - or not installed, on the GPU, on the
processor, not started yet), the note under the list with the Vulkan build, and the notes why it is where it is (the
setting's names the settings file's key, ``translator_device``, as `ocr_on_gpu.py` names ``ocr_runs_on``; the GPU's
memory is `ocr_on_gpu.py`'s note; the advice to update the driver is the dialog's, `gpu_driver.py`); and "Automatic",
the window's own word (the region editor's Erase row, `drawn_lettering.ERASE_WORDS`). The words are the ones of the
rest of the window: the translation program, the graphics card (ja 「グラフィックボード」), the graphics driver (ja
「グラフィックドライバー」), the processor (ja 「CPU」), this session (ja 「この起動中」).

Machine-translated; no native review."""

TEXTS: dict[str, dict[str, str]] = {
    # ------------------------------------------------------------------ the heading and what each row is
    "Translation program": {
        "ja": "翻訳プログラム", "es": "Programa de traducción", "pt": "Programa de tradução",
        "fr": "Programme de traduction", "de": "Übersetzungsprogramm", "it": "Programma di traduzione",
        "nl": "Vertaalprogramma", "pl": "Program tłumaczący", "ru": "Программа перевода", "tr": "Çeviri programı",
        "id": "Program penerjemah", "vi": "Chương trình dịch", "zh": "翻译程序", "zh-tw": "翻譯程式",
        "ko": "번역 프로그램", "th": "โปรแกรมแปล",
    },
    "Program": {
        "ja": "プログラム", "es": "Programa", "pt": "Programa", "fr": "Programme", "de": "Programm", "it": "Programma",
        "nl": "Programma", "pl": "Program", "ru": "Программа", "tr": "Program", "id": "Program", "vi": "Chương trình",
        "zh": "程序", "zh-tw": "程式", "ko": "프로그램", "th": "โปรแกรม",
    },
    "Release": {
        "ja": "リリース", "es": "Versión", "pt": "Versão", "fr": "Version", "de": "Version", "it": "Versione",
        "nl": "Versie", "pl": "Wydanie", "ru": "Выпуск", "tr": "Sürüm", "id": "Rilis", "vi": "Bản phát hành",
        "zh": "发行版本", "zh-tw": "發行版本", "ko": "릴리스", "th": "รุ่นที่เผยแพร่",
    },
    "Graphics card": {
        "ja": "グラフィックボード", "es": "Tarjeta gráfica", "pt": "Placa de vídeo", "fr": "Carte graphique",
        "de": "Grafikkarte", "it": "Scheda grafica", "nl": "Videokaart", "pl": "Karta graficzna", "ru": "Видеокарта",
        "tr": "Ekran kartı", "id": "Kartu grafis", "vi": "Card đồ họa", "zh": "显卡", "zh-tw": "顯示卡",
        "ko": "그래픽 카드", "th": "การ์ดจอ",
    },
    "Graphics driver": {
        "ja": "グラフィックドライバー", "es": "Controlador gráfico", "pt": "Driver gráfico", "fr": "Pilote graphique",
        "de": "Grafiktreiber", "it": "Driver grafico", "nl": "Grafisch stuurprogramma", "pl": "Sterownik graficzny",
        "ru": "Графический драйвер", "tr": "Grafik sürücüsü", "id": "Driver grafis", "vi": "Trình điều khiển đồ họa",
        "zh": "显卡驱动", "zh-tw": "顯示卡驅動程式", "ko": "그래픽 드라이버", "th": "ไดรเวอร์การ์ดจอ",
    },
    "GPU support": {
        "ja": "GPU 対応", "es": "Compatibilidad con GPU", "pt": "Suporte a GPU", "fr": "Prise en charge de la GPU",
        "de": "GPU-Unterstützung", "it": "Supporto GPU", "nl": "GPU-ondersteuning", "pl": "Obsługa GPU",
        "ru": "Поддержка GPU", "tr": "GPU desteği", "id": "Dukungan GPU", "vi": "Hỗ trợ GPU", "zh": "GPU 支持",
        "zh-tw": "GPU 支援", "ko": "GPU 지원", "th": "การรองรับ GPU",
    },
    "This session": {
        "ja": "この起動中", "es": "Esta sesión", "pt": "Esta sessão", "fr": "Cette session", "de": "Diese Sitzung",
        "it": "Questa sessione", "nl": "Deze sessie", "pl": "Ta sesja", "ru": "Этот сеанс", "tr": "Bu oturum",
        "id": "Sesi ini", "vi": "Phiên này", "zh": "本次会话", "zh-tw": "本次工作階段", "ko": "이번 세션",
        "th": "เซสชันนี้",
    },
    # ------------------------------------------------------------------ the values
    "Installed": {
        "ja": "インストール済み", "es": "Instalado", "pt": "Instalado", "fr": "Installé", "de": "Installiert",
        "it": "Installato", "nl": "Geïnstalleerd", "pl": "Zainstalowany", "ru": "Установлена", "tr": "Yüklü",
        "id": "Terpasang", "vi": "Đã cài", "zh": "已安装", "zh-tw": "已安裝", "ko": "설치됨", "th": "ติดตั้งแล้ว",
    },
    "Missing": {
        "ja": "見つかりません", "es": "No encontrado", "pt": "Não encontrado", "fr": "Introuvable", "de": "Fehlt",
        "it": "Mancante", "nl": "Ontbreekt", "pl": "Brak", "ru": "Не найдена", "tr": "Bulunamadı", "id": "Tidak ada",
        "vi": "Không có", "zh": "未找到", "zh-tw": "找不到", "ko": "없음", "th": "ไม่พบ",
    },
    "installed {installed}, expected {expected}": {
        "ja": "インストール済み: {installed}、想定: {expected}", "es": "instalada: {installed}; esperada: {expected}",
        "pt": "instalada: {installed}; esperada: {expected}", "fr": "installé : {installed}, attendu : {expected}",
        "de": "installiert {installed}, erwartet {expected}", "it": "installata {installed}, prevista {expected}",
        "nl": "geïnstalleerd {installed}, verwacht {expected}", "pl": "zainstalowane {installed}, oczekiwane {expected}",
        "ru": "установлен {installed}, ожидается {expected}", "tr": "yüklü {installed}, beklenen {expected}",
        "id": "terpasang {installed}, diharapkan {expected}", "vi": "đã cài {installed}, cần {expected}",
        "zh": "已安装 {installed}，应为 {expected}", "zh-tw": "已安裝 {installed}，應為 {expected}",
        "ko": "설치됨 {installed}, 예상 {expected}", "th": "ติดตั้ง {installed} ควรเป็น {expected}",
    },
    "Not the release this version of TASlation expects.": {
        "ja": "この版の TASlation が想定しているリリースではありません。",
        "es": "No es la versión que esta edición de TASlation espera.",
        "pt": "Não é a versão que esta edição do TASlation espera.",
        "fr": "Ce n'est pas la version que cette édition de TASlation attend.",
        "de": "Nicht die Version, die diese Ausgabe von TASlation erwartet.",
        "it": "Non è la versione prevista da questa edizione di TASlation.",
        "nl": "Niet de versie die deze uitgave van TASlation verwacht.",
        "pl": "To nie jest wydanie, którego oczekuje ta wersja TASlation.",
        "ru": "Это не тот выпуск, который ожидает эта версия TASlation.",
        "tr": "TASlation'ın bu sürümünün beklediği sürüm değil.",
        "id": "Bukan rilis yang diharapkan versi TASlation ini.",
        "vi": "Không phải bản phát hành mà phiên bản TASlation này cần.",
        "zh": "不是此版本 TASlation 所需的发行版本。",
        "zh-tw": "不是此版本 TASlation 所需的發行版本。",
        "ko": "이 버전의 TASlation이 예상하는 릴리스가 아닙니다.",
        "th": "ไม่ใช่รุ่นที่ TASlation เวอร์ชันนี้ต้องการ",
    },
    "unknown": {
        "ja": "不明", "es": "sin datos", "pt": "sem dados", "fr": "inconnu", "de": "unbekannt", "it": "sconosciuta",
        "nl": "onbekend", "pl": "nieznane", "ru": "неизвестно", "tr": "bilinmiyor", "id": "tidak diketahui",
        "vi": "không rõ", "zh": "未知", "zh-tw": "未知", "ko": "알 수 없음", "th": "ไม่ทราบ",
    },
    "{name}, {memory} GB": {
        "ja": "{name}、{memory} GB", "es": "{name}, {memory} GB", "pt": "{name}, {memory} GB", "fr": "{name}, {memory} Go",
        "de": "{name}, {memory} GB", "it": "{name}, {memory} GB", "nl": "{name}, {memory} GB", "pl": "{name}, {memory} GB",
        "ru": "{name}, {memory} ГБ", "tr": "{name}, {memory} GB", "id": "{name}, {memory} GB", "vi": "{name}, {memory} GB",
        "zh": "{name}，{memory} GB", "zh-tw": "{name}，{memory} GB", "ko": "{name}, {memory} GB",
        "th": "{name}, {memory} GB",
    },
    "No NVIDIA GPU found": {
        "ja": "NVIDIA の GPU が見つかりません", "es": "No se encontró ninguna GPU NVIDIA",
        "pt": "Nenhuma GPU NVIDIA encontrada", "fr": "Aucune GPU NVIDIA trouvée", "de": "Keine NVIDIA-GPU gefunden",
        "it": "Nessuna GPU NVIDIA trovata", "nl": "Geen NVIDIA-GPU gevonden", "pl": "Nie znaleziono GPU NVIDIA",
        "ru": "GPU NVIDIA не найден", "tr": "NVIDIA GPU bulunamadı", "id": "Tidak ada GPU NVIDIA",
        "vi": "Không tìm thấy GPU NVIDIA", "zh": "未找到 NVIDIA GPU", "zh-tw": "找不到 NVIDIA GPU",
        "ko": "NVIDIA GPU를 찾을 수 없음", "th": "ไม่พบ GPU ของ NVIDIA",
    },
    "Present (CUDA {version})": {
        "ja": "あり（CUDA {version}）", "es": "Presente (CUDA {version})", "pt": "Presente (CUDA {version})",
        "fr": "Présente (CUDA {version})", "de": "Vorhanden (CUDA {version})", "it": "Presente (CUDA {version})",
        "nl": "Aanwezig (CUDA {version})", "pl": "Jest (CUDA {version})", "ru": "Есть (CUDA {version})",
        "tr": "Var (CUDA {version})", "id": "Ada (CUDA {version})", "vi": "Có (CUDA {version})",
        "zh": "有（CUDA {version}）", "zh-tw": "有（CUDA {version}）", "ko": "있음(CUDA {version})",
        "th": "มี (CUDA {version})",
    },
    "Present (Vulkan)": {
        "ja": "あり（Vulkan）", "es": "Presente (Vulkan)", "pt": "Presente (Vulkan)", "fr": "Présente (Vulkan)",
        "de": "Vorhanden (Vulkan)", "it": "Presente (Vulkan)", "nl": "Aanwezig (Vulkan)", "pl": "Jest (Vulkan)",
        "ru": "Есть (Vulkan)", "tr": "Var (Vulkan)", "id": "Ada (Vulkan)", "vi": "Có (Vulkan)", "zh": "有（Vulkan）",
        "zh-tw": "有（Vulkan）", "ko": "있음(Vulkan)", "th": "มี (Vulkan)",
    },
    "Present": {
        "ja": "あり", "es": "Presente", "pt": "Presente", "fr": "Présente", "de": "Vorhanden", "it": "Presente",
        "nl": "Aanwezig", "pl": "Jest", "ru": "Есть", "tr": "Var", "id": "Ada", "vi": "Có", "zh": "有", "zh-tw": "有",
        "ko": "있음", "th": "มี",
    },
    "Not installed": {
        "ja": "インストールされていません", "es": "No instalado", "pt": "Não instalado", "fr": "Non installée",
        "de": "Nicht installiert", "it": "Non installato", "nl": "Niet geïnstalleerd", "pl": "Nie zainstalowano",
        "ru": "Не установлена", "tr": "Yüklü değil", "id": "Tidak terpasang", "vi": "Chưa cài", "zh": "未安装",
        "zh-tw": "未安裝", "ko": "설치되지 않음", "th": "ไม่ได้ติดตั้ง",
    },
    "On the GPU": {
        "ja": "GPU で動作", "es": "En la GPU", "pt": "Na GPU", "fr": "Sur la GPU", "de": "Auf der GPU",
        "it": "Sulla GPU", "nl": "Op de GPU", "pl": "Na GPU", "ru": "На GPU", "tr": "GPU'da", "id": "Di GPU",
        "vi": "Trên GPU", "zh": "在 GPU 上", "zh-tw": "在 GPU 上", "ko": "GPU에서", "th": "บน GPU",
    },
    "On the processor": {
        "ja": "CPU で動作", "es": "En el procesador", "pt": "No processador", "fr": "Sur le processeur",
        "de": "Auf dem Prozessor", "it": "Sul processore", "nl": "Op de processor", "pl": "Na procesorze",
        "ru": "На процессоре", "tr": "İşlemcide", "id": "Di prosesor", "vi": "Trên bộ xử lý", "zh": "在处理器上",
        "zh-tw": "在處理器上", "ko": "프로세서에서", "th": "บนโปรเซสเซอร์",
    },
    "Not started yet": {
        "ja": "まだ起動していません", "es": "Aún no iniciado", "pt": "Ainda não iniciado", "fr": "Pas encore démarré",
        "de": "Noch nicht gestartet", "it": "Non ancora avviato", "nl": "Nog niet gestart",
        "pl": "Jeszcze nie uruchomiono", "ru": "Ещё не запущена", "tr": "Henüz başlatılmadı", "id": "Belum dijalankan",
        "vi": "Chưa khởi động", "zh": "尚未启动", "zh-tw": "尚未啟動", "ko": "아직 시작되지 않음",
        "th": "ยังไม่ได้เริ่ม",
    },
    # ------------------------------------------------------------------ why it is where it is
    # (the settings file's translator_device: "cpu" the processor, "gpu" the GPU; the key's name as it is, as the OCR
    # readers' note names ocr_runs_on, `ocr_on_gpu.py`)
    "As set in translator_device": {
        "ja": "translator_device の設定どおり", "es": "Como indica translator_device",
        "pt": "Como indica translator_device", "fr": "Comme le veut translator_device",
        "de": "Wie in translator_device eingestellt", "it": "Come impostato in translator_device",
        "nl": "Zoals ingesteld in translator_device", "pl": "Jak ustawiono w translator_device",
        "ru": "Как задано в translator_device", "tr": "translator_device ayarına göre",
        "id": "Sesuai pengaturan translator_device", "vi": "Theo thiết lập translator_device",
        "zh": "按 translator_device 的设置", "zh-tw": "依 translator_device 的設定", "ko": "translator_device 설정대로",
        "th": "ตามที่ตั้งไว้ใน translator_device",
    },
    "The graphics card could not be used: {reason}": {
        "ja": "グラフィックボードを使えませんでした: {reason}", "es": "No se pudo usar la tarjeta gráfica: {reason}",
        "pt": "Não foi possível usar a placa de vídeo: {reason}",
        "fr": "La carte graphique n'a pas pu être utilisée : {reason}",
        "de": "Die Grafikkarte konnte nicht genutzt werden: {reason}",
        "it": "Non è stato possibile usare la scheda grafica: {reason}",
        "nl": "De videokaart kon niet worden gebruikt: {reason}",
        "pl": "Nie udało się użyć karty graficznej: {reason}", "ru": "Не удалось использовать видеокарту: {reason}",
        "tr": "Ekran kartı kullanılamadı: {reason}", "id": "Kartu grafis tidak dapat dipakai: {reason}",
        "vi": "Không dùng được card đồ họa: {reason}", "zh": "无法使用显卡：{reason}", "zh-tw": "無法使用顯示卡：{reason}",
        "ko": "그래픽 카드를 사용할 수 없었습니다: {reason}", "th": "ใช้การ์ดจอไม่ได้: {reason}",
    },
    # ------------------------------------------------------------------ under the list, with the Vulkan build
    "The translation program uses the GPU through Vulkan, which is not limited to NVIDIA.": {
        "ja": "翻訳プログラムは Vulkan で GPU を使います。Vulkan は NVIDIA に限りません。",
        "es": "El programa de traducción usa la GPU mediante Vulkan, que no se limita a NVIDIA.",
        "pt": "O programa de tradução usa a GPU por meio do Vulkan, que não se limita à NVIDIA.",
        "fr": "Le programme de traduction utilise la GPU via Vulkan, qui ne se limite pas à NVIDIA.",
        "de": "Das Übersetzungsprogramm nutzt die GPU über Vulkan, das nicht auf NVIDIA beschränkt ist.",
        "it": "Il programma di traduzione usa la GPU tramite Vulkan, che non è limitato a NVIDIA.",
        "nl": "Het vertaalprogramma gebruikt de GPU via Vulkan, dat niet tot NVIDIA beperkt is.",
        "pl": "Program tłumaczący używa GPU przez Vulkan, który nie ogranicza się do NVIDIA.",
        "ru": "Программа перевода использует GPU через Vulkan, который не ограничен NVIDIA.",
        "tr": "Çeviri programı GPU'yu Vulkan üzerinden kullanır; Vulkan NVIDIA ile sınırlı değildir.",
        "id": "Program penerjemah memakai GPU lewat Vulkan, yang tidak terbatas pada NVIDIA.",
        "vi": "Chương trình dịch dùng GPU qua Vulkan, vốn không chỉ dành cho NVIDIA.",
        "zh": "翻译程序通过 Vulkan 使用 GPU，Vulkan 不限于 NVIDIA。",
        "zh-tw": "翻譯程式透過 Vulkan 使用 GPU，Vulkan 不限於 NVIDIA。",
        "ko": "번역 프로그램은 Vulkan으로 GPU를 사용하며, Vulkan은 NVIDIA에 한정되지 않습니다.",
        "th": "โปรแกรมแปลใช้ GPU ผ่าน Vulkan ซึ่งไม่จำกัดเฉพาะ NVIDIA",
    },
    # (the window's own word: the region editor's Erase row, `drawn_lettering.ERASE_WORDS`)
    "Automatic": {
        "ja": "自動", "es": "Automático", "pt": "Automático", "fr": "Automatique", "de": "Automatisch",
        "it": "Automatico", "nl": "Automatisch", "pl": "Automatycznie", "ru": "Автоматически", "tr": "Otomatik",
        "id": "Otomatis", "vi": "Tự động", "zh": "自动", "zh-tw": "自動", "ko": "자동", "th": "อัตโนมัติ",
    },
}
