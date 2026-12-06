import cv2

from app.services.photo_fix import stretch_luminance


# Perjelas dokumen dengan denoise opsional, stretching, dan threshold lokal.
#
# Args:
#     image: ndarray BGR uint8 (H, W, 3), sudah divalidasi.
#     options: Mapping mode (binary/grayscale) dan denoise (teks true/false).
#
# Returns:
#     Tuple (result, settings): grayscale atau biner uint8 (H, W), serta mode
#     dan boolean denoise aktual. Encoding PNG dilakukan oleh route, bukan service.
#
# Raises:
#     ValueError: Mode atau pilihan denoise tidak didukung.
#
# Notes:
#     Median 3x3 menekan pencilan, stretching memperlebar intensitas, dan mode
#     binary membandingkan piksel dengan ambang Gaussian lokal 31x31 dikurangi 11.
#     Tidak melakukan OCR, koreksi perspektif, atau penyimpanan hasil. Input tidak diubah.
def docu_clear(image, options):
    mode = options.get("mode", "binary")
    if mode not in {"binary", "grayscale"}:
        raise ValueError("Mode DocuClear harus binary atau grayscale.")
    denoise = options.get("denoise", "false")
    if denoise not in {"true", "false"}:
        raise ValueError("Pengurangan noise harus true atau false.")

    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    if denoise == "true":
        gray = cv2.medianBlur(gray, 3)
    # Stretching memakai persentil 2–98 dari helper PhotoFix untuk memperlebar rentang intensitas.
    gray = stretch_luminance(gray)
    if mode == "binary":
        # Local thresholds cope with uneven document lighting better than a single cutoff.
        # T(x,y) = rata-rata Gaussian lingkungan 31x31 - 11; I > T menjadi putih, lainnya hitam.
        gray = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 31, 11)
    return gray, {"mode": mode, "denoise": denoise == "true"}
