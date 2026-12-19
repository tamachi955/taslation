"""Indonesian (Bahasa Indonesia) templates for `taslation.messages` (see `taslation.message_texts`): Anda, as the
window; its buttons as the window names them (Hentikan). Nouns do not change after a
number, so counts need no plural words.

Machine-translated; no native review."""

TEMPLATES: dict[str, str] = {
    "batch.reply_unusable": "balasan model tidak dapat dipakai",
    "batch.note_gave_up": "{units} unit halaman ditinggalkan setelah gagal berulang kali; unit itu diterjemahkan saat halamannya dibaca",
    "batch.note_retry_failed": "permintaan untuk {bubbles} baris gagal ({error}); dicoba lagi dalam dua bagian",
    "batch.note_retry_unusable": "permintaan untuk {bubbles} baris kembali tidak terpakai; dicoba lagi dalam dua bagian",
    "batch.note_unit_failed": "unit halaman {unit}: {error}; akan diterjemahkan saat halamannya dibaca",
    "batch.note_incomplete": ("{incomplete} dari {units} unit halaman kembali tidak lengkap; yang tidak lengkap diminta "
                              "ulang"),
    "batch.note_unit_incomplete": ("unit halaman {unit}: terjemahan tidak lengkap; bagian yang kurang diterjemahkan "
                                   "saat halamannya dibaca"),
    "viewer.gone": "TASlation tidak dapat melihat jendela penampil. Pastikan jendela terbuka dan tidak diminimalkan.",
    "viewer.no_area": "TASlation tidak dapat melihat jendela penampil. Pastikan jendela terbuka dan tidak diminimalkan.",
    "viewer.windows_only": "penangkapan jendela hanya tersedia di Windows",
    "viewer.api_failed": "TASlation tidak dapat melihat jendela penampil. Pastikan jendela terbuka dan tidak diminimalkan.",
    "viewer.window_api_failed": "TASlation tidak dapat melihat jendela penampil. Pastikan jendela terbuka dan tidak diminimalkan.",
    "viewer.empty_rect": "TASlation tidak dapat melihat jendela penampil. Pastikan jendela terbuka dan tidak diminimalkan.",
    "viewer.error": "{detail}",
    "viewer.wayland_full_screen": "Buat penampil memenuhi seluruh layar: di Wayland, TASlation hanya membacanya selama ia memenuhi layar.",
    "viewer.wayland_asking": "Pilih jendela penampil di dialog berbagi milik desktop.",
    "viewer.wayland_stopped": "Jendela penampil tidak dibagikan lagi. Pilih penampil lagi di TASlation untuk membagikannya.",
    "viewer.wayland_not_shared": "Tidak ada jendela yang dibagikan. Pilih penampil lagi di TASlation untuk membagikannya.",
    "viewer.wayland_no_portal": "Desktop ini tidak memiliki portal berbagi layar, yang diperlukan TASlation di Wayland.",
    "viewer.wayland_no_window_source": "Desktop ini hanya membagikan seluruh layar, bukan satu jendela, yang diperlukan TASlation di Wayland.",
    "viewer.wayland_share_failed": "Desktop tidak membagikan jendela. Pilih penampil lagi di TASlation untuk mencoba lagi.",
    "viewer.wayland_asking_both": "Pilih jendela penampil di dialog berbagi milik desktop, dan juga layar tempat jendela itu berada, kecuali penampil akan memenuhi seluruh layar.",
    "viewer.wayland_asking_screen": "Pilih layar tempat penampil berada di dialog berbagi milik desktop: TASlation hanya mencari letak jendelanya di sana.",
    "viewer.wayland_fill_or_share": "Buat penampil memenuhi seluruh layar, atau pilih penampil lagi di TASlation untuk membagikan juga layar tempatnya berada: TASlation lalu menemukan jendelanya di sana.",
    "viewer.wayland_not_found": "TASlation tidak dapat menemukan jendela penampil di layar yang dibagikan. Pastikan jendela itu ada di layar tersebut dan tidak tertutup apa pun.",
    "viewer.wayland_screen_only": "Hanya sebuah layar yang dibagikan, bukan jendela penampil. Pilih penampil lagi di TASlation dan pilih jendelanya di dialog.",
    "viewer.wayland_screen_unseen": "TASlation tidak menerima gambar dari layar yang dibagikan, sehingga tidak dapat menemukan jendela penampil di sana. Buat penampil memenuhi seluruh layar: TASlation lalu membacanya tanpa layar itu.",
    "pipeline.stage_finding": "Mencari balon...",
    "pipeline.stage_reading": "Membaca teks {done}/{total}...",
    "pipeline.stage_translating": "Menerjemahkan {bubbles} balon dengan {translator}...",
    "pipeline.stage_rendering": "Menggambar halaman...",
    "pipeline.no_translator": "tidak ada penerjemah yang diatur",
    "pipeline.cancelled": "dibatalkan",
    "pipeline.from_cache": "{bubbles} baris ditampilkan dari terjemahan sebelumnya.",
    "pipeline.translated": "{bubbles} baris diterjemahkan dalam {seconds:.0f} dtk.",
    "pipeline.to_review": "{review} layak dilihat: Tinjau > Periksa terjemahan (halaman)...",
    "pipeline.page_error": "{error}",
    "pipeline.no_content": "Tidak ada halaman di penampil. Pastikan buku terbuka, atau pakai Berkas > Atur area baca secara manual...",
    "ollama.unreachable": "TASlation tidak dapat menjangkau program penerjemah. Tekan Terjemahkan sebentar lagi; program berjalan sendiri.",
    "ollama.model_missing": "Model terjemahan {model} belum terpasang. Jalankan install.cmd lagi untuk memasangnya.",
    "ollama.http_error": "Program penerjemah menolak ({status}). Tekan Terjemahkan untuk mencoba lagi; jika terulang, mulai ulang PC Anda.",
    "ollama.timeout": "Penerjemahan terlalu lama. Tekan Terjemahkan untuk mencoba lagi.",
    "ollama.connection_failed": "Program penerjemah berhenti menjawab. Tekan Terjemahkan untuk mencoba lagi.",
    "ollama.bad_json": "Program penerjemah memberi jawaban yang tidak dapat dipakai TASlation. Tekan Terjemahkan untuk mencoba lagi.",
    "ollama.reported_error": "Program penerjemah memberi jawaban yang tidak dapat dipakai TASlation. Tekan Terjemahkan untuk mencoba lagi.",
    "ollama.broke_off": "Program penerjemah memberi jawaban yang tidak dapat dipakai TASlation. Tekan Terjemahkan untuk mencoba lagi.",
    "ollama.bad_answer": "Program penerjemah memberi jawaban yang tidak dapat dipakai TASlation. Tekan Terjemahkan untuk mencoba lagi.",
    "ollama.not_loopback": "alamat program penerjemah harus berupa alamat http loopback (komputer ini), bukan “{url}”",
    "ollama.slow": "Program penerjemah lambat menjawab (mungkin masih memuat). Hentikan membatalkan halaman ini.",
    "ollama.no_answer": "Program penerjemah tidak menjawab selama {seconds:.0f} dtk, jadi TASlation memintanya lagi.",
    "ollama.restarting": "Program penerjemah masih tidak menjawab, jadi TASlation memulainya lagi...",
    "ollama.not_answering": ("Program penerjemah di komputer ini tidak menjawab. Mulai ulang program itu (atau mulai "
                             "ulang TASlation), lalu tekan Terjemahkan."),
    "ollama.loaded": "Penerjemah siap.",
    "ollama.loading": "Menyiapkan penerjemah...",
    "ollama.gpu_unusable": "Terjemahan berjalan di prosesor, karena program penerjemah tidak dapat memakai kartu grafis (drivernya mungkin terlalu lama). Menerjemahkan jadi lebih lambat.",
    "translator.failed": "{detail}",
    "ocr.model_missing": ("Bagian yang membaca teks Jepang tidak ada. Klik dua kali install.cmd di folder TASlation. Halaman yang sudah diterjemahkan tetap tampil."),
    "ocr.error": "{detail}",
    "ocr.one_reader": "Pembacaan teks Jepang berjalan dalam bentuk dasar. Klik dua kali install.cmd untuk meningkatkannya.",
    "layout.classical": "Teks di atas gambar dicari dengan cara dasar. Klik dua kali install.cmd untuk menemukan lebih banyak.",
    "health.ollama_not_installed": "Program penerjemah belum terpasang. Klik dua kali install.cmd di folder TASlation.",
    "health.ollama_no_answer": ("Program penerjemah tidak berjalan. Mulai ulang PC Anda, lalu buka TASlation lagi. Halaman yang sudah diterjemahkan tetap dapat dibaca."),
    "health.engine_library_missing": "Program penerjemah tidak dapat berjalan: pustaka sistem {library} tidak ada. Pasang pustaka itu dengan pengelola paket sistem Anda, lalu buka TASlation lagi. Halaman yang sudah diterjemahkan tetap dapat dibaca.",
    "health.ocr_missing": ("Bagian yang membaca teks Jepang tidak ada. Klik dua kali install.cmd di folder TASlation. Halaman yang sudah diterjemahkan tetap tampil."),
    "pipeline.no_text": "Tidak ada teks di halaman ini.",
    "rename.unreadable": "{path} tidak dapat dibaca. Pindahkan keluar dari {folder}, lalu coba lagi.",
    "rename.busy": "{path} tidak dapat dibuka sekarang. Tutup program yang menahannya, lalu coba lagi.",
    "rename.in_way": "{path} menghalangi. Pindahkan keluar dari {folder}, lalu coba lagi.",
    "rename.no_name": "Nama itu tidak menyebut buku apa pun; beri buku ini namanya sendiri.",
    "rename.same_name": "Buku ini sudah bernama {book}.",
    "store.protected": "{files} file tersimpan dilindungi: mulai sekarang hanya pengguna Windows ini yang dapat membukanya, di komputer ini.",
    "store.not_protected": "{files} file tersimpan belum dapat dilindungi: program lain sedang memakainya. TASlation akan mencoba lagi saat dimulai berikutnya.",
    "store.not_here": "{files} file tersimpan tidak dapat dibuka oleh pengguna Windows ini di komputer ini: disimpan oleh pengguna Windows lain atau di komputer lain, atau rusak. TASlation tidak pernah menimpanya: buku seperti itu dimulai dari awal, dan filenya disimpan di sebelahnya dengan nama baru. Untuk membawa terjemahan sebuah buku ke sini, ekspor terjemahan itu di tempat ia disimpan (Berkas > Rak terjemahan... > Ekspor terjemahan...) lalu impor file tersebut di sini (Impor...).",
    "store.set_aside": "Sebuah file tersimpan dari buku ini tidak dapat dibuka oleh pengguna Windows ini di komputer ini: disimpan oleh pengguna Windows lain atau di komputer lain, atau rusak. File itu disimpan sebagai {path}, dan buku ini dimulai dari awal di sini. Untuk membawa terjemahannya ke sini, ekspor di tempat ia disimpan (Berkas > Rak terjemahan... > Ekspor terjemahan...) lalu impor file tersebut di sini (Impor...).",
    # the translation model the target language chooses (translate/models.py, translate/plamo.py)
    "translator.model_missing": "Model terjemahan untuk bahasa ini, {name}, belum terpasang. Jalankan install.cmd lagi untuk memasangnya.",
    "translator.other_model": "Model terjemahan untuk bahasa ini, {name}, belum terpasang; untuk sementara menerjemahkan dengan {used}. Jalankan install.cmd lagi untuk memasang {name}.",
    "plamo.cannot_write": "Model yang dipilih di pengaturan tidak bisa menerjemahkan ke bahasa ini. Hapus translator_model dari berkas pengaturan, maka TASlation memilih sendiri model yang tepat.",
}

# Linux and macOS: the codes whose text above names install.cmd, as said where TASlation is installed again with
# install.sh, run in a terminal in its folder (`taslation.messages.TEMPLATES_ELSEWHERE`, `taslation.systemtexts`)
TEMPLATES_ELSEWHERE: dict[str, str] = {
    "ollama.model_missing": "Model terjemahan {model} belum terpasang. Untuk memasangnya, buka terminal di folder TASlation lalu jalankan ./install.sh lagi.",
    "translator.model_missing": "Model terjemahan untuk bahasa ini, {name}, belum terpasang. Untuk memasangnya, buka terminal di folder TASlation lalu jalankan ./install.sh lagi.",
    "translator.other_model": "Model terjemahan untuk bahasa ini, {name}, belum terpasang; untuk sementara menerjemahkan dengan {used}. Untuk memasang {name}, buka terminal di folder TASlation lalu jalankan ./install.sh lagi.",
    "ocr.model_missing": "Bagian yang membaca teks Jepang tidak ada. Buka terminal di folder TASlation lalu jalankan ./install.sh. Halaman yang sudah diterjemahkan tetap tampil.",
    "ocr.one_reader": "Pembacaan teks Jepang berjalan dalam bentuk dasar. Untuk meningkatkannya, buka terminal di folder TASlation lalu jalankan ./install.sh.",
    "layout.classical": "Teks di atas gambar dicari dengan cara dasar. Untuk menemukan lebih banyak, buka terminal di folder TASlation lalu jalankan ./install.sh.",
    "health.ollama_not_installed": "Program penerjemah belum terpasang. Buka terminal di folder TASlation lalu jalankan ./install.sh.",
    "health.ocr_missing": "Bagian yang membaca teks Jepang tidak ada. Buka terminal di folder TASlation lalu jalankan ./install.sh. Halaman yang sudah diterjemahkan tetap tampil.",
}

# Linux and macOS: the codes whose text above names a part of Windows (the PC, a Windows user), as said there
# (`taslation.messages.TEMPLATES_WORDS`, `taslation.systemtexts`); macOS's own words after them
TEMPLATES_WORDS: dict[str, str] = {
    "ollama.http_error": "Program penerjemah menolak ({status}). Tekan Terjemahkan untuk mencoba lagi; jika terulang, mulai ulang komputer Anda.",
    "health.ollama_no_answer": "Program penerjemah tidak berjalan. Mulai ulang komputer Anda, lalu buka TASlation lagi. Halaman yang sudah diterjemahkan tetap dapat dibaca.",
    "store.protected": "{files} file tersimpan dilindungi: mulai sekarang hanya pengguna ini yang dapat membukanya, di komputer ini.",
    "store.not_here": "{files} file tersimpan tidak dapat dibuka oleh pengguna ini di komputer ini: disimpan oleh pengguna lain atau di komputer lain, atau rusak. TASlation tidak pernah menimpanya: buku seperti itu dimulai dari awal, dan filenya disimpan di sebelahnya dengan nama baru. Untuk membawa terjemahan sebuah buku ke sini, ekspor terjemahan itu di tempat ia disimpan (Berkas > Rak terjemahan... > Ekspor terjemahan...) lalu impor file tersebut di sini (Impor...).",
    "store.set_aside": "Sebuah file tersimpan dari buku ini tidak dapat dibuka oleh pengguna ini di komputer ini: disimpan oleh pengguna lain atau di komputer lain, atau rusak. File itu disimpan sebagai {path}, dan buku ini dimulai dari awal di sini. Untuk membawa terjemahannya ke sini, ekspor di tempat ia disimpan (Berkas > Rak terjemahan... > Ekspor terjemahan...) lalu impor file tersebut di sini (Impor...).",
}
TEMPLATES_MAC_WORDS: dict[str, str] = {
    "ollama.http_error": "Program penerjemah menolak ({status}). Tekan Terjemahkan untuk mencoba lagi; jika terulang, mulai ulang Mac Anda.",
    "health.ollama_no_answer": "Program penerjemah tidak berjalan. Mulai ulang Mac Anda, lalu buka TASlation lagi. Halaman yang sudah diterjemahkan tetap dapat dibaca.",
}

# in an installed package (`taslation.messages.TEMPLATES_PACKAGED`): no install.cmd there
TEMPLATES_PACKAGED: dict[str, str] = {
    "ollama.model_missing": "Model terjemahan {model} belum terpasang. Tutup TASlation lalu buka lagi: TASlation kemudian menawarkan untuk mengunduhnya.",
    "translator.model_missing": "Model terjemahan untuk bahasa ini, {name}, belum terpasang. Berkas > Unduh model memasangnya.",
    "translator.other_model": "Model terjemahan untuk bahasa ini, {name}, belum terpasang; untuk sementara menerjemahkan dengan {used}. Berkas > Unduh model memasang {name}.",
    "ocr.model_missing": "Bagian yang membaca teks Jepang tidak ada. Tutup TASlation lalu buka lagi: TASlation kemudian menawarkan untuk mengunduhnya. Halaman yang sudah diterjemahkan tetap tampil.",
    "ocr.one_reader": "Pembacaan teks Jepang berjalan dalam bentuk dasar. Tutup TASlation lalu buka lagi: TASlation kemudian menawarkan untuk mengunduh yang kurang.",
    "layout.classical": "Teks di atas gambar dicari dengan cara dasar.",
    "health.ollama_not_installed": "Program penerjemah tidak ada di antara berkas TASlation. Perbaiki TASlation di Pengaturan > Aplikasi, atau pasang ulang.",
    "health.ocr_missing": "Bagian yang membaca teks Jepang tidak ada. Tutup TASlation lalu buka lagi: TASlation kemudian menawarkan untuk mengunduhnya. Halaman yang sudah diterjemahkan tetap tampil.",
}
