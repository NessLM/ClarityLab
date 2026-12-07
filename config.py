# Batas request mencakup byte gambar dan overhead multipart; isi gambar divalidasi lagi di service.
class Config:
    MAX_IMAGE_BYTES = 4 * 1024 * 1024
    MAX_CONTENT_LENGTH = MAX_IMAGE_BYTES + 64 * 1024
    MAX_IMAGE_DIMENSION = 3072
    MAX_IMAGE_PIXELS = 2048 ** 2
