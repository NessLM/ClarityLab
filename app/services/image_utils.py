# Validasi server tetap diperlukan meskipun upload.js sudah memeriksa file di browser.

import cv2
import numpy as np


MAX_FILE_SIZE = 3 * 1024 * 1024
MAX_DIMENSION = 2048
ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png"}


# Validasi upload di server lalu decode menjadi array warna OpenCV.
#
# Args:
#     upload: FileStorage dari request.files; stream dibaca dari posisi saat ini.
#
# Returns:
#     ndarray BGR uint8 (H, W, 3) dengan sisi maksimal 2048 piksel.
#
# Raises:
#     ValueError: Upload/nama kosong, ekstensi tidak didukung, file kosong,
#         melebihi 3 MiB, gagal decode, atau dimensi melebihi batas.
#
# Notes:
#     Membaca maksimal batas+1 byte agar file terlalu besar dapat diketahui
#     tanpa membaca seluruh stream. Ekstensi saja tidak membuktikan isi valid.
#     IMREAD_COLOR menghasilkan tiga kanal; transparansi asli tidak dipertahankan.
#     Fungsi mengonsumsi stream dan tidak menyimpan file ke disk.
def read_uploaded_image(upload):
    if upload is None or not upload.filename:
        raise ValueError("Silakan pilih gambar terlebih dahulu.")

    extension = upload.filename.rsplit(".", 1)[-1].lower()

    if extension not in ALLOWED_EXTENSIONS:
        raise ValueError("Format harus JPG, JPEG, atau PNG.")

    file_bytes = upload.stream.read(MAX_FILE_SIZE + 1)

    if len(file_bytes) > MAX_FILE_SIZE:
        raise ValueError("Ukuran gambar maksimal 3 MB.")

    if not file_bytes:
        raise ValueError("File gambar kosong.")

    array = np.frombuffer(file_bytes, dtype=np.uint8)
    image = cv2.imdecode(array, cv2.IMREAD_COLOR)

    if image is None:
        raise ValueError("File tidak dapat dibaca sebagai gambar.")

    height, width = image.shape[:2]

    if width > MAX_DIMENSION or height > MAX_DIMENSION:
        raise ValueError(
            "Resolusi gambar maksimal 2048 x 2048 piksel."
        )

    return image
