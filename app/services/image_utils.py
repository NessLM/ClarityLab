# Validasi server tetap diperlukan meskipun upload.js sudah memeriksa file di browser.

import cv2
import numpy as np

from config import Config

ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png"}


# Periksa bahwa upload berisi JPG atau PNG yang bisa dibuka. Tolak file melewati 4 MiB, 3072
# piksel pada sisi terpanjang, atau 4.194.304 piksel secara total.
# Kembalikan array warna BGR 8-bit untuk OpenCV. Decoder tidak mempertahankan transparansi.
def read_uploaded_image(upload):
    if upload is None or not upload.filename:
        raise ValueError("Silakan pilih gambar terlebih dahulu.")

    extension = upload.filename.rsplit(".", 1)[-1].lower()

    if extension not in ALLOWED_EXTENSIONS:
        raise ValueError("Format harus JPG, JPEG, atau PNG.")

    # Baca paling banyak satu byte di atas batas. Byte tambahan cukup untuk mengenali file yang
    # terlalu besar.
    file_bytes = upload.stream.read(Config.MAX_IMAGE_BYTES + 1)

    if len(file_bytes) > Config.MAX_IMAGE_BYTES:
        raise ValueError("Ukuran gambar untuk pemrosesan maksimal 4 MiB.")

    if not file_bytes:
        raise ValueError("File gambar kosong.")

    # Nama file saja tidak memastikan isinya gambar. Coba buka dengan OpenCV sebelum memakai
    # dimensinya.
    array = np.frombuffer(file_bytes, dtype=np.uint8)
    image = cv2.imdecode(array, cv2.IMREAD_COLOR)

    if image is None:
        raise ValueError("File tidak dapat dibaca sebagai gambar.")

    height, width = image.shape[:2]

    if max(width, height) > Config.MAX_IMAGE_DIMENSION or width * height > Config.MAX_IMAGE_PIXELS:
        raise ValueError(
            f"Sisi terpanjang maksimal {Config.MAX_IMAGE_DIMENSION} piksel, total maksimal 4.194.304 piksel."
        )

    return image
