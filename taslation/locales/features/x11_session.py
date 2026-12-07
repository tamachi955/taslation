"""The line `taslation gui` and `taslation read` say on Linux and the BSDs outside an X11 session - a Wayland one, or
none - instead of starting the window's part (`cli._no_window_part`, `osys.display_session`). The placeholder IMAGE
is said as the line for another system says it in each language.

Machine-translated; no native review."""

TEXTS: dict[str, dict[str, str]] = {
    "Window capture needs an X11 (Xorg) desktop session here: under Wayland one program cannot follow another's window. Log in with an X11 session, or use `taslation translate IMAGE`.": {
        "ja": "ここでのウィンドウのキャプチャには X11（Xorg）のデスクトップセッションが必要です。Wayland では、あるプログラムが別のプログラムのウィンドウを追うことができません。X11 のセッションでログインするか、`taslation translate 画像` を使ってください。",
        "es": "Aquí la captura de ventanas necesita una sesión de escritorio X11 (Xorg): con Wayland un programa no puede seguir la ventana de otro. Inicia sesión con X11 o usa `taslation translate IMAGEN`.",
        "pt": "Aqui a captura de janelas exige uma sessão de área de trabalho X11 (Xorg): no Wayland um programa não pode acompanhar a janela de outro. Entre em uma sessão X11 ou use `taslation translate IMAGEM`.",
        "fr": "Ici, la capture de fenêtre nécessite une session de bureau X11 (Xorg) : sous Wayland, un programme ne peut pas suivre la fenêtre d'un autre. Ouvrez une session X11 ou utilisez `taslation translate IMAGE`.",
        "de": "Die Fensteraufnahme braucht hier eine X11-Desktopsitzung (Xorg): Unter Wayland kann ein Programm dem Fenster eines anderen nicht folgen. Melden Sie sich mit einer X11-Sitzung an oder verwenden Sie `taslation translate BILD`.",
        "it": "Qui la cattura delle finestre richiede una sessione desktop X11 (Xorg): con Wayland un programma non può seguire la finestra di un altro. Accedi con una sessione X11 oppure usa `taslation translate IMMAGINE`.",
        "nl": "Vensteropname vereist hier een X11-bureaubladsessie (Xorg): onder Wayland kan een programma het venster van een ander niet volgen. Meld je aan met een X11-sessie of gebruik `taslation translate AFBEELDING`.",
        "pl": "Przechwytywanie okna wymaga tu sesji pulpitu X11 (Xorg): w Waylandzie program nie może śledzić okna innego programu. Zaloguj się do sesji X11 albo użyj `taslation translate OBRAZ`.",
        "ru": "Здесь для захвата окна нужен сеанс рабочего стола X11 (Xorg): в Wayland одна программа не может следить за окном другой. Войдите в сеанс X11 или используйте `taslation translate ИЗОБРАЖЕНИЕ`.",
        "tr": "Pencere yakalama burada bir X11 (Xorg) masaüstü oturumu gerektirir: Wayland altında bir program başka bir programın penceresini izleyemez. Bir X11 oturumuyla giriş yapın veya `taslation translate GÖRÜNTÜ` kullanın.",
        "id": "Di sini penangkapan jendela memerlukan sesi desktop X11 (Xorg): di Wayland satu program tidak dapat mengikuti jendela program lain. Masuklah dengan sesi X11, atau gunakan `taslation translate GAMBAR`.",
        "vi": "Ở đây chụp cửa sổ cần một phiên màn hình X11 (Xorg): trên Wayland, một chương trình không thể theo dõi cửa sổ của chương trình khác. Hãy đăng nhập bằng phiên X11, hoặc dùng `taslation translate ẢNH`.",
        "zh": "此处的窗口捕获需要 X11（Xorg）桌面会话：在 Wayland 下，一个程序无法跟随另一个程序的窗口。请以 X11 会话登录，或使用 `taslation translate 图片`。",
        "zh-tw": "此處的視窗擷取需要 X11（Xorg）桌面工作階段：在 Wayland 下，一個程式無法跟隨另一個程式的視窗。請以 X11 工作階段登入，或使用 `taslation translate 圖片`。",
        "ko": "여기서 창 캡처에는 X11(Xorg) 데스크톱 세션이 필요합니다. Wayland에서는 한 프로그램이 다른 프로그램의 창을 따라갈 수 없습니다. X11 세션으로 로그인하거나 `taslation translate 이미지`를 사용하세요.",
        "th": "การจับภาพหน้าต่างที่นี่ต้องใช้เซสชันเดสก์ท็อป X11 (Xorg) เพราะบน Wayland โปรแกรมหนึ่งไม่สามารถติดตามหน้าต่างของอีกโปรแกรมหนึ่งได้ กรุณาเข้าสู่ระบบด้วยเซสชัน X11 หรือใช้ `taslation translate รูปภาพ`",
    },
}
