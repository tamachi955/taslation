"""Turkish (Türkçe) templates for `taslation.messages` (see `taslation.message_texts`): the polite imperative, as the
window; its buttons as the window names them (Durdur).

A noun after a number stays singular in Turkish ("3 sayfa"), so counts need no plural words; no suffix is put on a
placeholder (its sound decides the suffix), it goes on the noun after it ("{model} modeli", "{url} adresinde").

Machine-translated; no native review.
"""

TEMPLATES: dict[str, str] = {
    "batch.reply_unusable": "modelin yanıtı kullanılamadı",
    "batch.note_gave_up": "{units} sayfa birimi tekrarlanan hatalardan sonra bırakıldı; sayfaları okunurken çevrilir",
    "batch.note_retry_failed": "{bubbles} satırlık istek başarısız oldu ({error}); iki yarıya bölünerek yeniden deneniyor",
    "batch.note_retry_unusable": "{bubbles} satırlık istek kullanılamaz döndü; iki yarıya bölünerek yeniden deneniyor",
    "batch.note_unit_failed": "sayfa birimi {unit}: {error}; sayfası okunurken çevrilecek",
    "batch.note_incomplete": "{units} sayfa biriminden {incomplete} tanesi eksik döndü; eksik olanlar yeniden isteniyor",
    "batch.note_unit_incomplete": "sayfa birimi {unit}: eksik çeviri; eksik kalan kısım sayfası okunurken çevrilecek",
    "viewer.gone": "TASlation görüntüleyici penceresini göremiyor. Açık ve simge durumuna küçültülmemiş olduğunu denetleyin.",
    "viewer.no_area": "TASlation görüntüleyici penceresini göremiyor. Açık ve simge durumuna küçültülmemiş olduğunu denetleyin.",
    "viewer.windows_only": "pencere yakalama yalnızca Windows'ta kullanılabilir",
    "viewer.api_failed": "TASlation görüntüleyici penceresini göremiyor. Açık ve simge durumuna küçültülmemiş olduğunu denetleyin.",
    "viewer.window_api_failed": "TASlation görüntüleyici penceresini göremiyor. Açık ve simge durumuna küçültülmemiş olduğunu denetleyin.",
    "viewer.empty_rect": "TASlation görüntüleyici penceresini göremiyor. Açık ve simge durumuna küçültülmemiş olduğunu denetleyin.",
    "viewer.error": "{detail}",
    "viewer.wayland_full_screen": "Görüntüleyicinin tüm ekranı kaplamasını sağlayın: Wayland altında TASlation onu yalnızca ekranı kapladığı sürece okur.",
    "viewer.wayland_asking": "Masaüstünün paylaşım iletişim kutusunda görüntüleyicinin penceresini seçin.",
    "viewer.wayland_stopped": "Görüntüleyicinin penceresi artık paylaşılmıyor. Paylaşmak için TASlation'da görüntüleyiciyi yeniden seçin.",
    "viewer.wayland_not_shared": "Hiçbir pencere paylaşılmadı. Paylaşmak için TASlation'da görüntüleyiciyi yeniden seçin.",
    "viewer.wayland_no_portal": "Bu masaüstünde TASlation'ın Wayland altında ihtiyaç duyduğu ekran paylaşım portalı yok.",
    "viewer.wayland_no_window_source": "Bu masaüstü yalnızca ekranın tamamını paylaşıyor, tek bir pencereyi değil; TASlation Wayland altında buna ihtiyaç duyar.",
    "viewer.wayland_share_failed": "Masaüstü pencereyi paylaşmadı. Yeniden denemek için TASlation'da görüntüleyiciyi yeniden seçin.",
    "viewer.wayland_asking_both": "Masaüstünün paylaşım iletişim kutusunda görüntüleyicinin penceresini ve görüntüleyici tüm ekranı kaplamayacaksa bulunduğu ekranı da seçin.",
    "viewer.wayland_asking_screen": "Masaüstünün paylaşım iletişim kutusunda görüntüleyicinin bulunduğu ekranı seçin: TASlation orada yalnızca penceresinin yerini arar.",
    "viewer.wayland_fill_or_share": "Görüntüleyicinin tüm ekranı kaplamasını sağlayın ya da bulunduğu ekranı da paylaşmak için TASlation'da görüntüleyiciyi yeniden seçin: TASlation penceresini o zaman orada bulur.",
    "viewer.wayland_not_found": "TASlation görüntüleyicinin penceresini paylaşılan ekranda bulamıyor. Pencerenin o ekranda olduğunu ve hiçbir şeyin onu örtmediğini denetleyin.",
    "viewer.wayland_screen_only": "Görüntüleyicinin penceresi değil, yalnızca bir ekran paylaşıldı. TASlation'da görüntüleyiciyi yeniden seçin ve iletişim kutusunda penceresini seçin.",
    "viewer.wayland_screen_unseen": "TASlation paylaşılan ekranın görüntüsünü almıyor, bu yüzden görüntüleyici penceresini o ekranda bulamıyor. Görüntüleyicinin tüm ekranı kaplamasını sağlayın: TASlation onu o zaman ekran olmadan okur.",
    "pipeline.stage_finding": "Balonlar aranıyor...",
    "pipeline.stage_reading": "Metin okunuyor {done}/{total}...",
    "pipeline.stage_translating": "{bubbles} balon {translator} ile çevriliyor...",
    "pipeline.stage_rendering": "Sayfa çiziliyor...",
    "pipeline.no_translator": "çevirmen ayarlanmamış",
    "pipeline.cancelled": "iptal edildi",
    "pipeline.from_cache": "Önceki çevirilerden gösterilen satır: {bubbles}.",
    "pipeline.translated": "Çevrilen satır: {bubbles} ({seconds:.0f} sn).",
    "pipeline.to_review": "Bakmaya değer ({review}): Gözden geçir > Çevirileri denetle (sayfa)...",
    "pipeline.page_error": "{error}",
    "pipeline.no_content": "Görüntüleyicide sayfa bulunamadı. Kitabın açık olduğunu denetleyin veya Dosya > Okuma alanını elle ayarla... seçeneğini kullanın.",
    "ollama.unreachable": "TASlation çeviri programına ulaşamadı. Biraz sonra Çevir'e basın; kendiliğinden başlar.",
    "ollama.model_missing": ("{model} çeviri modeli kurulu değil. Kurmak için install.cmd dosyasını yeniden çalıştırın."),
    "ollama.http_error": "Çeviri programı reddetti ({status}). Yeniden denemek için Çevir'e basın; tekrarlarsa bilgisayarınızı yeniden başlatın.",
    "ollama.timeout": "Çeviri çok uzun sürdü. Yeniden denemek için Çevir'e basın.",
    "ollama.connection_failed": "Çeviri programı yanıt vermeyi bıraktı. Yeniden denemek için Çevir'e basın.",
    "ollama.bad_json": "Çeviri programı, TASlation'ın kullanamadığı bir yanıt verdi. Yeniden denemek için Çevir'e basın.",
    "ollama.reported_error": "Çeviri programı, TASlation'ın kullanamadığı bir yanıt verdi. Yeniden denemek için Çevir'e basın.",
    "ollama.broke_off": "Çeviri programı, TASlation'ın kullanamadığı bir yanıt verdi. Yeniden denemek için Çevir'e basın.",
    "ollama.bad_answer": "Çeviri programı, TASlation'ın kullanamadığı bir yanıt verdi. Yeniden denemek için Çevir'e basın.",
    "ollama.not_loopback": "çeviri programının adresi bu bilgisayarı gösteren (loopback) bir http adresi olmalı; verilen: “{url}”",
    "ollama.slow": "Çeviri programı yavaş yanıt veriyor (hâlâ yükleniyor olabilir). Durdur bu sayfayı iptal eder.",
    "ollama.no_answer": "Çeviri programı {seconds:.0f} sn yanıt vermedi, bu yüzden TASlation yeniden soruyor.",
    "ollama.restarting": "Çeviri programı hâlâ yanıt vermiyor, bu yüzden TASlation onu yeniden başlatıyor...",
    "ollama.not_answering": ("Bu bilgisayardaki çeviri programı yanıt vermiyor. Onu (veya TASlation'ı) yeniden "
                             "başlatın, sonra Çevir'e basın."),
    "ollama.loaded": "Çevirici hazır.",
    "ollama.loading": "Çevirici hazırlanıyor...",
    "ollama.gpu_unusable": "Çeviri işlemcide çalışıyor, çünkü çeviri programı ekran kartını kullanamadı (sürücüsü çok eski olabilir). Çeviri daha yavaş.",
    "translator.failed": "{detail}",
    "ocr.model_missing": ("Japonca okuyan bölüm eksik. TASlation klasöründeki install.cmd dosyasına çift tıklayın. Çevrilmiş sayfalar gösterilmeye devam eder."),
    "ocr.error": "{detail}",
    "ocr.one_reader": "Japonca okuma temel biçimde çalışıyor. İyileştirmek için install.cmd dosyasına çift tıklayın.",
    "layout.classical": "Çizimin üzerindeki yazılar temel yöntemle aranıyor. Daha fazlasını bulmak için install.cmd dosyasına çift tıklayın.",
    "health.ollama_not_installed": "Çeviri programı yüklü değil. TASlation klasöründeki install.cmd dosyasına çift tıklayın.",
    "health.ollama_no_answer": ("Çeviri programı başlamadı. Bilgisayarınızı yeniden başlatın, sonra TASlation'ı yeniden açın. Çevrilmiş sayfalar yine okunabilir."),
    "health.engine_library_missing": "Çeviri programı başlayamıyor: {library} sistem kitaplığı eksik. Sisteminizin paket yöneticisiyle kurun, sonra TASlation'ı yeniden açın. Çevrilmiş sayfalar yine okunabilir.",
    "health.ocr_missing": ("Japonca okuyan bölüm eksik. TASlation klasöründeki install.cmd dosyasına çift tıklayın. Çevrilmiş sayfalar gösterilmeye devam eder."),
    "pipeline.no_text": "Bu sayfada metin yok.",
    "rename.unreadable": "{path} okunamıyor. Onu {folder} dışına taşıyın, sonra yeniden deneyin.",
    "rename.busy": "{path} şu anda açılamıyor. Onu tutan programı kapatın, sonra yeniden deneyin.",
    "rename.in_way": "{path} engel oluyor. Onu {folder} dışına taşıyın, sonra yeniden deneyin.",
    "rename.no_name": "Bu ad bir kitabı belirtmiyor; kitaba kendi adını verin.",
    "rename.same_name": "Kitabın adı zaten {book}.",
    "store.protected": "{files} kayıtlı dosya korundu: bundan sonra yalnızca bu Windows kullanıcısı onları bu bilgisayarda açabilir.",
    "store.not_protected": "{files} kayıtlı dosya henüz korunamadı: başka bir program onları kullanıyor. TASlation bir sonraki başlatmada yeniden dener.",
    "store.not_here": "{files} kayıtlı dosya bu Windows kullanıcısı tarafından bu bilgisayarda açılamıyor: başka bir Windows kullanıcısı tarafından ya da başka bir bilgisayarda kaydedilmiş veya bozuk. TASlation bunların üzerine asla yazmaz: böyle bir kitap baştan başlar ve dosyası yeni bir adla yanında saklanır. Bir kitabın çevirilerini buraya getirmek için onları kaydedildikleri yerde dışa aktarın (Dosya > Çeviri kitaplığı... > Çevirileri dışa aktar...) ve o dosyayı burada içe aktarın (İçe aktar...).",
    "store.set_aside": "Bu kitabın kayıtlı bir dosyası bu Windows kullanıcısı tarafından bu bilgisayarda açılamıyor: başka bir Windows kullanıcısı tarafından ya da başka bir bilgisayarda kaydedilmiş veya bozuk. Dosya {path} olarak saklanıyor ve kitap burada baştan başlıyor. Çevirilerini buraya getirmek için onları kaydedildikleri yerde dışa aktarın (Dosya > Çeviri kitaplığı... > Çevirileri dışa aktar...) ve o dosyayı burada içe aktarın (İçe aktar...).",
    # the translation model the target language chooses (translate/models.py, translate/plamo.py)
    "translator.model_missing": "Bu dilin çeviri modeli {name} kurulu değil. Kurmak için install.cmd dosyasını yeniden çalıştırın.",
    "translator.other_model": "Bu dilin çeviri modeli {name} kurulu değil; şimdilik {used} modeliyle çevriliyor. {name} modelini kurmak için install.cmd dosyasını yeniden çalıştırın.",
    "plamo.cannot_write": "Ayarlarda seçilen model bu dile çeviri yapamıyor. Ayar dosyasından translator_model satırını silin; TASlation doğru modeli kendisi seçer.",
}

# Linux and macOS: the codes whose text above names install.cmd, as said where TASlation is installed again with
# install.sh, run in a terminal in its folder (`taslation.messages.TEMPLATES_ELSEWHERE`, `taslation.systemtexts`)
TEMPLATES_ELSEWHERE: dict[str, str] = {
    "ollama.model_missing": "{model} çeviri modeli kurulu değil. Kurmak için TASlation klasöründe bir terminal açın ve ./install.sh dosyasını yeniden çalıştırın.",
    "translator.model_missing": "Bu dilin çeviri modeli {name} kurulu değil. Kurmak için TASlation klasöründe bir terminal açın ve ./install.sh dosyasını yeniden çalıştırın.",
    "translator.other_model": "Bu dilin çeviri modeli {name} kurulu değil; şimdilik {used} modeliyle çevriliyor. {name} modelini kurmak için TASlation klasöründe bir terminal açın ve ./install.sh dosyasını yeniden çalıştırın.",
    "ocr.model_missing": "Japonca okuyan bölüm eksik. TASlation klasöründe bir terminal açın ve ./install.sh dosyasını çalıştırın. Çevrilmiş sayfalar gösterilmeye devam eder.",
    "ocr.one_reader": "Japonca okuma temel biçimde çalışıyor. İyileştirmek için TASlation klasöründe bir terminal açın ve ./install.sh dosyasını çalıştırın.",
    "layout.classical": "Çizimin üzerindeki yazılar temel yöntemle aranıyor. Daha fazlasını bulmak için TASlation klasöründe bir terminal açın ve ./install.sh dosyasını çalıştırın.",
    "health.ollama_not_installed": "Çeviri programı yüklü değil. TASlation klasöründe bir terminal açın ve ./install.sh dosyasını çalıştırın.",
    "health.ocr_missing": "Japonca okuyan bölüm eksik. TASlation klasöründe bir terminal açın ve ./install.sh dosyasını çalıştırın. Çevrilmiş sayfalar gösterilmeye devam eder.",
}

# Linux and macOS: the codes whose text above names a part of Windows (the PC, a Windows user), as said there
# (`taslation.messages.TEMPLATES_WORDS`, `taslation.systemtexts`); macOS's own words after them
TEMPLATES_WORDS: dict[str, str] = {
    "ollama.http_error": "Çeviri programı reddetti ({status}). Yeniden denemek için Çevir'e basın; tekrarlarsa bilgisayarınızı yeniden başlatın.",
    "health.ollama_no_answer": "Çeviri programı başlamadı. Bilgisayarınızı yeniden başlatın, sonra TASlation'ı yeniden açın. Çevrilmiş sayfalar yine okunabilir.",
    "store.protected": "{files} kayıtlı dosya korundu: bundan sonra yalnızca bu kullanıcı onları bu bilgisayarda açabilir.",
    "store.not_here": "{files} kayıtlı dosya bu kullanıcı tarafından bu bilgisayarda açılamıyor: başka bir kullanıcı tarafından ya da başka bir bilgisayarda kaydedilmiş veya bozuk. TASlation bunların üzerine asla yazmaz: böyle bir kitap baştan başlar ve dosyası yeni bir adla yanında saklanır. Bir kitabın çevirilerini buraya getirmek için onları kaydedildikleri yerde dışa aktarın (Dosya > Çeviri kitaplığı... > Çevirileri dışa aktar...) ve o dosyayı burada içe aktarın (İçe aktar...).",
    "store.set_aside": "Bu kitabın kayıtlı bir dosyası bu kullanıcı tarafından bu bilgisayarda açılamıyor: başka bir kullanıcı tarafından ya da başka bir bilgisayarda kaydedilmiş veya bozuk. Dosya {path} olarak saklanıyor ve kitap burada baştan başlıyor. Çevirilerini buraya getirmek için onları kaydedildikleri yerde dışa aktarın (Dosya > Çeviri kitaplığı... > Çevirileri dışa aktar...) ve o dosyayı burada içe aktarın (İçe aktar...).",
}
TEMPLATES_MAC_WORDS: dict[str, str] = {
    "ollama.http_error": "Çeviri programı reddetti ({status}). Yeniden denemek için Çevir'e basın; tekrarlarsa Mac'inizi yeniden başlatın.",
    "health.ollama_no_answer": "Çeviri programı başlamadı. Mac'inizi yeniden başlatın, sonra TASlation'ı yeniden açın. Çevrilmiş sayfalar yine okunabilir.",
}

# in an installed package (`taslation.messages.TEMPLATES_PACKAGED`): no install.cmd there
TEMPLATES_PACKAGED: dict[str, str] = {
    "ollama.model_missing": "{model} çeviri modeli kurulu değil. TASlation'ı kapatıp yeniden açın: o zaman indirmeyi önerir.",
    "translator.model_missing": "Bu dilin çeviri modeli {name} kurulu değil. Dosya > Modeli indir onu kurar.",
    "translator.other_model": "Bu dilin çeviri modeli {name} kurulu değil; şimdilik {used} modeliyle çevriliyor. Dosya > Modeli indir {name} modelini kurar.",
    "ocr.model_missing": "Japonca okuyan bölüm eksik. TASlation'ı kapatıp yeniden açın: o zaman indirmeyi önerir. Çevrilmiş sayfalar gösterilmeye devam eder.",
    "ocr.one_reader": "Japonca okuma temel biçimde çalışıyor. TASlation'ı kapatıp yeniden açın: o zaman eksik olanları indirmeyi önerir.",
    "layout.classical": "Çizimin üzerindeki yazılar temel yöntemle aranıyor.",
    "health.ollama_not_installed": "Çeviri programı TASlation'ın dosyaları arasında yok. TASlation'ı Ayarlar > Uygulamalar'dan onarın ya da yeniden yükleyin.",
    "health.ocr_missing": "Japonca okuyan bölüm eksik. TASlation'ı kapatıp yeniden açın: o zaman indirmeyi önerir. Çevrilmiş sayfalar gösterilmeye devam eder.",
}
