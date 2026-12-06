# Adaptasi LIME/DUAL; rujukan dan atribusi ada di THIRD_PARTY_NOTICES.md.

import cv2
import numpy as np


# Perhalus peta iluminasi dengan weighted least squares yang menjaga struktur.
#
# Args:
#     image: Array BGR float skala 0–1 (H, W, 3).
#
# Returns:
#     Peta iluminasi float (H, W), diperbesar kembali ke resolusi input.
#
# Notes:
#     Kanal maksimum membentuk estimasi awal. Sistem (I+L berbobot)T=initial
#     diselesaikan melalui conjugate gradient berpreconditioner diagonal tanpa
#     menyimpan matriks penuh. Maksimal 60 langkah pada peta sisi terpanjang 128.
#     Jalur peta sangat kecil memakai interpolasi langsung. Bukan solver PSF
#     atau iterasi Richardson–Lucy, dan tidak memodifikasi image.
def _refine_illumination(image):
    # Kanal paling terang menjadi perkiraan awal pencahayaan tiap piksel (LIME).
    illumination = image.max(axis=2)
    height, width = illumination.shape
    # shortcut: peta dibatasi 128 piksel per sisi; naikkan setelah biaya hosting terukur.
    scale = min(1.0, 128 / max(height, width))
    initial = cv2.resize(illumination, (max(1, round(width * scale)), max(1, round(height * scale))), interpolation=cv2.INTER_AREA)
    if min(initial.shape) < 2:
        return cv2.resize(initial, (width, height), interpolation=cv2.INTER_LINEAR)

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

    # Hitung A @ values untuk solver iluminasi tanpa membentuk matriks A.
    #
    # Args:
    #     values: Peta float pada ukuran peta iluminasi yang diperkecil.
    #
    # Returns:
    #     Array baru dengan bentuk values.
    #
    # Notes:
    #     Closure memakai wx/wy dari fungsi induk. Selisih horizontal/vertikal
    #     ditambahkan berpasangan agar mewakili regularisasi tetangga berbobot.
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

    # Selesaikan (I + Laplacian berbobot) T = initial; bobot menahan penghalusan di tepi.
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


# Terapkan gain bersama pada kanal warna dengan pembatas highlight.
#
# Args:
#     image: Array warna float (H, W, 3) dalam skala 0–1.
#     gain: Array pengali (H, W) yang dapat dibroadcast ke kanal warna.
#
# Returns:
#     Array warna float pada rentang 0–1 dengan bentuk image.
#
# Notes:
#     Gain dibatasi 0.125–8 lalu oleh 1/max_channel. Batas kedua menahan kanal
#     tertinggi agar tidak melewati 1. Pembulatan uint8 dilakukan pemanggil.
#     Pembatas dapat mengurangi gain yang diminta; input tidak dimodifikasi.
def _apply_gain(image, gain):
    # Gain sama untuk RGB menjaga rasio kanal; batas gain melindungi highlight jenuh.
    ceiling = 1 / np.maximum(image.max(axis=2), 1e-3)
    gain = np.minimum(np.clip(gain, 0.125, 8), ceiling)
    return np.clip(image * gain[:, :, None], 0, 1)


# Terangkan citra memakai kebalikan peta iluminasi yang dikoreksi gamma.
#
# Args:
#     image: Array BGR float skala 0–1.
#     illumination_gamma: Eksponen peta iluminasi yang dipilih pemanggil.
#
# Returns:
#     Array warna float hasil _apply_gain dengan resolusi input.
#
# Notes:
#     Pada T dalam 0–1, T^gamma mengecil ketika gamma dinaikkan sehingga 1/T^gamma
#     membesar. Floor mencegah pembagian nol; gain tetap dibatasi _apply_gain.
def _lift_shadows(image, illumination_gamma):
    # Pada peta 0–1, gamma lebih tinggi memberi pembagi lebih kecil sehingga lebih terang.
    illumination = np.maximum(_refine_illumination(image), 1e-3) ** illumination_gamma
    return _apply_gain(image, 1 / illumination)


# Bentuk bobot retensi koreksi untuk bayangan dan highlight.
#
# Args:
#     luminance: ndarray float (H, W), skala 0–1.
#
# Returns:
#     Tuple (shadow, highlight): dua array bobot 0–1 dengan bentuk input.
#
# Notes:
#     Smoothstep S(t)=3t²-2t³ membuat transisi halus dengan turunan nol pada
#     kedua ujung. Shadow naik pada intensitas 8–64; highlight turun pada
#     160–235. Angka tersebut adalah keputusan implementasi, bukan standar universal.
def _tonal_masks(luminance):
    shadow = np.clip((luminance * 255 - 8) / 56, 0, 1)
    highlight = np.clip((luminance * 255 - 160) / 75, 0, 1)
    # Smoothstep S(t)=3t^2-2t^3 menghubungkan 0 dan 1 dengan kemiringan nol pada kedua ujung.
    shadow = shadow * shadow * (3 - 2 * shadow)
    highlight = 1 - highlight * highlight * (3 - 2 * highlight)
    return shadow, highlight


# Tahan koreksi intensitas pada wilayah tonal pilihan pengguna.
#
# Args:
#     source: BGR uint8 (H, W, 3) sesudah denoise awal, sebelum koreksi intensitas.
#     enhanced: Kandidat BGR uint8 dengan bentuk yang sama.
#     shadow_strength: Kekuatan perlindungan bayangan 0–1.
#     highlight_strength: Kekuatan perlindungan highlight 0–1.
#
# Returns:
#     Array BGR uint8; enhanced diteruskan tanpa salinan jika kedua kekuatan nol.
#
# Notes:
#     w=(1-s*(1-mask_shadow))*(1-h*(1-mask_highlight)); hasil=source+w*(enhanced-source).
#     Satu bobot dipakai bersama pada ketiga kanal. Area dengan w=1 mempertahankan
#     kandidat, w=0 kembali ke source. Tidak memakai risiko histogram atau tanh Auto.
#     Array input tidak dimodifikasi; alias hasil saat nonaktif harus diperhatikan pemanggil.
def protect_manual_exposure(source, enhanced, shadow_strength, highlight_strength):
    if shadow_strength == 0 and highlight_strength == 0:
        return enhanced
    base = source.astype(np.float32)
    shadow, highlight = _tonal_masks(cv2.cvtColor(base / 255, cv2.COLOR_BGR2GRAY))
    # Tiap faktor menjadi 1 saat slider 0; perkalian membuat kedua perlindungan berlaku bersamaan.
    weight = (1 - shadow_strength * (1 - shadow)) * (1 - highlight_strength * (1 - highlight))
    # Interpolasi sumber + w*(kandidat-sumber): w=0 mempertahankan sumber, w=1 memakai kandidat.
    result = base + (enhanced.astype(np.float32) - base) * weight[:, :, None]
    return np.clip(result, 0, 255).round().astype(np.uint8)


# Batasi exposure foto gelap berdasarkan kombinasi risiko tonal.
#
# Args:
#     original: BGR uint8 asli untuk statistik; tidak dipakai untuk mengembalikan noise.
#     source: BGR uint8 sesudah denoise awal, sebelum exposure.
#     enhanced: Kandidat Gamma/LIME/DUAL, bentuk sama dengan source.
#
# Returns:
#     Tuple (result, settings): BGR uint8 dan statistik/kekuatan perlindungan.
#     Pada risiko nol, result merujuk enhanced tanpa salinan.
#
# Notes:
#     Risiko adalah minimum skor proporsi shadow, persentil terang, dan rentang
#     tonal. Semua tanda harus hadir. Koreksi terlindungi memakai 32*tanh(delta/32)
#     dalam skala 0–255 serta masker tonal; pembauran mengikuti risiko 0–1.
#     Gain RGB bersama diterapkan terhadap source. Tidak memodifikasi input.
#     Heuristik ini tidak mengenali maksud estetika pengguna atau jenis kamera.
def protect_auto_exposure(original, source, enhanced):
    luminance = cv2.cvtColor(original, cv2.COLOR_BGR2GRAY)
    low, high = np.percentile(luminance, (10, 95))
    shadow_fraction = float(np.mean(luminance < 32))
    shadow_score = float(np.clip((shadow_fraction - 0.1) / 0.2, 0, 1))
    highlight_score = float(np.clip((high - 140) / 40, 0, 1))
    contrast_score = float(np.clip((high - low - 110) / 60, 0, 1))
    # Ketiga tanda harus hadir; satu lampu kecil tidak cukup untuk menahan penerangan.
    strength = min(shadow_score, highlight_score, contrast_score)
    settings = {
        "applied": strength > 0, "strength": round(strength, 3),
        "shadow_fraction": round(shadow_fraction, 3),
        "p10": round(float(low), 2), "p95": round(float(high), 2),
    }
    if strength == 0:
        return enhanced, settings

    base = source.astype(np.float32) / 255
    before = cv2.cvtColor(base, cv2.COLOR_BGR2GRAY)
    after = cv2.cvtColor(enhanced.astype(np.float32) / 255, cv2.COLOR_BGR2GRAY)
    # Smoothstep menahan hitam pekat dan highlight dengan transisi tanpa batas mask keras.
    shadow, highlight = _tonal_masks(before)
    change = after - before
    # Tanh membatasi perubahan ke ±32 tingkat dengan halus, termasuk pada nada tengah.
    # Tanh hampir linear untuk koreksi kecil dan mendekati +/-1 untuk koreksi besar; 32/255 mengikuti skala 0–1.
    protected = (32 / 255) * np.tanh(change / (32 / 255)) * shadow * highlight
    target = before + (1 - strength) * change + strength * protected
    # Gunakan gain RGB bersama dari source agar denoise awal dan rasio kanal tetap terjaga.
    result = _apply_gain(base, target / np.maximum(before, 1e-3))
    return (result * 255).round().astype(np.uint8), settings


# Bangun satu kandidat exposure tanpa memilih hasil terbaik.
#
# Args:
#     image: BGR uint8 (H, W, 3).
#     method: gamma, lime, atau dual.
#     gamma: Eksponen konvensi x^(1/gamma), dipakai pada method gamma.
#     illumination_gamma: Eksponen peta iluminasi LIME/DUAL; default 0.7.
#
# Returns:
#     Array BGR uint8 pada resolusi input; gambar hitam total disalin.
#
# Raises:
#     ValueError: Nama metode exposure tidak didukung.
#
# Notes:
#     LIME membagi terhadap peta iluminasi yang diperhalus. DUAL menggabungkan
#     exposure asli/terang/gelap lalu mengambil target luminansinya. Gain kanal
#     bersama dan batas highlight mengurangi perubahan rasio warna/clipping.
#     Perlindungan tonal dan denoise dilakukan oleh pipeline, bukan fungsi ini.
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
        # DUAL membentuk exposure terang dan gelap, lalu menggabungkannya dengan asli.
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
