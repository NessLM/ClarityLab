# ClarityLab

[**Buka ClarityLab**](https://claritylab-five.vercel.app)

ClarityLab adalah aplikasi web untuk menganalisis kualitas gambar, memperbaiki foto, memperjelas dokumen, dan membuat stensil. Backend menggunakan Flask, OpenCV, dan NumPy. Antarmuka menggunakan HTML, CSS, dan JavaScript.

## Fitur

| Fitur | Kegunaan |
| --- | --- |
| Image Quality Check | Mengukur kecerahan, kontras, dan indikasi ketajaman, lalu menampilkan rekomendasi. |
| PhotoFix | Memperbaiki pencahayaan, kontras, noise, dan ketajaman dengan Auto Fix atau Manual Fix. |
| DocuClear | Memperjelas dokumen dalam mode grayscale atau hitam-putih adaptif, dengan pengurangan noise opsional. |
| StencilMaker | Membuat citra hitam-putih dengan satu ambang 0–255 dan opsi membalik warnanya. |

Unggah gambar dari Beranda untuk melihat pemeriksaan kualitas di `/editor`, atau buka **PhotoFix**, **DocuClear**, atau **StencilMaker** langsung dari navbar. Setiap halaman alat menampilkan preview, pengaturan, unduhan, dan pemeriksaan kualitas foto sebelum koreksi. PhotoFix menghasilkan JPG. DocuClear dan StencilMaker menghasilkan PNG. **Reset ke asli** mengembalikan pengaturan alat yang sedang dibuka ke nilai awal.

Browser menerima JPG, JPEG, dan PNG hingga **10 MB**. Bila perlu, browser menyiapkan salinan kerja JPG yang muat dalam batas API **4 MiB**, dengan sisi terpanjang **3072 piksel** dan total maksimal **4.194.304 piksel**. Saat berpindah alat di tab yang sama, foto kerja dan pengaturan alat tetap tersedia, dan preview kembali ke foto sebelum koreksi. Memuat ulang halaman mengosongkan sesi.

### PhotoFix

**Auto Fix** menampilkan gambar sebelum koreksi dan tiga kandidat. Browser mengirim tiga permintaan paralel ke endpoint yang sama, masing-masing dengan satu preset. Setelah ketiga kandidat siap, tombol unduh mengikuti pilihan pengguna.

| Kandidat | Preset API | Jika foto terlalu gelap | Jika perlu restorasi blur |
| --- | --- | --- | --- |
| Hasil 1 | `balanced` | Gamma adaptif | Richardson–Lucy |
| Hasil 2 | `smooth` | LIME | Wiener |
| Hasil 3 | `detail` | DUAL | CLS |

Foto yang cenderung terang memakai Gamma adaptif. Foto dengan kecerahan normal memakai Gamma netral. Koreksi kontras dan restorasi mengikuti kondisi gambar, sehingga beberapa kandidat dapat terlihat mirip. Ambang analisis merupakan aturan praktis ClarityLab. Noise dan tekstur dapat memengaruhi penilaian ketajaman, sementara restorasi bergantung pada kecocokan model blur Gaussian.

**Manual Fix** menampilkan satu hasil. Pilih transformasi intensitas, lalu atur kecerahan, kontras, proteksi bayangan dan highlight, pengurangan noise, serta penajaman atau restorasi blur sesuai kebutuhan. Klik **Terapkan Manual Fix** untuk melihat hasil.

## Jalankan di Windows

Gunakan Python 3.12. Jalankan perintah berikut dari folder proyek.

~~~powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe run.py
~~~

Buka [ClarityLab lokal](http://127.0.0.1:5000). Untuk mengambil salinan proyek, gunakan `git clone https://github.com/NessLM/ClarityLab.git`, lalu masuk ke folder `ClarityLab` sebelum menjalankan perintah di atas.

## Struktur kode

| Bagian | Lokasi |
| --- | --- |
| Server lokal dan titik masuk Vercel | [run.py](run.py), [src/index.py](src/index.py) |
| Halaman dan API Flask | [app/routes/](app/routes/) |
| Analisis dan pengolahan citra | [app/services/](app/services/) |
| Template, interaksi browser, dan tampilan | [app/templates/](app/templates/), [public/js/](public/js/), [public/css/](public/css/) |
| Skenario pengujian | [tests/](tests/) |

## API

Endpoint POST menerima `multipart/form-data` dengan `image` sebagai field wajib. Gunakan titik untuk desimal pada request API.

| Endpoint | Pengaturan utama | Respons |
| --- | --- | --- |
| `GET /api/health` | — | JSON status server |
| `POST /api/quality` | `image` | JSON dimensi, indikator kualitas, dan rekomendasi |
| `POST /api/photo-fix` | `mode`, `preset` untuk Auto, atau parameter Manual | JPG dan header `X-PhotoFix-Settings` |
| `POST /api/docu-clear` | `mode` bernilai `binary` atau `grayscale`, serta `denoise` bernilai `true` atau `false` | PNG dan header `X-DocuClear-Settings` |
| `POST /api/stencil-maker` | `threshold` berupa bilangan bulat 0–255, serta `negative` bernilai `true` atau `false` | PNG dan header `X-StencilMaker-Settings` |

DocuClear memakai `binary` dan pengurangan noise nonaktif secara bawaan. StencilMaker memakai ambang 128 dan Negative nonaktif secara bawaan. Pada StencilMaker, piksel yang tepat sama dengan ambang menjadi hitam sebelum penerapan Negative.

<details>
<summary>Parameter lengkap PhotoFix</summary>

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

</details>

Header pengaturan berisi JSON tentang metode dan parameter yang diterapkan. Respons gambar dibatasi 4 MiB, dikirim langsung dari memori, dan memakai `Cache-Control: no-store`. Kesalahan validasi dapat menghasilkan `400`. Batas ukuran request atau hasil dapat menghasilkan `413`. Gagal menyandikan gambar menghasilkan `500`.

## Deploy ke Vercel

Impor repo di Vercel, pilih root proyek dan preset **Flask**. [vercel.json](vercel.json) menggunakan `src/index.py` sebagai titik masuk dengan batas durasi 30 detik. Persiapan foto di browser menjaga ukuran file yang dikirim ke Flask di bawah batas payload yang dinyatakan di atas.

## Pengujian

~~~powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
node --test tests/frontend.test.cjs
~~~

Tes Python mencakup API dan pengolahan gambar. Tes JavaScript memeriksa alur Editor dengan simulasi DOM dan jaringan. Gunakan [foto contoh](tests/photofix-sample.png) untuk mencoba analisis, preview, dan unduhan lewat browser.

## Referensi teknis

- Koreksi foto gelap dipengaruhi oleh penelitian [LIME](https://arxiv.org/abs/1605.05034) dan [DUAL](https://arxiv.org/abs/1910.13688). Atribusi implementasi Python dan teks lisensi MIT sumber rujukan tersedia di [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
- Penajaman dan pengurangan noise merujuk pada [RawTherapee](https://rawpedia.pixls.us/sharpening/), [darktable](https://docs.darktable.org/usermanual/development/en/module-reference/processing-modules/denoise-profiled/), dan [contoh unsharp masking scikit-image](https://scikit-image.org/docs/stable/auto_examples/filters/plot_unsharp_mask.html).
- Dasar restorasi gambar mengacu pada dokumentasi [Richardson–Lucy](https://www.mathworks.com/help/images/ref/deconvlucy.html), [Wiener](https://www.mathworks.com/help/images/ref/deconvwnr.html), dan [dekonvolusi teratur](https://www.mathworks.com/help/images/ref/deconvreg.html).
