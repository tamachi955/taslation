"""The window's strings for the dialog when the translation program could not use the graphics card for a matter of the
graphics driver (`ui.dialogs.gpu_driver`: a driver older than the program's CUDA build, `llama_server.driver_fault`):
what happened, the installed driver's version, what to do (update the NVIDIA graphics driver with the NVIDIA app or
from NVIDIA's driver download page - words only -, then start TASlation again; for the Vulkan build's words, update
the graphics card's driver from the card's maker; the System page's group says the same advice,
`devices.engine_rows`), that translation runs on the processor meanwhile, the engine's reason line and the
button Continue on the processor (Quit is the start's dialog's: `gpu_start.py`). The words are the ones of the rest of
the window: the translation program, the graphics card (ja 「グラフィックボード」), the graphics driver (ja
「グラフィックドライバー」), the processor (ja 「CPU」).

Machine-translated; no native review."""

TEXTS: dict[str, dict[str, str]] = {
    "The graphics card could not be used for translation with the graphics driver installed.": {
        "ja": "インストールされているグラフィックドライバーでは、翻訳にグラフィックボードを使えませんでした。",
        "es": "No se pudo usar la tarjeta gráfica para traducir con el controlador gráfico instalado.",
        "pt": "Não foi possível usar a placa de vídeo para a tradução com o driver gráfico instalado.",
        "fr": "La carte graphique n'a pas pu être utilisée pour la traduction avec le pilote graphique installé.",
        "de": "Die Grafikkarte konnte mit dem installierten Grafiktreiber nicht für die Übersetzung genutzt werden.",
        "it": "Non è stato possibile usare la scheda grafica per la traduzione con il driver grafico installato.",
        "nl": "De videokaart kon met het geïnstalleerde grafische stuurprogramma niet voor de vertaling worden gebruikt.",
        "pl": "Nie udało się użyć karty graficznej do tłumaczenia z zainstalowanym sterownikiem graficznym.",
        "ru": "С установленным графическим драйвером не удалось использовать видеокарту для перевода.",
        "tr": "Yüklü grafik sürücüsüyle ekran kartı çeviri için kullanılamadı.",
        "id": "Kartu grafis tidak dapat dipakai untuk terjemahan dengan driver grafis yang terpasang.",
        "vi": "Không dùng được card đồ họa để dịch với trình điều khiển đồ họa đang cài.",
        "zh": "使用已安装的显卡驱动时，无法用显卡进行翻译。",
        "zh-tw": "使用已安裝的顯示卡驅動程式時，無法用顯示卡進行翻譯。",
        "ko": "설치된 그래픽 드라이버로는 그래픽 카드를 번역에 사용할 수 없었습니다.",
        "th": "ใช้การ์ดจอเพื่อแปลกับไดรเวอร์การ์ดจอที่ติดตั้งอยู่ไม่ได้",
    },
    "Installed graphics driver: version {version}.": {
        "ja": "インストールされているグラフィックドライバーのバージョン: {version}",
        "es": "Controlador gráfico instalado: versión {version}.",
        "pt": "Driver gráfico instalado: versão {version}.",
        "fr": "Pilote graphique installé : version {version}.",
        "de": "Installierter Grafiktreiber: Version {version}.",
        "it": "Driver grafico installato: versione {version}.",
        "nl": "Geïnstalleerd grafisch stuurprogramma: versie {version}.",
        "pl": "Zainstalowany sterownik graficzny: wersja {version}.",
        "ru": "Установленный графический драйвер: версия {version}.",
        "tr": "Yüklü grafik sürücüsü: sürüm {version}.",
        "id": "Driver grafis terpasang: versi {version}.",
        "vi": "Trình điều khiển đồ họa đang cài: phiên bản {version}.",
        "zh": "已安装的显卡驱动：版本 {version}。",
        "zh-tw": "已安裝的顯示卡驅動程式：版本 {version}。",
        "ko": "설치된 그래픽 드라이버: 버전 {version}.",
        "th": "ไดรเวอร์การ์ดจอที่ติดตั้งอยู่: เวอร์ชัน {version}",
    },
    "Update the NVIDIA graphics driver, with the NVIDIA app or from NVIDIA's driver download page, then start TASlation again.": {
        "ja": "NVIDIA アプリ、または NVIDIA のドライバーダウンロードページから NVIDIA のグラフィックドライバーを更新し、TASlation を起動し直してください。",
        "es": "Actualice el controlador gráfico de NVIDIA, con la aplicación NVIDIA o desde la página de descarga de controladores de NVIDIA, y luego vuelva a iniciar TASlation.",
        "pt": "Atualize o driver gráfico da NVIDIA, pelo aplicativo NVIDIA ou pela página de download de drivers da NVIDIA, e depois inicie o TASlation de novo.",
        "fr": "Mettez à jour le pilote graphique NVIDIA, avec l'application NVIDIA ou depuis la page de téléchargement des pilotes NVIDIA, puis redémarrez TASlation.",
        "de": "Aktualisieren Sie den NVIDIA-Grafiktreiber über die NVIDIA-App oder die Treiber-Downloadseite von NVIDIA und starten Sie TASlation dann neu.",
        "it": "Aggiorna il driver grafico NVIDIA con l'app NVIDIA o dalla pagina di download dei driver NVIDIA, poi riavvia TASlation.",
        "nl": "Werk het grafische stuurprogramma van NVIDIA bij via de NVIDIA-app of de downloadpagina voor stuurprogramma's van NVIDIA, en start TASlation daarna opnieuw.",
        "pl": "Zaktualizuj sterownik graficzny NVIDIA w aplikacji NVIDIA lub ze strony pobierania sterowników NVIDIA, a potem uruchom TASlation ponownie.",
        "ru": "Обновите графический драйвер NVIDIA через приложение NVIDIA или со страницы загрузки драйверов NVIDIA, затем снова запустите TASlation.",
        "tr": "NVIDIA grafik sürücüsünü NVIDIA uygulamasıyla ya da NVIDIA'nın sürücü indirme sayfasından güncelleyin, ardından TASlation'ı yeniden başlatın.",
        "id": "Perbarui driver grafis NVIDIA lewat aplikasi NVIDIA atau dari halaman unduhan driver NVIDIA, lalu jalankan TASlation lagi.",
        "vi": "Hãy cập nhật trình điều khiển đồ họa NVIDIA bằng ứng dụng NVIDIA hoặc từ trang tải trình điều khiển của NVIDIA, rồi khởi động lại TASlation.",
        "zh": "请通过 NVIDIA App 或 NVIDIA 驱动程序下载页面更新 NVIDIA 显卡驱动，然后重新启动 TASlation。",
        "zh-tw": "請透過 NVIDIA App 或 NVIDIA 驅動程式下載頁面更新 NVIDIA 顯示卡驅動程式，然後重新啟動 TASlation。",
        "ko": "NVIDIA 앱이나 NVIDIA 드라이버 다운로드 페이지에서 NVIDIA 그래픽 드라이버를 업데이트한 뒤 TASlation을 다시 시작하세요.",
        "th": "อัปเดตไดรเวอร์การ์ดจอ NVIDIA ผ่านแอป NVIDIA หรือจากหน้าดาวน์โหลดไดรเวอร์ของ NVIDIA แล้วเปิด TASlation ใหม่",
    },
    # (the Vulkan build's driver matter: a graphics card of any maker)
    "Update the graphics driver of your graphics card from the card's maker, then start TASlation again.": {
        "ja": "グラフィックボードのメーカーからグラフィックドライバーを更新し、TASlation を起動し直してください。",
        "es": "Actualice el controlador gráfico de su tarjeta gráfica desde el fabricante de la tarjeta y luego vuelva a "
              "iniciar TASlation.",
        "pt": "Atualize o driver gráfico da sua placa de vídeo pelo fabricante da placa e depois inicie o TASlation de "
              "novo.",
        "fr": "Mettez à jour le pilote graphique de votre carte graphique auprès du fabricant de la carte, puis "
              "redémarrez TASlation.",
        "de": "Aktualisieren Sie den Grafiktreiber Ihrer Grafikkarte über den Hersteller der Karte und starten Sie "
              "TASlation dann neu.",
        "it": "Aggiorna il driver grafico della tua scheda grafica dal produttore della scheda, poi riavvia TASlation.",
        "nl": "Werk het grafische stuurprogramma van uw videokaart bij via de fabrikant van de kaart, en start "
              "TASlation daarna opnieuw.",
        "pl": "Zaktualizuj sterownik graficzny karty graficznej u producenta karty, a potem uruchom TASlation ponownie.",
        "ru": "Обновите графический драйвер видеокарты у её производителя, затем снова запустите TASlation.",
        "tr": "Ekran kartınızın grafik sürücüsünü kartın üreticisinden güncelleyin, ardından TASlation'ı yeniden "
              "başlatın.",
        "id": "Perbarui driver grafis kartu grafis Anda dari pembuat kartu tersebut, lalu jalankan TASlation lagi.",
        "vi": "Hãy cập nhật trình điều khiển đồ họa của card đồ họa từ nhà sản xuất card, rồi khởi động lại TASlation.",
        "zh": "请从显卡制造商处更新显卡驱动，然后重新启动 TASlation。",
        "zh-tw": "請從顯示卡製造商更新顯示卡驅動程式，然後重新啟動 TASlation。",
        "ko": "그래픽 카드 제조사에서 그래픽 드라이버를 업데이트한 뒤 TASlation을 다시 시작하세요.",
        "th": "อัปเดตไดรเวอร์การ์ดจอจากผู้ผลิตการ์ดจอ แล้วเปิด TASlation ใหม่",
    },
    "Until then, translation runs on the processor, which is slower.": {
        "ja": "それまでは翻訳を CPU で行うため、時間がかかります。",
        "es": "Hasta entonces, la traducción se ejecuta en el procesador, que es más lento.",
        "pt": "Até lá, a tradução roda no processador, o que é mais lento.",
        "fr": "D'ici là, la traduction tourne sur le processeur, ce qui est plus lent.",
        "de": "Bis dahin läuft die Übersetzung auf dem Prozessor, was langsamer ist.",
        "it": "Fino ad allora la traduzione funziona sul processore, che è più lento.",
        "nl": "Tot dan draait de vertaling op de processor, wat trager is.",
        "pl": "Do tego czasu tłumaczenie działa na procesorze, co jest wolniejsze.",
        "ru": "До тех пор перевод выполняется на процессоре, а это медленнее.",
        "tr": "O zamana kadar çeviri işlemcide çalışır; bu daha yavaştır.",
        "id": "Sampai saat itu, terjemahan berjalan di prosesor, yang lebih lambat.",
        "vi": "Cho đến lúc đó, việc dịch chạy trên bộ xử lý và chậm hơn.",
        "zh": "在此之前，翻译在处理器上运行，速度较慢。",
        "zh-tw": "在此之前，翻譯在處理器上執行，速度較慢。",
        "ko": "그때까지 번역은 프로세서에서 실행되며 더 느립니다.",
        "th": "ระหว่างนี้ การแปลจะทำงานบนโปรเซสเซอร์ ซึ่งช้ากว่า",
    },
    "Details: {reason}": {
        "ja": "詳細: {reason}", "es": "Detalles: {reason}", "pt": "Detalhes: {reason}", "fr": "Détails : {reason}",
        "de": "Details: {reason}", "it": "Dettagli: {reason}", "nl": "Details: {reason}", "pl": "Szczegóły: {reason}",
        "ru": "Подробности: {reason}", "tr": "Ayrıntılar: {reason}", "id": "Rincian: {reason}", "vi": "Chi tiết: {reason}",
        "zh": "详细信息：{reason}", "zh-tw": "詳細資訊：{reason}", "ko": "자세한 내용: {reason}", "th": "รายละเอียด: {reason}",
    },
    "Continue on the processor": {
        "ja": "CPU で続ける", "es": "Continuar en el procesador", "pt": "Continuar no processador",
        "fr": "Continuer sur le processeur", "de": "Auf dem Prozessor weiter", "it": "Continua sul processore",
        "nl": "Doorgaan op de processor", "pl": "Kontynuuj na procesorze", "ru": "Продолжить на процессоре",
        "tr": "İşlemcide devam et", "id": "Lanjutkan di prosesor", "vi": "Tiếp tục trên bộ xử lý",
        "zh": "在处理器上继续", "zh-tw": "在處理器上繼續", "ko": "프로세서로 계속", "th": "ทำต่อบนโปรเซสเซอร์",
    },
}
