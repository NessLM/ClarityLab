# Pengujian integrasi Flask: client tiruan mengirim request tanpa membuka browser/server publik.
import io
import unittest
from contextlib import closing

import cv2
import numpy as np
from werkzeug.test import EnvironBuilder

from app import create_app


# Periksa integrasi halaman, aset, dan validasi request melalui test client Flask.
#
# Fixture dikonstruksi oleh test; hasilnya tidak mewakili semua foto pengguna.
# Skenario dan assertion perlu dijalankan sebelum dapat dilaporkan lulus.
class AppFlowTests(unittest.TestCase):
    # setUp dibuat ulang sebelum setiap test agar konfigurasi/client tidak saling bergantung.
    # Siapkan instance Flask dan client baru sebelum setiap skenario.
    #
    # Returns:
    #     None; self.client diisi untuk mensimulasikan request HTTP tanpa browser.
    #
    # Notes:
    #     unittest memanggil metode ini otomatis; tiap test menerima instance aplikasi baru.
    def setUp(self):
        self.client = create_app().test_client()

    # Buat berkas gambar di RAM; tidak perlu foto pengguna untuk memeriksa validasi request.
    # Buat berkas gambar sintetis di memori untuk upload pada test.
    #
    # Args:
    #     extension: Ekstensi encoder OpenCV, misalnya .png atau .jpg.
    #     shape: Tuple (tinggi, lebar, kanal) untuk fixture konstan.
    #     value: Intensitas pengisi array uint8.
    #
    # Returns:
    #     BytesIO berisi gambar ter-encode; caller memasangkannya dengan nama file multipart.
    #
    # Notes:
    #     Assertion encoder memeriksa prasyarat fixture, bukan keberhasilan endpoint.
    def image(self, extension=".png", shape=(80, 100, 3), value=40):
        ok, encoded = cv2.imencode(extension, np.full(shape, value, dtype=np.uint8))
        self.assertTrue(ok)
        return io.BytesIO(encoded.tobytes())

    # Periksa kedua URL halaman serta aset yang diperlukan antarmuka.
    #
    # Status 200 dan penanda HTML dipakai untuk menilai integrasi route, bukan tampilan visual.
    def test_pages_share_app_and_assets(self):
        for path in ("/", "/editor"):
            response = self.client.get(path)
            self.assertEqual(response.status_code, 200)
            for marker in (b'id="homeView"', b'id="editorView"', b'/js/quality.js'):
                self.assertIn(marker, response.data)
        for path in ("/css/style.css", "/js/editor.js", "/js/upload.js", "/js/quality.js", "/assets/logo.svg"):
            with self.client.get(path) as response:
                self.assertEqual(response.status_code, 200)

    # Kirim fixture PNG/JPEG melalui endpoint analisis.
    #
    # Dimensi, status kualitas, dan rekomendasi harus sesuai isi fixture konstan.
    def test_png_and_jpeg_quality(self):
        for extension in (".png", ".jpg"):
            response = self.client.post("/api/quality", data={"image": (self.image(extension), "photo" + extension)})
            self.assertEqual(response.status_code, 200)
            data = response.get_json()
            self.assertEqual((data["width"], data["height"]), (100, 80))
            self.assertEqual(data["quality"]["brightness"]["status"], "Terlalu Gelap")
            self.assertEqual(data["quality"]["contrast"]["status"], "Kontras Rendah")
            self.assertEqual(data["quality"]["sharpness"]["status"], "Berpotensi Buram")
            self.assertTrue(data["recommendations"])

    # Kirim file kosong, byte bukan gambar, ekstensi terlarang, dan request tanpa file.
    #
    # Backend harus menolak input sebagai error yang dapat dibaca klien.
    def test_invalid_uploads(self):
        for upload in ((io.BytesIO(b""), "empty.png"), (io.BytesIO(b"not an image"), "bad.png"), (self.image(), "bad.gif")):
            response = self.client.post("/api/quality", data={"image": upload})
            self.assertEqual(response.status_code, 400)
            self.assertEqual(response.get_json()["status"], "error")
        self.assertEqual(self.client.post("/api/quality").status_code, 400)

    # Uji batas dimensi dan byte upload secara terpisah.
    #
    # Batasi sisi terpanjang dan jumlah piksel secara terpisah.
    def test_dimensions_and_size(self):
        accepted = self.client.post("/api/quality", data={"image": (self.image(shape=(10, 3072, 3)), "wide.png")})
        self.assertEqual(accepted.status_code, 200)
        self.assertEqual(accepted.get_json()["width"], 3072)
        photo = np.random.default_rng(5).integers(0, 256, (1000, 1250, 3), dtype=np.uint8)
        ok, encoded = cv2.imencode(".png", photo)
        self.assertTrue(ok and 3 * 1024 * 1024 < encoded.nbytes < 4 * 1024 * 1024)
        self.assertEqual(self.client.post("/api/quality", data={"image": (io.BytesIO(encoded), "photo.png")}).status_code, 200)
        large = self.client.post("/api/quality", data={"image": (self.image(shape=(1, 3073, 3)), "wide.png")})
        self.assertEqual(large.status_code, 400)
        self.assertIn("3072", large.get_json()["message"])
        dense = self.client.post("/api/quality", data={"image": (self.image(shape=(2049, 2048, 3)), "dense.png")})
        self.assertEqual(dense.status_code, 400)
        with closing(EnvironBuilder(path="/api/quality", method="POST", data={"image": (io.BytesIO(b"x" * (4 * 1024 * 1024 + 1)), "large.png")})) as builder:
            environ = builder.get_environ()
            try:
                with self.client.open(environ) as oversized:
                    self.assertEqual(oversized.status_code, 400)
                    self.assertIn("4 MiB", oversized.get_json()["message"])
            finally:
                environ["wsgi.input"].close()


if __name__ == "__main__":
    unittest.main()
