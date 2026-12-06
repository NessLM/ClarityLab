# Batas request mencakup byte gambar dan overhead multipart; isi gambar divalidasi lagi di service.
class Config:
    MAX_IMAGE_BYTES = 3 * 1024 * 1024
    MAX_CONTENT_LENGTH = MAX_IMAGE_BYTES + 64 * 1024
    MAX_IMAGE_WIDTH = 2048
    MAX_IMAGE_HEIGHT = 2048
