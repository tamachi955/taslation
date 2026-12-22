# TASlation

[English](../../README.md) · [日本語](../../README.ja.md) · [Español](README.es.md) · [Português (Brasil)](README.pt.md) · [Français](README.fr.md) · [Deutsch](README.de.md) · [Italiano](README.it.md) · [Nederlands](README.nl.md) · [Polski](README.pl.md) · [Русский](README.ru.md) · [Türkçe](README.tr.md) · [Bahasa Indonesia](README.id.md) · [Tiếng Việt](README.vi.md) · [简体中文](README.zh.md) · [繁體中文](README.zh-tw.md) · [한국어](README.ko.md) · [ไทย](README.th.md)

Bu, ana dili Türkçe olan biri tarafından gözden geçirilmemiş bir makine çevirisidir (Machine-translated; no native review.). Japonca metin, [README.ja.md](../../README.ja.md), asıl metindir ve ikisi arasında fark olduğunda o geçerlidir. Bu metnin bağlantı verdiği kılavuz, kurulum ve hukuki durum metinleri İngilizcedir.

**Kendi mangalarınızı kendi bilgisayarınızda, okurken çevirerek okumak için bir araç**

TASlation (Tool Assisting Self-translation of manga), görüntüleyicinizin gösterdiği manga sayfasını okur, bu bilgisayarda çevirir ve çeviriyi görüntüleyicideki sayfanın üzerine bindirerek gösterir. TASlation'ın kendine ait bir penceresi yoktur: görüntüleyicinin üzerindeki saydam bir katman ve sayfanın yanındaki iki bölmeden ibarettir.

* **Sınır yok**: Sayfa sayısında da kullanım sayısında da sınır yoktur, hesap da gerekmez.
* **Hiçbir şey bilgisayarınızdan çıkmaz**: Ne sayfalar ne replikler ne de neyi okuduğunuz bu bilgisayarın dışına çıkar.
* **Her zamanki gibi okuyun**: Her zamanki görüntüleyicinizde, sayfaları her zamanki tuşlarla çevirerek.

https://github.com/user-attachments/assets/5c046a79-19c0-4df8-aae2-bd92cf994990

Yukarıdaki videoda görünen sayfalar, [OpenMantra veri kümesinde](https://github.com/mantra-inc/open-mantra-dataset) (Mantra Inc. tarafından yayımlanmıştır; Hinami, Ishiwatari, Yasuda, Matsui, "Towards Fully Automated Manga Translation", AAAI 2021) yer alan, Mitsuki Kuchitaka'nın (朽鷹みつき) バルーンドリーム adlı eserinden alınmıştır. Veri kümesi [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/) (atıf, ticari olmayan) lisansıyla sunulmaktadır; videodaki sayfalar değiştirilmiştir.

## Özellikler

* **Gerçek zamanlı çeviri**: Görüntüleyicide bir sayfayı çevirdiğinizde, balonları okuma sırasıyla (sağ üstteki balondan başlayarak) anında çevirileriyle değiştirilir. Önerilen bilgisayarda ilk balon, sayfa çevrildikten yaklaşık 0,8 saniye sonra gelir (bir ya da iki sayfalık bir ekranda), ondan sonra çeviri genellikle sizin okuma hızınızdan daha hızlı ilerler.
* **Görüntüleyicinin üzerinde**: Çeviriler, görüntüleyicinin gösterdiği sayfanın üzerinde saydam bir katman olarak görünür. Tuşlar görüntüleyiciye gitmeye devam eder, yani sayfalar görüntüleyicide olduğu gibi çevrilir (TASlation yalnızca birkaç tuşu kendisi alır: F2 çeviriyi gösterir veya gizler, Shift+F2 sayfayı çevirir, Ctrl+F2 menüyü açar; düzenleme sırasında Insert çevrilecek bir yer ekler, Delete seçilen bölgeleri kaldırır, Ctrl+Z ve Ctrl+Y geri alır ve yineler. Araçlar → "Klavye kısayolları..." ile değiştirilebilirler). Sol bölmede "Okuyucu modu"nu işaretlerseniz tıklamalar ve fare tekerleği de görüntüleyiciye gider. Okuyucu modunda işaretçiyi bir çevirinin üzerine getirdiğinizde yalnızca o balon aslını gösterir, yandaki bölme de aslını ve çeviriyi gösterir; bunları kopyalayabilir veya yeniden çevirtebilirsiniz.
* **Arka planda çeviri**: Çevirisi bitmeden çevirdiğiniz bir sayfa arka planda okunmaya ve çevrilmeye devam eder (görüntüleyicinin 0,8 saniye veya daha uzun gösterdiği bir sayfa). O sayfaya döndüğünüzde çeviri hazırdır. Sağ bölme ilerlemeyi gösterir.
* **Sınır yok**: Kaç sayfa okursanız okuyun, kaç kez yeniden çevirtirseniz çevirtin ücretsizdir. Hesap da kullanım kotası da yoktur.
* **Tamamen yerel**: Okuma da çeviri de bu bilgisayarda yapılır; ne sayfalar ne çeviriler dışarı gönderilir. Neyi okuduğunuzun kaydı yalnızca bu bilgisayarda bulunur. Yapay zekâya ek eğitim de yapılmaz.
* **Her görüntüleyici**: Görüntüleyicinin penceresi ekran görüntüsü alınarak okunur. Ekran görüntüsü alınabilen her görüntüleyiciyle çalışır. TASlation görüntüleyiciye tuş veya tıklama göndermez, penceresini de taşımaz.
* **Birçok dil**: 20 dile çeviri (İngilizce, İspanyolca, Portekizce (Brezilya), Fransızca, Almanca, İtalyanca, Rusça, Polonyaca, Felemenkçe, Türkçe, Endonezce, Vietnamca, Tayca, Çince (Basitleştirilmiş), Çince (Geleneksel), Korece, Arapça, İbranice, Hintçe, Bengalce). Bölmeler ve iletişim kutuları 17 dilde.
* **Doğru çeviri**: Metin 3 OCR modeliyle okunur; okumalar birbirini tutmadığında diğer ikisine en yakın olan okuma alınır. Yazılar iki yolla silinir (beyaz bir balon kâğıdının rengiyle doldurulur; çizimin üzerindeki yazının altında, görüntü tamamlama modeli LaMa çizimi tamamlar). Çeviriyi, yalnızca çeviri için yapılmış bir model olan PLaMo 3 Translate 2B yapar; modele önceki sayfaların bağlamı ve ad ve terim sözlüğü verilir. Bir çeviri uzun ve dar bir balona yatay sığmadığında satırları 90 derece döndürülür ve balon boyunca yerleştirilir. Çeviri sığsın diye asla kısaltılmaz. Tanınan elle çizilmiş ses efektleri, ses efekti olarak dizilir.
* **Çeviriyi düzenleme araçları**: TASlation düzenleme durumunda başlar ve düzeltmeleri doğrudan görüntüleyicinin üzerinde yaparsınız (yalnızca okurken "Okuyucu modu"na geçin). Tıklama bir bölgeyi seçer, sürükleme onu taşır veya boyutunu değiştirir, çift tıklama onu bölge düzenleyicisinde açar, Delete onu kaldırır, işaretçiyi üzerinde tutmak da aslını gösterir. Bölge ekleyebilir, okuma sırasını değiştirebilir, çeviriyi yeniden yazabilir, yazı tipini, kalın ve italik yazıyı seçebilir, resmin üzerine çizilmiş yazının nasıl silineceğini ve yeni yazının efektlerini seçebilir, bir ad ve terim sözlüğü (seri sözlüğü) tutabilir, bulup değiştirebilirsiniz. Çeviriler ve seri sözlüğü `.mangamod` dosyalarına dışa aktarılabilir ve bu dosyalardan içe aktarılabilir. Düzen → "Geri al" (Ctrl+Z) bir değişikliği geri alır.
* **Ücretsiz**: Yazar bu programdan hiçbir kazanç elde etmez. Ücretsizdir; reklam, bağış kabulü ve ücretli sürüm yoktur.
* **Mütevazı bir bilgisayarda çalışır**: 6 GB belleğe sahip bir NVIDIA GPU yeterlidir. 4 GB'lık bir GPU'da üçüncü OCR modeli dışında her şey GPU'da çalışır (4 GB'lık bir GPU'da denenmedi). GPU olmadan da çalışır, ancak iki sayfalık bir ekran o zaman yaklaşık 4 kat uzun sürer.

## Yapmadıkları

TASlation'da şu işlevler yoktur:

* sayfa görüntülerini kaydetme
* görüntüleyiciyi otomatik olarak kullanma
* ekran yakalama korumasını aşma

## Kurulum

1. [ZIP'i indirin](https://github.com/tamachi955/taslation/archive/refs/heads/main.zip) ve tamamını çıkarın.
2. `install.cmd` dosyasına çift tıklayın.
3. Kitabınızı görüntüleyicide açın ve Başlat menüsündeki "TASlation" ile başlatın. Çıkmak için sol bölmedeki Dosya → "Çık"ı ya da görev çubuğundaki TASlation düğmesini kullanın.

Sorular (çevrilecek dil, modellerin lisanslarının kabulü vb.) en başta toplu olarak sorulur. Ondan sonra kurulum yaklaşık 15 ila 60 dakikada biter.

### Güncelleme

Sol bölmede Yardım → "Güncellemeleri denetle..." seçeneğini seçin ve "Şimdi güncelle"ye basın. Ya da yeni ZIP'i indirin, TASlation'ı kapatın ve `update.cmd` dosyasına çift tıklayın. 0.8.1 veya daha eski bir TASlation sürümü bir kez ZIP ile güncellenmelidir.

TASlation 1.x'ten 2.0.0 veya sonrasına güncelleme geri alınamaz. 2.0.0 Ollama kullanmadığından bu güncelleme TASlation'ın modellerini Ollama'dan siler. Bu yüzden herhangi bir şeyi değiştirmeden önce bir kez onay ister.

### Kaldırma

`uninstall.cmd` dosyasına çift tıklayın ve iş bitince klasörü silin.

### Linux ve macOS (deneysel)

Linux ve macOS için TASlation 2.8.0'da deneyseldir. Yalnızca GitHub'ın barındırılan makinelerinde ve yalnızca işlemciyle doğrulandı: tüm test takımı ve programın baştan sona, yerine geçen bir görüntüleyiciyle X11'li Linux'ta, Wayland'li Linux'ta (GNOME, görüntüleyicinin penceresi her durumdayken) ve macOS'ta çalıştırılması. Henüz gerçek bir Linux bilgisayarda ya da gerçek bir Mac'te, ne de onların GPU'larında çalıştırılmadı. TASlation'ın doğrulandığı sistem Windows'tur.

1. ZIP'i indirin, tamamını çıkarın, bir terminalde o klasöre geçin ve `bash install.sh` komutunu çalıştırın (yalnızca İngilizce konuşur, sisteme hiçbir şey kurmaz ve eksik olanın nasıl edinileceğini söyler).
2. Linux'ta "TASlation"ı uygulamalar menüsünden ya da `./TASlation.sh` ile başlatın (bir X11 ya da Wayland oturumu gerekir). macOS'ta, yükleyicinin sonunda adını verdiği programa orada adını verdiği iki izni (ekran kaydı ve erişilebilirlik) verdikten sonra `TASlation.command` dosyasına çift tıklayın. Mac'te sayfadaki tuşlar ⌃⌥ ile bir harftir (⌃⌥S çeviriyi gösterir veya gizler).

Wayland'de TASlation görüntüleyiciyi masaüstünün ekran paylaşma iletişim kutusu üzerinden okur. Paylaşılan ekranın görüntüsünü göndermeyen bir masaüstünde yalnızca görüntüleyici tüm ekranı kapladığında çalışır; KDE Plasma'da ise sıradan bir penceredeki görüntüleyici doğrulanamadı.

Yardım → "Güncellemeleri denetle..." ile ya da `./update.sh` ile güncelleyin. Başka nelerin farklı olduğu ve nelerin doğrulanmadığı [docs/INSTALL.md](../INSTALL.md) içinde yazılıdır.

## Sistem gereksinimleri

| Öğe | Gerekenler |
|---|---|
| İşletim sistemi | Windows 10 (sürüm 1903 veya sonrası) / 11 (64 bit). Deneysel: Linux (x86-64, bir X11 ya da Wayland oturumu) ve macOS 14 veya sonrası (Apple silicon) |
| GPU | NVIDIA GPU (6 GB bellek) önerilir. 4 GB ile de, GPU olmadan da çalışır |
| Grafik sürücüsü | NVIDIA GPU kullanılıyorsa en güncel NVIDIA sürücüsü (Aralık 2026 tarihli 621.47 ile doğrulandı). Daha eski bir sürücüde, sürücü güncellenene kadar çeviri işlemcide çalışır |
| Ekran | 1920×1080 veya üstü önerilir. Daha küçük ya da 16:10 bir ekranda da kullanılabilir; sayfanın yanında az yer olan yerlerde bölmeler daralır |
| RAM | 16 GB önerilir |
| Boş disk alanı | Yaklaşık 4,6 GB (yaklaşık 1,8 GB'lık çeviri modeli dahil). NVIDIA GPU'lu bir bilgisayarda yaklaşık 3,7 GB daha |
| Ağ | Yalnızca kurulum ve güncelleme sırasında kullanılır |
| Görüntüleyici | Kitabı gösteren bir uygulama veya tarayıcı |

TASlation'ın başlattığı çeviri programı bu bilgisayarın içinde yalnızca TASlation'a yanıt verir ve TASlation kapatılınca durur.

NVIDIA dışında bir üreticinin GPU'sunda çeviri, o üreticinin en güncel sürücüsüyle Vulkan üzerinden o GPU'da çalışır. Windows'ta sayfanın okunması da (OCR ve yazının silinmesi), TASlation'ın başlangıçtaki denetiminden geçerse Vulkan üzerinden o GPU'da, geçmezse işlemcide çalışır. Intel Arc GPU'su ya da bazı Radeon RX 7000 / RX 9000 GPU'larından biri veya Ryzen AI işlemcilerin bazı dahili GPU'larından biri olan bir bilgisayarda `install.cmd`, sayfanın okunmasını da o GPU'da yapan deneysel bir derlemeyi önerir (bu GPU'ların listesi [docs/INSTALL.md](../INSTALL.md) içindedir). Proje bu tür donanımlarda hiçbir ölçüm yapmamıştır. Ayar dosyasında (Araçlar → "Ayar dosyasını aç") `translator_device = "cpu"` olursa çeviri işlemcide çalışır.

Bölmeler daraltılsa bile sığmadığında (örneğin %200 görüntü ölçeğindeki 16:10 bir ekranda iki sayfa tam ekran gösterildiğinde), "Menüyü aç" tuşu menüyü açar. Bu tuş Araçlar → "Klavye kısayolları..." içinde görülebilir (değiştirmediyseniz Ctrl+F2).

Portekizce (Brezilya) ve Türkçeye çeviride başka bir çeviri modeli (yaklaşık 2,7 GB) kullanıldığından yaklaşık 5,5 GB boş disk alanı gerekir.

| İşlem | GPU ile | GPU olmadan |
|---|---|---|
| Bir sayfa gösteren bir ekran (yaklaşık 7 satır) | yaklaşık 2 sn | yaklaşık 8 sn |
| İki sayfa gösteren bir ekran (yaklaşık 17 satır) | yaklaşık 4 sn | yaklaşık 18 sn |

Intel Core i7-9700F, 48 GB RAM ve GeForce GTX 1660 Ti (6 GB) ile ölçülmüştür.

## Belgeler

* [Kılavuz](../MANUAL.md): kullanım, ayarlar, sınırlamalar
* [Kurulum ve sistem gereksinimleri ayrıntılı olarak](../INSTALL.md)
* [Hukuki durum](../LEGAL.md): ülke ülke özet
* [Gizlilik](../../PRIVACY.md): bilgisayarda kalanlar ve ağın ne zaman kullanıldığı (İngilizce)
* [Değişiklik geçmişi](../../CHANGELOG.md)

## Lisans

TASlation'ın kodu MIT lisanslıdır (`LICENSE`). Kullandığı projeler ve modeller ile bunların lisansları [docs/THIRD_PARTY.md](../THIRD_PARTY.md) içinde listelenmiştir. 3 OCR modelinin ağırlıkları CC BY-NC-SA 4.0 lisanslıdır; herkes kurulum sırasında kendisi kabul edip indirir. Çeviri programı, yükleyicinin llama.cpp'nin resmi sürümlerinden indirdiği llama.cpp sunucusudur (MIT lisansı).

Built with PLaMo: çeviri için Preferred Networks'ün PLaMo 3 Translate 2B modeli kullanılır (PLaMo Community License, 17 Kasım 2026'da revize edildi). Portekizce (Brezilya) ve Türkçe için Qwen3.5 4B (Apache-2.0) kullanılır.
