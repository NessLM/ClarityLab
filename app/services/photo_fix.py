# Pengatur alur PhotoFix; rumus blur ada di deblur.py, exposure gelap di low_light.py.
#
# Auto menentukan koreksi dari analisis gambar, Manual menerima pengaturan pengguna.
# Keduanya mengembalikan pasangan (gambar BGR uint8, metadata pengaturan aktual).
# Alur penggunaan dan parameter API PhotoFix ada di README.md.

import math

import cv2
import numpy as np

from app.services.quality_checker import analyze_quality
from app.services.low_light import enhance_low_light, protect_auto_exposure, protect_manual_exposure
from app.services.deblur import deblur_luminance, estimate_blur_sigma, frequency_deblur


# Petakan batas bawah dan atas dari persentil ke 0 dan 255. Persentil membantu mengurangi
# pengaruh beberapa piksel ekstrem.
# Jika kedua batas sama, salin gambar untuk menghindari pembagian dengan nol.
def stretch_luminance(luminance, percentiles=(2, 98)):
    low, high = np.percentile(luminance, percentiles)
    if high <= low:
        return luminance.copy()
    return np.clip((luminance.astype(np.float32) - low) * 255 / (high - low), 0, 255).round().astype(np.uint8)


# Perkirakan gangguan dari selisih gambar terhadap versi median 3×3. Nilainya memakai satuan
# intensitas. Tekstur dan kompresi bisa ikut terbaca sebagai noise.
def _noise_level(luminance):
    # Median menahan pengaruh tepi; residual dipakai sebagai perkiraan kasar noise.
    residual = luminance.astype(np.float32) - cv2.medianBlur(luminance, 3).astype(np.float32)
    # Faktor 1,4826 mendekatkan median simpangan absolut ke sigma noise Gaussian.
    return float(np.median(np.abs(residual))) * 1.4826


# Redam noise pada kanal terang-gelap dengan membandingkan potongan gambar yang mirip. Kekuatan
# filter mengikuti noise, lalu dibatasi oleh max_h.
# Kembalikan salinan jika filter mati atau perkiraan noise di bawah 1.
def _reduce_noise(luminance, noise, strength=1, max_h=10):
    if strength <= 0 or noise < 1:
        return luminance.copy()
    # Jendela pencarian kecil membatasi biaya tiga hasil pada resolusi penuh.
    h = min(max_h, max(1, 0.8 * noise * strength))
    # Non-local means membandingkan patch serupa; h lebih tinggi meredam lebih kuat.
    return cv2.fastNlMeansDenoising(luminance, None, h, 3, 11)


# Redam bintik warna pada Cr dan Cb langsung di array YCrCb. Kanal Y tetap utuh. Hasil True
# berarti setidaknya satu kanal warna difilter.
def _reduce_chroma_noise(color, strength=1):
    changed = False
    if strength <= 0:
        return changed
    # YCrCb: kanal 0 = terang-gelap (Y), kanal 1/2 = komponen warna (Cr/Cb).
    for channel in (1, 2):
        chroma = color[:, :, channel]
        noise = _noise_level(chroma)
        if noise >= 1:
            # Bilateral memperhalus warna dengan mempertimbangkan jarak dan selisih nilai.
            color[:, :, channel] = cv2.bilateralFilter(chroma, 5, min(24, max(4, 3 * noise * strength)), 2 * strength)
            changed = True
    return changed


# Pertegas tepi dari selisih gambar dan versi Gaussian-nya. Amount mengatur besarnya penguatan,
# sedangkan radius adalah sigma Gaussian dalam piksel.
# Rumus dasarnya I + amount × (I − Gaussian(I)). Kode masih menahan noise dan membatasi halo.
def _sharpen_luminance(luminance, amount, radius):
    base = luminance.astype(np.float32)
    # Ambil detail dari selisih piksel asli dan versi halus. Contohnya, nilai 150 dikurangi 140
    # menghasilkan detail 10 sebelum pembatas.
    detail = base - cv2.GaussianBlur(base, (0, 0), radius)
    # Penerangan bisa mengangkat noise, jadi ambang dihitung ulang sebelum sharpening.
    noise = _noise_level(luminance)
    threshold = max(0.5, 1.5 * noise)
    # Sisakan bagian detail di atas ambang noise agar grain kecil tidak ikut dikuatkan.
    detail = np.sign(detail) * np.maximum(np.abs(detail) - threshold, 0)
    # Cari tepi pada panduan yang lebih halus agar bintik kecil tidak dianggap struktur.
    guide = cv2.GaussianBlur(base, (0, 0), 0.8)
    dx = cv2.Sobel(guide, cv2.CV_32F, 1, 0, ksize=3, scale=0.125)
    dy = cv2.Sobel(guide, cv2.CV_32F, 0, 1, ksize=3, scale=0.125)
    edge_floor = max(0.5, 0.75 * noise)
    edge_mask = np.clip((cv2.magnitude(dx, dy) - edge_floor) / edge_floor, 0, 1)
    change = np.clip(amount * detail * edge_mask, -20, 20)
    # Rentang tetangga membatasi garis terang/gelap berlebih di sepanjang tepi.
    neighborhood = np.ones((5, 5), np.uint8)
    low = cv2.erode(base, neighborhood)
    high = cv2.dilate(base, neighborhood)
    allowance = np.maximum(0.5, 0.1 * (high - low))
    result = np.clip(base + change, low - allowance, high + allowance)
    return np.clip(result, 0, 255).round().astype(np.uint8)


# Pilih metode restorasi dan batasi perubahan Y menurut ruang yang masih tersedia di kanal
# warna. Fungsi memperbarui Y pada array color sebagai acuan perhitungan.
# Kembalikan luminansi hasil dan catatan iterasi atau regularisasi. Metadata None berarti
# restorasi dilewati.
def _restore_luminance(color, luminance, sigma, noise, iterations=12, strength=1,
                       method="richardson-lucy", regularization=None):
    settings = {"method": method, "psf": "gaussian", "sigma": sigma, "strength": strength}
    if method == "richardson-lucy":
        restored, steps = deblur_luminance(luminance, sigma, noise, iterations, strength)
        settings["iterations"] = steps
        active = steps > 0
    else:
        restored, coefficient = frequency_deblur(luminance, sigma, noise, method, regularization, strength)
        settings["regularization"] = coefficient
        active = coefficient is not None
    color[:, :, 0] = luminance
    bgr = cv2.cvtColor(color, cv2.COLOR_YCrCb2BGR).astype(np.int16)
    # Kanal warna dipertahankan; koreksi Y dibatasi agar RGB tidak terpotong.
    change = restored.astype(np.int16) - luminance.astype(np.int16)
    # Int16 mengizinkan selisih negatif; uint8 akan berputar jika hasilnya di bawah nol.
    # Semua kanal RGB harus tetap 0–255, jadi gunakan ruang tersisa yang paling sempit.
    change = np.clip(change, -bgr.min(axis=2), 255 - bgr.max(axis=2))
    result = np.clip(luminance.astype(np.int16) + change, 0, 255).astype(np.uint8)
    return result, settings if active else None


# Atur satu hasil PhotoFix dari gambar sebelum koreksi. Auto memilih jalur dari kondisi foto dan
# preset. Manual mengikuti pengaturan yang diterima dari form.
# Kembalikan gambar BGR 8-bit dan parameter yang dipakai agar browser bisa menampilkan
# ringkasannya.
def photo_fix(image, options):
    mode = options.get("mode", "auto")
    if mode not in {"auto", "manual"}:
        raise ValueError("Mode PhotoFix harus auto atau manual.")
    # Mulai dari gambar asli setiap request agar koreksi tidak menumpuk.
    # OpenCV membaca BGR; pisahkan Y dari Cr/Cb agar restorasi hanya mengolah luminansi.
    color = cv2.cvtColor(image, cv2.COLOR_BGR2YCrCb)
    luminance = color[:, :, 0]
    percentiles = (2, 98)

    # AUTO FIX — tentukan koreksi dari kondisi foto dan preset.
    if mode == "auto":
        preset = options.get("preset", "balanced")
        # Kode preset lama dipertahankan untuk API; label layar tetap Hasil 1/2/3.
        profiles = {"smooth": (0.65, 1.3), "balanced": (1.0, 1.0), "detail": (1.35, 0.8)}
        if preset not in profiles:
            raise ValueError("Pilihan Auto Fix harus smooth, balanced, atau detail.")
        sharpen_strength, denoise_strength = profiles[preset]
        # 1. Baca kondisi foto sebelum pengolahan. Estimasi blur di tahap ini dipakai bersama
        # oleh semua kandidat.
        quality = analyze_quality(image)
        is_dark = quality["brightness"]["status"] == "Terlalu Gelap"
        low, high = np.percentile(luminance, (10, 90))
        noise = _noise_level(luminance)
        has_detail = float(luminance.std()) >= 3
        # Gambar polos/kecil tidak cukup informatif untuk mencoba restorasi blur.
        is_blurry = quality["sharpness"]["status"] == "Berpotensi Buram" and has_detail and min(luminance.shape) >= 9
        if is_blurry:
            # Ukur pada luminansi asli agar ketiga metode membandingkan PSF yang sama.
            blur_sigma, sigma_estimation = estimate_blur_sigma(luminance, noise)
        if is_dark or is_blurry:
            # Preferensi pengguna: noise lebih bersih, meskipun tekstur sedikit lembut.
            sharpen_strength = 1.0
            denoise_strength = 1.25
        stretch = bool(
            not is_dark and has_detail and min(luminance.shape) >= 16
            # Jangan merentangkan rentang intensitas yang sebagian besar berisi noise.
            and high - low > max(10, 6 * noise)
            and quality["contrast"]["status"] == "Kontras Rendah"
        )
        # 2. Redam bintik sebelum meningkatkan kontras. Koreksi lokal dibaurkan lebih sedikit
        # saat estimasi noise tinggi.
        adjusted = _reduce_noise(luminance, noise, denoise_strength)
        denoised_chroma = _reduce_chroma_noise(color, denoise_strength)
        if stretch:
            stretched = stretch_luminance(adjusted, (0, 100))
            local = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(stretched)
            # CLAHE menambah kontras lokal; bobot diturunkan saat perkiraan noise tinggi.
            weight = 0.6 / (1 + noise / 6)
            adjusted = cv2.addWeighted(adjusted, 1 - weight, local, weight, 0)

        # 3. Tentukan pencahayaan. Rata-rata dan median memberi nilai acuan untuk menghitung
        # Gamma adaptif.
        reference = (float(adjusted.mean()) + float(np.median(adjusted))) / 2
        # Target dibatasi agar koreksi tidak memaksa semua foto ke satu kecerahan tetap.
        target = float(np.clip(reference, 105, 150))
        gamma = 1.0
        # Foto normal melewati exposure; foto gelap dibandingkan lewat tiga pendekatan.
        method = {"balanced": "gamma", "smooth": "lime", "detail": "dual"}[preset] if is_dark else "gamma"
        if method == "gamma" and quality["brightness"]["status"] != "Normal" and 0 < reference < 255 and target != reference:
            # Dari target = reference^(1/gamma) pada skala 0–1, cari gamma lewat logaritma.
            gamma = round(float(np.clip(math.log(reference / 255) / math.log(target / 255), 0.3, 3)), 2)
        denoise_post = False
        exposure_protection = None
        sharpening_noise = noise
        if is_dark:
            color[:, :, 0] = adjusted
            working = cv2.cvtColor(color, cv2.COLOR_YCrCb2BGR)
            exposed = enhance_low_light(working, method, gamma)
            # Foto gelap berkontras tinggi tidak dipaksa mengangkat siluet atau memutihkan lampu.
            exposed, exposure_protection = protect_auto_exposure(image, working, exposed)
            color = cv2.cvtColor(exposed, cv2.COLOR_BGR2YCrCb)
            adjusted = color[:, :, 0].copy()
            # Shadow yang diterangkan dapat menampakkan noise; taksir ulang sebelum restorasi.
            post_noise = _noise_level(adjusted)
            adjusted = _reduce_noise(adjusted, post_noise, denoise_strength, max_h=16)
            denoise_post = _reduce_chroma_noise(color, denoise_strength) or post_noise >= 1
            sharpening_noise = max(noise, post_noise)
        else:
            values = np.arange(256, dtype=np.float32) / 255
            # LUT berisi hasil transformasi untuk tiap intensitas 0–255; gamma 1 identitas.
            adjusted = cv2.LUT(adjusted, (255 * values ** (1 / gamma)).round().astype(np.uint8))

        # 4. Pilih dekonvolusi bila syarat blur terpenuhi. Pada kasus lain, pertimbangkan
        # penajaman ringan.
        sharpen = 0.0
        radius = 0.0
        deblur = None
        sharpness = float(cv2.Laplacian(adjusted, cv2.CV_64F).var())
        if is_blurry:
            # Sigma hasil penaksiran sama untuk semua kandidat; metodenya tetap berbeda.
            # shortcut: hanya Gaussian isotropik; perlu model arah untuk motion blur.
            restoration = {"balanced": "richardson-lucy", "smooth": "wiener", "detail": "cls"}[preset]
            # Simpan sebagian noise awal sebagai batas agar denoise tidak memicu restorasi berlebih.
            restoration_noise = max(_noise_level(adjusted), 0.5 * sharpening_noise)
            # Blur lebih lebar diberi lebih banyak langkah RL; noise tinggi menguranginya.
            iterations = int(np.clip(round((8 + 4 * blur_sigma) / (1 + restoration_noise / 8)), 8, 20))
            adjusted, deblur = _restore_luminance(color, adjusted, blur_sigma, restoration_noise, iterations, strength=0.85, method=restoration)
            if deblur:
                deblur["sigma_estimation"] = sigma_estimation
        elif has_detail and sharpness < 160:
            # Blur yang terdeteksi mendapat dekonvolusi; cabang ini hanya penajaman ringan.
            softness = 1 - sharpness / 160
            sharpen = round(sharpen_strength * (0.35 + 1.25 * softness) / (1 + sharpening_noise / 6), 2)
            radius = round(1 + 0.6 * softness, 2)
            adjusted = _sharpen_luminance(adjusted, sharpen, radius)
        settings = {
            "mode": mode, "preset": preset, "method": method, "gamma": gamma,
            "stretch": bool(stretch), "sharpen": sharpen, "radius": radius,
            "denoise": noise >= 1 or denoised_chroma or denoise_post, "denoise_post": denoise_post,
            "denoise_strength": denoise_strength,
            "deblur": deblur,
        }
        if method in {"lime", "dual"}:
            settings["illumination_gamma"] = 0.7
        if exposure_protection is not None:
            settings["exposure_protection"] = exposure_protection
        if not is_dark and not stretch and gamma == 1 and sharpen == 0 and not settings["denoise"] and not deblur:
            return image.copy(), settings
        color[:, :, 0] = adjusted
        return cv2.cvtColor(color, cv2.COLOR_YCrCb2BGR), settings
    # MANUAL FIX — baca dan validasi pilihan yang dikirim dari browser.
    else:
        # Validasi di server tetap perlu: request bisa dikirim tanpa memakai slider browser.
        method = options.get("method", "gamma")
        if method not in {"gamma", "log", "lime", "dual"}:
            raise ValueError("Metode intensitas harus gamma, log, lime, atau dual.")
        restoration = options.get("restoration", "sharpen")
        if restoration not in {"sharpen", "richardson-lucy", "wiener", "cls"}:
            raise ValueError("Metode penajaman harus sharpen, richardson-lucy, wiener, atau cls.")
        try:
            gamma = float(options.get("gamma", "1"))
            sharpen = float(options.get("sharpen", "0"))
            radius = float(options.get("radius", "2"))
            brightness = float(options.get("brightness", "0"))
            contrast = float(options.get("contrast", "0"))
            illumination_gamma = float(options.get("illumination_gamma", "0.7"))
            denoise_strength = float(options.get("denoise_strength", "1"))
            deblur_sigma = float(options.get("deblur_sigma", "1.5"))
            deblur_iterations = int(options.get("deblur_iterations", "12"))
            deblur_strength = float(options.get("deblur_strength", "0.85"))
            deblur_regularization = float(options.get("deblur_regularization", "0.005"))
            shadow_protection = float(options.get("shadow_protection", "0"))
            highlight_protection = float(options.get("highlight_protection", "0"))
        except (ValueError, TypeError):
            raise ValueError("Pengaturan Manual Fix harus berupa angka.") from None
        if not math.isfinite(gamma) or not 0.3 <= gamma <= 3:
            raise ValueError("Gamma harus berada antara 0,3 dan 3.")
        if not math.isfinite(sharpen) or not 0 <= sharpen <= 5:
            raise ValueError("Sharpening harus berada antara 0 dan 5.")
        if not math.isfinite(radius) or not 0.5 <= radius <= 5:
            raise ValueError("Radius sharpening harus berada antara 0,5 dan 5 piksel.")
        if not math.isfinite(brightness) or not -100 <= brightness <= 100:
            raise ValueError("Kecerahan harus berada antara -100 dan 100.")
        if not math.isfinite(contrast) or not -100 <= contrast <= 100:
            raise ValueError("Kontras harus berada antara -100 dan 100.")
        if not math.isfinite(illumination_gamma) or not 0.3 <= illumination_gamma <= 1:
            raise ValueError("Gamma iluminasi harus berada antara 0,3 dan 1.")
        if not math.isfinite(denoise_strength) or not 0 <= denoise_strength <= 2:
            raise ValueError("Kekuatan pengurangan noise harus berada antara 0 dan 2.")
        if not math.isfinite(deblur_sigma) or not 0.5 <= deblur_sigma <= 3:
            raise ValueError("Sigma blur harus berada antara 0,5 dan 3 piksel.")
        if not 4 <= deblur_iterations <= 24:
            raise ValueError("Iterasi restorasi harus berupa bilangan bulat antara 4 dan 24.")
        if not math.isfinite(deblur_strength) or not 0 <= deblur_strength <= 1:
            raise ValueError("Kekuatan restorasi harus berada antara 0 dan 1.")
        if not math.isfinite(deblur_regularization) or not 0.001 <= deblur_regularization <= 0.1:
            raise ValueError("Regularisasi harus berada antara 0,001 dan 0,1.")
        if not math.isfinite(shadow_protection) or not 0 <= shadow_protection <= 1:
            raise ValueError("Perlindungan bayangan harus berada antara 0 dan 1.")
        if not math.isfinite(highlight_protection) or not 0 <= highlight_protection <= 1:
            raise ValueError("Perlindungan highlight harus berada antara 0 dan 1.")
        denoise_post = options.get("denoise_post", "false")
        if denoise_post not in {"true", "false"}:
            raise ValueError("Pengurangan noise setelah penerangan harus true atau false.")
        stretch = options.get("stretch", "false")
        if stretch not in {"true", "false"}:
            raise ValueError("Contrast stretching harus true atau false.")
        settings = {
            "mode": mode, "method": method, "gamma": gamma, "stretch": stretch == "true",
            "brightness": brightness, "contrast": contrast,
            "shadow_protection": shadow_protection, "highlight_protection": highlight_protection,
            "sharpen": sharpen if restoration == "sharpen" else 0,
            "radius": radius if restoration == "sharpen" else 0,
            "restoration": restoration, "deblur": None,
            "denoise": False, "denoise_strength": denoise_strength, "denoise_post": False,
        }
        if method in {"lime", "dual"}:
            settings["illumination_gamma"] = illumination_gamma

    # 1. Kenali pengaturan netral agar piksel sumber dapat dikembalikan persis jika tidak perlu
    # diproses.
    no_restoration = (restoration == "sharpen" and sharpen == 0) or (restoration != "sharpen" and deblur_strength == 0)
    neutral_tone = method == "gamma" and gamma == 1 and not settings["stretch"] and brightness == 0 and contrast == 0
    # Request lama yang netral tetap identik; nilai noise eksplisit mengizinkan denoise saja.
    if neutral_tone and no_restoration and (denoise_strength == 0 or "denoise_strength" not in options):
        return image.copy(), settings
    # 2. Redam noise. Jika proteksi tonal diaktifkan, simpan gambar bersih sebelum koreksi
    # sebagai pembanding.
    noise = _noise_level(luminance)
    luminance = _reduce_noise(luminance, noise, denoise_strength)
    settings["denoise"] = _reduce_chroma_noise(color, denoise_strength) or (denoise_strength > 0 and noise >= 1)
    protection_source = None
    if shadow_protection > 0 or highlight_protection > 0:
        # Simpan hasil denoise sebelum stretching/exposure; jangan memasukkan noise asli kembali.
        color[:, :, 0] = luminance
        protection_source = cv2.cvtColor(color, cv2.COLOR_YCrCb2BGR)
    # 3. Terapkan stretching dan koreksi intensitas pilihan pengguna.
    if settings["stretch"]:
        luminance = stretch_luminance(luminance, percentiles)
    if method in {"lime", "dual"}:
        color[:, :, 0] = luminance
        exposed = enhance_low_light(cv2.cvtColor(color, cv2.COLOR_YCrCb2BGR), method, illumination_gamma=illumination_gamma)
        color = cv2.cvtColor(exposed, cv2.COLOR_BGR2YCrCb)
        luminance = color[:, :, 0].copy()
    values = np.arange(256, dtype=np.float32) / 255
    # Gamma/Log mengolah LUT; LIME/DUAL sudah mengoreksi exposure pada tahap sebelumnya.
    if method == "log":
        values = np.log1p(9 * values) / np.log(10)
    elif method == "gamma":
        values = values ** (1 / settings["gamma"])
    # Kontras diputar terhadap titik tengah 127,5; brightness menggeser intensitas.
    # Nilai kontras 0 memberi faktor 1, sedangkan brightness 0 memberi offset 0.
    values = (values * 255 - 127.5) * (2 ** (contrast / 100)) + 127.5 + brightness * 2.55
    luminance = cv2.LUT(luminance, np.clip(values, 0, 255).round().astype(np.uint8))
    # 4. Tahan perubahan nada yang diminta pengguna. Setelah itu, denoise tambahan bisa meredam
    # bintik yang terlihat setelah penerangan.
    if protection_source is not None:
        color[:, :, 0] = luminance
        candidate = cv2.cvtColor(color, cv2.COLOR_YCrCb2BGR)
        protected = protect_manual_exposure(protection_source, candidate, shadow_protection, highlight_protection)
        color = cv2.cvtColor(protected, cv2.COLOR_BGR2YCrCb)
        luminance = color[:, :, 0].copy()
    if denoise_post == "true" and denoise_strength > 0:
        post_noise = _noise_level(luminance)
        luminance = _reduce_noise(luminance, post_noise, denoise_strength, max_h=16)
        settings["denoise_post"] = _reduce_chroma_noise(color, denoise_strength) or post_noise >= 1
        settings["denoise"] = settings["denoise"] or settings["denoise_post"]
        noise = max(noise, post_noise)
    # 5. Selesaikan dengan dekonvolusi atau penajaman. Tahap ini memakai gambar yang sudah
    # melewati koreksi cahaya.
    if restoration != "sharpen":
        restoration_noise = max(_noise_level(luminance), 0.5 * noise) if denoise_strength > 0 else _noise_level(luminance)
        luminance, settings["deblur"] = _restore_luminance(
            color, luminance, deblur_sigma, restoration_noise, deblur_iterations, deblur_strength,
            method=restoration, regularization=deblur_regularization,
        )
    elif settings["sharpen"]:
        luminance = _sharpen_luminance(luminance, sharpen, radius)
    color[:, :, 0] = luminance
    return cv2.cvtColor(color, cv2.COLOR_YCrCb2BGR), settings
