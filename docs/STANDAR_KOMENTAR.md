# Standar komentar ClarityLab

Dokumentasi kode ditujukan untuk anggota tim yang membaca atau merawat implementasi. Bahasa penjelasan memakai Indonesia; nama fungsi, parameter, istilah API, dan penanda Args/Returns/Raises tetap mengikuti kode. Ini pilihan proyek, bukan klaim mengikuti seluruh konvensi suatu perusahaan.

## Pola yang diterapkan

Dokumentasi juga mencakup seluruh route, service pendukung, factory Flask, helper fixture Python, 54 skenario tes Python, dan 13 skenario frontend saat pembaruan ini. Route mencatat input HTTP implisit, bentuk respons, dan error yang benar-benar ditangani; metode tes menjelaskan tujuan serta alasan assertion tanpa menyatakannya sudah lulus. Jumlah skenario ini adalah cakupan dokumentasi saat ini, bukan metrik mutu atau hasil pengujian.

1. **Kontrak fungsi Python:** gunakan komentar `#` di atas definisi/decorator, tanpa blok triple-quote di dalam fungsi. Isi menjelaskan ringkasan tujuan, Args, Returns, Raises jika ada penolakan eksplisit, dan Notes untuk perilaku penting. Cantumkan bentuk array, dtype, urutan kanal, skala angka, satuan, dan arti keluaran tuple. Helper mengasumsikan input valid dari pemanggil kecuali disebutkan sebaliknya.
2. **Efek samping:** sebutkan perubahan in-place, penggunaan state/DOM, kepemilikan object URL, serta kemungkinan keluaran mengacu pada objek input. Jangan mengklaim salinan jika fungsi meneruskan array yang sama.
3. **Rumus:** jelaskan arti simbol, normalisasi, alasan pemilihan metode, serta konsekuensi parameter. Bedakan formulasi metode dari tambahan heuristik ClarityLab. Penjelasan panjang dan rujukan teori berada di PHOTOFIX.md agar kode tetap terbaca.
4. **JavaScript:** gunakan komentar baris `//` di atas fungsi/handler; jangan memakai `#` karena bukan sintaks komentar JavaScript. Penjelasan mencakup parameter dan efek proses; komentar lokal menjelaskan pembatalan request, respons usang, pelepasan memori, dan hubungan dengan backend. Dokumentasi tidak menyatakan error dilempar jika fungsi menangkapnya sendiri sebagai status UI.
5. **Tes:** dokumentasikan alasan fixture dan apa yang hendak dibuktikan. Nama test dan assertion menyatakan harapan, bukan hasil yang sudah lulus. Bedakan fixture sintetis, DOM tiruan, test client Flask, dan foto/browser nyata.
6. **Pemeliharaan:** perbarui komentar jika perilaku berubah. Jangan menambah TODO/FIXME tanpa masalah konkret, menyembunyikan implementasi di komentar, atau mengulang setiap assignment/perulangan. Fungsi kecil yang jelas cukup dijelaskan singkat.

Contoh informasi penting di kode inti:

- `_reduce_chroma_noise` mengubah Cr/Cb **in-place** dan mengembalikan boolean, bukan gambar baru.
- `protect_manual_exposure` dapat meneruskan objek `enhanced` saat nonaktif; pemanggil harus memahami alias tersebut.
- `frequency_deblur` mengembalikan gambar dan koefisien aktual; keluaran kedua None berarti dilewati.
- `photo_fix` memvalidasi parameter request, mengembalikan BGR uint8/settings, dan tidak menyimpan gambar ke disk.
- `applyFix` mengelola request dan DOM, sedangkan algoritma piksel tetap dijalankan Python.

## Dokumentasi alur JavaScript dan fixture tes

Fungsi bernama dan callback didokumentasikan sesuai perannya. Komentar baris `//` di atas definisi digunakan untuk kontrak fungsi dan helper yang memiliki parameter/keluaran; komentar sebelum event handler menjelaskan pemicu, efek samping, serta alasan pencegahan reload atau penolakan respons usang. Callback sederhana pada map/forEach tidak diberi kontrak panjang ketika tujuan kelompoknya sudah dijelaskan.

Pada `photo-fix.js`, perhatikan perpindahan URL dari `pendingUrls` ke `resultUrls`, pembatalan satu grup Auto, reset bersama ketiga alat, dan perbedaan mengubah slider dengan menekan Terapkan. Pada `upload.js`, perhatikan pemindahan URL lokal ke preview asli, nomor pilihan file, dan kedalaman drag/drop. Pada `quality.js`, controller aktif menentukan respons mana yang boleh mengubah panel. Pada `editor.js`, klik modifier mempertahankan perilaku browser dan popstate tidak menambah riwayat baru.

Pada `tests/frontend.test.cjs`, dokumentasi menjelaskan bahwa get/element, fetch, Image.decode, FormData, URL, dan respons sukses adalah tiruan terkontrol. Helper upload menunggu satu giliran event loop, bukan penyelesaian analisis otomatis. Helper respons tidak menjalankan algoritma Python. Stub focus/scroll tidak membuktikan aksesibilitas atau layout nyata. Komentar `#` di atas kelas tes Python merangkum lingkup suite dan keterbatasan fixture. Penambahan dokumentasi ini tidak menjalankan ulang test suite.

## Dasar pemilihan referensi

[Google Python Style Guide](https://google.github.io/styleguide/pyguide.html#38-comments-and-docstrings) menjadi rujukan isi kontrak fungsi; format akhirnya memakai komentar `#` di atas fungsi sesuai pilihan pengguna, bukan docstring Google-style. [PEP 8](https://peps.python.org/pep-0008/#comments) menekankan kejelasan dan konsistensi komentar; proyek memakai bahasa Indonesia untuk pembaca tim saat ini, sehingga ini bukan adopsi seluruh preferensi bahasa PEP 8.

[Google Engineering Practices](https://google.github.io/eng-practices/review/reviewer/looking-for.html#comments) membedakan komentar alasan implementasi dari dokumentasi tujuan/penggunaan fungsi. Artikel [Stack Overflow tentang komentar](https://stackoverflow.blog/2021/12/23/best-practices-for-writing-code-comments/) menekankan informasi yang mengurangi kebingungan dan menghindari pengulangan kode. [Airbnb JavaScript Style Guide](https://github.com/airbnb/javascript#comments) menjadi rujukan bentuk komentar JavaScript; proyek hanya mengadopsi bagian yang relevan.

[Anandastoon](https://anandastoon.com/karya/programmer-tips-berkomentar-di-kodingan/) dan [Coding 102](https://stackoverflow.blog/2023/02/13/coding-102-writing-code-other-people-can-read/) memberi konteks keterbacaan bagi rekan kerja. [Panduan Linux Kernel](https://www.kernel.org/doc/html/latest/process/coding-style.html#commenting) mendukung penjelasan tujuan dan bagian kompleks tanpa anotasi berlebihan; aturan format bahasa C-nya tidak diterapkan ke Python/JavaScript. [Diskusi Software Engineering Stack Exchange](https://softwareengineering.stackexchange.com/questions/315792/best-way-of-writing-comments-in-code) diperlakukan sebagai perspektif komunitas, bukan standar normatif; pertanyaannya ditutup sebagai berbasis opini.

Format XML documentation C# tidak diterapkan karena bahasa proyek ini Python/JavaScript. Referensi TechTarget yang diberikan tidak dapat diakses saat peninjauan dan tidak digunakan sebagai dasar. Tidak ada skill baru yang dibuat atau diinstal.

Dokumentasi tidak menjamin implementasi bebas kesalahan dan tidak menggantikan pengujian. Perubahan komentar kali ini diperiksa melalui perbandingan struktur kode Python tanpa docstring serta teks executable JavaScript tanpa komentar dokumentasi; kualitas foto dan perilaku browser belum diuji ulang.

Format saat ini mengikuti permintaan pengguna: penjelasan dipindahkan keluar dari body fungsi/kelas memakai `#` pada Python dan `//` pada JavaScript. Isi parameter/keluaran tetap dipertahankan. Metadata `__doc__` Python tidak lagi berisi penjelasan tersebut; komentar dibaca langsung dari source.
