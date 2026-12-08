"""The lines `taslation gui` and `taslation read` say on macOS where the window's part cannot run there
(`cli._no_window_part`, `cli.macos_window_part_missing`): no desktop session of a person logged in at the Mac, or a
permission of Privacy & Security missing - each named as System Settings names it in that language. The placeholder
IMAGE is said as the line for another system says it in each language.

Machine-translated; no native review."""

TEXTS: dict[str, dict[str, str]] = {
    "Window capture on macOS needs the desktop of a person logged in at this Mac, not a login over the network; use `taslation translate IMAGE` here.": {
        "ja": "macOS でのウィンドウのキャプチャには、この Mac に直接ログインしている人のデスクトップが必要です（ネットワーク越しのログインでは使えません）。ここでは `taslation translate 画像` を使ってください。",
        "es": "En macOS, la captura de ventanas necesita el escritorio de una persona que haya iniciado sesión en este Mac, no una sesión por red; aquí usa `taslation translate IMAGEN`.",
        "pt": "No macOS, a captura de janelas exige a mesa de uma pessoa que tenha iniciado sessão neste Mac, não um acesso pela rede; aqui use `taslation translate IMAGEM`.",
        "fr": "Sous macOS, la capture de fenêtre nécessite le bureau d'une personne connectée sur ce Mac, pas une connexion par le réseau ; ici, utilisez `taslation translate IMAGE`.",
        "de": "Die Fensteraufnahme braucht unter macOS den Schreibtisch einer Person, die an diesem Mac angemeldet ist, keine Anmeldung über das Netzwerk; verwenden Sie hier `taslation translate BILD`.",
        "it": "Su macOS la cattura delle finestre richiede la scrivania di una persona che ha effettuato l'accesso su questo Mac, non un accesso via rete; qui usa `taslation translate IMMAGINE`.",
        "nl": "Vensteropname op macOS vereist het bureaublad van iemand die op deze Mac is ingelogd, geen login via het netwerk; gebruik hier `taslation translate AFBEELDING`.",
        "pl": "Przechwytywanie okna w macOS wymaga biurka osoby zalogowanej na tym Macu, a nie logowania przez sieć; tutaj użyj `taslation translate OBRAZ`.",
        "ru": "Для захвата окна в macOS нужен рабочий стол человека, вошедшего в систему на этом Mac, а не вход по сети; здесь используйте `taslation translate ИЗОБРАЖЕНИЕ`.",
        "tr": "macOS'ta pencere yakalama, bu Mac'te oturum açmış bir kişinin masaüstünü gerektirir, ağ üzerinden bir oturumu değil; burada `taslation translate GÖRÜNTÜ` kullanın.",
        "id": "Di macOS, penangkapan jendela memerlukan desktop orang yang masuk langsung di Mac ini, bukan masuk lewat jaringan; di sini gunakan `taslation translate GAMBAR`.",
        "vi": "Trên macOS, chụp cửa sổ cần màn hình của người đã đăng nhập trực tiếp trên máy Mac này, không phải đăng nhập qua mạng; ở đây hãy dùng `taslation translate ẢNH`.",
        "zh": "在 macOS 上，窗口捕获需要直接登录这台 Mac 的用户的桌面，而不是通过网络登录；此处请使用 `taslation translate 图片`。",
        "zh-tw": "在 macOS 上，視窗擷取需要直接登入這台 Mac 的使用者的桌面，而不是透過網路登入；此處請使用 `taslation translate 圖片`。",
        "ko": "macOS에서 창 캡처에는 이 Mac에 직접 로그인한 사람의 데스크톱이 필요하며, 네트워크를 통한 로그인으로는 안 됩니다. 여기서는 `taslation translate 이미지`를 사용하세요.",
        "th": "บน macOS การจับภาพหน้าต่างต้องใช้เดสก์ท็อปของผู้ที่เข้าสู่ระบบที่ Mac เครื่องนี้โดยตรง ไม่ใช่การเข้าสู่ระบบผ่านเครือข่าย ที่นี่ให้ใช้ `taslation translate รูปภาพ`",
    },
    "TASlation needs the Screen Recording permission: in System Settings, Privacy & Security, Screen & System Audio Recording, turn it on for the program TASlation runs in (Terminal, or Python), then start TASlation again.": {
        "ja": "TASlation には画面収録の許可が必要です。システム設定の「プライバシーとセキュリティ」→「画面収録とシステムオーディオ録音」で、TASlation を動かしているプログラム（ターミナル、または Python）をオンにしてから、TASlation をもう一度起動してください。",
        "es": "TASlation necesita el permiso de grabación de pantalla: en Ajustes del Sistema, Privacidad y seguridad, Grabación de pantalla y audio del sistema, actívalo para el programa en el que se ejecuta TASlation (Terminal o Python) y vuelve a iniciar TASlation.",
        "pt": "O TASlation precisa da permissão de gravação de tela: em Ajustes do Sistema, Privacidade e Segurança, Gravação de Tela e Áudio do Sistema, ative-a para o programa em que o TASlation roda (Terminal ou Python) e inicie o TASlation de novo.",
        "fr": "TASlation a besoin de l'autorisation d'enregistrement de l'écran : dans Réglages Système, Confidentialité et sécurité, Enregistrement de l'écran et de l'audio du système, activez-la pour le programme dans lequel TASlation s'exécute (Terminal ou Python), puis relancez TASlation.",
        "de": "TASlation braucht die Berechtigung zur Bildschirmaufnahme: Aktivieren Sie sie unter Systemeinstellungen, Datenschutz & Sicherheit, Bildschirm- & Systemaudioaufnahme für das Programm, in dem TASlation läuft (Terminal oder Python), und starten Sie TASlation dann neu.",
        "it": "TASlation richiede il permesso di registrazione dello schermo: in Impostazioni di Sistema, Privacy e sicurezza, Registrazione schermo e audio di sistema, attivalo per il programma in cui gira TASlation (Terminale o Python), poi avvia di nuovo TASlation.",
        "nl": "TASlation heeft de toestemming voor schermopname nodig: zet die in Systeeminstellingen, Privacy en beveiliging, Scherm- en systeemaudio-opname aan voor het programma waarin TASlation draait (Terminal of Python) en start TASlation daarna opnieuw.",
        "pl": "TASlation potrzebuje uprawnienia do nagrywania ekranu: w Ustawieniach systemowych, Prywatność i ochrona, Nagrywanie ekranu i dźwięku systemowego włącz je dla programu, w którym działa TASlation (Terminal lub Python), a potem uruchom TASlation ponownie.",
        "ru": "TASlation нужно разрешение на запись экрана: в Системных настройках, «Конфиденциальность и безопасность», «Запись экрана и системного аудио» включите его для программы, в которой работает TASlation (Терминал или Python), затем снова запустите TASlation.",
        "tr": "TASlation'ın ekran kaydı iznine ihtiyacı var: Sistem Ayarları, Gizlilik ve Güvenlik, Ekran ve Sistem Sesi Kaydı bölümünde TASlation'ın çalıştığı program (Terminal veya Python) için açın, sonra TASlation'ı yeniden başlatın.",
        "id": "TASlation memerlukan izin perekaman layar: di Pengaturan Sistem, Privasi & Keamanan, Perekaman Layar & Audio Sistem, aktifkan untuk program tempat TASlation berjalan (Terminal atau Python), lalu jalankan TASlation lagi.",
        "vi": "TASlation cần quyền ghi màn hình: trong Cài đặt hệ thống, Quyền riêng tư & Bảo mật, Ghi màn hình & âm thanh hệ thống, hãy bật quyền này cho chương trình chạy TASlation (Terminal hoặc Python), rồi khởi động lại TASlation.",
        "zh": "TASlation 需要屏幕录制权限：在“系统设置”的“隐私与安全性”→“录屏与系统录音”中，为运行 TASlation 的程序（终端或 Python）打开它，然后重新启动 TASlation。",
        "zh-tw": "TASlation 需要螢幕錄製權限：在「系統設定」的「隱私權與安全性」→「螢幕與系統錄音」中，為執行 TASlation 的程式（終端機或 Python）開啟它，然後重新啟動 TASlation。",
        "ko": "TASlation에는 화면 기록 권한이 필요합니다. 시스템 설정의 개인정보 보호 및 보안 > 화면 및 시스템 오디오 녹음에서 TASlation이 실행되는 프로그램(터미널 또는 Python)에 대해 켠 다음 TASlation을 다시 시작하세요.",
        "th": "TASlation ต้องใช้สิทธิ์การบันทึกหน้าจอ: ในการตั้งค่าระบบ > ความเป็นส่วนตัวและความปลอดภัย > การบันทึกหน้าจอและเสียงระบบ ให้เปิดสิทธิ์นี้สำหรับโปรแกรมที่ใช้รัน TASlation (Terminal หรือ Python) แล้วเริ่ม TASlation ใหม่",
    },
    "TASlation needs the Accessibility permission: in System Settings, Privacy & Security, Accessibility, turn it on for the program TASlation runs in (Terminal, or Python), then start TASlation again.": {
        "ja": "TASlation にはアクセシビリティの許可が必要です。システム設定の「プライバシーとセキュリティ」→「アクセシビリティ」で、TASlation を動かしているプログラム（ターミナル、または Python）をオンにしてから、TASlation をもう一度起動してください。",
        "es": "TASlation necesita el permiso de accesibilidad: en Ajustes del Sistema, Privacidad y seguridad, Accesibilidad, actívalo para el programa en el que se ejecuta TASlation (Terminal o Python) y vuelve a iniciar TASlation.",
        "pt": "O TASlation precisa da permissão de acessibilidade: em Ajustes do Sistema, Privacidade e Segurança, Acessibilidade, ative-a para o programa em que o TASlation roda (Terminal ou Python) e inicie o TASlation de novo.",
        "fr": "TASlation a besoin de l'autorisation d'accessibilité : dans Réglages Système, Confidentialité et sécurité, Accessibilité, activez-la pour le programme dans lequel TASlation s'exécute (Terminal ou Python), puis relancez TASlation.",
        "de": "TASlation braucht die Berechtigung für Bedienungshilfen: Aktivieren Sie sie unter Systemeinstellungen, Datenschutz & Sicherheit, Bedienungshilfen für das Programm, in dem TASlation läuft (Terminal oder Python), und starten Sie TASlation dann neu.",
        "it": "TASlation richiede il permesso di accessibilità: in Impostazioni di Sistema, Privacy e sicurezza, Accessibilità, attivalo per il programma in cui gira TASlation (Terminale o Python), poi avvia di nuovo TASlation.",
        "nl": "TASlation heeft de toestemming voor toegankelijkheid nodig: zet die in Systeeminstellingen, Privacy en beveiliging, Toegankelijkheid aan voor het programma waarin TASlation draait (Terminal of Python) en start TASlation daarna opnieuw.",
        "pl": "TASlation potrzebuje uprawnienia dostępności: w Ustawieniach systemowych, Prywatność i ochrona, Dostępność włącz je dla programu, w którym działa TASlation (Terminal lub Python), a potem uruchom TASlation ponownie.",
        "ru": "TASlation нужно разрешение универсального доступа: в Системных настройках, «Конфиденциальность и безопасность», «Универсальный доступ» включите его для программы, в которой работает TASlation (Терминал или Python), затем снова запустите TASlation.",
        "tr": "TASlation'ın erişilebilirlik iznine ihtiyacı var: Sistem Ayarları, Gizlilik ve Güvenlik, Erişilebilirlik bölümünde TASlation'ın çalıştığı program (Terminal veya Python) için açın, sonra TASlation'ı yeniden başlatın.",
        "id": "TASlation memerlukan izin aksesibilitas: di Pengaturan Sistem, Privasi & Keamanan, Aksesibilitas, aktifkan untuk program tempat TASlation berjalan (Terminal atau Python), lalu jalankan TASlation lagi.",
        "vi": "TASlation cần quyền trợ năng: trong Cài đặt hệ thống, Quyền riêng tư & Bảo mật, Trợ năng, hãy bật quyền này cho chương trình chạy TASlation (Terminal hoặc Python), rồi khởi động lại TASlation.",
        "zh": "TASlation 需要辅助功能权限：在“系统设置”的“隐私与安全性”→“辅助功能”中，为运行 TASlation 的程序（终端或 Python）打开它，然后重新启动 TASlation。",
        "zh-tw": "TASlation 需要輔助使用權限：在「系統設定」的「隱私權與安全性」→「輔助使用」中，為執行 TASlation 的程式（終端機或 Python）開啟它，然後重新啟動 TASlation。",
        "ko": "TASlation에는 손쉬운 사용 권한이 필요합니다. 시스템 설정의 개인정보 보호 및 보안 > 손쉬운 사용에서 TASlation이 실행되는 프로그램(터미널 또는 Python)에 대해 켠 다음 TASlation을 다시 시작하세요.",
        "th": "TASlation ต้องใช้สิทธิ์การช่วยการเข้าถึง: ในการตั้งค่าระบบ > ความเป็นส่วนตัวและความปลอดภัย > การช่วยการเข้าถึง ให้เปิดสิทธิ์นี้สำหรับโปรแกรมที่ใช้รัน TASlation (Terminal หรือ Python) แล้วเริ่ม TASlation ใหม่",
    },
}
