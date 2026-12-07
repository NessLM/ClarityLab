# ClarityLab

Konvensi dokumentasi fungsi, efek samping, dan penjelasan rumus dijelaskan di [Standar komentar ClarityLab](docs/STANDAR_KOMENTAR.md).

Untuk memahami struktur, integrasi website–Python, berkas tes, dan urutan presentasi, baca [Peta proyek dan panduan presentasi](docs/PETA_PROYEK_DAN_PRESENTASI.md). Rumus serta alur PhotoFix dijelaskan lebih lanjut di [panduan kode inti](docs/PHOTOFIX.md).

Aplikasi Flask untuk memeriksa dan memperbaiki kualitas gambar dengan OpenCV dan NumPy. Tampilan Beranda dan Editor memakai HTML, CSS, dan JavaScript tanpa framework tambahan.

## Jalankan di Windows

Dari folder proyek:

~~~powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe run.py
~~~

Buka http://127.0.0.1:5000. Dev server memakai debug dari run.py; gunakan hanya untuk pengembangan. Untuk preview tanpa debugger/reloader:

~~~powershell
.\.venv\Scripts\python.exe -m flask --app src.index:app run --no-debugger --no-reload --port 5000
~~~

## Kolaborasi melalui GitHub

Untuk anggota tim yang baru menyiapkan proyek:

~~~powershell
git clone https://github.com/NessLM/ClarityLab.git
cd ClarityLab
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe run.py
~~~

Gunakan Python 3.12. Virtual environment, cache, dan konfigurasi rahasia tidak ikut repository; setiap anggota membuat `.venv` sendiri. Untuk memakai perintah singkat, aktifkan environment dengan `.\.venv\Scripts\Activate.ps1`, lalu jalankan `python run.py`.

Untuk perubahan berikutnya, buat branch sendiri agar pekerjaan tim tidak saling menimpa:

~~~powershell
git switch main
git pull --ff-only
git switch -c fitur/nama-perubahan
# Edit file, lalu periksa perubahan sebelum commit.
git status
git add .
git commit -m "Jelaskan perubahan"
git push -u origin fitur/nama-perubahan
~~~

Buka pull request dari branch tersebut ke `main`. Setelah branch pernah dipush, perubahan berikutnya cukup di-commit lalu `git push`. Anggota tim memerlukan akses write dari pemilik repository untuk push langsung; siapa pun yang bisa membaca repository dapat clone.

## Persiapan Vercel

Konfigurasi deployment sudah disiapkan; belum dipublikasikan atau diuji build-nya di Vercel. Fitur dan tampilan tidak berubah pada tahap persiapan ini.

- `src/index.py` mengekspor instance Flask `app` dari factory yang sama dengan aplikasi lokal. `run.py` memakai instance tersebut untuk pengembangan.
- `.python-version` memilih Python 3.12. Vercel menentukan patch yang tersedia untuk seri tersebut.
- `requirements.txt` mengunci dependency langsung sesuai versi pada `.venv`: Flask 3.1.3, NumPy 2.5.5, OpenCV headless 4.14.0.94. Dependency transitif mengikuti resolver paket; ini bukan lockfile lengkap. Tidak diperlukan Gunicorn atau dependency frontend.
- `vercel.json` memakai preset Flask dengan durasi maksimum function 30 detik. File pengembangan dikecualikan dari bundle function. Templates dan services tetap disertakan.
- `public/` dikirim sebagai aset statis dan dilayani CDN Vercel pada URL yang sama (`/css`, `/js`, `/assets`); folder ini tidak dimasukkan ulang ke bundle Python. Flask tetap melayani aset yang sama pada server lokal.
- `.vercelignore` mengecualikan virtual environment, cache, data pengujian, metadata lokal dan `.env` dari upload deployment. `.gitignore` mengecualikan file lokal dari commit berikutnya; file yang sudah terlanjur tracked harus ditinjau terpisah.

Saat siap deploy melalui dashboard Vercel:

1. Push source ke repository GitHub, lalu import repository di Vercel.
2. Pilih root folder yang berisi `vercel.json`, `requirements.txt`, dan folder `src`. Gunakan **Framework Preset: Flask**.
3. Biarkan override Build Command, Install Command, dan Output Directory nonaktif agar preset menangani build. Aplikasi ini tidak memerlukan environment variable, database, atau penyimpanan upload.
4. Buat deployment Preview, lalu periksa `/api/health`, `/`, `/editor`, aset statis, upload dan hasil ketiga alat sebelum promosi ke Production.

Untuk preview menggunakan runtime Vercel, setelah Vercel CLI tersedia dan project terhubung, jalankan `vercel dev` dari root proyek. Server Flask lokal hanya memverifikasi aplikasi lokal dan tidak menggantikan build Vercel.

Browser menerima JPG/JPEG/PNG hingga 10 MB. Bila perlu, browser menyiapkan salinan JPG hingga 4 MiB, dengan sisi terpanjang hingga 3072 piksel dan total hingga 4.194.304 piksel. Sisi panjang yang lebih besar tidak menambah batas total piksel untuk Auto Fix. Batas request Flask 4 MiB + 64 KiB menyisakan ruang untuk multipart di bawah batas default Vercel 4,5 MB. Hasil API dibatasi 4 MiB. Performa dan kompatibilitas instalasi Linux perlu diperiksa pada deployment Preview.

Rujukan: [Flask di Vercel](https://vercel.com/docs/frameworks/backend/flask), [runtime Python](https://vercel.com/docs/functions/runtimes/python), dan [batas Functions](https://vercel.com/docs/functions/limitations).

## Yang tersedia

- Beranda responsif, pemilihan file dan drag-and-drop.
- Upload JPG/JPEG/PNG hingga 10 MB. File yang melebihi batas kerja diperkecil atau dikompres di browser. Editor menampilkan dimensi salinan yang dipakai.
- Preview gambar asli dan navigasi Beranda–Editor tanpa reload, termasuk Back/Forward.
- Analisis kecerahan, kontras, ketajaman dan rekomendasi dari POST /api/quality.
- PhotoFix Auto Fix dan Manual Fix: gamma, logaritmik, kecerahan, kontras, contrast stretching, serta kekuatan dan radius sharpening.
- DocuClear dengan hasil hitam-putih adaptif atau grayscale, serta pengurangan noise opsional.
- StencilMaker dengan threshold 0–255 dan image negative.
- Preview sebelum–sesudah, reset ke gambar asli, download JPG untuk PhotoFix serta PNG untuk DocuClear/StencilMaker.
- Status kosong, loading, sukses, error, dan retry.
- Satu gambar di memori browser; refresh mengosongkan sesi. Backend tidak menyimpan upload permanen.

DocuClear dan StencilMaker sudah diimplementasikan, tetapi integrasi terbaru belum diuji; pengujian diserahkan kepada pengguna sesuai permintaan. Konfigurasi Vercel sudah disiapkan; build dan deployment di Vercel belum dilakukan.

## Menggunakan PhotoFix

1. Pilih atau tarik satu JPG/PNG pada Beranda atau Editor. Preview asli dan analisis kualitas terbuka otomatis.
2. Pada bagian PhotoFix, klik **Jalankan Auto Fix**, atau buka **Manual Fix** untuk mengatur parameter sendiri.
3. Untuk Manual Fix, atur **Perlindungan bayangan** dan **Perlindungan highlight** bila dibutuhkan (0% nonaktif, nilai tinggi menahan perubahan pada area terkait). Pilih Gamma, Logarithmic, LIME, atau DUAL. Gamma iluminasi muncul untuk LIME/DUAL. Kecerahan dan kontras memakai 0 sebagai netral. Pilih Sharpening (kekuatan/radius), Richardson–Lucy (sigma/iterasi/kekuatan), atau Wiener/CLS (sigma/regularisasi/kekuatan). Aktifkan **Kurangi noise** bila dibutuhkan; kekuatan dan opsi pass setelah penerangan lalu dapat diatur. Klik **Terapkan Manual Fix**; slider tidak memanggil API setiap kali digeser.
4. Auto Fix menampilkan **Sebelum · Asli** dan tiga hasil berlabel **Hasil 1**, **Hasil 2**, dan **Hasil 3**. Desktop memakai grid 2 × 2; mobile menumpuk keempatnya. Radio bertuliskan **Pilih** di bawah hasil menentukan download; Hasil 1 menjadi pilihan awal, tanpa klaim sebagai hasil terbaik. Manual Fix tetap menampilkan dua gambar sebelum–sesudah.
5. Klik tombol download di bawah preview. Auto Fix memakai `<nama-asli>-photofix-<preset>.jpg` sesuai pilihan; Manual Fix memakai `<nama-asli>-photofix.jpg`. Browser dapat menambah nomor jika nama tersebut sudah ada.
6. **Reset ke asli** menghapus preview hasil, tautan download, dan mengembalikan parameter manual ke nilai netral. Gambar asli dan laporan kualitas tetap ada.

Setiap pemrosesan dimulai dari file yang dipilih atau salinan kerja yang disiapkan browser. Preview sebelum koreksi dan analisis kualitas memakai masukan yang sama, sehingga hasil percobaan sebelumnya tidak ikut diproses. Mengubah pengaturan manual membatalkan proses dan menghapus hasil lama sampai diterapkan lagi. Mengganti gambar juga mengosongkan hasil dan pengaturan. Navigasi Beranda–Editor tidak menghapus sesi; refresh menghapusnya.

Frontend meminta tiga hasil Auto Fix melalui tiga request paralel ke endpoint PhotoFix yang sama, dengan satu AbortController dan timeout bersama 30 detik. Masing-masing request mengirim file asli serta satu preset; batas upload/hasil tetap berlaku per request. Hasil baru ditampilkan setelah ketiganya selesai dan dapat didekode. Jika salah satu gagal, proses lain dibatalkan dan seluruh URL hasil sementara dilepas; pengguna dapat mencoba lagi. Perubahan pilihan download tidak memanggil API lagi. DocuClear dan StencilMaker tetap memakai dua gambar, asli dan satu hasil.

### Cara kerja dan batasan

Auto Fix foto gelap sekarang menambahkan perlindungan bayangan/highlight setelah Gamma/LIME/DUAL, sebelum denoise pascapenerangan. Risiko mengikuti proporsi hampir hitam, persentil terang, dan rentang tonal gambar asli. Bila risiko nol, hasil exposure lama diteruskan persis. Bila aktif, perubahan dibatasi halus dan dibobot menurut luminansi agar siluet serta highlight tidak ikut dipaksa terang. Manual Fix menyediakan slider perlindungan bayangan dan highlight 0–100% secara terpisah, default 0%. Rumus, ambang, dan batasan ada di [panduan kode](docs/PHOTOFIX.md#perlindungan-bayangan-dan-highlight-pada-auto); kecocokan foto botol asli dan foto malam belum diuji.

PhotoFix memisahkan luminansi dan krominansi untuk peredaman noise serta penajaman/restorasi; exposure LIME/DUAL memakai peta iluminasi/gain RGB. Urutan Manual Fix: pengurangan noise opsional, stretching opsional, transformasi Gamma/Log/LIME/DUAL, kontras/kecerahan, perlindungan bayangan/highlight pilihan, pass noise setelah penerangan opsional, lalu Sharpening atau restorasi blur. Parameter netral dengan noise nonaktif tetap mengembalikan salinan asli sebelum encoding JPG. Auto Fix memakai alur adaptif di bawah. Tidak menggunakan AI.

- **Auto Fix (revisi exposure dan deblurring, 28 November 2026, belum diuji):** keputusan mengikuti status `analyze_quality`. Kecerahan **Normal** (85–185) tetap melewati koreksi penerangan; kontras **Cukup** (simpangan baku minimal 38) melewati stretching/CLAHE. Pada foto yang tidak gelap, koreksi kontras rendah masih memakai stretching minimum–maksimum dan CLAHE (clip limit 2, grid 8 × 8), bobot `0.6 / (1 + estimasi_noise / 6)`, serta batas ukuran/detail/noise sebelumnya. Foto terlalu terang tetap memakai gamma adaptif menuju referensi 105–150, dibatasi 0,3–3. Foto **Terlalu Gelap** masuk ke tiga pendekatan exposure di bawah tanpa stretching/CLAHE. Foto **Berpotensi Buram** mendapat salah satu dari tiga metode restorasi jika simpangan baku luminansi asli minimal 3 dan sisi terkecil minimal 9 piksel. Restorasi dijalankan setelah exposure/peredaman noise, menggantikan unsharp masking tambahan. Pada foto lain, unsharp masking masih mengikuti variansi Laplacian setelah peredaman/koreksi, dengan batas 160 dan penjagaan noise/halo. Panel kualitas tetap merujuk gambar asli.
- **Tiga pendekatan untuk foto gelap:** Hasil 1 (`balanced`) memakai gamma adaptif dengan pembatas gain; Hasil 2 (`smooth`) memakai adaptasi LIME berupa pembagian terhadap peta iluminasi; Hasil 3 (`detail`) memakai adaptasi DUAL berupa koreksi gambar asli dan inversnya, kemudian penggabungan exposure. Ketiganya memakai faktor noise 1,25 sesuai preferensi hasil lebih bersih. Label tetap Hasil 1/2/3 dengan radio Pilih; ringkasan parameter menyebut metode yang diterapkan. Tidak ada pemeringkatan otomatis sebagai hasil terbaik. Pada foto yang juga buram, masing-masing exposure dilanjutkan dengan metode restorasi sesuai nomor hasil (Richardson–Lucy/Wiener/CLS). Untuk foto yang tidak gelap dan tidak buram, profil sebelumnya tetap digunakan: faktor sharpening/noise 1/1, 0,65/1,3, dan 1,35/0,8. Alternatif pada foto normal atau polos tetap bisa mirip.
- **Tiga metode untuk foto buram:** Hasil 1 memakai damped Richardson–Lucy; Hasil 2 memakai Wiener dengan noise-to-signal ratio; Hasil 3 memakai CLS/Tikhonov dengan penalti Laplacian. Sigma Gaussian ditaksir dari profil tepi luminansi asli dan dipakai sama pada ketiga metode; kekuatan tetap 85%. Estimator mencocokkan kurva erf pada kandidat sigma 0,6–2,8 piksel, dengan maksimal 32 profil dari 256 titik. Minimal enam profil dan rentang antarkuartil maksimal 0,8 diperlukan; jika tidak, dipakai cadangan 1,5 piksel. Ini heuristik Gaussian, belum estimasi motion blur atau PSF kamera terkalibrasi. Iterasi RL Auto mengikuti sigma/noise dalam rentang 8–20 dan berhenti dini jika perubahan di bawah `1e-5`. Wiener memakai `conj(H) / (|H|² + K)`; CLS memakai `conj(H) / (|H|² + λ|P|²)`, dengan P Laplacian diskret. Dari perkiraan rasio noise r, K = clip(max(0,0025, r), 0,001, 0,1) dan λ = clip(2 × max(0,0025, r), 0,001, 0,1). Wiener/CLS memakai DFT float32 dengan padding pantulan, penguatan maksimum 4, dan komponen DC dipertahankan. Koefisien dan batas penguatan ini heuristik konservatif, bukan hasil optimasi kualitas yang telah diuji.
- **Noise, halo, dan warna pada deblurring:** pada Richardson–Lucy, residual yang mendekati estimasi noise diberi damping dan rasio koreksi iterasi dibatasi 0,25–4. Wiener/CLS memakai regularisasi dan batas penguatan frekuensi. Ketiga metode berbagi pembatas akhir berikut. Perubahan akhir diberi masker struktur dan ambang noise, dibatasi maksimum 48 tingkat luminansi serta rentang minimum–maksimum lingkungan berdasarkan sigma dengan toleransi 10% kontras lokal. Kompensasi drift rata-rata hanya bekerja pada area restorasi aktif. Kanal Cr/Cb tidak direstorasi oleh algoritma deblurring; perubahan Y dibatasi lagi agar tidak menambah clipping RGB. Pengurangan noise warna yang sudah ada tetap berjalan terpisah. Ini menjaga rona dan pencahayaan keseluruhan, tanpa menjanjikan piksel RGB identik setelah filter/encoding JPG. Kernel yang tidak cocok masih dapat menghasilkan halo/artefak, dan diagnosis Laplacian tetap bisa keliru pada tekstur minim/noise. Kualitas serta waktu proses belum diukur.
- **Adaptasi LIME/DUAL yang dibatasi:** iluminasi awal adalah maksimum kanal RGB, diperhalus dengan weighted least squares. Sistem `I + Laplacian berbobot` diselesaikan dengan conjugate gradient berpreconditioner diagonal, maksimal 60 iterasi pada peta dengan sisi terpanjang 128 piksel, kemudian diinterpolasi ke resolusi asli. Bobot struktur dibatasi 100 dan regularisasi 0,15; gamma peta iluminasi 0,7. Ini pendekatan numerik terbatas, bukan reproduksi identik solver/paper referensi. DUAL memakai Mertens fusion OpenCV dengan bobot exposure 1, kontras/saturasi 0 untuk mendukung foto grayscale dan menghindari pemberian bobot besar pada grain. Untuk sisi terkecil di bawah 16 piksel, fusion memakai bobot well-exposedness per piksel tanpa piramida. Hasil fusion diproyeksikan ke gain luminansi yang sama pada kanal RGB; gain dibatasi 0,125–8 dan oleh highlight agar rasio kanal tidak dipotong karena clipping. Semua pendekatan mempertahankan resolusi; tidak ada AI atau dependency baru.
- **Noise setelah penerangan:** foto gelap mendapat estimasi ulang noise luminansi dan pass non-local means kedua setelah exposure, sebelum sharpening. Batas `h` pass ini 16, dibanding 10 pada pass awal. Noise warna juga ditangani ulang. Kekuatan sharpening memperhitungkan nilai noise terbesar sebelum/sesudah exposure. Flag `denoise_post` menyatakan apakah filter pascapenerangan diterapkan; tahap dilewati jika tidak ada estimasi noise yang cukup. Auto foto yang tidak gelap melewati pass tambahan ini; Manual Fix dapat mengaktifkannya secara eksplisit.
- **Manual Fix (kontrol restorasi/noise, belum diuji):** gamma global 0,3–3 (1 netral) dipakai hanya pada metode Gamma; Log memakai `log(1 + 9x) / log(10)`. LIME/DUAL memakai gamma iluminasi 0,3–1 (default 0,7), tanpa pembatas diagnosis otomatis; pengguna memilihnya secara eksplisit. Kecerahan/kontras tetap −100–100 (0 netral), memakai faktor kontras `2 ** (contrast / 100)` dan offset `brightness * 2.55` setelah transformasi. Stretching memakai persentil 2–98. Metode penajaman saling eksklusif: Sharpening 0–5/radius 0,5–5, atau restorasi blur dengan sigma 0,5–3 piksel dan kekuatan efek 0–100% (default 85%). Richardson–Lucy memakai iterasi bulat 4–24 (default 12); Wiener/CLS memakai regularisasi 0,001–0,1 (default 0,005). Kontrol metode yang tidak aktif disembunyikan/dinonaktifkan. Semua metode restorasi memakai proteksi luminansi/warna yang sama dengan Auto Fix dan tidak ditumpuk dengan Sharpening. Kekuatan 0 menonaktifkan restorasi.
- **Pengurangan noise manual:** checkbox Kurangi noise awalnya nonaktif agar reset tetap netral. Jika diaktifkan, kekuatan 0–2 (nilai awal 1,25) mengatur luminansi dan krominansi; nilai 0 menonaktifkan filter. Checkbox pass setelah penerangan awalnya tercentang tetapi hanya aktif jika noise diaktifkan. Noise juga dapat diproses sendiri tanpa mengubah exposure atau penajaman. Ambang noise dan proteksi halo tetap bekerja dalam algoritma restorasi meskipun filter noise eksplisit dimatikan. Tekstur halus bisa ikut melembut. Iterasi/kekuatan tinggi dapat menambah artefak dan waktu proses.
- **Preferensi noise Auto Fix:** sesuai pilihan pengguna, foto gelap/buram memakai faktor pengurangan noise 1,25 dan kekuatan restorasi 85%. Estimasi noise sebelum/sesudah koreksi ikut membatasi semua metode restorasi agar pass denoise tidak membuat algoritma menganggap residual sepenuhnya bebas noise. Hasil dapat lebih lembut; peningkatan kualitas belum diukur. Tidak ada metode yang dijamin paling baik untuk semua foto, dan nilai slider maksimum tidak selalu menghasilkan kualitas terbaik.
- **Perlindungan noise Auto dan Manual Fix (adaptasi 28 November 2026, belum diuji):** noise diperkirakan dari residual median filter 3 × 3. Pada estimasi minimal 1, luminansi diproses dengan OpenCV fast non-local means: patch 3 × 3, pencarian 11 × 11, dan `h = min(10, max(1, 0.8 * noise * faktor_profil))`. Pencarian dibatasi untuk menjaga beban tiga request Auto Fix. Kanal Cr/Cb diproses terpisah dengan bilateral filter 5 piksel jika noise pada masing-masing kanal terdeteksi. Kanal warna tidak diberi sharpening. Manual Fix yang seluruhnya netral dengan noise nonaktif tetap melewati semua filter dan mengembalikan salinan asli sebelum encoding. Header auto `denoise` aktif bila peredaman luminansi atau krominansi diterapkan.
- **Masker struktur dan kontrol halo:** setelah koreksi intensitas, sharpening memperkirakan ulang noise untuk ambang detail. Gradien Sobel pada luminansi yang dihaluskan membentuk masker bertahap, sehingga area tanpa struktur yang cukup mendapat sedikit atau tanpa penajaman. Hasil dibatasi ke rentang minimum–maksimum lingkungan 5 × 5 dengan toleransi 10% kontras lokal (minimal 0,5 tingkat intensitas), selain batas perubahan absolut 20. Tujuannya membatasi pinggiran terang/gelap di sekitar tepi tanpa menghilangkan seluruh efek sharpening. Angka parameter, API, serta tampilan tidak berubah. Estimasi noise/masker masih heuristik; tekstur halus bisa ikut melembut dan artefak JPEG belum tentu hilang. Waktu pemrosesan pada foto ukuran maksimum dan hosting belum diukur.
- Area dengan intensitas tunggal tidak direntangkan. Gambar hitam/putih polos tidak dipaksa berubah oleh Auto Fix.
- Auto Fix memakai heuristik; hasil tidak selalu lebih baik untuk setiap foto. Sharpening dapat mempertegas noise dan tidak memulihkan detail yang sudah hilang.
- Angka pada panel pemeriksaan kualitas tetap merujuk gambar asli, bukan hasil PhotoFix.
- Preview hasil dan download memakai blob JPG yang sama, kualitas encoder 90 dan resolusi tetap. Kompresi JPEG bersifat lossy; pengaturan netral sekalipun dapat menghasilkan piksel download yang berbeda dari asli. Transparansi PNG dan metadata asli tidak dipertahankan.
- Gambar tidak disimpan permanen di server. Hasil download menjadi file lokal yang disimpan browser atas permintaan pengguna.

Referensi pengembangan Manual Fix: [contoh unsharp masking scikit-image](https://scikit-image.org/docs/stable/auto_examples/filters/plot_unsharp_mask.html) menjelaskan pengaruh radius dan amount serta rumus `original + amount * (original - blurred)`. [Dokumentasi darktable](https://darktable-org.github.io/dtdocs/en/module-reference/processing-modules/sharpen/) menjelaskan pengaturan radius/kekuatan dan risiko penajaman berlebihan. Implementasi ClarityLab tetap memakai OpenCV/NumPy yang sudah tersedia, tanpa dependency baru. Auto Fix menggabungkan beberapa koreksi; sharpening manual saja tidak meniru perubahan kecerahan dan kontras Auto Fix.

Proyek open source terkait untuk mempelajari pengolahan foto: [RawTherapee](https://github.com/RawTherapee/RawTherapee) dan [darktable](https://github.com/darktable-org/darktable) merupakan aplikasi desktop pengolahan foto; [scikit-image](https://github.com/scikit-image/scikit-image) menyediakan library Python dan contoh algoritma. Ketiganya referensi pendekatan, bukan dependency baru atau layanan yang menerima foto pengguna.

Referensi exposure: [paper LIME](https://arxiv.org/abs/1605.05034) dan [implementasi Python LIME/DUAL oleh Souhaib Attaiki](https://github.com/pvnieo/Low-light-Image-Enhancement). Adaptasi PhotoFix memakai solver matrix-free NumPy/OpenCV yang dibatasi, tanpa matriks sparse resolusi penuh dan tanpa SciPy; atribusi serta lisensi MIT referensi ada di [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Jalur deblurring mengacu pada prinsip Richardson–Lucy dengan damping di [RawTherapee](https://rawpedia.pixls.us/sharpening/), [referensi scikit-image](https://scikit-image.org/docs/stable/api/skimage.restoration.html), serta rumus dan asumsi [Wiener](https://www.mathworks.com/help/images/ref/deconvwnr.html) dan [regularized deconvolution](https://www.mathworks.com/help/images/ref/deconvreg.html). Ini implementasi rumus memakai NumPy/OpenCV, bukan port kode MATLAB atau penambahan dependency. Kualitas/waktu proses belum dibandingkan pada foto pengguna.

### Contoh awal Manual Fix dan cara membaca kodenya

Panduan bersama untuk memahami metode, rumus yang diberi komentar, serta alur Auto/Manual tersedia di [Panduan kode inti PhotoFix](docs/PHOTOFIX.md). Narasi untuk naskah jurnal tersedia di [Draf metode penelitian](docs/METODE_PENELITIAN_PHOTOFIX.md); evaluasi belum diklaim.

Angka ini titik awal untuk dicoba, belum hasil pengukuran foto pengguna. Bandingkan dengan asli pada zoom 100% yang sama.

| Pengaturan | Buram, pencahayaan normal | Gelap, tidak buram |
| --- | --- | --- |
| Transformasi intensitas | Gamma, nilai 1 | LIME, gamma iluminasi 0,6 |
| Kecerahan / kontras / stretching | 0 / 0 / mati | 0 / 0 / mati |
| Metode penajaman | Wiener | Sharpening, kekuatan 0 |
| Sigma / regularisasi / kekuatan restorasi | 1,5 px / 0,005 / 70% | Tidak dipakai |
| Kurangi noise / kekuatan | Aktif / 1,25 | Aktif / 1,5 |
| Kurangi noise setelah penerangan | Mati | Aktif |

Jika foto buram masih bergrain/berhalo, coba regularisasi 0,01–0,02 atau turunkan kekuatan restorasi ke 50–60%. Untuk perbandingan Richardson–Lucy, mulai sigma 1,5 px, 8–12 iterasi, kekuatan 70%, dan noise 1,25. Nilai regularisasi Wiener dan CLS tidak setara kekuatannya meskipun angkanya sama. Jika LIME terlalu terang, turunkan gamma iluminasi ke 0,45–0,55; jika masih gelap, naikkan bertahap ke 0,7. Untuk foto gelap sekaligus buram, gabungkan LIME dengan Wiener setelah menilai exposure-nya. Penjagaan kanal warna tidak berarti RGB identik: luminansi memang berubah, noise warna disaring, dan JPG dikompresi.

Komentar Indonesia pada kode inti menjelaskan alasan tiap tahap. Urutan bacanya: `quality_checker.py::analyze_quality` menentukan kebutuhan koreksi; `photo_fix.py::photo_fix` memilih alur Auto/Manual dan memvalidasi parameter; `low_light.py::enhance_low_light` menangani pencahayaan; `deblur.py::deblur_luminance` dan `frequency_deblur` memulihkan blur; `_limit_restoration` membatasi noise/halo/drift; `photo_fix.py::_restore_luminance` menjaga batas RGB. Terakhir `image_api.py::transform_photo` mengirim JPG beserta metadata, lalu `photo-fix.js` menghubungkan hasil terpilih dengan preview dan download. Batas diagnosis dan parameter heuristik adalah keputusan implementasi ClarityLab, bukan jaminan dari paper referensi.

Adaptasi PhotoFix mempelajari masker kontras, penajaman selektif, dan pengendalian halo dari [dokumentasi sharpening RawTherapee](https://rawpedia.pixls.us/sharpening/) serta [modul ipsharpen.cc](https://github.com/RawTherapee/RawTherapee/blob/dev/rtengine/ipsharpen.cc). Penanganan noise luminansi/warna secara terpisah dan pilihan non-local means dipelajari dari [denoise (profiled) darktable](https://docs.darktable.org/usermanual/development/en/module-reference/processing-modules/denoise-profiled/); [modul sharpen.c](https://github.com/darktable-org/darktable/blob/master/src/iop/sharpen.c) juga menjadi rujukan mekanisme ambang penajaman. Ini implementasi terbatas untuk JPG/PNG menggunakan OpenCV/NumPy, bukan port modul desktop/RAW atau klaim kesetaraan hasil. Profil sensor/ISO kamera dan pipeline wavelet lengkap tidak diterapkan; noise diperkirakan dari gambar yang diunggah. Tidak ada AI atau dependency baru.

## API PhotoFix

`POST /api/photo-fix`, body `multipart/form-data`:

| Field | Nilai | Default |
| --- | --- | --- |
| `image` | File JPG/JPEG/PNG, maks. 4 MiB, sisi terpanjang 3072 piksel dan total 4.194.304 piksel | Wajib |
| `mode` | `auto` atau `manual` | `auto` |
| `preset` | `smooth`, `balanced`, atau `detail` (auto); satu request menghasilkan satu JPG | `balanced` |
| `method` | `gamma`, `log`, `lime`, atau `dual` (manual) | `gamma` |
| `gamma` | Angka finite 0.3–3 (manual) | `1` |
| `brightness` | Angka finite −100–100 (manual); negatif lebih gelap | `0` |
| `contrast` | Angka finite −100–100 (manual); negatif mengurangi kontras | `0` |
| `shadow_protection` | Angka finite 0–1 (manual); UI 0–100% | `0` |
| `highlight_protection` | Angka finite 0–1 (manual); UI 0–100% | `0` |
| `stretch` | String `true` atau `false` (manual) | `false` |
| `sharpen` | Angka finite 0–5 (manual) | `0` |
| `radius` | Angka finite 0.5–5 piksel (manual) | `2` |
| `restoration` | `sharpen`, `richardson-lucy`, `wiener`, atau `cls` (manual) | `sharpen` |
| `illumination_gamma` | Angka finite 0.3–1; dipakai LIME/DUAL | `0.7` |
| `deblur_sigma` | Angka finite 0.5–3 piksel; semua metode restorasi blur | `1.5` |
| `deblur_iterations` | Bilangan bulat 4–24; Richardson–Lucy | `12` |
| `deblur_strength` | Angka finite 0–1; UI menampilkan 0–100% | `0.85` |
| `deblur_regularization` | Angka finite 0.001–0.1; Wiener/CLS | `0.005` |
| `denoise_strength` | Angka finite 0–2; 0 nonaktif | `1` untuk kompatibilitas API lama; UI mengirim 0 jika checkbox mati |
| `denoise_post` | String `true` atau `false`; pass noise setelah koreksi intensitas | `false` untuk API lama; UI mengirim pilihan checkbox |

Dalam mode otomatis, backend memilih parameter dan mengabaikan parameter manual. Dalam mode manual, semua parameter divalidasi, termasuk gamma walaupun metode log dipilih. Gunakan titik untuk angka desimal pada request API; antarmuka menampilkan angka dalam format Indonesia.

Request manual lama tanpa `denoise_strength` mempertahankan perilaku sebelumnya: request netral mengembalikan asli, request koreksi aktif memakai noise strength 1 pada pass awal. Request baru dengan kekuatan noise eksplisit lebih dari 0 dapat menjalankan noise reduction saja. UI baru selalu mengirim field tersebut sesuai checkbox, serta field metode/parameter lain. Semua angka tetap divalidasi meskipun kontrol metode tersebut sedang tidak aktif.

Request manual lama tanpa `brightness`, `contrast`, atau `radius` tetap diterima. Kecerahan/kontras default netral; radius default berubah dari 1 piksel tetap menjadi 2 piksel, sehingga sharpening dengan kekuatan yang sama dapat menghasilkan tepi lebih tegas. Mode manual menambahkan ketiga parameter tersebut ke header pengaturan hasil. Request auto lama tanpa `preset` tetap menghasilkan satu JPG Hasil 1 (`balanced`). Kode preset dan akhiran nama download tetap dipertahankan untuk kompatibilitas; label antarmuka memakai Hasil 1/2/3. Header auto menambahkan `preset`, `radius`, dan `denoise` (boolean apakah peredaman noise diterapkan); field lama tetap tersedia.

Sukses: `200 image/jpeg` dengan `Content-Disposition: attachment`, `Cache-Control: no-store`, dan header `X-PhotoFix-Settings` berisi JSON parameter yang diterapkan. Respons berupa biner langsung, tanpa base64 atau file sementara di server.

Untuk foto gelap, header auto `method` sekarang dapat bernilai `gamma`, `lime`, atau `dual`. `gamma` tetap menunjukkan gamma global (1 untuk LIME/DUAL); gamma peta iluminasi dicatat terpisah sebagai `illumination_gamma: 0.7`. Boolean `denoise_post` mencatat peredaman noise pascapenerangan. Input API, kode preset, format JPG, dan nama download tetap; ringkasan frontend mengenali LIME/DUAL tanpa menambahkan kontrol baru.

Auto foto gelap menambahkan objek `exposure_protection` dengan `applied` (boolean), `strength` (0–1), `shadow_fraction`, `p10`, dan `p95`. Angka gamma/iluminasi menggambarkan kandidat exposure sebelum perlindungan tonal; hasil akhirnya dapat menerima pembauran lokal. Objek ini khusus Auto. Manual mengirim dan mencatat `shadow_protection` serta `highlight_protection` sebagai angka 0–1. Keduanya default 0 untuk mempertahankan request lama; tidak ada pemeriksaan risiko histogram pada pilihan Manual.

Header Auto/Manual menyertakan `deblur`: `null` jika restorasi tidak diterapkan, atau objek `{"method":"richardson-lucy","psf":"gaussian","sigma":1.5,"iterations":12,"strength":0.85}` dengan nilai aktual. `method` pada level atas tetap metode exposure. Untuk Wiener/CLS, objek tersebut memakai `method: "wiener"`/`"cls"` dan `regularization` aktual sebagai pengganti `iterations`. Pada semua restorasi blur, `sharpen`/`radius` unsharp masking bernilai 0; ringkasan menampilkan sigma, kekuatan, serta iterasi atau regularisasi sesuai metode. Auto menambahkan `deblur.sigma_estimation` berisi `source` (`edge-spread` atau `fallback`) dan jumlah `profiles` yang diterima. Sigma/iterasi/regularisasi aktual tetap dibaca oleh ringkasan yang ada. Manual tetap menggunakan sigma pengguna, tanpa penaksiran otomatis. Manual juga mencatat metode `restoration` yang dipilih; gambar polos/kecil atau efek 0 dapat menghasilkan `deblur: null`. `denoise_strength` mencatat kekuatan pilihan dan boolean `denoise`/`denoise_post` menyatakan filter yang diterapkan. Preview manual tetap dua gambar; Auto tetap asli + tiga hasil.

Error validasi: `400` dengan JSON `status` dan `message`. Hasil lebih besar dari 4 MiB ditolak dengan `413`; batas request Flask sebesar 4 MiB + 64 KiB juga dapat menghasilkan `413` HTML. Kegagalan encoding mengembalikan `500`. Frontend menangani respons error JSON maupun non-JSON dan timeout setelah 30 detik; pengguna dapat menjalankan proses lagi. Batas payload hosting sebenarnya belum diverifikasi melalui deployment.

## Menggunakan DocuClear

1. Upload foto dokumen menggunakan alur yang sama dengan PhotoFix.
2. Buka bagian **DocuClear** di Editor. Pilih **Hitam-putih** untuk tulisan atau **Grayscale** untuk mempertahankan gradasi.
3. Aktifkan **Kurangi noise** bila gambar berbintik. Opsi ini nonaktif secara default karena filter median dapat menghapus goresan tulisan tipis.
4. Klik **Terapkan DocuClear**. Preview bersama akan menampilkan **Sebelum · Asli** dan **Sesudah · DocuClear**.
5. Klik **Download hasil PNG** di bawah preview untuk menyimpan `<nama-asli>-docuclear.png`.
6. Klik **Reset ke asli** untuk menghapus hasil dan mengembalikan pengaturan semua alat ke default.

Semua alat memakai satu area hasil dan satu download. Hasil terbaru menggantikan hasil sebelumnya, tidak menumpuk transformasi. Memilih pengaturan lain menghapus hasil lama; klik terapkan lagi untuk menghasilkan preview baru. Mengganti gambar membatalkan proses yang masih berjalan. Laporan kualitas tetap merujuk gambar asli.

Urutan DocuClear: grayscale → median 3 × 3 (opsional) → contrast stretching persentil 2–98 → adaptive Gaussian threshold (mode hitam-putih, blok 31 dan C = 11). Bila rentang persentil datar, stretching dilewati. Mode grayscale berhenti sebelum thresholding. PNG menggunakan kompresi lossless dan mempertahankan resolusi, tetapi warna, transparansi, dan metadata asli tidak dipertahankan.

DocuClear tidak melakukan OCR, mengoreksi perspektif, merotasi halaman, atau memulihkan tulisan yang hilang. Thresholding dan stretching dapat menghilangkan detail tipis atau mengubah area gelap yang rata; coba grayscale atau nonaktifkan pengurangan noise bila perlu.

### API DocuClear

`POST /api/docu-clear`, body `multipart/form-data`:

| Field | Nilai | Default |
| --- | --- | --- |
| `image` | JPG/JPEG/PNG dengan batas upload yang sama | Wajib |
| `mode` | `binary` atau `grayscale` | `binary` |
| `denoise` | String `true` atau `false` | `false` |

Sukses: `200 image/png`, `Content-Disposition: attachment`, `Cache-Control: no-store`, dan header `X-DocuClear-Settings` berisi JSON `mode` serta `denoise` yang diterapkan. Validasi gagal mengembalikan `400` JSON; hasil lebih dari 4 MiB ditolak dengan `413`; kegagalan encoding mengembalikan `500`. Request terlalu besar dapat menghasilkan `413` HTML dari Flask. Frontend memakai penanganan error dan timeout 30 detik yang sama dengan PhotoFix. Preview dan download menggunakan blob hasil yang sama.

## Menggunakan StencilMaker

1. Upload gambar, lalu buka bagian **StencilMaker** di Editor.
2. Atur **Threshold** antara 0 dan 255 (default 128). Sebelum efek negatif, intensitas grayscale di atas threshold menjadi putih; intensitas lainnya menjadi hitam.
3. Aktifkan **Negatif** untuk menukar hitam dan putih setelah thresholding.
4. Klik **Buat stencil**, bandingkan preview sebelum–sesudah, lalu klik **Download hasil PNG** di bawah preview.
5. File disimpan sebagai `<nama-asli>-stencilmaker.png`. Reset ke asli menghapus hasil dan mengembalikan pengaturan seluruh alat ke default.

Pemrosesan selalu dimulai dari gambar asli: grayscale → threshold biner global → image negative opsional. Resolusi tetap, hasil hanya bernilai 0/255, dan PNG tidak menambahkan kompresi lossy. Warna, transparansi, dan metadata asli tidak dipertahankan. Thresholding global dapat menghilangkan detail pada gambar dengan pencahayaan tidak merata; sesuaikan ambang sesuai gambar. StencilMaker tidak menambahkan jembatan penghubung yang diperlukan untuk stencil potong fisik.

### API StencilMaker

`POST /api/stencil-maker`, body `multipart/form-data`:

| Field | Nilai | Default |
| --- | --- | --- |
| `image` | JPG/JPEG/PNG dengan batas upload yang sama | Wajib |
| `threshold` | Bilangan bulat 0–255 | `128` |
| `negative` | String `true` atau `false` | `false` |

Sukses: `200 image/png`, `Content-Disposition: attachment`, `Cache-Control: no-store`, dan header `X-StencilMaker-Settings` berisi JSON threshold serta status negatif yang diterapkan. Validasi gagal mengembalikan `400` JSON; hasil lebih dari 4 MiB ditolak dengan `413`; kegagalan encoding mengembalikan `500`. Batas request Flask, timeout, pembatalan respons lama, preview, dan download mengikuti alur bersama PhotoFix/DocuClear.

Implementasi StencilMaker dan perubahan integrasi bersama belum dijalankan atau diuji oleh agen, sesuai permintaan pengguna. Checklist untuk pengujian mandiri: coba threshold 0/128/255, negatif aktif/nonaktif, gambar seragam, download PNG, reset, ganti gambar saat proses berjalan, dan bergantian memakai ketiga alat. Pastikan negatif membalik hasil normal, nama/format download sesuai alat terakhir, dan hasil lama tidak muncul kembali.

## Struktur antarmuka

- app/templates/index.html: dokumen bersama, Beranda, navigasi, footer.
- app/templates/editor.html: memakai dokumen bersama pada URL /editor.
- app/templates/_editor.html: preview, analisis dan rekomendasi.
- public/css/style.css: tema dan tata letak responsif.
- public/js/editor.js: state memori dan History API.
- public/js/upload.js: validasi, preview, dan drag-and-drop.
- public/js/quality.js: request analisis, pembatalan request lama, laporan dan retry.
- public/js/photo-fix.js: kontrol ketiga alat dan alur bersama pembatalan proses, preview hasil, reset dan download.
- app/services/photo_fix.py: validasi parameter dan transformasi luminansi.
- app/services/low_light.py: adaptasi bounded LIME/DUAL, solver iluminasi, pembatas gain RGB dan exposure fusion.
- app/services/deblur.py: Richardson–Lucy, Wiener dan CLS pada luminansi, pembatas bersama noise/halo dan drift tonal.
- app/services/docu_clear.py: validasi mode, grayscale, filtering, contrast stretching dan thresholding dokumen.
- app/services/stencil_maker.py: validasi threshold, thresholding biner dan image negative.
- app/routes/image_api.py: API analisis kualitas dan endpoint biner ketiga alat.

Fondasi Flask, API analisis kualitas, validasi upload, dan konfigurasi sebelumnya tetap dipakai. Ketiga alat menggunakan service dan endpoint terpisah tanpa dependency tambahan.

## Pengujian

Revisi perlindungan Manual menambahkan skenario kekuatan bayangan/highlight yang independen, kondisi netral/nonaktif, validasi batas/NaN/infinity, metadata API, payload persentase, ringkasan hasil, reset 0%, serta preview dua gambar dan download. Skenario disiapkan tetapi tidak dijalankan sesuai permintaan pengguna; pemeriksaan terbatas pada sintaks dan konsistensi integrasi.

Skenario perlindungan exposure disiapkan untuk scene underexposure dengan highlight kecil yang harus meneruskan hasil lama, scene gelap berkontras tinggi yang mempertahankan bayangan/highlight, rasio warna RGB, metadata ketiga kandidat/API, dan jalur Manual yang tetap. Tes fitur/foto/browser tidak dijalankan sesuai permintaan pengguna. Pemeriksaan sintaks dan konsistensi dokumen tidak membuktikan kualitas maupun pelestarian foto botol yang asli.

Revisi adaptasi blur menambahkan skenario profil tepi vertikal/diagonal pada beberapa lebar Gaussian, fallback ketika informasi tidak cukup, kesamaan sigma antarmetode, dan metadata API. Skenario tersebut disiapkan tetapi belum dijalankan; pengguna menguji foto/browser sendiri. Pemeriksaan sintaks tidak membuktikan peningkatan kualitas, ketepatan sigma, atau waktu proses.

Revisi awal tiga metode blur mengganti variasi sigma Auto Fix dengan Richardson–Lucy/Wiener/CLS; sigma pada tahap itu masih tetap 1,5. Skenario disiapkan untuk pemulihan tepi sintetis, regularisasi dan kekuatan efek, batas/noise/halo, krominansi, validasi API, metadata, kontrol kondisional/reset, serta pilihan preview/download. Tes tersebut belum dijalankan karena pengguna menguji sendiri; hanya sintaks Python/JavaScript/Jinja dan konsistensi diff diperiksa. Kualitas, waktu proses, dan memori DFT pada resolusi maksimum belum diukur.

Revisi kontrol Manual Fix menambahkan skenario LIME/DUAL dengan gamma iluminasi, Richardson–Lucy dengan sigma/iterasi/kekuatan pilihan, noise reduction saja dan kondisi nonaktif, validasi batas/NaN/infinity/iterasi pecahan, payload frontend, kontrol kondisional, reset, serta ringkasan dan download manual dua gambar. Auto noise 1,25/restorasi 85% dicatat dalam regresi. Tes belum dijalankan; pengguna menguji foto/browser sendiri. Pemeriksaan sintaks tidak membuktikan kualitas atau waktu proses, khususnya iterasi manual hingga 24 pada foto besar.

Revisi Richardson–Lucy menambahkan skenario pemulihan tepi dengan blur Gaussian yang diketahui, tiga perkiraan PSF, noise/halo, tepi yang tidak membungkus, gambar polos/kecil, pemeliharaan krominansi/rata-rata luminansi, metadata API, dan ringkasan/download kandidat terpilih. Regresi lama yang hanya mengharapkan variasi unsharp masking pada input buram diperbarui untuk jalur deconvolution. Tes fitur/foto/browser belum dijalankan atas permintaan pengguna; pemeriksaan hanya sintaks dan konsistensi diff. Biaya hingga 12 iterasi per kandidat pada resolusi maksimum serta gabungan exposure + restorasi belum diukur terhadap timeout 30 detik.

Revisi LIME/DUAL menambahkan skenario tiga metode exposure pada citra gelap, perbedaan output pada scene uji, gain/rasio kanal warna, peta iluminasi finite, gambar hitam/kecil dan highlight, pass noise setelah exposure, metadata API, serta ringkasan LIME/DUAL di frontend. Regresi kecerahan normal tetap dipertahankan. Tes tersebut belum dijalankan sesuai permintaan pengguna; hanya sintaks dan konsistensi diff yang diperiksa. Batas waktu 30 detik dan beban tambahan solver/fusion/denoise pada file maksimum belum diukur.

Adaptasi sharpening/noise menambahkan skenario struktur berulang dengan noise sintetis (galat turun sambil mempertahankan perbedaan detail), batas halo pada tepi kontras, serta pengurangan noise warna dengan rata-rata luminansi/krominansi yang tetap dekat dengan input. Tes baru dan tes regresi lama belum dijalankan pada revisi ini, sesuai permintaan pengguna. Pemeriksaan sintaks bukan pengujian kualitas atau kecepatan proses.

Revisi tiga alternatif Auto Fix menambahkan skenario batas kecerahan normal, kontras cukup yang tidak memicu koreksi global, variasi preset, validasi API, empat preview, pemilihan download tanpa request baru, kembali ke dua preview Manual Fix, pembatalan tiga request, kegagalan salah satu hasil, dan pelepasan object URL. Pada revisi ini hanya sintaks dan konsistensi diff yang diperiksa; tes fitur/browser serta penilaian foto nyata diserahkan kepada pengguna.

Skenario regresi PhotoFix diperbarui pada 28 November 2026 untuk arah kecerahan/kontras, pengaruh radius/kekuatan pada tepi buram, validasi parameter, pengiriman slider, ringkasan hasil, reset, serta preview/download. Ditambahkan kasus noise sintetis: membandingkan sharpening terlindungi dengan unsharp masking tanpa perlindungan, menjaga perbedaan tepi, mencegah Auto Fix merentangkan noise pada foto hampir polos, serta memastikan koreksi kecerahan meredam noise dan pengaturan netral tetap identik. Tes tersebut belum dijalankan pada revisi ini; pengguna melakukan pengujian sendiri. Hasil verifikasi historis di bawah bukan bukti bahwa revisi terbaru sudah lolos.

~~~powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
node --test tests/frontend.test.cjs
~~~

Hasil verifikasi PhotoFix pada **24 November 2026**, sebelum penambahan DocuClear dan perubahan alur preview bersama:

| Pemeriksaan | Hasil |
| --- | --- |
| 11 tes Python | Lolos: halaman/API, batas upload, arah gamma/log, citra polos, stretching, sharpening, validasi parameter, dan regresi detail terang yang jarang muncul |
| 7 tes JavaScript | Lolos: upload, navigasi, retry, pemrosesan dari asli, pembatalan respons lama, reset dan tautan download |
| Opera GX desktop, Flask lokal | File picker → upload → analisis → Auto Fix → before–after → download JPG selesai |
| Manual gamma 1,55 dan sharpening 0,4 | Preview berubah, parameter hasil sesuai, download JPG selesai |
| Manual logaritmik dan contrast stretching | Proses berhasil, gamma nonaktif, ringkasan sesuai |
| Reset ke asli | Parameter kembali netral, hasil/download tersembunyi, preview asli tetap tampil |
| Pemeriksaan dua file download | Auto 12.887 byte dan manual gamma 10.946 byte; keduanya dapat didekode sebagai 640 × 480 dan byte-nya identik dengan keluaran API untuk parameter yang sama |

Citra uji sintetis tersedia di `tests/photofix-sample.png`. Untuk mengulang secara manual, gunakan file ini dan alur PhotoFix di atas. Hasil Auto Fix mempertahankan tulisan terang yang menempati sebagian kecil gambar; regression test berada di `tests/test_photo_fix.py`.

Tes JavaScript memakai DOM/jaringan simulasi. Screenshot Beranda, Editor, dan panel PhotoFix kosong sudah diperiksa pada ukuran 1440 × 900 serta 390 × 844; interaksi before–after dan download di atas diuji langsung pada browser desktop. Pengujian di perangkat mobile fisik, lintas-browser, deployment, dan penilaian pada kumpulan foto nyata belum dilakukan.

### Checklist DocuClear untuk pengguna

Implementasi DocuClear belum dijalankan, dites, atau diperiksa melalui browser oleh agen, sesuai permintaan pengguna. Hasil tes PhotoFix di atas merupakan catatan sebelumnya, bukan verifikasi ulang integrasi terbaru.

- Coba dokumen JPG dan PNG di kedua mode; pastikan preview asli tetap utuh dan label hasil sesuai.
- Coba pengurangan noise aktif/nonaktif pada tulisan tipis dan gambar berbintik.
- Download hasil PNG, buka file tersebut, dan cocokkan dengan preview serta resolusi aslinya.
- Bergantian jalankan PhotoFix dan DocuClear; periksa label, format download JPG/PNG, dan hasil terbaru.
- Ubah pengaturan, reset ke asli, dan ganti gambar saat proses berjalan; pastikan hasil lama tidak muncul kembali.
- Coba navigasi Beranda–Editor, error jaringan, gambar tidak valid, batas ukuran/resolusi, dan tampilan mobile.
