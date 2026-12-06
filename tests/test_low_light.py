# Pengujian exposure/proteksi: scene sintetis memisahkan bayangan, nada tengah, highlight, dan kanal warna.
import unittest

import numpy as np

from app.services.low_light import enhance_low_light, protect_auto_exposure, protect_manual_exposure, _refine_illumination


# Periksa exposure, iluminasi, dan perlindungan tonal pada fixture terkendali.
#
# Fixture dikonstruksi oleh test; hasilnya tidak mewakili semua foto pengguna.
# Skenario dan assertion perlu dijalankan sebelum dapat dilaporkan lulus.
class LowLightTests(unittest.TestCase):
    # Variasikan satu kontrol sambil menahan yang lain untuk memisahkan efek bayangan dan highlight.
    # Buat patch hitam, bayangan, nada tengah, dan highlight.
    #
    # Ubah satu kontrol setiap kali; nonaktif harus identik dan efek parsial berada di antara pembanding.
    def test_manual_protection_zero_is_exact_and_controls_are_independent(self):
        gray = np.tile(np.array([0, 12, 100, 210, 255], np.uint8), (32, 1))
        source = np.repeat(gray[:, :, None], 3, axis=2)
        enhanced = np.clip(source.astype(float) + 40, 0, 255).astype(np.uint8)
        original = source.copy()
        candidate = enhanced.copy()
        np.testing.assert_array_equal(protect_manual_exposure(source, enhanced, 0, 0), enhanced)
        shadows = protect_manual_exposure(source, enhanced, 1, 0)
        highlights = protect_manual_exposure(source, enhanced, 0, 1)
        np.testing.assert_array_equal(shadows[:, 0], source[:, 0])
        self.assertLess(float(shadows[:, 1].mean()), float(enhanced[:, 1].mean()))
        np.testing.assert_array_equal(shadows[:, 2:], enhanced[:, 2:])
        np.testing.assert_array_equal(highlights[:, :3], enhanced[:, :3])
        self.assertLess(float(highlights[:, 3].mean()), float(enhanced[:, 3].mean()))
        partial = protect_manual_exposure(source, enhanced, 0.5, 0)
        self.assertGreater(float(partial[:, 1].mean()), float(shadows[:, 1].mean()))
        self.assertLess(float(partial[:, 1].mean()), float(enhanced[:, 1].mean()))
        np.testing.assert_array_equal(source, original)
        np.testing.assert_array_equal(enhanced, candidate)

    # Bukti yang diharapkan hanya untuk fixture ini; tidak membuktikan foto botol asli identik.
    # Gunakan scene gelap dengan highlight kecil yang tidak cukup memicu proteksi Auto.
    #
    # Kandidat exposure lama harus diteruskan persis; ini belum membuktikan foto botol asli terjaga.
    def test_uniform_underexposure_keeps_the_existing_exposure_results(self):
        image = np.full((64, 96, 3), (40, 60, 80), np.uint8)
        image[20:48, 32:60] = (10, 20, 30)
        image[:1] = 200  # Highlight kecil tidak cukup untuk menganggap seluruh scene berkontras tinggi.
        for method in ("gamma", "lime", "dual"):
            enhanced = enhance_low_light(image, method, gamma=2)
            result, settings = protect_auto_exposure(image, image, enhanced)
            np.testing.assert_array_equal(result, enhanced)
            self.assertFalse(settings["applied"])
            self.assertEqual(settings["strength"], 0)

    # Buat siluet, nada tengah, dan bagian terang yang jelas pada fixture.
    #
    # Periksa pengangkatan shadow/highlight yang tertahan serta informasi nada tengah yang masih dibuka.
    def test_dark_high_contrast_scene_preserves_deep_shadows_and_highlights(self):
        gray = np.full((64, 96), 70, np.uint8)
        gray[:, :48] = 12
        gray[:, 80:] = 210
        gray[:8, 80:] = 255
        image = np.repeat(gray[:, :, None], 3, axis=2)
        original = image.copy()
        for method in ("gamma", "lime", "dual"):
            enhanced = enhance_low_light(image, method, gamma=2)
            candidate = enhanced.copy()
            result, settings = protect_auto_exposure(image, image, enhanced)
            self.assertTrue(settings["applied"])
            self.assertGreater(settings["strength"], 0)
            self.assertLessEqual(float(result[:, :40].mean()), 18)
            self.assertLess(float(result[:, :40].mean()), float(enhanced[:, :40].mean()))
            self.assertLessEqual(float(result[16:, 84:].mean()), 220)
            np.testing.assert_array_equal(result[:8, 80:], image[:8, 80:])
            self.assertGreater(float(result[:, 52:76].mean()), float(image[:, 52:76].mean()))
            self.assertEqual(result.shape, image.shape)
            self.assertEqual(result.dtype, np.uint8)
            np.testing.assert_array_equal(enhanced, candidate)
        np.testing.assert_array_equal(image, original)

    # Rasio kanal memeriksa gain warna bersama; bukan penilaian perseptual seluruh warna pada foto nyata.
    # Gunakan patch warna dengan perbandingan kanal yang diketahui.
    #
    # Gain bersama diharapkan menjaga rasio dalam toleransi pembulatan dan tidak mengangkat hitam nol.
    def test_exposure_protection_keeps_rgb_ratios_and_black_pixels(self):
        image = np.full((64, 96, 3), (30, 60, 90), np.uint8)
        image[:, :48] = 8
        image[:, 80:] = 210
        image[:8, :16] = 0
        enhanced = enhance_low_light(image, "lime")
        result, settings = protect_auto_exposure(image, image, enhanced)
        self.assertTrue(settings["applied"])
        np.testing.assert_array_equal(result[:8, :16], 0)
        patch = result[:, 52:76].astype(float)
        np.testing.assert_allclose(patch[:, :, 1], 2 * patch[:, :, 0], atol=2)
        np.testing.assert_allclose(patch[:, :, 2], 3 * patch[:, :, 0], atol=2)

    # Pisahkan original bergangguan dari source yang sudah dibersihkan.
    #
    # Original hanya boleh memengaruhi statistik risiko, bukan mengembalikan piksel noise ke hasil.
    def test_protection_uses_denoised_source_without_reintroducing_original_noise(self):
        image = np.full((64, 96, 3), 70, np.uint8)
        image[:, :48] = 12
        image[:, 80:] = 210
        source = image.copy()
        image[::2, :48] = 8
        image[1::2, :48] = 16
        result, settings = protect_auto_exposure(image, source, source.copy())
        self.assertTrue(settings["applied"])
        np.testing.assert_array_equal(result, source)

    # Bandingkan dua gamma iluminasi pada citra gelap yang sama.
    #
    # Gamma lebih tinggi pada konvensi implementasi ini diharapkan menghasilkan penerangan lebih kuat.
    def test_illumination_gamma_controls_lime_strength(self):
        image = np.full((48, 64, 3), 30, np.uint8)
        mild = enhance_low_light(image, "lime", illumination_gamma=0.4)
        strong = enhance_low_light(image, "lime", illumination_gamma=0.8)
        self.assertGreater(float(strong.mean()), float(mild.mean()))

    # Buat dua wilayah iluminasi dengan batas terang-gelap.
    #
    # Peta harus tetap finite, berukuran sama, serta mempertahankan urutan pencahayaan wilayah.
    def test_illumination_is_finite_and_retains_a_light_boundary(self):
        image = np.full((64, 96, 3), 0.08, np.float32)
        image[:, 48:] = 0.55
        illumination = _refine_illumination(image)
        self.assertEqual(illumination.shape, image.shape[:2])
        self.assertTrue(np.isfinite(illumination).all())
        self.assertGreater(float(illumination[:, 70:].mean()), float(illumination[:, :26].mean()))

    # Jalankan Gamma, LIME, dan DUAL pada gradien gelap sintetis.
    #
    # Periksa kenaikan intensitas, perbedaan kandidat, tipe data, dan sumber yang tidak berubah.
    def test_three_methods_brighten_a_dark_scene_with_distinct_outputs(self):
        gray = np.tile(np.linspace(8, 65, 96).astype(np.uint8), (64, 1))
        image = np.repeat(gray[:, :, None], 3, axis=2)
        original = image.copy()
        results = [enhance_low_light(image, method, gamma=2) for method in ("gamma", "lime", "dual")]
        for result in results:
            self.assertGreater(float(result.mean()), float(image.mean()))
            self.assertEqual(result.shape, image.shape)
            self.assertEqual(result.dtype, np.uint8)
        for first, second in ((0, 1), (0, 2), (1, 2)):
            self.assertGreater(float(np.abs(results[first].astype(float) - results[second]).mean()), 1)
        np.testing.assert_array_equal(image, original)

    # Gunakan ukuran sangat kecil, hitam total, dan titik highlight.
    #
    # Periksa bentuk, nilai finite, serta perlakuan hitam total tanpa asumsi detail dapat diciptakan.
    def test_black_small_images_and_sparse_highlights_do_not_overflow(self):
        for shape in ((1, 1, 3), (2, 7, 3), (24, 32, 3)):
            for method in ("gamma", "lime", "dual"):
                black = np.zeros(shape, np.uint8)
                np.testing.assert_array_equal(enhance_low_light(black, method, gamma=2), black)
                image = np.full(shape, 25, np.uint8)
                image[0, 0] = 255
                result = enhance_low_light(image, method, gamma=2)
                self.assertEqual(result.shape, shape)
                self.assertEqual(result.dtype, np.uint8)
                self.assertTrue(np.isfinite(result).all())

    # Jalankan ketiga metode exposure pada patch warna berasio diketahui.
    #
    # Periksa penerangan dan proporsi kanal dalam toleransi pembulatan, bukan seluruh persepsi warna.
    def test_lime_preserves_channel_ratios_without_clipping(self):
        image = np.full((48, 64, 3), (10, 20, 30), np.uint8)
        for method in ("gamma", "lime", "dual"):
            result = enhance_low_light(image, method, gamma=2).astype(float)
            self.assertGreater(float(result.mean()), float(image.mean()))
            np.testing.assert_allclose(result[:, :, 1], 2 * result[:, :, 0], atol=2)
            np.testing.assert_allclose(result[:, :, 2], 3 * result[:, :, 0], atol=2)


if __name__ == "__main__":
    unittest.main()
