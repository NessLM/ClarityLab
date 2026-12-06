# Peta proyek ClarityLab dan panduan presentasi

Panduan ini mengikuti berkas yang ada di proyek. Urutan pembangunan di bawah adalah cara menjelaskan atau membangun ulang arsitekturnya, bukan catatan tanggal pengerjaan. Komentar menjelaskan maksud kode; keberadaan komentar dan fungsi test bukan bukti bahwa pengujian sudah lulus.

## 1. Website ini dibuat memakai apa?

| Bagian | Teknologi | Peran |
| --- | --- | --- |
| Struktur halaman | HTML dan template Jinja | Menyusun Beranda, Editor, form, dan tempat preview. |
| Tampilan | CSS di `public/css/style.css` | Warna, ukuran, grid, kondisi responsif, dan status antarmuka. |
| Interaksi browser | JavaScript biasa | Upload, navigasi tanpa reload, request API, pilihan hasil, dan download. |
| Web server/backend | Python dengan Flask | Mengirim HTML, menerima request, memvalidasi data, dan memanggil service. |
| Operasi gambar | OpenCV | Konversi warna, filter, threshold, konvolusi, DFT, serta decoding/encoding. |
| Perhitungan array | NumPy | Statistik intensitas, masker, rumus piksel, dan pembatas nilai. |
| Pemeriksaan | unittest dan Node test runner | Menyimpan skenario service, API, dan alur frontend tiruan. |

JavaScript berjalan di browser. Python berjalan pada server lokal atau hosting. Keduanya bertukar data melalui HTTP; browser tidak menjalankan langsung fungsi Python. Library yang dipakai backend dicatat di `requirements.txt`. Proyek ini tidak memakai React dan tidak membutuhkan Node untuk melayani website Flask; Node dipakai pada berkas tes frontend.

## 2. Peta folder yang perlu dipahami

```text
ClarityLab/
├── run.py                    Menjalankan server lokal dengan debug
├── src/index.py              Membuat dan mengekspor objek Flask untuk hosting
├── config.py                 Konfigurasi batas request
├── requirements.txt          Dependency Python yang dipasang di environment
├── vercel.json               Konfigurasi target deployment Vercel
├── app/
│   ├── __init__.py           create_app: merakit aplikasi Flask
│   ├── routes/
│   │   ├── pages.py          URL halaman / dan /editor
│   │   └── image_api.py      URL /api/... untuk pengolahan dan analisis
│   ├── templates/
│   │   ├── index.html        Dokumen bersama Beranda dan Editor
│   │   ├── editor.html       Mewarisi index.html melalui Jinja
│   │   └── _editor.html      Isi workspace Editor dan seluruh kontrol
│   └── services/
│       ├── image_utils.py    Validasi/decode gambar upload
│       ├── quality_checker.py   Statistik kecerahan, kontras, ketajaman
│       ├── recommendation.py    Pesan saran dari status analisis
│       ├── photo_fix.py      Pengatur Auto Fix dan Manual Fix
│       ├── low_light.py      Exposure dan perlindungan tonal
│       ├── deblur.py         Estimasi sigma dan restorasi blur
│       ├── docu_clear.py     Pengolahan dokumen
│       └── stencil_maker.py  Threshold dan image negative
├── public/
│   ├── assets/logo.svg       Aset logo, bukan algoritma pengolahan foto
│   ├── css/style.css         Sistem tampilan dan layout
│   └── js/                  Penghubung antarmuka dengan API
├── tests/                    Skenario pemeriksaan; tidak dipanggil oleh tombol website
└── docs/                     Panduan teknis dan draf metode penelitian
```

`.venv` berisi environment dan dependency lokal, bukan kode fitur yang ditulis tim. `__pycache__` dan berkas `.pyc` adalah cache hasil kompilasi Python; baca/edit berkas `.py`, bukan `.pyc`. Jika ada folder `outputs`, jalur API yang sekarang memakai buffer memori untuk respons sehingga tidak bergantung pada penyimpanan hasil permanen di folder itu. Berkas tes gambar adalah fixture, bukan aset wajib tampilan.

## 3. Bagaimana frontend terintegrasi dengan Python?

```mermaid
sequenceDiagram
    participant U as Pengguna
    participant B as Browser / JavaScript
    participant F as Flask / API
    participant S as Service OpenCV + NumPy
    U->>B: Pilih JPG/PNG
    B->>B: Validasi awal, decode preview, simpan File asli
    B->>F: POST /api/quality (FormData)
    F->>S: Validasi gambar dan analyze_quality
    S-->>F: Angka/status kualitas
    F-->>B: JSON kualitas dan rekomendasi
    U->>B: Klik Auto atau Terapkan Manual
    B->>F: POST /api/photo-fix (File asli + parameter)
    F->>S: photo_fix(image, request.form)
    S-->>F: Array gambar BGR + settings
    F-->>B: Biner JPG + header metadata JSON
    B->>B: Blob URL untuk preview dan download
```

1. `run.py` mengimpor `app` dari `src/index.py`. Berkas tersebut memanggil `create_app()` dari `app/__init__.py`.
2. `create_app()` menentukan lokasi template dan file statis, memuat `Config`, serta mendaftarkan blueprint halaman dan API. Blueprint mengelompokkan route agar aplikasi tidak ditulis dalam satu berkas besar.
3. Browser membuka `/`. Flask menjalankan route di `pages.py`, kemudian Jinja menghasilkan HTML dari `index.html`. HTML memuat CSS dan empat script beratribut `defer`.
4. `upload.js` memeriksa format, ukuran, dan dimensi di browser. File dibuka sebagai preview melalui object URL, disimpan di `window.claritylab.file`, lalu analisis dimulai. Pemeriksaan server tetap dilakukan karena request dapat dikirim tanpa form browser.
5. `quality.js` membungkus File dalam FormData dan mengirim `fetch('/api/quality', ...)`. Flask membaca `request.files`, memvalidasi gambar, lalu mengembalikan JSON yang dipakai untuk mengisi panel kualitas.
6. `photo-fix.js` mengirim File asli dan nilai pengaturan sebagai FormData ke `/api/photo-fix`. File masuk melalui `request.files`; nilai seperti gamma/mode masuk melalui `request.form`. Data form awalnya berupa teks sehingga backend harus mengubah dan memvalidasi angkanya.
7. Service mengembalikan array BGR uint8 dan dictionary pengaturan. Route mengubah array menjadi JPG kualitas 90, mengirim biner gambar melalui body HTTP, dan menaruh metadata JSON dalam header `X-PhotoFix-Settings`.
8. Browser membaca `response.blob()`, membuat object URL, dan menampilkan hasil. Tautan download menunjuk blob yang sama. Mengunduh tidak menjalankan algoritma sekali lagi.

Auto membuat tiga request paralel, masing-masing satu kandidat. Hasil ditampilkan sesudah seluruh kandidat siap. Manual membuat satu hasil. AbortController, pemeriksaan identitas request, serta pelepasan object URL mencegah hasil lama menimpa pilihan baru dan membatasi penumpukan memori browser.

## 4. Fungsi empat berkas JavaScript pada gambar

| Berkas | Penjelasan singkat saat presentasi |
| --- | --- |
| `editor.js` | Menyimpan state bersama dan mengganti bagian halaman yang terlihat. History API mengganti URL tanpa reload penuh; Back/Forward juga diselaraskan. |
| `upload.js` | Menangani pemilihan/drag-and-drop file, validasi awal, preview asli, reset pemrosesan lama, dan pemicu analisis. |
| `quality.js` | Meminta analisis Python, menampilkan nilai/status/rekomendasi, dan menyediakan retry jika gagal. Panel mengacu pada gambar asli. |
| `photo-fix.js` | Mengirim parameter alat, menampilkan hasil, mengganti kandidat download, memperbarui output slider, serta menangani reset/error/timeout. Rumus piksel dijalankan di Python. |

Navigasi tanpa reload mempertahankan state yang berada di memori. Refresh membuat state baru. Ini bukan penyimpanan sesi permanen atau database.

## 5. Cara menjelaskan rumus yang penting

Panduan lengkap RL/Wiener/CLS, parameter, dan notasi array ada di [PHOTOFIX.md](PHOTOFIX.md). Ringkasan untuk presentasi:

| Rumus/operasi | Fungsi dan teori sederhana |
| --- | --- |
| Mean, standar deviasi, variansi Laplacian | Mean mengukur rata-rata terang; standar deviasi mengukur sebaran intensitas; variansi Laplacian mengukur variasi respons tepi. Ambang status adalah heuristik, dan noise dapat menaikkan skor Laplacian. |
| Gamma: `x^(1/gamma)` | Kurva nonlinier untuk mengatur intensitas 0–1. Dalam konvensi kode ini, gamma di atas 1 menerangkan; gamma 1 netral. |
| Log: `log(1 + 9x) / log(10)` | Membesarkan perbedaan pada intensitas rendah sambil mempertahankan endpoint 0 dan 1. Slider gamma tidak dipakai di jalur Log. |
| Stretching: `(I-low)*255/(high-low)` | Memetakan rentang terpilih ke 0–255. Persentil menahan pencilan; jika high=low, rumus dilewati untuk menghindari pembagian nol. |
| Kontras dan brightness | `(I-127.5)*2^(contrast/100)+127.5+brightness*2.55`: kontras mengubah jarak dari titik tengah; brightness menggeser intensitas. |
| Unsharp masking | `detail = I-Gaussian(I)`, lalu detail ditambahkan kembali dengan ambang noise. Mempertegas detail yang tersisa tanpa model pembalikan blur. |
| Model blur: `y=h*x+n` | Citra teramati adalah citra tajam yang dikonvolusikan PSF ditambah noise. PSF Gaussian di sini adalah pendekatan, bukan kernel sebenarnya yang diketahui. |
| Richardson–Lucy | Estimasi diburamkan kembali dan dibandingkan terhadap input, kemudian diperbarui berulang. Damping menahan koreksi setingkat noise. |
| Wiener | `conj(H)/(|H|²+K)`: pembalikan blur pada frekuensi diimbangi koefisien noise. |
| CLS/Tikhonov | `conj(H)/(|H|²+lambda*|P|²)`: penalti Laplacian menahan solusi yang terlalu berosilasi. Ini terkait dengan Wiener, dengan penalti berbeda. |
| Profil tepi / erf | Step yang diburamkan Gaussian membentuk transisi erf. Kode mencocokkan bentuk transisi untuk menaksir sigma; MSE pada tahap ini menilai kecocokan model tepi, bukan kualitas restorasi terhadap foto tajam. |
| LIME dan DUAL | LIME memakai peta iluminasi; DUAL menggabungkan exposure asli/terang/gelap. Solver conjugate gradient memperbaiki peta iluminasi, berbeda dari iterasi RL pada foto. |
| Smoothstep: `S(t)=3t²-2t³` | Membuat bobot transisi 0–1 dengan kemiringan nol di ujungnya agar batas perlindungan tonal tidak berubah mendadak. |
| Tanh: `32*tanh(delta/32)` | Hampir linear di dekat nol dan dibatasi mendekati ±32. Auto memakainya untuk menahan koreksi besar saat risiko tonal aktif. |
| Pembauran: `asal+w*(hasil-asal)` | w=0 mempertahankan sumber; w=1 memakai kandidat. Manual membentuk w dari dua slider proteksi dan masker tonal. |
| Threshold / negative | StencilMaker menghasilkan putih jika I>T dan hitam jika I<=T. Negative uint8 adalah 255-I. |
| Adaptive threshold | DocuClear menggunakan ambang lokal rata-rata Gaussian area 31x31 dikurangi 11. Berbeda dari satu ambang global untuk seluruh gambar. |

Koefisien, pembatas noise/halo, fallback sigma, dan kriteria risiko merupakan keputusan implementasi yang perlu dievaluasi. Jangan menyebut hasilnya optimal hanya karena rumus berasal dari metode yang dikenal. Rujukan teori dan atribusi tersedia di [panduan PhotoFix](PHOTOFIX.md), [draf metode penelitian](METODE_PENELITIAN_PHOTOFIX.md), dan [pemberitahuan referensi](../THIRD_PARTY_NOTICES.md).

## 6. Cara membaca berkas tes pada gambar

Pola dasarnya adalah **siapkan input → jalankan fungsi/request → periksa harapan**. `assertEqual` memeriksa kesamaan, `assertLess` memeriksa nilai yang diharapkan lebih kecil, sedangkan `assert_array_equal` membandingkan array piksel. Assertion bukan perintah memperbaiki gambar dan bukan catatan hasil pengujian.

| Berkas | Apa yang diperiksa |
| --- | --- |
| `test_app.py` | Halaman dan aset dapat diambil, analisis JPG/PNG, serta penolakan file kosong/rusak/terlalu besar. Test client Flask mensimulasikan HTTP tanpa browser nyata. |
| `test_low_light.py` | Peta iluminasi, perbedaan exposure, proteksi tonal, kondisi nol/nonaktif, serta rasio kanal pada fixture sintetis. |
| `test_deblur.py` | Estimasi sigma, restorasi tepi buatan, regularisasi, noise, halo, dan batas gambar. Acuan sintetis memungkinkan pemeriksaan error yang diketahui. |
| `test_photo_fix.py` | Gabungan pipeline Auto/Manual, validasi angka, metadata, serta respons API hasil gambar. |
| `frontend.test.cjs` | State dan alur JavaScript memakai DOM/fetch/Image tiruan di Node. Tidak menjalankan browser sungguhan atau menghitung kualitas foto. |

Contoh: gambar tepi tajam dibuat dengan NumPy, diburamkan dengan Gaussian yang sigmanya diketahui, kemudian direstorasi. Error kuadrat terhadap acuan tajam dapat diperiksa untuk fixture itu. Ini tidak membuktikan semua foto nyata menjadi lebih baik. Skenario yang membandingkan tiga sigma menguji sensitivitas solver, bukan menggambarkan tiga kandidat Auto saat ini yang memakai tiga metode berbeda.

Tes yang tersimpan belum tentu pernah dijalankan atau lulus. Pengujian fungsi, kualitas foto nyata, browser, dan performa perlu dilaporkan terpisah berdasarkan pelaksanaan aktual. Pekerjaan komentar/dokumentasi ini tidak menjalankan skenario tersebut.

## 7. Urutan membangun sistem seperti ini

1. Siapkan environment Python dan dependency dari `requirements.txt`.
2. Buat factory Flask yang mengatur template, aset statis, konfigurasi, dan blueprint.
3. Buat route HTML, susun halaman Jinja, lalu atur tampilan melalui CSS.
4. Buat service pengolahan sebagai fungsi Python yang menerima array dan parameter serta mengembalikan array hasil/settings.
5. Buat endpoint API yang memvalidasi upload, memanggil service, dan mengemas respons JSON atau biner.
6. Hubungkan tombol/form dengan fetch dan FormData pada JavaScript. Tangani loading, error, pembatalan, preview, dan download.
7. Tambahkan analisis kualitas dan keputusan Auto; sediakan form Manual untuk parameter eksplisit.
8. Simpan skenario tes untuk masing-masing lapisan dan dokumentasikan batas metode. Siapkan entry point/config hosting sesuai lingkungan deployment.

Menjalankan `python run.py` memulai server pengembangan lokal. `src/index.py` sendiri mengekspor objek aplikasi untuk diimpor hosting; isinya tidak perlu menduplikasi kode web. Konfigurasi deployment yang tersedia tidak membuktikan website sudah berhasil di-deploy.

## 8. Naskah presentasi singkat

“ClarityLab menggunakan Flask sebagai penghubung antara website dan pengolahan citra Python. HTML dan CSS membentuk halaman, sedangkan JavaScript menangani input serta mengirim File asli melalui API. Backend memvalidasi citra dan menggunakan OpenCV serta NumPy untuk menghitung kualitas dan menjalankan koreksi.

Pada PhotoFix, Auto menentukan koreksi berdasarkan kondisi gambar dan menampilkan tiga kandidat. Manual memberi kendali parameter kepada pengguna. Peredaman noise, pengendalian halo, dan perlindungan tonal digunakan untuk membatasi efek samping koreksi. Hasil dikirim kembali sebagai JPG dengan metadata parameter, kemudian digunakan bersama untuk preview dan download.

Kode dipisahkan menjadi route, service, dan frontend agar alurnya dapat dijelaskan per lapisan. Berkas tests menyimpan skenario pemeriksaan; keberhasilan fungsi dan peningkatan kualitas harus dibuktikan melalui pengujian aktual, bukan disimpulkan dari keberadaan metode atau komentar.”

Urutan demo yang dapat dipakai: buka Beranda → pilih gambar → jelaskan panel kualitas asli → jalankan Auto → pilih/download kandidat → terapkan Manual → tunjukkan metadata/ringkasan → jelaskan batas metode dan rencana evaluasi. Simpan hasil yang ingin dibandingkan sebelum mengganti proses karena preview memakai hasil terbaru.
