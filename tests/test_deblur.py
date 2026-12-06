# Pengujian numerik deblur memakai citra sintetis; fungsi test adalah harapan yang perlu dijalankan, bukan hasil uji.
import unittest

import cv2
import numpy as np

from app.services.deblur import deblur_luminance, estimate_blur_sigma, frequency_deblur


# Periksa kontrak dan pembatas numerik solver pada tepi/noise sintetis.
#
# Fixture dikonstruksi oleh test; hasilnya tidak mewakili semua foto pengguna.
# Skenario dan assertion perlu dijalankan sebelum dapat dilaporkan lulus.
class DeblurTests(unittest.TestCase):
    # Sigma pembuat blur diketahui; toleransi memeriksa taksiran pada tepi vertikal/diagonal sederhana.
    # Buat tepi vertikal/diagonal lalu terapkan blur Gaussian dengan sigma diketahui.
    #
    # Estimator diharapkan mengikuti perubahan lebar blur dalam toleransi fixture, tanpa memutasi input.
    def test_edge_spread_adapts_sigma_to_different_blur_widths(self):
        for diagonal in (False, True):
            yy, xx = np.indices((128, 160))
            sharp = np.where(xx + (yy if diagonal else 0) >= (140 if diagonal else 80), 195, 65).astype(np.uint8)
            estimates = []
            for sigma in (0.8, 1.6, 2.4):
                blurred = cv2.GaussianBlur(sharp, (0, 0), sigma, borderType=cv2.BORDER_REFLECT)
                original = blurred.copy()
                estimated, metadata = estimate_blur_sigma(blurred, 0)
                self.assertEqual(metadata["source"], "edge-spread")
                self.assertGreaterEqual(metadata["profiles"], 6)
                self.assertLessEqual(metadata["profiles"], 32)
                self.assertAlmostEqual(estimated, sigma, delta=0.4)
                estimates.append(estimated)
                np.testing.assert_array_equal(blurred, original)
            self.assertLess(estimates[0], estimates[1])
            self.assertLess(estimates[1], estimates[2])

    # Gunakan gambar polos atau terlalu kecil untuk estimasi profil tepi.
    #
    # Sigma cadangan dan sumber fallback harus tercatat ketika informasi tidak memadai.
    def test_edge_spread_falls_back_without_sufficient_reliable_edges(self):
        for image in (np.zeros((64, 96), np.uint8), np.full((20, 20), 120, np.uint8)):
            sigma, metadata = estimate_blur_sigma(image, 0)
            self.assertEqual(sigma, 1.5)
            self.assertEqual(metadata["source"], "fallback")

    # Bandingkan restorasi Wiener/CLS dengan tepi tajam sintetis yang diketahui.
    #
    # Error acuan, dimensi, dtype, mean, dan perbedaan hasil diperiksa pada fixture ini saja.
    def test_frequency_methods_restore_a_known_blur_and_keep_shape_and_mean(self):
        sharp = np.full((81, 127), 65, np.uint8)
        sharp[:, 63:] = 195
        blurred = cv2.GaussianBlur(sharp, (0, 0), 1.5, borderType=cv2.BORDER_REFLECT)
        original = blurred.copy()
        results = []
        for method in ("wiener", "cls"):
            result, coefficient = frequency_deblur(blurred, 1.5, 0, method)
            self.assertEqual(result.shape, blurred.shape)
            self.assertEqual(result.dtype, np.uint8)
            self.assertTrue(np.isfinite(result).all())
            self.assertGreaterEqual(coefficient, 0.001)
            self.assertLessEqual(coefficient, 0.1)
            self.assertLess(float(np.square(result.astype(float) - sharp).mean()), float(np.square(blurred.astype(float) - sharp).mean()))
            self.assertLess(abs(float(result.mean()) - float(blurred.mean())), 1)
            results.append(result)
        self.assertFalse(np.array_equal(*results))
        np.testing.assert_array_equal(blurred, original)

    # Variasikan koefisien regularisasi dan nonaktifkan kekuatan restorasi.
    #
    # Efek nol harus identik dengan sumber; koefisien berbeda perlu memengaruhi hasil fixture.
    def test_frequency_regularization_and_strength_are_effective(self):
        image = np.full((64, 96), 65, np.uint8)
        image[:, 48:] = 195
        image = cv2.GaussianBlur(image, (0, 0), 1.5)
        for method in ("wiener", "cls"):
            disabled, coefficient = frequency_deblur(image, 1.5, 2, method, strength=0)
            np.testing.assert_array_equal(disabled, image)
            self.assertIsNone(coefficient)
            results = []
            for value in (0.001, 0.1):
                result, coefficient = frequency_deblur(image, 1.5, 2, method, value)
                self.assertEqual(coefficient, value)
                results.append(result)
            self.assertFalse(np.array_equal(*results))

    # Gunakan tepi dekat batas, noise sintetis, dan citra polos/kecil.
    #
    # Periksa pembatas overshoot, gangguan, dan kondisi solver yang harus dilewati.
    def test_frequency_noise_halos_borders_and_flat_fields_are_guarded(self):
        image = np.full((64, 96), 80, np.uint8)
        image[:, :16] = 180
        blurred = cv2.GaussianBlur(image, (0, 0), 1.5, borderType=cv2.BORDER_REFLECT)
        noisy = np.clip(np.random.default_rng(52).normal(120, 3, (64, 96)), 0, 255).round().astype(np.uint8)
        for method in ("wiener", "cls"):
            result, _ = frequency_deblur(blurred, 1.5, 0, method)
            self.assertGreaterEqual(int(result.min()), 70)
            self.assertLessEqual(int(result.max()), 190)
            np.testing.assert_array_equal(result[:, 40:], blurred[:, 40:])
            result, _ = frequency_deblur(noisy, 1.5, 3, method)
            self.assertLessEqual(float(result.std()), 1.3 * float(noisy.std()))
            for shape in ((1, 1), (2, 9), (32, 48)):
                flat = np.full(shape, 120, np.uint8)
                result, coefficient = frequency_deblur(flat, 1.5, 0, method)
                np.testing.assert_array_equal(result, flat)
                self.assertIsNone(coefficient)

    # Bandingkan kekuatan RL nol, parsial, dan penuh pada input yang sama.
    #
    # Efek parsial diharapkan lebih dekat ke input daripada efek penuh.
    def test_restoration_strength_can_disable_or_blend_the_effect(self):
        image = np.full((64, 96), 65, np.uint8)
        image[:, 48:] = 195
        image = cv2.GaussianBlur(image, (0, 0), 1.5)
        disabled, steps = deblur_luminance(image, 1.5, 0, strength=0)
        partial, _ = deblur_luminance(image, 1.5, 0, strength=0.5)
        full, _ = deblur_luminance(image, 1.5, 0, strength=1)
        np.testing.assert_array_equal(disabled, image)
        self.assertEqual(steps, 0)
        self.assertLess(float(np.abs(partial.astype(float) - image).mean()), float(np.abs(full.astype(float) - image).mean()))

    # Acuan tajam diketahui: blur buatan dapat dibandingkan ke acuan memakai error kuadrat.
    # Buramkan tepi acuan dengan PSF diketahui sebelum menjalankan RL.
    #
    # MSE terhadap acuan diharapkan menurun; ini bukan pengukuran foto pengguna tanpa acuan.
    def test_known_gaussian_blur_moves_closer_to_the_sharp_edge(self):
        sharp = np.full((80, 128), 65, np.uint8)
        sharp[:, 64:] = 195
        blurred = cv2.GaussianBlur(sharp, (0, 0), 1.5, borderType=cv2.BORDER_REFLECT)
        original = blurred.copy()
        result, steps = deblur_luminance(blurred, 1.5, noise=0)
        self.assertGreater(steps, 0)
        self.assertLessEqual(steps, 12)
        self.assertLess(float(np.square(result.astype(float) - sharp).mean()), float(np.square(blurred.astype(float) - sharp).mean()))
        self.assertLess(abs(float(result.mean()) - float(blurred.mean())), 1)
        np.testing.assert_array_equal(blurred, original)

    # Menguji sensitivitas solver terhadap sigma; bukan berarti tiga kandidat Auto kini hanya berbeda sigma.
    # Jalankan solver RL yang sama dengan beberapa sigma.
    #
    # Mengukur sensitivitas PSF; tiga hasil Auto saat ini menggunakan tiga metode berbeda.
    def test_three_psfs_produce_different_restorations(self):
        sharp = np.full((64, 96), 65, np.uint8)
        sharp[:, 48:] = 195
        blurred = cv2.GaussianBlur(sharp, (0, 0), 1.5)
        results = [deblur_luminance(blurred, sigma, noise=0)[0] for sigma in (0.9, 1.5, 2.1)]
        for first, second in ((0, 1), (0, 2), (1, 2)):
            self.assertFalse(np.array_equal(results[first], results[second]))

    # Uji gambar konstan, ukuran kecil, dan noise sintetis.
    #
    # Solver perlu melewati input tidak informatif dan menahan amplifikasi noise.
    def test_flat_fields_tiny_images_and_noise_are_guarded(self):
        for shape in ((1, 1), (2, 9), (32, 48)):
            for value in (0, 120, 255):
                image = np.full(shape, value, np.uint8)
                result, steps = deblur_luminance(image, 2.1, noise=0)
                np.testing.assert_array_equal(result, image)
                self.assertEqual(steps, 0)
        noisy = np.clip(np.random.default_rng(51).normal(120, 3, (64, 96)), 0, 255).round().astype(np.uint8)
        result, _ = deblur_luminance(noisy, 2.1, noise=3)
        self.assertTrue(np.isfinite(result).all())
        self.assertEqual(result.dtype, np.uint8)
        self.assertLessEqual(float(result.std()), 1.3 * float(noisy.std()))

    # Letakkan tepi di sisi gambar dengan bagian jauh yang konstan.
    #
    # Periksa rentang halo dan pastikan detail tepi tidak muncul di sisi berlawanan.
    def test_halos_are_bounded_and_a_border_does_not_wrap(self):
        image = np.full((64, 96), 80, np.uint8)
        image[:, :16] = 180
        blurred = cv2.GaussianBlur(image, (0, 0), 1.5, borderType=cv2.BORDER_REFLECT)
        result, _ = deblur_luminance(blurred, 2.1, noise=0)
        self.assertGreaterEqual(int(result.min()), 70)
        self.assertLessEqual(int(result.max()), 190)
        np.testing.assert_array_equal(result[:, 40:], blurred[:, 40:])


if __name__ == "__main__":
    unittest.main()
