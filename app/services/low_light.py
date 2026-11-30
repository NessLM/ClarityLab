"""Adaptasi LIME/DUAL; rujukan dan atribusi ada di THIRD_PARTY_NOTICES.md."""

import cv2
import numpy as np


def _refine_illumination(image):
    """Perkirakan peta pencahayaan halus, sambil mempertahankan batas objek."""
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


def _apply_gain(image, gain):
    # Gain sama untuk RGB menjaga rasio kanal; batas gain melindungi highlight jenuh.
    ceiling = 1 / np.maximum(image.max(axis=2), 1e-3)
    gain = np.minimum(np.clip(gain, 0.125, 8), ceiling)
    return np.clip(image * gain[:, :, None], 0, 1)


def _lift_shadows(image, illumination_gamma):
    # Pada peta 0–1, gamma lebih tinggi memberi pembagi lebih kecil sehingga lebih terang.
    illumination = np.maximum(_refine_illumination(image), 1e-3) ** illumination_gamma
    return _apply_gain(image, 1 / illumination)


def _tonal_masks(luminance):
    """Bobot retensi koreksi: naik pada shadow 8–64, turun pada highlight 160–235."""
    shadow = np.clip((luminance * 255 - 8) / 56, 0, 1)
    highlight = np.clip((luminance * 255 - 160) / 75, 0, 1)
    shadow = shadow * shadow * (3 - 2 * shadow)
    highlight = 1 - highlight * highlight * (3 - 2 * highlight)
    return shadow, highlight


def protect_manual_exposure(source, enhanced, shadow_strength, highlight_strength):
    """Baurkan koreksi dengan sumber memakai dua kekuatan pilihan pengguna (0–1).

    Satu bobot berlaku untuk seluruh kanal RGB. Area nada tengah dengan bobot 1
    mempertahankan kandidat; bobot 0 kembali ke gambar sebelum koreksi intensitas.
    Manual tidak memakai skor risiko atau batas perubahan nada tengah milik Auto.
    """
    if shadow_strength == 0 and highlight_strength == 0:
        return enhanced
    base = source.astype(np.float32)
    shadow, highlight = _tonal_masks(cv2.cvtColor(base / 255, cv2.COLOR_BGR2GRAY))
    weight = (1 - shadow_strength * (1 - shadow)) * (1 - highlight_strength * (1 - highlight))
    result = base + (enhanced.astype(np.float32) - base) * weight[:, :, None]
    return np.clip(result, 0, 255).round().astype(np.uint8)


def protect_auto_exposure(original, source, enhanced):
    """Batasi koreksi Auto pada foto gelap yang sudah punya area terang kuat.

    original menentukan risiko dari histogram; source adalah hasil denoise sebelum
    exposure. Jika risiko nol, teruskan enhanced persis agar jalur lama tetap berlaku.
    Nilai ambang adalah heuristik proyek, bukan pendeteksi maksud estetika pengguna.
    """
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
    protected = (32 / 255) * np.tanh(change / (32 / 255)) * shadow * highlight
    target = before + (1 - strength) * change + strength * protected
    # Gunakan gain RGB bersama dari source agar denoise awal dan rasio kanal tetap terjaga.
    result = _apply_gain(base, target / np.maximum(before, 1e-3))
    return (result * 255).round().astype(np.uint8), settings


def enhance_low_light(image, method, gamma=1, illumination_gamma=0.7):
    """Terangkan lewat gain RGB bersama, dengan ukuran hasil sama seperti input."""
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
