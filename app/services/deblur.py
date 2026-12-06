# Restorasi luminansi: Richardson–Lucy, Wiener, dan CLS dengan PSF Gaussian.
#
# Model dasarnya: foto buram = konvolusi foto tajam dengan PSF + noise.
# PSF menjelaskan penyebaran satu titik cahaya; sigma menentukan lebar sebaran.
# Auto menaksir lebar Gaussian dari profil tepi; Manual memakai sigma pilihan pengguna.
# Penaksiran ini tetap terbatas pada model Gaussian, bukan blur sebenarnya yang diketahui.
# Penjelasan alur dan rumus: docs/PHOTOFIX.md.

import math

import cv2
import numpy as np


# Taksir lebar blur Gaussian dari bentuk transisi tepi yang lolos seleksi.
#
# Args:
#     luminance: ndarray uint8 (H, W), luminansi asli sebelum koreksi.
#     noise: Estimasi skala noise dalam satuan intensitas 0–255.
#
# Returns:
#     Tuple (sigma, metadata): sigma dalam piksel; metadata mencatat source
#     edge-spread/fallback dan jumlah profil diterima.
#
# Notes:
#     Step * Gaussian membentuk kurva erf. Model dicocokkan dengan least squares
#     pada kandidat sigma 0.6–2.8; amplitudo/offset intensitas disesuaikan agar
#     pemilihan menilai bentuk transisi. Median profil dipakai jika jumlah dan
#     konsistensinya cukup; jika tidak, sigma cadangan 1.5. Bukan estimasi motion
#     blur atau kalibrasi PSF kamera. Tidak memodifikasi input.
def estimate_blur_sigma(luminance, noise):
    metadata = {"source": "fallback", "profiles": 0}
    if min(luminance.shape) < 25 or float(luminance.std()) < 3:
        return 1.5, metadata
    base = luminance.astype(np.float32)
    guide = cv2.GaussianBlur(base, (0, 0), 0.6)
    dx = cv2.Sobel(guide, cv2.CV_32F, 1, 0, ksize=3, scale=0.125)
    dy = cv2.Sobel(guide, cv2.CV_32F, 0, 1, ksize=3, scale=0.125)
    magnitude = cv2.magnitude(dx, dy)
    # Tensor struktur memilih tepi yang searah, bukan pertemuan banyak tekstur/noise.
    energy = cv2.GaussianBlur(dx * dx + dy * dy, (0, 0), 2)
    orientation_x = cv2.GaussianBlur(dx * dx - dy * dy, (0, 0), 2)
    orientation_y = cv2.GaussianBlur(2 * dx * dy, (0, 0), 2)
    coherence = cv2.magnitude(orientation_x, orientation_y) / np.maximum(energy, 1e-6)
    mask = (coherence > 0.9) & (magnitude > max(2, 2 * noise))
    mask &= magnitude >= cv2.dilate(magnitude, np.ones((5, 5), np.uint8))
    mask[:9] = mask[-9:] = False
    mask[:, :9] = mask[:, -9:] = False
    points = np.flatnonzero(mask)
    if points.size > 256:
        points = points[np.argpartition(magnitude.flat[points], -256)[-256:]]
    points = points[np.argsort(magnitude.flat[points])[::-1]]

    positions = np.arange(-8, 9, dtype=np.float32)
    widths = np.arange(0.6, 2.81, 0.2)
    # Gaussian * step menghasilkan kurva erf; offset mengizinkan posisi tepi antar-piksel.
    models = np.array([[0.5 * (1 + math.erf((float(t) - offset) / (math.sqrt(2) * sigma)))
                        for t in positions] for sigma in widths for offset in (-0.5, 0, 0.5)], np.float32)
    centered = models - models.mean(axis=1, keepdims=True)
    model_energy = np.sum(centered * centered, axis=1)
    samples = []
    selected = []
    for point in points:
        y, x = divmod(int(point), luminance.shape[1])
        if any((x - px) ** 2 + (y - py) ** 2 < 100 for px, py in selected):
            continue
        nx, ny = dx[y, x] / magnitude[y, x], dy[y, x] / magnitude[y, x]
        # Rata-rata tiga garis sejajar menekan gangguan kecil tanpa mengaburkan arah normal tepi.
        tangent = np.arange(-1, 2, dtype=np.float32)[:, None]
        map_x = (x + positions[None, :] * nx - tangent * ny).astype(np.float32)
        map_y = (y + positions[None, :] * ny + tangent * nx).astype(np.float32)
        profile = cv2.remap(base, map_x, map_y, cv2.INTER_LINEAR).mean(axis=0)
        contrast = float(profile[-3:].mean() - profile[:3].mean())
        if contrast < max(16, 8 * noise) or float(np.abs(np.diff(profile)).sum()) > 1.25 * contrast:
            continue
        # Sesuaikan amplitudo/offset terang-gelap agar pemilihan sigma menilai bentuk transisinya.
        amplitude = (centered @ (profile - profile.mean())) / model_energy
        # MSE mengukur kecocokan profil terhadap model tepi; ini bukan MSE kualitas hasil terhadap foto tajam acuan.
        errors = np.mean((centered * amplitude[:, None] + profile.mean() - profile) ** 2, axis=1)
        best = int(np.argmin(errors))
        if math.sqrt(float(errors[best])) / contrast > 0.06:
            continue
        # Setiap sigma mempunyai tiga kandidat offset posisi; // 3 mengambil indeks sigmanya.
        samples.append(float(widths[best // 3]))
        selected.append((x, y))
        if len(samples) == 32:
            break
    metadata["profiles"] = len(samples)
    # Banyak tepi tidak menjamin satu blur seragam; sebaran terlalu lebar memakai cadangan.
    if len(samples) < 6 or float(np.ptp(np.percentile(samples, (25, 75)))) > 0.8:
        return 1.5, metadata
    metadata["source"] = "edge-spread"
    return round(float(np.median(samples)), 1), metadata


# Pulihkan luminansi memakai damped Richardson–Lucy dengan PSF Gaussian.
#
# Args:
#     luminance: ndarray uint8 (H, W).
#     sigma: Lebar Gaussian dalam piksel; kernel simetris dan ternormalisasi.
#     noise: Skala noise 0–255 yang menentukan peredaman residual.
#     iterations: Batas langkah pembaruan, dapat berhenti lebih awal.
#     strength: Kekuatan koreksi akhir 0–1; 0 menonaktifkan restorasi.
#
# Returns:
#     Tuple (result, steps): luminansi uint8 baru dan iterasi aktual; steps=0
#     untuk efek nol, gambar terlalu kecil, atau variasi intensitas terlalu rendah.
#
# Notes:
#     Pada RL dasar, estimasi diperbarui dengan rasio observed/predicted yang
#     dikonvolusikan PSF balik. Gaussian simetris membuat kernel balik sama.
#     Damping/clip dan _limit_restoration adalah proteksi tambahan ClarityLab,
#     bukan jaminan konvergensi ke foto tajam asli. Input tidak dimodifikasi.
def deblur_luminance(luminance, sigma, noise, iterations=12, strength=1):
    if strength == 0 or min(luminance.shape) < 3 or float(luminance.std()) < 0.5:
        return luminance.copy(), 0
    # Float 0–1 menghindari pembulatan uint8 di setiap koreksi; epsilon menghindari nol.
    observed = luminance.astype(np.float32) / 255
    estimate = np.maximum(observed, 1e-4)
    # Radius 3 sigma menampung hampir seluruh sebaran; ukuran ganjil punya titik tengah.
    size = 2 * math.ceil(3 * sigma) + 1
    kernel = cv2.getGaussianKernel(size, sigma, cv2.CV_32F)

    # Terapkan PSF Gaussian separabel pada estimasi/respons koreksi RL.
    #
    # Args:
    #     values: Array float 2D pada skala perhitungan solver.
    #
    # Returns:
    #     Array terkonvolusi dengan bentuk values.
    #
    # Notes:
    #     Closure memakai kernel dari sigma fungsi induk. Border pantulan menahan
    #     pengaruh sambungan batas. PSF simetris membuat operator balik RL sama.
    def convolve(values):
        # Pantulan batas mencegah detail tepi muncul kembali di sisi berlawanan.
        return cv2.sepFilter2D(values, -1, kernel, kernel, borderType=cv2.BORDER_REFLECT)

    floor = max(0.5, noise) / 255
    steps = 0
    for _ in range(iterations):
        # Buramkan estimasi saat ini, lalu bandingkan dengan foto buram yang diterima.
        predicted = convolve(estimate)
        residual = observed - predicted
        # Selisih setingkat noise diberi koreksi kecil agar grain tidak ikut dipertegas.
        damping = residual * residual / (residual * residual + floor * floor)
        # Tanpa damping, rasio ini sama dengan observed / predicted pada RL dasar.
        ratio = 1 + damping * residual / np.maximum(predicted, 1e-4)
        # PSF Gaussian simetris: kernel balik RL sama dengan kernel konvolusi di atas.
        updated = np.clip(estimate * convolve(np.clip(ratio, 0.25, 4)), 0, 1)
        steps += 1
        difference = float(np.abs(updated - estimate).mean())
        estimate = updated
        # Berhenti saat perubahan sudah sangat kecil, bukan memaksa semua iterasi habis.
        if difference < 1e-5:
            break

    return _limit_restoration(luminance, estimate, sigma, noise, strength), steps


# Pulihkan luminansi dengan Wiener atau CLS/Tikhonov pada domain DFT.
#
# Args:
#     luminance: ndarray uint8 (H, W).
#     sigma: Lebar PSF Gaussian dalam piksel.
#     noise: Skala noise 0–255 untuk penaksiran koefisien otomatis.
#     method: wiener atau cls.
#     regularization: K/lambda positif; None memakai heuristik noise/sinyal.
#     strength: Kekuatan koreksi akhir 0–1.
#
# Returns:
#     Tuple (result, coefficient): luminansi uint8 baru dan K/lambda aktual;
#     coefficient None jika restorasi dilewati.
#
# Raises:
#     ValueError: method bukan wiener atau cls.
#
# Notes:
#     Wiener: conj(H)/(|H|²+K). CLS: conj(H)/(|H|²+lambda*|P|²).
#     H adalah DFT PSF dan P respons Laplacian. CLS menambahkan penalti perubahan
#     spasial; koefisien tidak dicari melalui solver multiplier optimal.
#     Padding pantulan, batas gain, komponen DC, dan pembatas akhir menahan
#     artefak. Input tidak dimodifikasi; PSF yang salah tetap dapat merusak detail.
def frequency_deblur(luminance, sigma, noise, method, regularization=None, strength=1):
    if method not in {"wiener", "cls"}:
        raise ValueError("Restorasi frekuensi harus wiener atau cls.")
    if strength == 0 or min(luminance.shape) < 3 or float(luminance.std()) < 0.5:
        return luminance.copy(), None
    observed = luminance.astype(np.float32) / 255
    if regularization is None:
        # Auto menaksir daya noise / variansi foto; Manual memakai nilai dari slider.
        noise_ratio = (max(0.5, noise) / 255) ** 2 / max(float(observed.var()), 1e-6)
        # Faktor 2 untuk CLS adalah heuristik proyek, bukan konstanta universal metodenya.
        # Lantai konservatif juga menahan artefak kompresi yang bisa lolos estimasi median.
        regularization = float(np.clip(max(0.0025, noise_ratio) * (2 if method == "cls" else 1), 0.001, 0.1))

    # DFT bersifat periodik; padding pantulan menjauhkan sambungan dari area foto.
    height, width = luminance.shape
    padding = max(16, 4 * math.ceil(3 * sigma))
    rows = cv2.getOptimalDFTSize(height + 2 * padding)
    cols = cv2.getOptimalDFTSize(width + 2 * padding)
    padded = cv2.copyMakeBorder(observed, padding, rows - height - padding,
                               padding, cols - width - padding, cv2.BORDER_REFLECT)
    size = 2 * math.ceil(3 * sigma) + 1
    kernel = cv2.getGaussianKernel(size, sigma, cv2.CV_32F)
    psf = np.zeros_like(padded)
    # Perkalian kolom @ baris membentuk PSF Gaussian 2D dari kernel 1D.
    psf[:size, :size] = kernel @ kernel.T
    # DFT menganggap asal kernel di (0, 0); geser pusat PSF agar hasil tidak bergeser.
    psf = np.roll(psf, (-(size // 2), -(size // 2)), axis=(0, 1))
    transfer = cv2.dft(psf, flags=cv2.DFT_COMPLEX_OUTPUT)
    # Dua kanal DFT OpenCV adalah real dan imajiner; |H|² = real² + imajiner².
    power = transfer[:, :, 0] ** 2 + transfer[:, :, 1] ** 2
    if method == "cls":
        # Penalti |P|² menahan osilasi frekuensi tinggi; P adalah Laplacian diskret.
        vertical = np.cos(2 * np.pi * np.arange(rows, dtype=np.float32) / rows)
        horizontal = np.cos(2 * np.pi * np.arange(cols, dtype=np.float32) / cols)
        penalty = (4 - 2 * vertical[:, None] - 2 * horizontal[None, :]) ** 2
    else:
        penalty = 1
    denominator = np.maximum(power + regularization * penalty, 1e-7)
    # [:, :, None] menambahkan sumbu agar pembagi 2D berlaku pada kedua kanal kompleks.
    inverse = transfer / denominator[:, :, None]
    # Membalik tanda bagian imajiner menghasilkan complex conjugate, conj(H).
    inverse[:, :, 1] *= -1
    # Batasi penguatan frekuensi yang hampir hilang agar noise tidak meledak.
    gain = cv2.magnitude(inverse[:, :, 0], inverse[:, :, 1])
    inverse *= np.minimum(1, 4 / np.maximum(gain, 1e-7))[:, :, None]
    spectrum = cv2.dft(padded, flags=cv2.DFT_COMPLEX_OUTPUT)
    restored = cv2.mulSpectrums(spectrum, inverse, 0)
    restored[0, 0] = spectrum[0, 0]  # Komponen DC menyimpan rata-rata kecerahan.
    # DFT balik mengembalikan piksel; potong padding agar resolusi hasil tetap sama.
    estimate = cv2.idft(restored, flags=cv2.DFT_SCALE | cv2.DFT_REAL_OUTPUT)
    estimate = estimate[padding:padding + height, padding:padding + width]
    return _limit_restoration(luminance, estimate, sigma, noise, strength), regularization


# Batasi koreksi semua solver dengan kepercayaan struktur dan rentang lokal.
#
# Args:
#     luminance: Luminansi acuan uint8 (H, W) sebelum restorasi.
#     estimate: Estimasi solver float pada skala 0–1, bentuk sama.
#     sigma: Menentukan ukuran lingkungan pembatas halo.
#     noise: Skala noise 0–255 untuk ambang koreksi.
#     strength: Faktor koreksi 0–1.
#
# Returns:
#     Array luminansi uint8 baru; input tidak dimodifikasi.
#
# Notes:
#     Selisih estimasi-acuan dikembalikan ke skala 0–255, diberi ambang dan
#     confidence Sobel. Minimum/maksimum lokal membatasi overshoot. Kompensasi
#     rata-rata hanya di area aktif; clipping/pembulatan membuat pelestarian
#     mean bersifat pendekatan, bukan identitas piksel atau ukuran mutu.
def _limit_restoration(luminance, estimate, sigma, noise, strength):
    base = luminance.astype(np.float32)
    observed = base / 255
    guide = cv2.GaussianBlur(base, (0, 0), 0.8)
    # Sobel mengukur perubahan tepi pada panduan yang dihaluskan, bukan grain mentah.
    dx = cv2.Sobel(guide, cv2.CV_32F, 1, 0, ksize=3, scale=0.125)
    dy = cv2.Sobel(guide, cv2.CV_32F, 0, 1, ksize=3, scale=0.125)
    edge_floor = max(0.5, 0.75 * noise)
    confidence = np.clip((cv2.magnitude(dx, dy) - edge_floor) / max(0.5, 1.5 * noise), 0, 1)
    change = (estimate - observed) * 255
    # Koreksi kecil dibuang; confidence 0–1 melindungi area datar; strength membaurkan efek.
    change = np.sign(change) * np.maximum(np.abs(change) - max(0.25, 0.5 * noise), 0) * confidence * strength
    neighborhood = np.ones((2 * math.ceil(2 * sigma) + 1,) * 2, np.uint8)
    low = cv2.erode(base, neighborhood)
    high = cv2.dilate(base, neighborhood)
    # Erode/dilate mencari minimum/maksimum sekitar piksel untuk membatasi halo.
    allowance = np.maximum(0.5, 0.1 * (high - low))
    lower = np.maximum(low - allowance - base, -48)
    upper = np.minimum(high + allowance - base, 48)
    change = np.clip(change, lower, upper)
    # Koreksi drift hanya pada area yang direstorasi, supaya area datar tetap tenang.
    weight = float(confidence.mean())
    if weight > 1e-6:
        for _ in range(3):
            change = np.clip(change - float(change.mean()) * confidence / weight, lower, upper)
    return np.clip(base + change, 0, 255).round().astype(np.uint8)
