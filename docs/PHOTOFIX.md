# Panduan kode inti PhotoFix

Panduan ini menjelaskan implementasi ClarityLab saat ini agar anggota tim dapat membaca kode dan menerangkan metodenya. Ini dokumentasi cara kerja, bukan laporan keberhasilan pengujian. Semua pengolahan memakai OpenCV/NumPy tanpa model AI.

## Mulai membaca dari mana?

| File | Bagian yang perlu dibaca | Tanggung jawab |
| --- | --- | --- |
| [quality_checker.py](../app/services/quality_checker.py) | `analyze_quality` | Mengukur pencahayaan, kontras, dan indikasi blur pada gambar asli. |
| [photo_fix.py](../app/services/photo_fix.py) | `photo_fix` | Memvalidasi pengaturan dan mengatur urutan koreksi Auto/Manual. |
| [photo_fix.py](../app/services/photo_fix.py) | `_noise_level`, `_reduce_noise`, `_reduce_chroma_noise` | Memperkirakan dan mengurangi noise luminansi/warna. |
| [photo_fix.py](../app/services/photo_fix.py) | `_sharpen_luminance`, `_restore_luminance` | Menghubungkan penajaman/restorasi dengan pembatas luminansi dan warna. |
| [deblur.py](../app/services/deblur.py) | `deblur_luminance`, `frequency_deblur`, `_limit_restoration` | Menjalankan RL/Wiener/CLS dan membatasi artefaknya. |
| [low_light.py](../app/services/low_light.py) | `enhance_low_light`, `_refine_illumination` | Mengoreksi foto gelap melalui Gamma/LIME/DUAL. |
| [image_api.py](../app/routes/image_api.py) | `check_quality`, `transform_photo` | Menghubungkan request browser dengan service Python dan mengirim hasil. |
| [photo-fix.js](../public/js/photo-fix.js) | `applyFix`, `loadResult`, `selectAutoResult`, `updateDownload` | Mengirim pengaturan, menampilkan kandidat, dan menentukan download. |

Komentar pada [upload.js](../public/js/upload.js), [quality.js](../public/js/quality.js), dan [editor.js](../public/js/editor.js) menjelaskan pengelolaan File asli, respons analisis lama, serta navigasi tanpa reload.

## Istilah yang dipakai kode

| Istilah | Arti dalam PhotoFix |
| --- | --- |
| Luminansi / `Y` | Komponen terang-gelap yang dipakai untuk penajaman/restorasi. |
| `Cr`, `Cb` | Komponen warna dalam YCrCb. Noise warna diolah terpisah. |
| PSF | Model penyebaran satu titik cahaya akibat blur. Di sini berupa Gaussian simetris. |
| `sigma` | Lebar Gaussian dalam piksel, bukan persentase kekuatan efek. |
| `noise` | Perkiraan tingkat gangguan dari residual median filter; belum mengetahui noise kamera sebenarnya. |
| `strength` | Besarnya koreksi restorasi yang dibaurkan ke gambar sebelum restorasi. |
| Iterasi | Jumlah langkah pembaruan estimasi pada Richardson–Lucy. |
| Regularisasi | Pengendali penguatan noise pada Wiener/CLS. Nilai antar-metode tidak setara meskipun angkanya sama. |
| Halo / ringing | Pinggiran terang-gelap atau osilasi di dekat tepi setelah restorasi terlalu agresif. |
| DFT | Perubahan representasi piksel menjadi komponen frekuensi untuk perhitungan Wiener/CLS. |

Restorasi terutama mengubah Y agar kanal warna tidak ikut diberi penajaman. Ini upaya menjaga warna, bukan jaminan setiap RGB identik: noise warna dapat disaring, exposure memang mengubah terang-gelap, konversi warna mengalami pembulatan, dan JPG memakai kompresi lossy.

## Perbedaan Richardson–Lucy, Wiener, dan CLS

Model sederhananya:

```text
y = h * x + n
y = foto buram yang tersedia
x = foto tajam yang ingin diperkirakan
h = PSF / model blur
n = noise
* = konvolusi, yaitu penyebaran nilai piksel ke sekitarnya
```

Ketiganya mencoba memperkirakan `x` dari `y` dan PSF. Auto menaksir sigma dari profil tepi, sedangkan Manual menggunakan pilihan pengguna. PSF yang tidak cocok tetap membatasi hasil semua metode.

| Metode | Cara berpikir sederhana | Kontrol utama | Risiko |
| --- | --- | --- | --- |
| Richardson–Lucy (RL) | Buat estimasi, buramkan estimasi itu, bandingkan dengan input, lalu perbaiki berulang. | Sigma, iterasi, kekuatan. | Terlalu banyak iterasi bisa mempertegas noise dan halo. |
| Wiener | Balik efek blur di domain frekuensi sambil memasukkan perkiraan rasio daya noise terhadap sinyal. | Sigma, koefisien regularisasi `K`, kekuatan. | Perkiraan noise terlalu kecil memperkuat gangguan; terlalu besar melembutkan detail. |
| CLS/Tikhonov | Cari hasil yang menjelaskan input sekaligus beri penalti pada solusi yang terlalu berosilasi. | Sigma, koefisien regularisasi `lambda`, kekuatan. | Penalti terlalu kuat menghaluskan detail; PSF salah tetap dapat menghasilkan artefak. |

### Richardson–Lucy: memperbaiki estimasi sedikit demi sedikit

Di `deblur_luminance`, `observed` adalah luminansi input yang dinormalisasi ke 0–1 dan `estimate` adalah perkiraan foto tajam.

1. `predicted = convolve(estimate)` menyimulasikan bagaimana estimasi itu terlihat jika terkena blur Gaussian.
2. `residual = observed - predicted` menunjukkan ketidakcocokan simulasi dengan foto input.
3. `damping` mengecilkan koreksi jika residual sebanding dengan perkiraan noise.
4. Rasio koreksi dikonvolusi dan dikalikan ke estimasi. Kernel balik sama dengan kernel depan karena Gaussian yang dipakai simetris.
5. Proses berhenti ketika iterasi habis atau perubahan rata-rata sangat kecil.

RL dasar menggunakan pembaruan perkalian dan berhubungan dengan model statistik Poisson. Versi ClarityLab menambahkan damping, pembatas rasio, dan proteksi akhir; hasilnya tidak boleh disebut reproduksi identik solver referensi. Auto menghitung 8–20 iterasi dari sigma/noise; Manual mengizinkan 4–24. Rumus Auto adalah clip(round((8 + 4 × sigma) / (1 + noise_restorasi / 8)), 8, 20). [Referensi RL dan damping](https://www.mathworks.com/help/images/ref/deconvlucy.html).

### Wiener: pembalikan blur dengan perkiraan noise

Di `frequency_deblur`, PSF diubah menjadi `H` melalui DFT. Foto input juga diubah menjadi spektrum, kemudian dikalikan filter berikut sebelum DFT balik:

```text
filter = conj(H) / (|H|² + K)
```

`conj(H)` adalah complex conjugate, sedangkan `|H|²` adalah daya respons blur. Pembalikan langsung berbahaya ketika respons blur mendekati nol: pembagian dapat memperbesar noise. Penambahan `K` menahan penguatan tersebut. [Referensi Wiener](https://www.mathworks.com/help/images/ref/deconvwnr.html).

Untuk Auto, rasio noise r diperkirakan dari variansi noise dibagi variansi luminansi yang sudah diproses. Koefisien K memakai clip(max(0,0025, r), 0,001, 0,1). Lantai konservatif ini dimaksudkan untuk menahan artefak yang lolos estimator median, belum terbukti melalui tes foto. Ini perkiraan praktis, bukan pengukuran sinyal bersih. Manual menggunakan nilai slider. Wiener di sini tidak mempunyai loop iterasi RL.

### CLS/Tikhonov: pembalikan blur dengan batas kehalusan

CLS di sini memakai bentuk regularisasi Tikhonov dengan operator Laplacian:

```text
tujuan: minimalkan ||h * x - y||² + lambda * ||P * x||²
filter: conj(H) / (|H|² + lambda * |P|²)
```

Bagian pertama mempertahankan kecocokan dengan foto input. Bagian kedua memberi penalti pada perubahan spasial yang diukur Laplacian. Pada domain frekuensi, penalti lebih kuat pada frekuensi tinggi yang rentan menguatkan noise/ringing. [Referensi regularized deconvolution](https://www.mathworks.com/help/images/ref/deconvreg.html).

Dalam kode, `penalty` Wiener bernilai 1, sedangkan CLS memakai kuadrat respons Laplacian. Jadi keduanya masih satu keluarga filter dekonvolusi frekuensi, dengan model regularisasi berbeda. Untuk Auto, lambda memakai clip(2 × max(0,0025, r), 0,001, 0,1), dengan r perkiraan rasio noise. Faktor dua adalah heuristik ClarityLab. Kode tidak mencari multiplier optimal seperti solver MATLAB `deconvreg`.

## Bagaimana sigma Auto menyesuaikan foto?

`estimate_blur_sigma` membaca luminansi asli, bukan hasil exposure masing-masing kandidat. Tensor struktur menyaring tepi yang searah. Dari maksimal 256 titik, profil intensitas diambil melintasi arah normal tepi dan dirata-ratakan dari tiga garis sejajar. Kurva step yang diburamkan Gaussian dicocokkan memakai fungsi erf dengan kandidat sigma 0,6–2,8 px, langkah 0,2. Profil lemah, tidak cukup monoton, atau kesalahan model relatif di atas 6% ditolak.

Maksimal 32 profil diterima. Median dipakai jika sedikitnya enam profil lolos dan rentang antarkuartilnya tidak melebihi 0,8 px. Jika tidak, fungsi mengembalikan 1,5 px dengan sumber `fallback`; jika berhasil, sumbernya `edge-spread`. Sumber dan jumlah profil dicatat di `deblur.sigma_estimation`. Ini heuristik tepi alami, belum pengukuran PSF yang tervalidasi. Prinsip hubungan blur dan respons tepi dapat dibaca di [Bergstrom dkk.](https://arxiv.org/abs/2301.00856). Manual tetap memakai slider sigma sendiri. Tidak ada kontrol UI baru.

## Alur Auto Fix yang benar-benar berjalan

```mermaid
flowchart LR
    A[File asli] --> B[Analisis ulang di backend]
    B --> C[Peredaman noise awal]
    C --> D[Koreksi exposure atau kontras bila perlu]
    D --> P[Perlindungan tonal bila berisiko]
    P --> E[Peredaman ulang noise pada foto gelap]
    E --> F[Restorasi blur atau penajaman ringan]
    F --> G[JPG dan metadata]
```

1. Browser mengirim tiga request paralel, masing-masing berisi File asli dan satu kode preset. Backend menjalankan `photo_fix` untuk setiap request.
2. BGR diubah menjadi YCrCb. Backend memanggil `analyze_quality` sendiri; keputusan tidak bergantung pada angka yang sudah ditampilkan di browser.
3. Ambang brightness adalah kurang dari 85 untuk gelap, 85–185 normal, dan lebih dari 185 cenderung terang. Kontras rendah berarti simpangan baku kurang dari 38. Potensi blur berarti variansi Laplacian kurang dari 65. Semua ini heuristik aplikasi, bukan standar universal.
4. Noise Y diperkirakan dan dapat dikurangi dengan non-local means. Noise Cr/Cb diperiksa dan dapat dikurangi dengan bilateral filter. Filter dilewati jika perkiraan noise tidak cukup besar.
5. Kecerahan normal melewati koreksi exposure. Kontras cukup melewati stretching/CLAHE. Kontras rendah pada foto yang tidak gelap dapat dikoreksi setelah lolos pemeriksaan ukuran, detail, dan rentang noise. Foto cenderung terang dapat memakai gamma untuk menggelapkan.
6. Foto gelap memakai tiga pendekatan exposure di tabel berikut, tanpa stretching/CLAHE tambahan pada cabang gelap. Kandidat exposure melewati perlindungan tonal bila distribusi intensitas menunjukkan risiko pengangkatan bayangan berlebihan. Noise kemudian ditaksir dan diredam ulang karena grain di shadow dapat ikut terlihat.
7. Input yang terindikasi blur, memiliki simpangan baku luminansi minimal 3, dan sisi terkecil minimal 9 piksel masuk ke restorasi tiga metode. Semua memakai sigma hasil penaksiran profil tepi yang sama dan kekuatan 85%; jika penaksiran tidak cukup meyakinkan, sigma cadangan adalah 1,5 px. Foto lain dapat memakai unsharp masking ringan jika masih cukup lembut; restorasi dan unsharp masking tidak ditumpuk.
8. Hasil dibatasi, digabung kembali dengan komponen warna, lalu dikirim sebagai JPG beserta metadata. Frontend menunggu ketiga gambar siap sebelum menampilkan asli + tiga hasil. Hasil 1 dipilih awal tanpa klaim terbaik; radio Pilih menentukan file download.

| Kandidat | Exposure jika foto gelap | Restorasi jika foto juga memenuhi syarat blur |
| --- | --- | --- |
| Hasil 1 (`balanced`) | Gamma adaptif dengan pembatas gain. | Richardson–Lucy. |
| Hasil 2 (`smooth`) | Adaptasi LIME: mengangkat shadow menggunakan peta iluminasi. | Wiener. |
| Hasil 3 (`detail`) | Adaptasi DUAL: menggabungkan exposure asli/terang/gelap. | CLS/Tikhonov. |

Pada foto normal yang buram, ketiganya tidak memakai koreksi exposure tetapi metode restorasinya tetap berbeda. Pada foto yang tidak gelap dan tidak terindikasi blur, profil lama masih membedakan kekuatan unsharp masking/noise. Foto polos atau foto yang tidak membutuhkan koreksi bisa menghasilkan kandidat serupa atau identik. Tidak ada pemilihan hasil paling baik secara otomatis.

### Perlindungan bayangan dan highlight pada Auto

`protect_auto_exposure` membaca distribusi grayscale gambar asli. Risiko naik bertahap saat proporsi piksel di bawah 32 melampaui 10% (penuh pada 30%), persentil 95 melampaui 140 (penuh pada 180), dan jarak persentil 95–10 melampaui 110 (penuh pada 170). Kekuatan memakai skor terendah dari ketiganya, sehingga semua tanda diperlukan. Ini heuristik untuk mempertahankan rentang tonal, bukan pendeteksi maksud estetika atau jenis kamera.

Jika skor risiko nol, kandidat exposure diteruskan persis tanpa pembauran tambahan. Jalur ini mempertahankan pemrosesan lama untuk scene kekurangan exposure yang tidak menunjukkan kombinasi risiko tersebut. Kecocokan foto botol asli tetap perlu diperiksa pengguna; fixture sintetis bukan bukti bahwa foto tertentu sudah terjaga.

Jika risiko positif, perubahan luminansi dari kandidat dibatasi halus dengan `32 * tanh(delta / 32)` dalam skala 0–255, kemudian dibobot memakai smoothstep. Bobot shadow naik dari 0 ke 1 pada luminansi sebelum exposure 8–64, sedangkan bobot highlight turun dari 1 ke 0 pada 160–235. Hitam pekat dan highlight dengan demikian mendapat koreksi lebih kecil. Hasil terproteksi dibaurkan dengan perubahan kandidat sesuai kekuatan risiko, sehingga batas ±32 berlaku penuh pada risiko 1 dan pembauran terjadi pada risiko parsial. Gain RGB bersama diterapkan terhadap gambar yang sudah melalui denoise awal.

Perlindungan ini hanya dipanggil pada cabang Auto foto gelap, setelah Gamma/LIME/DUAL dan sebelum denoise pascapenerangan. Manual memakai dua slider tersendiri melalui `protect_manual_exposure`, bukan skor risiko atau pembatas nada tengah Auto. Header Auto mencatat `exposure_protection`: `applied`, `strength`, `shadow_fraction`, `p10`, dan `p95`. Metadata ini tidak menambah kontrol atau mengubah label preview. Perlindungan exposure tidak menjanjikan piksel hasil akhir tetap sama setelah denoise, sharpening/restorasi, dan encoding JPG.

### Bagian LIME/DUAL yang membingungkan

`_refine_illumination` memakai kanal RGB paling terang sebagai peta pencahayaan awal. Peta dihaluskan dengan least squares berbobot: area datar lebih diratakan, sedangkan batas objek dipertahankan lewat bobot yang lebih kecil. Sistem dihitung melalui selisih tetangga sehingga tidak perlu membuat matriks besar.

Loop conjugate gradient di fungsi itu menyelesaikan **peta iluminasi**, bukan mengulang restorasi blur. Solver dibatasi 60 langkah pada peta dengan sisi terpanjang 128 piksel, kemudian peta diperbesar kembali. Ini berbeda dari iterasi Richardson–Lucy yang mengubah estimasi luminansi foto pada resolusi asli.

LIME memakai pembagian terhadap peta iluminasi yang telah dikoreksi gamma. DUAL juga membuat exposure gelap melalui gambar invers, lalu menggabungkan tiga exposure. Hasil akhirnya dipakai untuk menentukan gain bersama RGB, dengan pembatas highlight. Algoritma ini adaptasi terbatas, bukan reproduksi penuh paper/solver referensi; atribusi ada di [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md).

## Alur Manual Fix

Manual memakai fungsi pemrosesan dan proteksi yang sama, dengan pengaturan dari form. Status normal pada panel tidak melarang koreksi manual yang memang dipilih pengguna.

```text
File asli
→ validasi semua parameter di backend
→ kurangi noise awal, jika aktif dan terdeteksi
→ contrast stretching, jika dipilih
→ koreksi Gamma/Log/LIME/DUAL
→ penyesuaian kontras dan kecerahan
→ perlindungan bayangan/highlight, sesuai slider
→ kurangi noise setelah penerangan, jika dipilih dan terdeteksi
→ Sharpening ATAU RL/Wiener/CLS
→ gabungkan warna → satu JPG → preview sebelum/sesudah dan download
```

- Gamma memakai `x^(1/gamma)` pada rentang 0–1. Nilai 1 netral, lebih besar dari 1 menerangkan. Log memakai `log(1 + 9x) / log(10)` tanpa memakai slider gamma.
- LIME/DUAL memakai gamma iluminasi tersendiri. Gamma global tidak diterapkan lagi pada cabang ini.
- Kontras memakai faktor `2^(contrast/100)` terhadap titik tengah 127,5; kecerahan menambah `brightness * 2.55`. Keduanya netral pada 0.
- Perlindungan bayangan/highlight masing-masing 0–100% (API 0–1), default 0. Keduanya menahan koreksi intensitas, bukan menambah terang sendiri. Slider bekerja pada Gamma/Log/LIME/DUAL, stretching, kecerahan, dan kontras, sebelum pass noise lanjutan/restorasi.
- `protect_manual_exposure` membaurkan kandidat dengan gambar yang sudah melalui denoise awal, memakai satu bobot bersama untuk BGR. Masker smoothstep 8–64 untuk shadow dan 160–235 untuk highlight sama seperti Auto. Bobot Manual adalah `(1 - s*(1 - mask_shadow)) * (1 - h*(1 - mask_highlight))`. S/h adalah kekuatan pengguna. Manual tidak memakai skor risiko histogram atau tanh pembatas nada tengah Auto. Area nada tengah dengan bobot 1 tetap memakai kandidat. Kedua nilai 0 melewati tahap ini sepenuhnya, sedangkan request tanpa koreksi intensitas tidak diubah hanya karena perlindungan dinaikkan.
- Persentase dikirim saat tombol Terapkan ditekan, dicatat dalam header hasil, ditampilkan di ringkasan bila aktif, dan kembali ke 0% saat reset atau ganti file. Perlindungan tidak membatasi perubahan yang dilakukan sharpening/dekonvolusi setelahnya.
- Sharpening memakai unsharp masking: `detail = asli - versi Gaussian`, lalu detail di atas ambang noise ditambahkan kembali. Ini penegasan detail tanpa model pembalikan PSF.
- RL hanya menampilkan iterasi; Wiener/CLS hanya menampilkan regularisasi. Sigma dan kekuatan tersedia untuk semua restorasi blur. Nilai restorasi 0 menonaktifkan efek restorasi tersebut.
- Checkbox noise yang mati membuat UI mengirim `denoise_strength = 0`. Filter denoise dimatikan, tetapi proteksi noise/halo dalam algoritma penajaman/restorasi tetap berjalan. Pass setelah penerangan berada **sebelum** restorasi, bukan filter tambahan setelah RL/Wiener/CLS.
- Menggeser slider menghapus hasil lama; request baru dibuat setelah tombol Terapkan ditekan. Setiap request mulai dari File asli. Manual menampilkan asli + satu hasil.

Request manual netral dengan noise nonaktif mengembalikan salinan input sebelum encoding. JPEG tetap dapat mengubah piksel download. API lama tanpa parameter noise mempunyai jalur kompatibilitas tersendiri; UI sekarang selalu mengirim nilai eksplisit.

## Cara membaca proteksi noise, halo, dan warna

`_limit_restoration` dipakai oleh ketiga metode blur. Ia menerima estimasi restorasi lalu membatasi koreksi terhadap luminansi sebelum restorasi:

1. Buat panduan yang sedikit dihaluskan, lalu ukur gradien Sobel. Struktur yang lebih kuat dibanding perkiraan noise mendapat `confidence` lebih tinggi.
2. Buang koreksi kecil setingkat noise. Kalikan sisanya dengan confidence dan kekuatan pilihan agar area datar tidak ikut terlalu dipertegas.
3. Cari minimum/maksimum lingkungan melalui erode/dilate. Batasi perubahan terhadap rentang lokal dengan toleransi 10%, minimal 0,5 tingkat, serta batas absolut 48 tingkat luminansi.
4. Kurangi drift rata-rata pada area restorasi aktif. Karena ada clipping dan pembulatan, ini mengurangi pergeseran kecerahan, bukan menjamin rata-rata identik.
5. Di `_restore_luminance`, batasi lagi perubahan Y agar tidak membuat kanal BGR keluar dari 0–255. Kemudian gabungkan dengan Cr/Cb yang sudah melalui tahap pengurangan noise jika diperlukan.

Pada Wiener/CLS, padding pantulan mengurangi pengaruh sambungan batas DFT. Penguatan filter dibatasi maksimum 4 dan komponen DC spektrum gambar berpading dipertahankan. Setelah DFT balik, padding dipotong. Batas-batas bersama ini sengaja menahan efek ekstrem; karena itu metode berbeda belum tentu menghasilkan perbedaan visual besar.

## Arti penulisan NumPy/OpenCV yang sering membingungkan

| Bentuk kode | Penjelasan |
| --- | --- |
| `color[:, :, 0]` | Ambil kanal Y untuk semua baris/kolom. Ini view; penulisan ke view dapat mengubah array induk. |
| `.copy()` | Buat array terpisah agar perubahan berikutnya tidak ikut menimpa sumbernya. |
| `[:, :, None]` | Tambahkan sumbu satu kanal agar array 2D dapat dibagi/dikalikan ke beberapa kanal melalui broadcasting. |
| `kernel @ kernel.T` | Perkalian matriks kolom dengan baris untuk membentuk Gaussian 2D. |
| `astype(np.float32) / 255` | Hitung pada bilangan pecahan 0–1 agar koreksi tidak dibulatkan di setiap langkah. |
| `astype(np.int16)` | Izinkan selisih negatif; uint8 akan berputar jika pengurangan melewati nol. |
| `np.maximum(a, epsilon)` | Beri batas minimum agar pembagian/logaritma tidak menerima nilai nol yang bermasalah. |
| `np.clip(x, low, high)` | Batasi nilai; angka di luar rentang diganti dengan batas terdekat. |
| `.round().astype(np.uint8)` | Kembalikan hasil akhir ke intensitas bulat 0–255 setelah perhitungan dan pembatasan. |
| `axis=2` | Hitung melintasi kanal warna pada gambar tiga dimensi. |
| `transfer[:, :, 0/1]` | Pada output DFT OpenCV dua kanal, 0 adalah bagian real dan 1 bagian imajiner. |

## Mengapa kode browser juga perlu dibaca?

`upload.js` menyimpan File asli dalam state `window.claritylab`. Blob URL adalah alamat sementara di memori browser untuk preview. `editor.js` memakai History API supaya berpindah Beranda–Editor tidak membuang state. Refresh membuat state baru.

`quality.js` meminta analisis **gambar asli**, terpisah dari `photo-fix.js` yang meminta gambar hasil. Panel kualitas tidak otomatis menjadi pengukuran sesudah perbaikan. Controller dan pemeriksaan identitas request mencegah respons lama mengganti hasil upload baru.

`image_api.py::transform_photo` menerima FormData, memvalidasi gambar, memanggil service, meng-encode JPG kualitas 90, lalu mengirim biner. Pengaturan aktual berada dalam header `X-PhotoFix-Settings`. Frontend membaca header untuk ringkasan, bukan menebak metode dari label Hasil 1/2/3. `method` adalah metode exposure; `deblur.method` adalah metode restorasi blur.

Auto meminta tiga gambar secara paralel dengan timeout bersama 30 detik. Satu kegagalan membatalkan grup dan membuang hasil sementara. Setelah selesai, memilih radio tidak meminta pemrosesan lagi. Preview dan download memakai blob hasil yang sama; `URL.revokeObjectURL` melepaskan memori ketika hasil tidak dipakai lagi.

## Contoh penjelasan untuk presentasi

“PhotoFix memakai pengolahan citra tanpa AI. Auto Fix menganalisis kecerahan, kontras, dan indikasi blur pada gambar asli untuk menentukan koreksi. Foto gelap mempunyai alternatif Gamma, LIME, dan DUAL. Foto yang memenuhi syarat blur mempunyai alternatif Richardson–Lucy, Wiener, dan CLS, dengan model Gaussian yang sama. Noise ditangani sebelum penajaman, lalu hasil restorasi dibatasi untuk mengurangi noise, halo, serta clipping warna. Manual Fix memakai alur dasar yang sama dengan parameter yang dipilih pengguna. Pengguna membandingkan kandidat dan menentukan hasil download.”

Untuk laporan, bedakan keberhasilan fungsi dari kualitas restorasi. Tiga metode tersedia belum membuktikan semuanya lebih baik dari gambar asli. Ambang analisis, keterbatasan penaksiran PSF Gaussian, faktor regularisasi, dan pengendalian artefak adalah keterbatasan yang perlu disebutkan. Hasil pengujian foto, kualitas warna, waktu proses, dan penggunaan memori harus diisi dari pengamatan aktual tim.
