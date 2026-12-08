import cv2

from app.services.photo_fix import stretch_luminance


# Siapkan dokumen sebagai grayscale atau hitam-putih. Keduanya memakai stretching dan dapat
# memakai median 3×3.
# Kembalikan gambar satu kanal 8-bit dan pengaturan yang dipakai. Route Flask yang mengemas
# hasil sebagai PNG.
def docu_clear(image, options):
    mode = options.get("mode", "binary")
    if mode not in {"binary", "grayscale"}:
        raise ValueError("Mode DocuClear harus binary atau grayscale.")
    denoise = options.get("denoise", "false")
    if denoise not in {"true", "false"}:
        raise ValueError("Pengurangan noise harus true atau false.")

    # 1. Ubah foto ke grayscale dan kurangi bintik bila opsi median dipilih.
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    if denoise == "true":
        gray = cv2.medianBlur(gray, 3)
    # 2. Rentangkan intensitas dengan persentil 2–98 agar tulisan lebih mudah dibedakan dari
    # latarnya.
    gray = stretch_luminance(gray)
    # 3. Pada mode hitam-putih, hitung ambang per lokasi agar bayangan pada kertas tidak
    # menentukan seluruh hasil.
    if mode == "binary":
        # Ambang setempat = rata-rata Gaussian 31×31 dikurangi 11. Piksel di atasnya menjadi
        # putih.
        gray = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 31, 11)
    return gray, {"mode": mode, "denoise": denoise == "true"}
