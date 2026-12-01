"""The window's strings for the translation engine TASlation starts (`taslation.llama_server`): the status line while
it starts again (Start translator again: `ui.jobs.restart_translator`), and the help's paragraph on its end; what comes
of a start is a message of `taslation.messages`. (They were the strings of Ollama started by TASlation, and the
paragraph lost its sentence on a translation program the reader started: TASlation starts its own.)

Machine-translated; no native review."""

from __future__ import annotations

TEXTS: dict[str, dict[str, str]] = {
    "Starting the translation program...": {
        "ja": "翻訳プログラムを起動しています...",
        "es": "Iniciando el programa de traducción...",
        "pt": "Iniciando o programa de tradução...",
        "fr": "Démarrage du programme de traduction...",
        "de": "Das Übersetzungsprogramm wird gestartet...",
        "it": "Avvio del programma di traduzione...",
        "nl": "Het vertaalprogramma wordt gestart...",
        "pl": "Uruchamianie programu tłumaczącego...",
        "ru": "Запуск программы перевода...",
        "tr": "Çeviri programı başlatılıyor...",
        "id": "Menjalankan program penerjemah...",
        "vi": "Đang khởi động chương trình dịch...",
        "zh": "正在启动翻译程序...",
        "zh-tw": "正在啟動翻譯程式...",
        "ko": "번역 프로그램을 시작하는 중...",
        "th": "กำลังเริ่มโปรแกรมแปล...",
    },
    "When you close TASlation, it stops the translation program it started, unless another program is using it.": {
        "ja": "TASlation を閉じると、TASlation が起動した翻訳プログラムも止まります。ただし、ほかのプログラムが使っているときは止めません。",
        "es": "Al cerrar TASlation, se detiene el programa de traducción que inició, salvo que otro programa lo esté usando.",
        "pt": "Ao fechar o TASlation, ele para o programa de tradução que iniciou, a menos que outro programa o esteja usando.",
        "fr": "Quand vous fermez TASlation, il arrête le programme de traduction qu'il a démarré, sauf si un autre programme l'utilise.",
        "de": "Wenn Sie TASlation schließen, beendet es das Übersetzungsprogramm, das es gestartet hat, außer ein anderes Programm nutzt es.",
        "it": "Quando chiudi TASlation, il programma di traduzione che ha avviato si ferma, a meno che un altro programma lo stia usando.",
        "nl": "Als u TASlation sluit, stopt het het vertaalprogramma dat het heeft gestart, tenzij een ander programma het gebruikt.",
        "pl": "Po zamknięciu TASlation zatrzymuje uruchomiony przez siebie program tłumaczący, chyba że używa go inny program.",
        "ru": "Когда вы закрываете TASlation, он останавливает запущенную им программу перевода, если ею не пользуется другая программа.",
        "tr": "TASlation'ı kapattığınızda, başka bir program kullanmıyorsa başlattığı çeviri programını da durdurur.",
        "id": "Saat Anda menutup TASlation, program penerjemah yang dijalankannya ikut dihentikan, kecuali sedang dipakai program lain.",
        "vi": "Khi bạn đóng TASlation, nó sẽ dừng chương trình dịch mà nó đã khởi động, trừ khi một chương trình khác đang dùng.",
        "zh": "关闭 TASlation 时，它会停止自己启动的翻译程序，除非另一个程序正在使用它。",
        "zh-tw": "關閉 TASlation 時，它會停止自己啟動的翻譯程式，除非另一個程式正在使用它。",
        "ko": "TASlation을 닫으면 TASlation이 시작한 번역 프로그램도 멈춥니다. 다른 프로그램이 사용 중이면 멈추지 않습니다.",
        "th": "เมื่อปิด TASlation โปรแกรมแปลที่ TASlation เริ่มไว้จะหยุดด้วย เว้นแต่มีโปรแกรมอื่นใช้อยู่",
    },
}
