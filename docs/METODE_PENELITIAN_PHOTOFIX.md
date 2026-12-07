# Draf metode penelitian PhotoFix

Dokumen ini mengikuti implementasi ClarityLab pada 28 November 2026, termasuk penaksiran sigma blur dari profil tepi. Bagian evaluasi masih berupa rencana; tidak ada klaim peningkatan kualitas atau keberhasilan pengujian. Jumlah dan sumber citra, perangkat pengujian, serta penilaian pengguna perlu dilengkapi sesuai pelaksanaan penelitian. Rujukan di bawah perlu diformat kembali mengikuti gaya sitasi jurnal tujuan.

## 1. Fokus dan tahapan penelitian

Penelitian ini berfokus pada penyempurnaan fitur pengolahan foto PhotoFix pada aplikasi berbasis web ClarityLab. Penyempurnaan diarahkan pada penyesuaian pencahayaan, kontras, ketajaman, dan pengendalian noise melalui pengolahan citra tanpa model kecerdasan buatan. Sistem menyediakan Auto Fix untuk menentukan koreksi berdasarkan kondisi citra serta Manual Fix untuk memberikan kendali parameter kepada pengguna. Kedua mode menggunakan komponen pengolahan yang sama agar koreksi dapat ditelusuri dari parameter dan urutan prosesnya.

Tahapan metode meliputi penerimaan dan validasi citra, analisis kualitas awal, pengurangan noise, koreksi intensitas sesuai kebutuhan, penajaman atau restorasi blur, pengendalian artefak dan warna, serta penyajian hasil. Implementasi menggunakan Python, Flask, OpenCV, dan NumPy pada backend, dengan JavaScript untuk pengiriman citra, preview, pemilihan hasil, dan download. Penelitian tidak menggunakan proses pelatihan model.

## 2. Penerimaan citra dan analisis kualitas awal

Citra masukan menggunakan JPG/JPEG/PNG hingga 10 MB. Apabila perlu, browser menyiapkan salinan kerja JPG sebelum mengirim citra ke API. Backend memvalidasi ekstensi, ukuran maksimal 4 MiB, keberhasilan decoding, serta sisi terpanjang maksimal 3072 piksel dan total maksimal 4.194.304 piksel. OpenCV membaca citra sebagai tiga kanal BGR. Preview, analisis, serta setiap percobaan Auto Fix dan Manual Fix memakai masukan yang sama sebelum koreksi sehingga transformasi dari percobaan sebelumnya tidak terakumulasi.

Analisis awal dilakukan pada citra grayscale. Kecerahan diukur menggunakan rata-rata intensitas, kontras menggunakan simpangan baku intensitas, dan indikasi ketajaman menggunakan variansi respons Laplacian. Untuk citra grayscale \(I\) yang mempunyai \(N\) piksel, ketiga ukuran dinyatakan sebagai:

\[
\mu = \frac{1}{N}\sum_{p=1}^{N} I_p,
\qquad
c = \sqrt{\frac{1}{N}\sum_{p=1}^{N}(I_p-\mu)^2},
\qquad
q = \operatorname{Var}(\nabla^2 I).
\]

Kecerahan dikategorikan terlalu gelap apabila \(\mu < 85\), normal apabila \(85 \leq \mu \leq 185\), dan cenderung terang apabila \(\mu > 185\). Kontras dianggap rendah apabila \(c < 38\). Citra diberi indikasi berpotensi buram apabila \(q < 65\). Nilai ambang tersebut merupakan heuristik implementasi ClarityLab dan tidak diperlakukan sebagai standar mutu universal. Variansi Laplacian dapat meningkat akibat noise, sedangkan area yang sedikit tekstur dapat menghasilkan nilai rendah meskipun tidak mengalami blur optik.

## 3. Pemisahan luminansi dan pengurangan noise

Untuk proses koreksi, citra BGR dikonversi ke YCrCb. Kanal Y digunakan sebagai komponen luminansi, sedangkan Cr dan Cb menyimpan komponen krominansi. Penajaman dan dekonvolusi bekerja pada luminansi agar kanal warna tidak ikut diberi penguatan detail secara langsung.

Tingkat noise diperkirakan dari median nilai absolut residual antara luminansi dan hasil median filter 3 × 3, dikalikan faktor 1,4826. Perkiraan ini digunakan sebagai pendekatan praktis terhadap tingkat gangguan, bukan sebagai pengukuran noise sensor yang diketahui. Jika estimasi noise mencapai sedikitnya satu tingkat intensitas dan pengurangan noise aktif, luminansi diproses dengan fast non-local means. Ukuran patch adalah 3 × 3 dan jendela pencarian 11 × 11. Kekuatan filter mengikuti estimasi noise dan faktor pengurangan yang dipilih, dengan batas parameter \(h\) sebesar 10 pada tahap awal dan 16 pada tahap setelah penerangan.

Noise pada Cr/Cb diperkirakan secara terpisah dan dapat dikurangi menggunakan bilateral filter. Pemisahan tersebut membedakan gangguan terang-gelap dari bintik warna. Untuk Auto Fix pada citra gelap atau berpotensi buram, faktor pengurangan noise ditetapkan sebesar 1,25 sebagai pilihan implementasi yang mengutamakan hasil lebih bersih. Efektivitas pilihan ini terhadap pelestarian detail masih memerlukan evaluasi.

## 4. Koreksi pencahayaan dan kontras

Pada Auto Fix, citra dengan status kecerahan normal tidak diberi koreksi exposure, sedangkan citra dengan kontras cukup tidak diberi stretching/CLAHE. Citra tidak gelap yang mempunyai kontras rendah dapat diproses dengan stretching rentang minimum–maksimum dan CLAHE, setelah pemeriksaan ukuran, variasi intensitas, serta dominasi noise. CLAHE menggunakan clip limit 2 dan grid 8 × 8. Hasilnya dibaurkan dengan luminansi sebelumnya menggunakan bobot yang mengecil saat perkiraan noise meningkat.

Citra gelap menghasilkan tiga alternatif exposure: Gamma adaptif, adaptasi LIME, dan adaptasi DUAL. Gamma memakai transformasi \(x^{1/\gamma}\) pada intensitas ternormalisasi. Parameter gamma dihitung dari referensi rata-rata dan median luminansi menuju target yang dibatasi pada 105–150, dengan gamma dibatasi pada 0,3–3. Citra yang cenderung terang juga dapat memakai gamma untuk menurunkan pencahayaan.

Adaptasi LIME memperkirakan iluminasi awal melalui maksimum kanal warna, kemudian memperhalus peta menggunakan least squares berbobot. Adaptasi DUAL membentuk koreksi exposure pada citra asli dan inversnya, kemudian melakukan exposure fusion. Prinsip tersebut merujuk pada [LIME oleh Guo](https://arxiv.org/abs/1605.05034) dan [DUAL oleh Zhang, Nie, dan Zheng](https://arxiv.org/abs/1910.13688). Implementasi ClarityLab membatasi penyelesaian peta iluminasi pada sisi terpanjang 128 piksel dan maksimal 60 langkah conjugate gradient; metode yang digunakan merupakan adaptasi terbatas, bukan reproduksi identik penelitian rujukan. Detail atribusi implementasi tersedia pada [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md).

Target pencahayaan diterapkan melalui gain bersama pada kanal RGB dengan pembatas highlight. Pada Auto Fix foto gelap, kandidat exposure selanjutnya diperiksa dengan perlindungan tonal adaptif. Risiko pengangkatan bayangan dihitung dari proporsi piksel grayscale di bawah 32, persentil 95, dan rentang persentil 95–10 pada gambar asli. Skor ketiganya meningkat secara linear pada rentang masing-masing 10–30%, 140–180, dan 110–170, lalu dibatasi 0–1. Kekuatan perlindungan adalah skor terendah. Pemilihan ambang tersebut merupakan heuristik implementasi yang masih memerlukan evaluasi; prosedur tidak mengidentifikasi niat estetika pengguna atau membedakan asal kamera.

Pada risiko nol, hasil exposure diteruskan tanpa pembauran tambahan sehingga jalur pemrosesan sebelumnya dipertahankan. Pada risiko positif, perubahan luminansi kandidat dibatasi dengan fungsi tanh berskala 32 tingkat intensitas dan dibobot menggunakan transisi smoothstep. Bobot bayangan naik pada intensitas sebelum exposure 8–64, sedangkan bobot highlight turun pada 160–235. Perubahan terproteksi dibaurkan dengan perubahan kandidat menurut kekuatan risiko, kemudian diterapkan melalui gain RGB bersama pada citra yang sudah melalui denoise awal. Pembatasan penuh ±32 tingkat berlaku pada risiko 1; pada risiko parsial, sebagian koreksi kandidat tetap dipertahankan. Tujuannya menahan pengangkatan siluet dan area terang pada citra berkontras tinggi, tanpa otomatis membatasi semua citra kekurangan exposure dengan kekuatan yang sama. Efektivitas dan pelestarian hasil yang sebelumnya dinilai sesuai belum diklaim.

Setelah perlindungan exposure, noise luminansi dan warna diperkirakan serta dapat dikurangi kembali sebelum restorasi. Tahap ini ditujukan untuk menangani gangguan yang ikut terlihat akibat pengangkatan shadow, bukan untuk mengasumsikan bahwa seluruh noise dapat dihilangkan. Pembatas tonal adaptif berbasis histogram tersebut khusus Auto Fix. Manual Fix menyediakan perlindungan bayangan dan highlight secara independen melalui kekuatan pilihan pengguna, sebagaimana dijelaskan pada bagian berikut.

## 5. Penaksiran blur dan tiga metode restorasi

Restorasi blur pada Auto Fix dijalankan untuk citra yang memenuhi indikasi blur, mempunyai simpangan baku luminansi minimal 3, dan sisi terkecil minimal 9 piksel. Degradasi dimodelkan sebagai \(y = h * x + n\), dengan \(y\) citra buram, \(x\) citra yang diperkirakan, \(h\) point-spread function atau PSF, dan \(n\) noise. PSF dibatasi pada Gaussian isotropik sehingga belum memodelkan arah motion blur maupun blur yang berbeda antarwilayah.

Lebar Gaussian ditaksir dari profil intensitas yang melintasi tepi pada luminansi asli. Penaksiran ini menggunakan model step yang dikonvolusikan dengan Gaussian, yang membentuk kurva transisi berbasis fungsi error atau erf. Hubungan antara blur Gaussian dan respons tepi dibahas dalam [Bergstrom, Conran, dan Messinger](https://arxiv.org/abs/2301.00856); penelitian [Luxen dan Förstner](https://www.isprs.org/proceedings/xxxiv/part3/papers/paper151.pdf) juga menggunakan informasi tepi untuk penaksiran PSF. Estimator ClarityLab merupakan heuristik tersendiri dan tidak diklaim identik dengan algoritma kedua rujukan tersebut.

Kandidat tepi disaring berdasarkan kekuatan gradien dan koherensi arah. Profil dengan kontras rendah, perubahan yang terlalu tidak monoton, atau kesalahan pencocokan model yang besar ditolak. Maksimal 32 profil diterima dari paling banyak 256 kandidat titik. Sigma dipilih melalui pencocokan model pada rentang 0,6–2,8 piksel dengan langkah 0,2, lalu median hasil dibulatkan satu desimal. Estimasi digunakan jika sedikitnya enam profil diterima dan rentang antarkuartilnya tidak melebihi 0,8 piksel. Jika syarat tersebut gagal, sistem menggunakan sigma cadangan 1,5 piksel. Prosedur ini belum merupakan kalibrasi PSF kamera dan dapat dipengaruhi tekstur, kompresi, serta bentuk tepi alami.

Sigma yang sama digunakan pada tiga alternatif restorasi agar perbedaan kandidat berasal dari metode yang diterapkan. Hasil 1 menggunakan damped Richardson–Lucy, Hasil 2 menggunakan Wiener, dan Hasil 3 menggunakan CLS/Tikhonov. Kekuatan pembauran restorasi Auto ditetapkan 85%. Apabila citra sekaligus gelap dan buram, setiap pendekatan exposure dilanjutkan dengan metode restorasi sesuai nomor hasil.

Richardson–Lucy memperbarui estimasi secara iteratif dengan membandingkan input terhadap hasil konvolusi estimasi dan PSF. Versi ClarityLab menggunakan damping untuk mengecilkan koreksi setingkat noise, pembatas rasio koreksi 0,25–4, dan penghentian dini saat perubahan rata-rata kurang dari \(10^{-5}\) pada skala 0–1. Jumlah langkah Auto dihitung dari sigma dan perkiraan noise dengan rentang 8–20; blur yang lebih lebar mendapat lebih banyak langkah, sedangkan noise lebih tinggi mengurangi jumlahnya. Prinsip iterasi dan damping merujuk pada [dokumentasi Richardson–Lucy](https://www.mathworks.com/help/images/ref/deconvlucy.html), sedangkan rumus adaptasi jumlah langkah merupakan heuristik proyek.

Wiener dan CLS dihitung pada domain frekuensi menggunakan DFT. Bentuk filter keduanya adalah:

\[
W_{\mathrm{Wiener}} = \frac{H^*}{|H|^2+K},
\qquad
W_{\mathrm{CLS}} = \frac{H^*}{|H|^2+\lambda|P|^2}.
\]

\(H\) merupakan transformasi PSF, \(H^*\) complex conjugate, dan \(P\) respons Laplacian. Wiener memasukkan perkiraan rasio daya noise terhadap variansi luminansi; CLS menambahkan penalti Laplacian untuk mengendalikan osilasi solusi. Perbedaan ini mengikuti prinsip [Wiener](https://www.mathworks.com/help/images/ref/deconvwnr.html) dan [regularized deconvolution](https://www.mathworks.com/help/images/ref/deconvreg.html). Implementasi tidak menjalankan pencarian multiplier optimal seperti solver MATLAB `deconvreg`.

Untuk Auto, misalkan \(r\) adalah perkiraan rasio noise tersebut. Koefisien Wiener menggunakan \(\operatorname{clip}(\max(0{,}0025,r),0{,}001,0{,}1)\), sedangkan CLS menggunakan \(\operatorname{clip}(2\max(0{,}0025,r),0{,}001,0{,}1)\). Lantai koefisien ini merupakan pilihan konservatif untuk menahan penguatan gangguan yang mungkin tidak terdeteksi oleh estimator median. Penguatan filter frekuensi dibatasi maksimum 4. Batas tersebut diterapkan pada Auto dan Manual, sementara koefisien Manual mengikuti nilai pengguna. Hubungan parameter ini dengan kualitas visual belum dinyatakan sebagai hasil pengujian.

## 6. Pengendalian artefak dan Manual Fix

Ketiga metode restorasi menggunakan pembatas akhir yang sama. Masker struktur dihitung dari gradien Sobel pada luminansi yang dihaluskan. Koreksi kecil setingkat noise ditekan, lalu perubahan dibatasi terhadap rentang minimum–maksimum lingkungan, toleransi kontras lokal, dan batas absolut 48 tingkat luminansi. Kompensasi drift rata-rata diterapkan pada area restorasi aktif untuk mengurangi perubahan pencahayaan keseluruhan. Wiener/CLS juga memakai padding pantulan dan mempertahankan komponen DC pada citra berpading sebelum padding dipotong kembali.

Perubahan Y selanjutnya dibatasi agar konversi ke BGR tidak menambah clipping kanal di luar 0–255. Mekanisme ini ditujukan untuk mempertahankan karakter warna, tetapi tidak menjamin RGB identik karena koreksi luminansi, denoise krominansi, konversi warna, dan encoding tetap dapat mengubah nilai piksel. Pembatasan juga dapat mengurangi perbedaan visual antarmetode.

Manual Fix menerima pengaturan langsung dari pengguna dan memvalidasinya pada backend. Urutan pengolahan adalah pengurangan noise awal opsional, stretching opsional, transformasi Gamma/Log/LIME/DUAL, penyesuaian kecerahan dan kontras, perlindungan bayangan/highlight pilihan, pengurangan noise setelah penerangan opsional, kemudian penajaman atau restorasi pilihan. Status normal pada analisis awal tidak menghalangi koreksi manual yang sengaja dipilih.

Perlindungan Manual menyediakan kekuatan bayangan dan highlight masing-masing 0–100% dengan default 0%. Citra sebelum koreksi intensitas yang sudah melalui denoise awal digunakan sebagai sumber pembauran. Masker smoothstep memakai rentang tonal yang sama dengan Auto, tetapi kekuatannya mengikuti pengguna tanpa skor risiko histogram dan tanpa batas perubahan nada tengah berbasis tanh. Bobot pembauran adalah hasil perkalian retensi bayangan dan highlight, diterapkan sama pada seluruh kanal BGR. Nilai 0 melewati perlindungan dan mempertahankan jalur sebelumnya; nilai lebih tinggi mendekatkan area terkait ke citra sebelum koreksi. Proses ini tidak menggantikan pengaturan pencahayaan dan tidak membatasi penajaman/dekonvolusi berikutnya. Efektivitas kontrol tersebut belum dinyatakan sebagai hasil evaluasi.

Pengguna dapat memilih unsharp masking dengan kekuatan dan radius, Richardson–Lucy dengan sigma/iterasi/kekuatan, atau Wiener/CLS dengan sigma/regularisasi/kekuatan. Sigma Manual dibatasi 0,5–3 piksel, iterasi RL 4–24, regularisasi Wiener/CLS 0,001–0,1, dan kekuatan restorasi 0–100%. Penaksiran sigma otomatis tidak mengganti pilihan sigma Manual. Unsharp masking dan dekonvolusi bersifat saling eksklusif. Citra yang tidak masuk restorasi Auto juga dapat menerima unsharp masking ringan apabila memenuhi pemeriksaan detail dan ketajaman setelah koreksi.

## 7. Penyajian hasil dan rencana evaluasi

Auto Fix menampilkan citra asli dan tiga kandidat hasil, sedangkan Manual Fix menampilkan citra asli dan satu hasil. Setiap hasil mempertahankan dimensi masukan dan dikirim sebagai JPG kualitas 90. Backend menyertakan metadata parameter aktual; sumber estimasi sigma dicatat sebagai profil tepi atau nilai cadangan, dan metadata Auto foto gelap juga mencatat aktivasi/kekuatan perlindungan tonal beserta statistik pemicunya. Pemilihan kandidat menentukan blob yang dipakai untuk preview dan download tanpa melakukan koreksi ulang. Panel analisis kualitas tetap menampilkan ukuran citra asli dan tidak dianggap sebagai pengukuran kualitas hasil.

Evaluasi direncanakan dalam dua bagian. Pengujian black box memeriksa apakah upload, Auto Fix, Manual Fix, pemilihan hasil, reset, dan download berfungsi sesuai skenario. Penilaian kualitas dilakukan dengan membandingkan citra asli, ketiga hasil Auto, dan pengaturan Manual pada area serta pembesaran yang sama, terutama tepi objek, area bertekstur, area datar, dan warna. Indikator pengamatan meliputi keterbacaan detail, noise, halo/ringing, pencahayaan, dan perubahan warna.

Keberhasilan fungsi tidak diperlakukan sebagai bukti peningkatan kualitas. Kenaikan variansi Laplacian juga tidak cukup untuk menyimpulkan detail asli pulih karena noise dapat menaikkan ukuran tersebut. PSNR/SSIM terhadap acuan hanya relevan jika tersedia citra tajam pembanding yang sesuai atau degradasi sintetis yang diketahui; penggunaannya tidak diasumsikan pada data yang belum dikumpulkan. Perbandingan awal dan pengujian kembali setelah penyempurnaan perlu dicatat dari pengamatan aktual. Sampai pengujian dilaksanakan, naskah tidak menyatakan metode tertentu terbaik, persentase peningkatan, ketepatan estimator sigma, maupun keberhasilan menjaga warna.

## Pemetaan ke kode

`image_utils.py::read_uploaded_image` melakukan validasi; `quality_checker.py::analyze_quality` menghitung ukuran awal; `photo_fix.py::photo_fix` mengatur keputusan Auto/Manual dan koreksi; `low_light.py` menangani exposure; `deblur.py::estimate_blur_sigma`, `deblur_luminance`, `frequency_deblur`, dan `_limit_restoration` menangani blur serta artefak; `image_api.py::transform_photo` mengirim JPG/metadata; `photo-fix.js` mengelola kandidat, preview, dan download. Komentar serta penjelasan variabel dapat dibaca di [Panduan kode inti PhotoFix](PHOTOFIX.md).
