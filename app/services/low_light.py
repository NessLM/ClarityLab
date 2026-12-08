# Adaptasi LIME/DUAL; rujukan dan atribusi ada di THIRD_PARTY_NOTICES.md.

import cv2
import numpy as np


# Perkirakan peta cahaya dari kanal paling terang, lalu haluskan tanpa meratakan batas objek.
# Masukan dan peta memakai nilai 0–1.
# Solver conjugate gradient bekerja pada peta kecil dan berhenti paling lambat setelah 60
# langkah.
def _refine_illumination(image):
    # 1. Ambil kanal paling terang sebagai perkiraan cahaya awal di tiap piksel.
    illumination = image.max(axis=2)
    height, width = illumination.shape
    # shortcut: peta dibatasi 128 piksel per sisi; naikkan setelah biaya hosting terukur.
    scale = min(1.0, 128 / max(height, width))
    initial = cv2.resize(illumination, (max(1, round(width * scale)), max(1, round(height * scale))), interpolation=cv2.INTER_AREA)
    if min(initial.shape) < 2:
        return cv2.resize(initial, (width, height), interpolation=cv2.INTER_LINEAR)

    # 2. Ukur batas antarpiksel. Batas yang jelas diberi bobot penghalusan lebih kecil.
    dx = np.diff(initial, axis=1)
    dy = np.diff(initial, axis=0)
    # Perubahan besar memberi bobot kecil: batas objek tidak diratakan seperti area datar.
    wx = np.minimum(100, 1 / (np.abs(cv2.GaussianBlur(dx, (0, 0), 3)) * np.abs(dx) + 1e-3)) * 0.15
    wy = np.minimum(100, 1 / (np.abs(cv2.GaussianBlur(dy, (0, 0), 3)) * np.abs(dy) + 1e-3)) * 0.15
    diagonal = np.ones_like(initial)
    diagonal[:, :-1] += wx
    diagonal[:, 1:] += wx
    diagonal[:-1, :] += wy
    diagonal[1:, :] += wy

    # Hitung pengaruh tiap piksel dan tetangganya pada persamaan peta cahaya. Selisih berbobot
    # menggantikan matriks besar agar pemakaian memori tetap kecil.
    def apply_system(values):
        # Hitung perkalian A @ values melalui selisih tetangga, tanpa membangun matriks A.
        result = values.copy()
        horizontal = wx * (values[:, :-1] - values[:, 1:])
        vertical = wy * (values[:-1, :] - values[1:, :])
        result[:, :-1] += horizontal
        result[:, 1:] -= horizontal
        result[:-1, :] += vertical
        result[1:, :] -= vertical
        return result

    # 3. Perbaiki peta cahaya dengan conjugate gradient. Iterasi mencari peta yang halus sambil
    # menjaga batas objek.
    estimate = initial.copy()
    residual = initial - apply_system(estimate)
    # Pembagian diagonal adalah preconditioner: membantu solver mencapai toleransi lebih cepat.
    direction = residual / diagonal
    product = float(np.sum(residual * direction, dtype=np.float64))
    tolerance = max(1e-12, float(np.sum(initial * initial, dtype=np.float64)) * 1e-8)
    for _ in range(60):
        if float(np.sum(residual * residual, dtype=np.float64)) <= tolerance:
            break
        projected = apply_system(direction)
        denominator = float(np.sum(direction * projected, dtype=np.float64))
        if denominator <= 1e-20:
            break
        step = product / denominator
        # Conjugate gradient memperbaiki estimasi T, bukan menajamkan piksel foto.
        estimate += step * direction
        residual -= step * projected
        preconditioned = residual / diagonal
        next_product = float(np.sum(residual * preconditioned, dtype=np.float64))
        direction = preconditioned + (next_product / max(product, 1e-20)) * direction
        product = next_product
    refined = cv2.resize(np.clip(estimate, 0, 1), (width, height), interpolation=cv2.INTER_LINEAR)
    # Nilai minimum mencegah pembagian dengan iluminasi nol pada tahap penerangan.
    return np.clip(refined, 1e-3, 1)


# Kalikan ketiga kanal warna pada satu piksel dengan angka yang sama. Batasi gain agar kanal
# yang paling terang tidak melampaui nilai 1.
def _apply_gain(image, gain):
    # Gain sama untuk RGB menjaga rasio kanal; batas gain melindungi highlight jenuh.
    ceiling = 1 / np.maximum(image.max(axis=2), 1e-3)
    gain = np.minimum(np.clip(gain, 0.125, 8), ceiling)
    return np.clip(image * gain[:, :, None], 0, 1)


# Angkat bayangan dengan membagi intensitas terhadap peta cahaya berpangkat gamma. Peta yang
# kecil memberi penguatan lebih besar, dengan batas dari _apply_gain.
def _lift_shadows(image, illumination_gamma):
    # Pada peta 0–1, gamma lebih tinggi memberi pembagi lebih kecil sehingga lebih terang.
    illumination = np.maximum(_refine_illumination(image), 1e-3) ** illumination_gamma
    return _apply_gain(image, 1 / illumination)


# Buat dua peta yang menunjukkan berapa banyak koreksi boleh lewat di setiap piksel. Bobot
# bayangan naik pada 8–64 dan bobot highlight turun pada 160–235.
def _tonal_masks(luminance):
    # Ubah intensitas ke skala 0–255. Bagilah dengan lebar transisi: 64 − 8 = 56 dan 235 − 160 =
    # 75.
    shadow = np.clip((luminance * 255 - 8) / 56, 0, 1)
    highlight = np.clip((luminance * 255 - 160) / 75, 0, 1)
    # Smoothstep S(t)=3t^2-2t^3 menghubungkan 0 dan 1 dengan kemiringan nol pada kedua ujung.
    shadow = shadow * shadow * (3 - 2 * shadow)
    highlight = 1 - highlight * highlight * (3 - 2 * highlight)
    return shadow, highlight


# Campur gambar sebelum koreksi dengan kandidat hasil sesuai dua slider perlindungan. Kedua
# slider memakai skala 0–1.
# Kembalikan kandidat yang sama jika kedua slider nol. Jika aktif, hitung hasil baru dengan satu
# bobot per piksel untuk semua kanal.
def protect_manual_exposure(source, enhanced, shadow_strength, highlight_strength):
    if shadow_strength == 0 and highlight_strength == 0:
        return enhanced
    base = source.astype(np.float32)
    shadow, highlight = _tonal_masks(cv2.cvtColor(base / 255, cv2.COLOR_BGR2GRAY))
    # Hitung porsi koreksi yang boleh lewat. Pada bayangan pekat dengan slider 50% dan highlight
    # 0%, bobotnya 0,5.
    weight = (1 - shadow_strength * (1 - shadow)) * (1 - highlight_strength * (1 - highlight))
    # Interpolasi sumber + w*(kandidat-sumber): w=0 mempertahankan sumber, w=1 memakai kandidat.
    result = base + (enhanced.astype(np.float32) - base) * weight[:, :, None]
    return np.clip(result, 0, 255).round().astype(np.uint8)


# Tahan koreksi pada foto gelap yang masih punya bayangan pekat dan area terang. Foto asli
# dipakai untuk mengukur risikonya, sedangkan hasil denoise awal menjadi dasar pembauran.
# Kembalikan gambar hasil dan catatan risiko. Jika risikonya nol, teruskan kandidat tanpa
# salinan.
def protect_auto_exposure(original, source, enhanced):
    # 1. Ukur foto asli: bagian hampir hitam, persentil terang, dan jarak terang-gelap.
    luminance = cv2.cvtColor(original, cv2.COLOR_BGR2GRAY)
    low, high = np.percentile(luminance, (10, 95))
    shadow_fraction = float(np.mean(luminance < 32))
    shadow_score = float(np.clip((shadow_fraction - 0.1) / 0.2, 0, 1))
    highlight_score = float(np.clip((high - 140) / 40, 0, 1))
    contrast_score = float(np.clip((high - low - 110) / 60, 0, 1))
    # 2. Ambil skor terkecil agar proteksi hanya aktif ketika ketiga petunjuk mendukungnya.
    strength = min(shadow_score, highlight_score, contrast_score)
    settings = {
        "applied": strength > 0, "strength": round(strength, 3),
        "shadow_fraction": round(shadow_fraction, 3),
        "p10": round(float(low), 2), "p95": round(float(high), 2),
    }
    if strength == 0:
        return enhanced, settings

    # 3. Batasi selisih antara foto yang sudah dibersihkan dan kandidat yang diterangkan.
    base = source.astype(np.float32) / 255
    before = cv2.cvtColor(base, cv2.COLOR_BGR2GRAY)
    after = cv2.cvtColor(enhanced.astype(np.float32) / 255, cv2.COLOR_BGR2GRAY)
    # Smoothstep menahan hitam pekat dan highlight dengan transisi tanpa batas mask keras.
    shadow, highlight = _tonal_masks(before)
    change = after - before
    # Tanh meneruskan koreksi kecil hampir apa adanya dan menahan koreksi besar mendekati ±32
    # sebelum bobot tonal.
    protected = (32 / 255) * np.tanh(change / (32 / 255)) * shadow * highlight
    target = before + (1 - strength) * change + strength * protected
    # Gunakan gain RGB bersama dari source agar denoise awal dan rasio kanal tetap terjaga.
    result = _apply_gain(base, target / np.maximum(before, 1e-3))
    return (result * 255).round().astype(np.uint8), settings


# Buat satu kandidat pencahayaan dari Gamma, LIME, atau DUAL. Masukan BGR 8-bit dikonversi ke
# skala 0–1 selama perhitungan.
# Kembalikan gambar BGR 8-bit. Tahap perlindungan tonal dan denoise dijalankan oleh PhotoFix.
def enhance_low_light(image, method, gamma=1, illumination_gamma=0.7):
    if method not in {"gamma", "lime", "dual"}:
        raise ValueError("Metode foto gelap harus gamma, lime, atau dual.")
    source = image.astype(np.float32) / 255
    if not np.any(source):
        # Hitam total tidak menyimpan informasi untuk dipulihkan oleh koreksi exposure.
        return image.copy()
    luminance = cv2.cvtColor(source, cv2.COLOR_BGR2GRAY)
    if method == "gamma":
        target = luminance ** (1 / gamma)
    else:
        lifted = _lift_shadows(source, illumination_gamma)
        if method == "lime":
            return (lifted * 255).round().astype(np.uint8)
        # DUAL menerangkan citra invers lalu membaliknya kembali untuk mendapat versi yang lebih
        # gelap. Gabungkan dengan sumber dan versi terang.
        lowered = 1 - _lift_shadows(1 - source, illumination_gamma)
        exposures = [source, lifted, lowered]
        if min(source.shape[:2]) < 16:
            # Gambar kecil tidak cukup untuk piramida; pakai bobot kedekatan ke midtone.
            weights = [np.exp(-0.5 * ((cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY) - 0.5) / 0.2) ** 2) for frame in exposures]
            fused = sum(frame * weight[:, :, None] for frame, weight in zip(exposures, weights)) / sum(weights)[:, :, None]
        else:
            frames = [(frame * 255).round().astype(np.uint8) for frame in exposures]
            # Bobot exposure menghindari grain mendapat bobot besar sebagai kontras.
            fused = cv2.createMergeMertens(0, 0, 1).process(frames)
        target = cv2.cvtColor(np.clip(fused, 0, 1), cv2.COLOR_BGR2GRAY)
    # Ambil target luminansi lalu terapkan gain bersama; warna tidak difusikan per kanal.
    result = _apply_gain(source, target / np.maximum(luminance, 1e-3))
    return (result * 255).round().astype(np.uint8)
