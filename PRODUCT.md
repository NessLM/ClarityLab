# ClarityLab
<!-- impeccable:product-schema 1 -->

## Platform
web

## Users and purpose
Aplikasi publik untuk memahami kualitas gambar dan melakukan transformasi citra. Proyek mata kuliah Pengolahan Citra dengan materi transformasi spasial dan frekuensi.

## Stack
Flask, OpenCV, NumPy, HTML, CSS, JavaScript. Target hosting Vercel; belum di-deploy pada tahap ini.

## Workflow and constraints
Upload satu JPG/JPEG/PNG sampai 10 MB. Browser menyiapkan salinan kerja JPG bila gambar melewati batas API 4 MiB, 3072 piksel pada sisi terpanjang, atau total 4.194.304 piksel. Langsung masuk Editor tanpa reload, tampilkan preview, lakukan analisis brightness/contrast/sharpness otomatis, tampilkan rekomendasi. File disimpan dalam memori browser dan diproses in-memory di backend tanpa database atau penyimpanan permanen. Refresh mengosongkan sesi. Tanpa akun atau riwayat.

## Scope and truth
Auto foto gelap memakai perlindungan tonal adaptif setelah kandidat Gamma/LIME/DUAL dan sebelum denoise pascapenerangan. Aktivasi mengikuti proporsi hampir hitam serta keberadaan area terang/rentang tonal; skor nol meneruskan hasil exposure lama persis. Koreksi berisiko dibatasi dengan tanh/smoothstep untuk menahan siluet dan highlight. Jalur Auto gelap mempertahankan perlindungan berbasis risiko ini; Manual kini mempunyai dua slider terpisah. Tiga kandidat Auto dan alur preview/download tetap. Kecocokan pada foto botol asli maupun foto malam belum diuji; statistik dan kekuatan dicatat dalam metadata.

Manual Fix menyediakan Gamma/Log/LIME/DUAL, gamma iluminasi, serta Sharpening/Richardson–Lucy/Wiener/CLS. Sigma dan kekuatan berlaku pada semua restorasi blur; iterasi hanya pada Richardson–Lucy dan regularisasi hanya pada Wiener/CLS. Noise memiliki aktivasi/kekuatan dan pass setelah penerangan. Perlindungan bayangan/highlight Manual memakai dua slider 0–100% dengan default 0%, tanpa gating histogram Auto. Pembauran koreksi dilakukan setelah intensitas dan sebelum noise lanjutan/restorasi, memakai sumber yang sudah melalui denoise awal. Nilai dicatat di metadata dan kembali ke 0 saat reset; jalur lama tetap ketika nonaktif. Kontrol metode tidak aktif disembunyikan/dinonaktifkan; preview manual tetap dua gambar. Preferensi pengguna mengutamakan noise bersih dengan detail sedikit lebih lembut: Auto foto gelap/buram memakai noise 1,25 dan restorasi 85%. Regresi fitur/kualitas/waktu proses belum diuji.

Auto Fix foto buram memakai tiga model restorasi luminansi: Hasil 1 damped Richardson–Lucy (8–20 iterasi adaptif), Hasil 2 Wiener, Hasil 3 CLS/Tikhonov dengan penalti Laplacian. Ketiganya memakai sigma Gaussian hasil penaksiran profil tepi asli yang sama (0,6–2,8 px, cadangan 1,5 px) dan pembatas noise/halo/warna bersama. Wiener/CLS memakai lantai regularisasi Auto yang lebih konservatif dan penguatan frekuensi maksimal 4 pada Auto/Manual. Restorasi menggantikan unsharp masking tambahan; pada foto gelap sekaligus buram, dilakukan setelah exposure dan pengurangan noise. Kode preset, label Hasil 1/2/3, pilihan download tetap. Penaksiran PSF masih heuristik dan hanya Gaussian isotropik; kualitas, ketepatan sigma, memori, dan waktu proses belum diuji. Narasi jurnal ada di docs/METODE_PENELITIAN_PHOTOFIX.md tanpa klaim hasil.

Untuk foto gelap, Auto Fix menggunakan tiga pendekatan exposure: gamma adaptif, adaptasi LIME dengan peta iluminasi, dan adaptasi DUAL dengan exposure fusion. Noise luminansi/warna diproses ulang setelah penerangan sebelum restorasi/penajaman. Solver dibatasi pada peta iluminasi sisi maksimum 128 piksel dan tidak menambah dependency. Label Hasil 1/2/3, radio Pilih, preview/download, serta Manual Fix tetap. Foto normal tetap melewati koreksi penerangan. Exposure dan pemulihan blur merupakan tahap terpisah; tes fitur, kualitas dan waktu proses diserahkan kepada pengguna.

Revisi Auto Fix 28 November 2026 mempertahankan gamma 1 untuk kecerahan normal dan melewati koreksi kontras global jika kontras cukup, mengikuti status pemeriksaan kualitas. Auto Fix menyediakan tiga alternatif pengurangan noise/penajaman dengan preview asli + tiga hasil dan pilihan download. Manual Fix, DocuClear, dan StencilMaker tetap memakai preview asli + satu hasil. Pengujian fitur/visual revisi ini diserahkan kepada pengguna.

Adaptasi berikutnya memisahkan peredaman noise luminansi/krominansi, memakai non-local means terbatas untuk luminansi, serta menambahkan masker struktur dan pembatas halo lokal pada sharpening. Prinsip dipelajari dari RawTherapee/darktable dan diimplementasikan dengan OpenCV/NumPy tanpa AI atau perubahan tampilan/API. Kualitas hasil, waktu proses, dan regresi fitur belum diuji; pengguna melakukan tes sendiri.

API health, analisis kualitas, dan PhotoFix sudah diimplementasikan. PhotoFix menyediakan Auto Fix, Manual Fix (gamma/log, contrast stretching, sharpening), preview sebelum–sesudah, reset, dan download JPG. Selalu mengolah gambar asli; hasil tidak menumpuk. Hasil JPG tidak mempertahankan transparansi/metadata. Laporan kualitas tetap merujuk asli. Verifikasi otomatis dan alur browser desktop selesai pada 24 November 2026; rincian dan batas pengujian ada di README.md.

DocuClear baru diimplementasikan: grayscale, contrast stretching, median filter opsional, thresholding adaptif, preview bersama, dan download PNG. Implementasi serta integrasi terbaru belum diuji; pengguna meminta melakukan pengujian sendiri. Hasil verifikasi PhotoFix di atas adalah catatan sebelum perubahan integrasi DocuClear.

StencilMaker diimplementasikan dengan threshold biner global 0–255 (default 128), image negative opsional, preview bersama, dan download PNG. Integrasi ketiga alat belum diuji ulang; pengguna melakukan pengujian sendiri. Konfigurasi Vercel disiapkan dengan entrypoint src/index.py, Python 3.12, dependency langsung terkunci, dan pengecualian file pengembangan. Build dan deployment Vercel belum dilakukan.

## Brand commitments
Nama ClarityLab, bahasa Indonesia. Pengguna belum memiliki identitas warna dan meminta saran.

Pengguna meminta teks antarmuka ringkas: hapus klaim tanpa akun/registrasi, tanpa AI, penyimpanan permanen, peringatan refresh pada footer, dan keterangan yang berulang atau tidak membantu tindakan. Tetap tampilkan bantuan parameter, batas file, status proses dan error yang berguna. Detail implementasi dan batas teknis disimpan di dokumentasi.
