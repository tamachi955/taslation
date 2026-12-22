# TASlation

[English](../../README.md) · [日本語](../../README.ja.md) · [Español](README.es.md) · [Português (Brasil)](README.pt.md) · [Français](README.fr.md) · [Deutsch](README.de.md) · [Italiano](README.it.md) · [Nederlands](README.nl.md) · [Polski](README.pl.md) · [Русский](README.ru.md) · [Türkçe](README.tr.md) · [Bahasa Indonesia](README.id.md) · [Tiếng Việt](README.vi.md) · [简体中文](README.zh.md) · [繁體中文](README.zh-tw.md) · [한국어](README.ko.md) · [ไทย](README.th.md)

Ini adalah terjemahan mesin yang belum diperiksa oleh penutur asli (Machine-translated; no native review.). Teks bahasa Jepang, [README.ja.md](../../README.ja.md), adalah naskah asli dan yang berlaku bila keduanya berbeda. Panduan, instalasi, dan kedudukan hukum yang ditautkan dari teks ini berbahasa Inggris.

**Alat untuk membaca manga Anda sendiri di komputer Anda sendiri sambil menerjemahkannya**

TASlation (Tool Assisting Self-translation of manga) membaca halaman manga yang sedang ditampilkan penampil Anda, menerjemahkannya di komputer ini, dan menampilkan terjemahannya di atas halaman di penampil. TASlation tidak punya jendela sendiri: yang ada hanyalah lapisan transparan di atas penampil dan dua panel di samping halaman.

* **Tanpa batas**: tidak ada batas jumlah halaman maupun jumlah kali, dan tidak perlu akun.
* **Tidak ada yang keluar dari komputer**: halaman, dialog, dan apa yang Anda baca tidak keluar dari komputer ini.
* **Baca seperti biasa**: di penampil yang biasa Anda pakai, membalik halaman dengan tombol yang biasa.

https://github.com/user-attachments/assets/5c046a79-19c0-4df8-aae2-bd92cf994990

Halaman-halaman dalam video di atas berasal dari バルーンドリーム karya Mitsuki Kuchitaka (朽鷹みつき), yang termuat dalam [dataset OpenMantra](https://github.com/mantra-inc/open-mantra-dataset) (diterbitkan oleh Mantra Inc.; Hinami, Ishiwatari, Yasuda, Matsui, "Towards Fully Automated Manga Translation", AAAI 2021). Dataset ini disediakan dengan lisensi [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/) (atribusi, nonkomersial); halaman dalam video telah diubah.

## Fitur

* **Terjemahan waktu nyata**: saat Anda membalik halaman di penampil, balon-balonnya langsung diganti dengan terjemahannya, sesuai urutan baca (mulai dari balon kanan atas). Pada komputer yang disarankan, balon pertama muncul sekitar 0,8 detik setelah halaman dibalik (pada layar yang menampilkan satu atau dua halaman), dan setelah itu terjemahan umumnya berjalan lebih cepat daripada kecepatan Anda membaca.
* **Di atas penampil**: terjemahan muncul sebagai lapisan transparan di atas halaman yang ditampilkan penampil. Tombol keyboard tetap sampai ke penampil, jadi halaman dibalik seperti biasa di penampil (TASlation hanya mengambil sedikit tombol: F2 menampilkan atau menyembunyikan terjemahan, Shift+F2 menerjemahkan halaman, Ctrl+F2 membuka menu, dan saat menyunting, Insert menambahkan bagian untuk diterjemahkan, Delete membuang wilayah yang dipilih, serta Ctrl+Z dan Ctrl+Y membatalkan dan mengulangi. Tombol-tombol ini bisa diubah di Alat → "Tombol pintasan..."). Jika Anda mencentang "Mode pembaca" di panel kiri, klik dan roda mouse juga sampai ke penampil. Dalam mode pembaca, jika penunjuk diletakkan di atas terjemahan, hanya balon itu yang menampilkan teks asli, dan panel di sampingnya menampilkan teks asli dan terjemahan untuk disalin atau diterjemahkan lagi.
* **Terjemahan di latar belakang**: halaman yang Anda balik sebelum terjemahannya selesai tetap dibaca dan diterjemahkan di latar belakang (halaman yang ditampilkan penampil selama 0,8 detik atau lebih). Saat Anda kembali ke halaman itu, terjemahannya sudah ada. Panel kanan menampilkan kemajuannya.
* **Tanpa batas**: gratis, berapa pun halaman yang Anda baca dan berapa kali pun Anda menerjemahkan ulang. Tanpa akun dan tanpa kuota.
* **Sepenuhnya lokal**: pembacaan dan penerjemahan dilakukan di komputer ini, dan halaman maupun terjemahan tidak dikirim ke luar. Catatan tentang apa yang Anda baca hanya ada di komputer ini. Tidak ada pelatihan tambahan AI.
* **Penampil apa saja**: jendela penampil dibaca melalui tangkapan layar. Bekerja dengan semua penampil yang bisa diambil tangkapan layarnya. TASlation tidak mengirim tombol atau klik ke penampil dan tidak memindahkan jendelanya.
* **Banyak bahasa**: menerjemahkan ke 20 bahasa (Inggris, Spanyol, Portugis (Brasil), Prancis, Jerman, Italia, Rusia, Polandia, Belanda, Turki, Indonesia, Vietnam, Thai, Tionghoa (Sederhana), Tionghoa (Tradisional), Korea, Arab, Ibrani, Hindi, Bengali). Panel dan dialog tersedia dalam 17 bahasa.
* **Terjemahan akurat**: teks dibaca oleh 3 model OCR, dan bila hasil bacaannya berbeda, dipilih bacaan yang paling dekat dengan dua lainnya. Tulisan dihapus dengan dua cara (balon putih diisi dengan warna kertasnya; di bawah tulisan pada gambar, model pelengkap gambar LaMa melengkapi gambarnya). Terjemahan dibuat oleh PLaMo 3 Translate 2B, model khusus terjemahan, yang diberi konteks halaman sebelumnya dan kamus nama serta istilah. Bila terjemahan tidak muat mendatar di balon yang tinggi dan sempit, barisnya diputar 90 derajat dan diletakkan mengikuti balon. Terjemahan tidak pernah dipendekkan agar muat. Efek suara tulisan tangan yang dikenali ditata sebagai efek suara.
* **Alat untuk menyunting terjemahan**: TASlation dimulai dalam keadaan menyunting, dan Anda memperbaikinya langsung di atas penampil (bila hanya membaca, gunakan "Mode pembaca"). Klik memilih wilayah, seret memindahkannya atau mengubah ukurannya, klik dua kali membukanya di penyunting wilayah, Delete membuangnya, dan penunjuk yang diam di atasnya menampilkan teks asli. Anda bisa menambah wilayah, mengubah urutan baca, menulis ulang terjemahan, memilih fon, tebal, dan miring, memilih cara tulisan yang digambar pada gambar dihapus dan efek tulisan barunya, menyimpan kamus nama dan istilah (kamus seri), serta mencari dan mengganti. Terjemahan dan kamus seri dapat diekspor ke berkas `.mangamod` dan diimpor dari berkas itu. Edit → "Batalkan" (Ctrl+Z) membatalkan perubahan.
* **Gratis**: pembuatnya tidak memperoleh keuntungan dari program ini. Gratis, tanpa iklan, tanpa menerima donasi, dan tanpa versi berbayar.
* **Berjalan di komputer sederhana**: GPU NVIDIA dengan memori 6 GB sudah cukup. Dengan GPU 4 GB, semuanya kecuali model OCR ketiga berjalan di GPU (belum dicoba di GPU 4 GB). Tanpa GPU pun bisa berjalan, tetapi layar dua halaman memerlukan waktu sekitar 4 kali lebih lama.

## Yang tidak dilakukan

Fitur-fitur berikut tidak ada di TASlation:

* menyimpan gambar halaman
* mengoperasikan penampil secara otomatis
* melewati perlindungan terhadap tangkapan layar

## Instalasi

1. [Unduh ZIP](https://github.com/tamachi955/taslation/archive/refs/heads/main.zip) dan ekstrak semuanya.
2. Klik dua kali `install.cmd`.
3. Buka buku di penampil, lalu jalankan "TASlation" dari menu Start. Untuk keluar, gunakan Berkas → "Keluar" di panel kiri, atau tombol TASlation di bilah tugas.

Pertanyaan (bahasa tujuan terjemahan, persetujuan atas lisensi model, dan sebagainya) diajukan sekaligus di awal. Setelah itu instalasi selesai dalam sekitar 15–60 menit.

### Pembaruan

Di panel kiri, pilih Bantuan → "Periksa pembaruan..." lalu tekan "Perbarui sekarang". Atau unduh ZIP yang baru, tutup TASlation, dan klik dua kali `update.cmd`. TASlation versi 0.8.1 atau lebih lama perlu diperbarui sekali dengan ZIP.

Pembaruan dari TASlation 1.x ke 2.0.0 atau yang lebih baru tidak dapat dibatalkan. Karena 2.0.0 tidak memakai Ollama, pembaruan ini menghapus model TASlation dari Ollama. Karena itu, pembaruan ini bertanya sekali sebelum mengubah apa pun.

### Pencopotan

Klik dua kali `uninstall.cmd`, lalu hapus foldernya setelah selesai.

### Linux dan macOS (eksperimental)

TASlation untuk Linux dan macOS masih eksperimental di 2.8.0. Ini hanya diperiksa di mesin yang di-hosting GitHub, hanya dengan prosesor: seluruh rangkaian pengujian, dan program dari awal sampai akhir dengan penampil pengganti di Linux dengan X11, di Linux dengan Wayland (GNOME, dengan jendela penampil dalam keadaan apa pun), dan di macOS. Ini belum pernah dijalankan di PC Linux sungguhan maupun Mac sungguhan, juga belum di GPU-nya. Sistem tempat TASlation sudah diperiksa adalah Windows.

1. Unduh ZIP, ekstrak semuanya, buka folder itu di terminal, lalu jalankan `bash install.sh` (hanya berbahasa Inggris, tidak memasang apa pun ke sistem, dan memberi tahu cara mendapatkan yang kurang).
2. Di Linux, jalankan "TASlation" dari menu aplikasi atau dengan `./TASlation.sh` (perlu sesi X11 atau Wayland). Di macOS, klik dua kali `TASlation.command` setelah memberi program yang disebut penginstal di bagian akhirnya dua izin yang disebut di sana (perekaman layar dan aksesibilitas). Di Mac, tombol di halaman adalah ⌃⌥ dengan sebuah huruf (⌃⌥S menampilkan atau menyembunyikan terjemahan).

Di Wayland, TASlation membaca penampil melalui dialog berbagi layar milik desktop. Di desktop yang tidak mengirim gambar layar yang dibagikan, ini hanya berfungsi bila penampil memenuhi seluruh layar, dan di KDE Plasma penampil dalam jendela biasa belum dapat diperiksa.

Perbarui dengan Bantuan → "Periksa pembaruan..." atau dengan `./update.sh`. Perbedaan lainnya, dan apa yang belum diperiksa, ada di [docs/INSTALL.md](../INSTALL.md).

## Persyaratan sistem

| Item | Yang diperlukan |
|---|---|
| OS | Windows 10 (versi 1903 atau lebih baru) / 11 (64-bit). Eksperimental: Linux (x86-64, sesi X11 atau Wayland) dan macOS 14 atau lebih baru (Apple silicon) |
| GPU | Disarankan GPU NVIDIA (memori 6 GB). Bisa berjalan dengan 4 GB, juga tanpa GPU |
| Driver grafis | Untuk GPU NVIDIA, driver NVIDIA terbaru (diperiksa dengan 621.47 dari Desember 2026). Dengan driver yang lebih lama, terjemahan berjalan di prosesor sampai driver diperbarui |
| Layar | Disarankan 1920×1080 atau lebih besar. Layar yang lebih kecil atau layar 16:10 juga bisa dipakai; di tempat yang ruangnya sempit di samping halaman, panel menjadi lebih ramping |
| RAM | Disarankan 16 GB |
| Ruang disk kosong | Sekitar 4,6 GB (termasuk model terjemahan sekitar 1,8 GB). Pada komputer dengan GPU NVIDIA, tambahan sekitar 3,7 GB |
| Jaringan | Hanya dipakai saat instalasi dan pembaruan |
| Penampil | Aplikasi atau peramban yang menampilkan buku |

Program penerjemah yang dijalankan TASlation hanya menjawab TASlation, di dalam komputer ini, dan berhenti saat TASlation ditutup.

Dengan GPU dari produsen selain NVIDIA, terjemahan berjalan di GPU itu melalui Vulkan, dengan driver terbaru dari produsennya. Di Windows, pembacaan halaman (OCR dan penghapusan tulisan) juga berjalan di GPU itu melalui Vulkan jika lulus pemeriksaan TASlation saat mulai; jika tidak, di prosesor. Pada komputer dengan GPU Intel Arc, atau dengan sebagian Radeon RX 7000 / RX 9000 atau sebagian GPU terintegrasi prosesor Ryzen AI, `install.cmd` menawarkan build eksperimental yang juga melakukan pembacaan halaman di GPU itu (daftar GPU tersebut ada di [docs/INSTALL.md](../INSTALL.md)). Proyek ini belum melakukan pengukuran apa pun pada perangkat keras seperti itu. Dengan `translator_device = "cpu"` di berkas pengaturan (Alat → "Buka berkas pengaturan"), terjemahan berjalan di prosesor.

Bila panel yang dirampingkan pun tetap tidak muat (misalnya, dua halaman layar penuh pada layar 16:10 dengan skala tampilan 200 %), tombol "Buka menu" membuka menu. Tombol itu bisa dilihat di Alat → "Tombol pintasan..." (Ctrl+F2 bila belum Anda ubah).

Terjemahan ke bahasa Portugis (Brasil) dan Turki memakai model terjemahan lain (sekitar 2,7 GB), sehingga diperlukan ruang disk kosong sekitar 5,5 GB.

| Proses | Dengan GPU | Tanpa GPU |
|---|---|---|
| Satu layar berisi satu halaman (sekitar 7 baris) | sekitar 2 dtk | sekitar 8 dtk |
| Satu layar berisi dua halaman (sekitar 17 baris) | sekitar 4 dtk | sekitar 18 dtk |

Diukur pada Intel Core i7-9700F dengan RAM 48 GB dan GeForce GTX 1660 Ti (6 GB).

## Dokumentasi

* [Panduan](../MANUAL.md): cara pemakaian, pengaturan, batasan
* [Instalasi dan persyaratan sistem secara rinci](../INSTALL.md)
* [Kedudukan hukum](../LEGAL.md): ringkasan per negara
* [Privasi](../../PRIVACY.md): apa yang tetap di komputer dan kapan jaringan digunakan (bahasa Inggris)
* [Riwayat perubahan](../../CHANGELOG.md)

## Lisensi

Kode TASlation berlisensi MIT (`LICENSE`). Proyek dan model yang dipakainya, beserta lisensinya, tercantum di [docs/THIRD_PARTY.md](../THIRD_PARTY.md). Bobot ketiga model OCR berlisensi CC BY-NC-SA 4.0, dan setiap orang menyetujuinya sendiri dan mengambilnya saat instalasi. Program penerjemahnya adalah server llama.cpp (lisensi MIT), yang diunduh penginstal dari rilis resmi llama.cpp.

Built with PLaMo: terjemahan memakai PLaMo 3 Translate 2B dari Preferred Networks (PLaMo Community License, direvisi 17 November 2026). Bahasa Portugis (Brasil) dan Turki memakai Qwen3.5 4B (Apache-2.0).
