# Pengujian integrasi Flask: client tiruan mengirim request tanpa membuka browser/server publik.
import io
import unittest
from contextlib import closing

import cv2
import numpy as np
from werkzeug.test import EnvironBuilder

from app import create_app


# Uji halaman dan API langsung melalui test client Flask. Gambar buatan membuat hasil yang
# diharapkan mudah diketahui.
class AppFlowTests(unittest.TestCase):
    # Buat test client baru untuk setiap skenario agar keadaan dari tes sebelumnya tidak ikut
    # terbawa.
    def setUp(self):
        self.client = create_app().test_client()

    # Buat gambar satu warna di memori. Shape berurutan tinggi, lebar, dan kanal. OpenCV
    # menyandikannya sebagai PNG atau JPG untuk dikirim seperti file upload.
    def image(self, extension=".png", shape=(80, 100, 3), value=40):
        ok, encoded = cv2.imencode(extension, np.full(shape, value, dtype=np.uint8))
        self.assertTrue(ok)
        return io.BytesIO(encoded.tobytes())

    # Alamat alat harus langsung menampilkan panel yang sesuai, termasuk saat JS belum berjalan.
    def test_pages_share_app_and_assets(self):
        panels = {"photofix", "docuclear", "stencilmaker"}
        for path in ("/", "/editor", "/photofix", "/docuclear", "/stencilmaker"):
            response = self.client.get(path)
            self.assertEqual(response.status_code, 200)
            for marker in (b'id="homeView"', b'id="editorView"', b'/js/quality.js'):
                self.assertIn(marker, response.data)
            html = response.get_data(as_text=True)
            self.assertIn('<details id="analysisPanel" class="analysis-panel" open>', html)
            self.assertIn('<summary class="analysis-summary"><a href="/editor" data-view="editor">Image Quality Check</a></summary>', html)
            view = path.removeprefix("/") or "home"
            if view != "editor":
                self.assertIn(f'href="{path}" data-view="{view}" aria-current="page"', html)
            for panel in panels:
                hidden = " hidden" if panel != view else ""
                self.assertRegex(html, rf'id="{panel}Panel"[^>]*?aria-labelledby="{panel}Settings"{hidden}>')
        for path in ("/css/style.css", "/js/editor.js", "/js/upload.js", "/js/quality.js", "/assets/logo.svg"):
            with self.client.get(path) as response:
                self.assertEqual(response.status_code, 200)

    # Gunakan PNG dan JPG dengan isi yang sama untuk memeriksa dimensi, status kualitas, dan
    # saran yang dikirim API.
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

    # Pastikan file kosong, rusak, salah ekstensi, dan request tanpa file ditolak dengan status
    # 400.
    def test_invalid_uploads(self):
        for upload in ((io.BytesIO(b""), "empty.png"), (io.BytesIO(b"not an image"), "bad.png"), (self.image(), "bad.gif")):
            response = self.client.post("/api/quality", data={"image": upload})
            self.assertEqual(response.status_code, 400)
            self.assertEqual(response.get_json()["status"], "error")
        self.assertEqual(self.client.post("/api/quality").status_code, 400)

    # Periksa batas lebar, jumlah piksel, dan ukuran file satu per satu agar penyebab penolakan
    # jelas.
    def test_dimensions_and_size(self):
        # 1. Terima foto dengan lebar tepat 3072 piksel. Tingginya kecil agar jumlah piksel
        # tidak ikut melewati batas.
        accepted = self.client.post("/api/quality", data={"image": (self.image(shape=(10, 3072, 3)), "wide.png")})
        self.assertEqual(accepted.status_code, 200)
        self.assertEqual(accepted.get_json()["width"], 3072)
        # 2. Buat PNG 3–4 MiB dari piksel acak. PNG satu warna terlalu mudah dikompres untuk
        # menguji batas ini.
        photo = np.random.default_rng(5).integers(0, 256, (1000, 1250, 3), dtype=np.uint8)
        ok, encoded = cv2.imencode(".png", photo)
        self.assertTrue(ok and 3 * 1024 * 1024 < encoded.nbytes < 4 * 1024 * 1024)
        # Kirim PNG tadi dan periksa bahwa API menerimanya dengan status 200.
        self.assertEqual(self.client.post("/api/quality", data={"image": (io.BytesIO(encoded), "photo.png")}).status_code, 200)
        # 3. Tambah satu piksel pada lebar. Jumlah piksel masih kecil, jadi penolakan berasal
        # dari batas sisi.
        large = self.client.post("/api/quality", data={"image": (self.image(shape=(1, 3073, 3)), "wide.png")})
        self.assertEqual(large.status_code, 400)
        self.assertIn("3072", large.get_json()["message"])
        # 4. Jaga kedua sisi di bawah 3072, tetapi lewati batas jumlah piksel.
        dense = self.client.post("/api/quality", data={"image": (self.image(shape=(2049, 2048, 3)), "dense.png")})
        self.assertEqual(dense.status_code, 400)
        # 5. Kirim data satu byte di atas 4 MiB untuk menguji batas file sebelum decoding. Tutup
        # stream request setelah tes.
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
