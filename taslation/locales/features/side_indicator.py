"""The window's strings for the indicator beside the page (`ui.side`, `ui.side_model`, `ui.side_view`): its hover text
(the summary, a screen, a run of the narrow bar), the right pane's stack of the pages in play (`ui.seethrough`) and the
Reader's status slot (`ui.status_slot`); its row in the Settings dialog is in `settings_dialog`. The viewer is named
as the window's other strings name it (ja ビューア, de Viewer, pl czytnik, zh 查看器, zh-tw 檢視器, th โปรแกรมอ่าน); a
page is counted as the window counts it (ja 「ページ目」, ko 「페이지」).

Machine-translated; no native review."""

TEXTS: dict[str, dict[str, str]] = {
    # ------------------------------------------------------------------ the stack of the pages in play (the right pane)
    # a card's word by its state ("done" is the page strip's), and the row's words: the pages behind by their states
    "working": {
        "ja": "処理中", "es": "en curso", "pt": "em andamento", "fr": "en cours", "de": "in Arbeit", "it": "in corso",
        "nl": "bezig", "pl": "w toku", "ru": "в работе", "tr": "işleniyor", "id": "dikerjakan", "vi": "đang xử lý",
        "zh": "处理中", "zh-tw": "處理中", "ko": "처리 중", "th": "กำลังทำ",
    },
    "finishing": {
        "ja": "仕上げ中", "es": "finalizando", "pt": "finalizando", "fr": "finalisation", "de": "wird abgeschlossen",
        "it": "in chiusura", "nl": "afronden", "pl": "kończenie", "ru": "завершение", "tr": "tamamlanıyor",
        "id": "menyelesaikan", "vi": "đang hoàn tất", "zh": "收尾中", "zh-tw": "收尾中", "ko": "마무리 중",
        "th": "กำลังเก็บงาน",
    },
    "paused": {
        "ja": "一時停止", "es": "en pausa", "pt": "em pausa", "fr": "en pause", "de": "pausiert", "it": "in pausa",
        "nl": "gepauzeerd", "pl": "wstrzymane", "ru": "на паузе", "tr": "duraklatıldı", "id": "dijeda",
        "vi": "tạm dừng", "zh": "已暂停", "zh-tw": "已暫停", "ko": "일시 정지", "th": "หยุดชั่วคราว",
    },
    "not done": {
        "ja": "未完了", "es": "sin terminar", "pt": "não concluído", "fr": "non terminé", "de": "nicht fertig",
        "it": "non finito", "nl": "niet klaar", "pl": "niegotowe", "ru": "не готово", "tr": "bitmedi",
        "id": "belum selesai", "vi": "chưa xong", "zh": "未完成", "zh-tw": "未完成", "ko": "미완료", "th": "ยังไม่เสร็จ",
    },
    "{n} working": {
        "ja": "処理中 {n}", "es": "en curso: {n}", "pt": "em andamento: {n}", "fr": "en cours : {n}",
        "de": "{n} in Arbeit", "it": "in corso: {n}", "nl": "{n} bezig", "pl": "w toku: {n}", "ru": "в работе: {n}",
        "tr": "{n} işleniyor", "id": "{n} dikerjakan", "vi": "{n} đang xử lý", "zh": "处理中 {n}",
        "zh-tw": "處理中 {n}", "ko": "처리 중 {n}", "th": "กำลังทำ {n}",
    },
    "{n} paused": {
        "ja": "一時停止 {n}", "es": "en pausa: {n}", "pt": "em pausa: {n}", "fr": "en pause : {n}",
        "de": "{n} pausiert", "it": "in pausa: {n}", "nl": "{n} gepauzeerd", "pl": "wstrzymane: {n}",
        "ru": "на паузе: {n}", "tr": "{n} duraklatıldı", "id": "{n} dijeda", "vi": "{n} tạm dừng",
        "zh": "已暂停 {n}", "zh-tw": "已暫停 {n}", "ko": "일시 정지 {n}", "th": "หยุดชั่วคราว {n}",
    },
    "{n} done": {
        "ja": "完了 {n}", "es": "terminadas: {n}", "pt": "concluídas: {n}", "fr": "terminées : {n}",
        "de": "{n} fertig", "it": "finite: {n}", "nl": "{n} klaar", "pl": "gotowe: {n}", "ru": "готово: {n}",
        "tr": "{n} bitti", "id": "{n} selesai", "vi": "{n} xong", "zh": "完成 {n}", "zh-tw": "完成 {n}",
        "ko": "완료 {n}", "th": "เสร็จแล้ว {n}",
    },
    "{n} not done": {
        "ja": "未完了 {n}", "es": "sin terminar: {n}", "pt": "não concluídas: {n}", "fr": "non terminées : {n}",
        "de": "{n} nicht fertig", "it": "non finite: {n}", "nl": "{n} niet klaar", "pl": "niegotowe: {n}",
        "ru": "не готово: {n}", "tr": "{n} bitmedi", "id": "{n} belum selesai", "vi": "{n} chưa xong",
        "zh": "未完成 {n}", "zh-tw": "未完成 {n}", "ko": "미완료 {n}", "th": "ยังไม่เสร็จ {n}",
    },
    "{n} line(s) to go": {
        "ja": "残り {n} 行", "es": "quedan {n} línea(s)", "pt": "faltam {n} linha(s)", "fr": "encore {n} ligne(s)",
        "de": "noch {n} Zeile(n)", "it": "restano {n} riga/e", "nl": "nog {n} regel(s)",
        "pl": "zostało wierszy: {n}", "ru": "осталось строк: {n}", "tr": "{n} satır kaldı", "id": "tinggal {n} baris",
        "vi": "còn {n} dòng", "zh": "还剩 {n} 行", "zh-tw": "還剩 {n} 行", "ko": "{n}줄 남음", "th": "เหลือ {n} บรรทัด",
    },
    "{n} turned too fast to catch: turn back to them in the viewer to have them read.": {
        "ja": "{n} ページはめくるのが速すぎて取り込めませんでした。ビューアでそのページに戻ると読み取ります。",
        "es": "{n} se pasaron demasiado rápido para captarlas: vuelve a ellas en el visor para que se lean.",
        "pt": "{n} foram viradas rápido demais para serem captadas: volte a elas no visualizador para que sejam lidas.",
        "fr": "{n} page(s) tournée(s) trop vite pour être prise(s) : revenez-y dans la visionneuse pour qu'elles soient lues.",
        "de": "{n} zu schnell umgeblättert, um sie zu erfassen: blättern Sie im Viewer dorthin zurück, damit sie gelesen werden.",
        "it": "{n} girata/e troppo in fretta per essere presa/e: torna a quelle pagine nel visualizzatore per farle leggere.",
        "nl": "{n} te snel omgeslagen om vast te leggen: ga in de viewer terug naar die pagina's om ze te laten lezen.",
        "pl": "Stron przewróconych zbyt szybko, by je uchwycić: {n}. Wróć do nich w czytniku, aby zostały odczytane.",
        "ru": "Перелистано слишком быстро, чтобы снять: {n}. Вернитесь к этим страницам в просмотрщике, чтобы их прочитали.",
        "tr": "{n} sayfa yakalanamayacak kadar hızlı çevrildi: okunmaları için görüntüleyicide onlara geri dönün.",
        "id": "{n} dibalik terlalu cepat untuk ditangkap: kembali ke halaman itu di penampil agar dibaca.",
        "vi": "{n} trang được lật quá nhanh nên chưa chụp được: hãy quay lại các trang đó trong trình xem để đọc.",
        "zh": "{n} 页翻得太快，未能截取：在查看器中翻回这些页面即可读取。",
        "zh-tw": "{n} 頁翻得太快，未能擷取：在檢視器中翻回這些頁面即可讀取。",
        "ko": "{n}페이지는 너무 빨리 넘겨 담지 못했습니다. 뷰어에서 그 페이지로 돌아가면 읽습니다.",
        "th": "{n} หน้าพลิกเร็วเกินกว่าจะจับภาพได้: ย้อนกลับไปที่หน้านั้นในโปรแกรมอ่านเพื่อให้อ่าน",
    },
    "Loading the model...": {
        "ja": "モデルを読み込んでいます...", "es": "Cargando el modelo...", "pt": "Carregando o modelo...",
        "fr": "Chargement du modèle...", "de": "Modell wird geladen...", "it": "Caricamento del modello...",
        "nl": "Model wordt geladen...", "pl": "Wczytywanie modelu...", "ru": "Загрузка модели...", "tr": "Model yükleniyor...",
        "id": "Memuat model...", "vi": "Đang tải mô hình...", "zh": "正在加载模型...", "zh-tw": "正在載入模型...",
        "ko": "모델을 불러오는 중...", "th": "กำลังโหลดโมเดล...",
    },
    "Reading the page...": {
        "ja": "ページを読み取っています...", "es": "Leyendo la página...", "pt": "Lendo a página...", "fr": "Lecture de la page...",
        "de": "Seite wird gelesen...", "it": "Lettura della pagina...", "nl": "Pagina wordt gelezen...",
        "pl": "Odczytywanie strony...", "ru": "Чтение страницы...", "tr": "Sayfa okunuyor...", "id": "Membaca halaman...",
        "vi": "Đang đọc trang...", "zh": "正在读取页面...", "zh-tw": "正在讀取頁面...", "ko": "페이지를 읽는 중...",
        "th": "กำลังอ่านหน้า...",
    },
    "This page could not be translated. Translate tries again.": {
        "ja": "このページを翻訳できませんでした。「翻訳」でもう一度試します。",
        "es": "No se pudo traducir esta página. Traducir lo intenta de nuevo.",
        "pt": "Não foi possível traduzir esta página. Traduzir tenta de novo.",
        "fr": "Cette page n'a pas pu être traduite. Traduire réessaie.",
        "de": "Diese Seite konnte nicht übersetzt werden. Übersetzen versucht es erneut.",
        "it": "Non è stato possibile tradurre questa pagina. Traduci riprova.",
        "nl": "Deze pagina kon niet worden vertaald. Vertalen probeert het opnieuw.",
        "pl": "Nie udało się przetłumaczyć tej strony. Przetłumacz próbuje ponownie.",
        "ru": "Не удалось перевести эту страницу. «Перевести» пробует снова.",
        "tr": "Bu sayfa çevrilemedi. Çevir yeniden dener.",
        "id": "Halaman ini tidak dapat diterjemahkan. Terjemahkan mencoba lagi.",
        "vi": "Không dịch được trang này. Dịch sẽ thử lại.",
        "zh": "无法翻译此页。按“翻译”重试。",
        "zh-tw": "無法翻譯此頁。按「翻譯」重試。",
        "ko": "이 페이지를 번역하지 못했습니다. 번역으로 다시 시도합니다.",
        "th": "แปลหน้านี้ไม่ได้ กด แปล เพื่อลองอีกครั้ง",
    },
    "Nothing to read on this page.": {
        "ja": "このページには読み取るものがありません。", "es": "No hay nada que leer en esta página.",
        "pt": "Não há nada para ler nesta página.", "fr": "Rien à lire sur cette page.",
        "de": "Auf dieser Seite gibt es nichts zu lesen.", "it": "Niente da leggere in questa pagina.",
        "nl": "Niets te lezen op deze pagina.", "pl": "Na tej stronie nie ma nic do odczytania.",
        "ru": "На этой странице нечего читать.", "tr": "Bu sayfada okunacak bir şey yok.",
        "id": "Tidak ada yang perlu dibaca di halaman ini.", "vi": "Trang này không có gì để đọc.",
        "zh": "此页没有可读取的内容。", "zh-tw": "此頁沒有可讀取的內容。", "ko": "이 페이지에는 읽을 것이 없습니다.",
        "th": "ไม่มีอะไรให้อ่านในหน้านี้",
    },
}
