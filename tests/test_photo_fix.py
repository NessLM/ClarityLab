# Pengujian service dan API PhotoFix: parameter, piksel sintetis, metadata, validasi, dan format download.
import io
import json
import unittest
from unittest.mock import patch

import cv2
import numpy as np

from app import create_app
from app.services.photo_fix import _reduce_noise, photo_fix


# Periksa pipeline Auto/Manual beserta validasi dan metadata API PhotoFix.
#
# Fixture dikonstruksi oleh test; hasilnya tidak mewakili semua foto pengguna.
# Skenario dan assertion perlu dijalankan sebelum dapat dilaporkan lulus.
class PhotoFixTests(unittest.TestCase):
    # Bandingkan gamma tanpa proteksi dengan proteksi shadow/highlight secara terpisah.
    #
    # Wilayah yang relevan harus ditahan sementara wilayah pembanding tetap sesuai kandidat.
    def test_manual_protection_controls_gamma_correction_by_tonal_region(self):
        image = np.full((48, 96, 3), 100, np.uint8)
        image[:, :32] = 12
        image[:, 64:] = 210
        options = {"mode": "manual", "gamma": "2", "denoise_strength": "0"}
        baseline, _ = photo_fix(image, options)
        shadows, settings = photo_fix(image, {**options, "shadow_protection": "1"})
        highlights, _ = photo_fix(image, {**options, "highlight_protection": "1"})
        self.assertEqual(settings["shadow_protection"], 1)
        self.assertEqual(settings["highlight_protection"], 0)
        self.assertLess(float(shadows[:, :32].mean()), float(baseline[:, :32].mean()))
        np.testing.assert_array_equal(shadows[:, 32:], baseline[:, 32:])
        np.testing.assert_array_equal(highlights[:, :64], baseline[:, :64])
        self.assertLess(float(highlights[:, 64:].mean()), float(baseline[:, 64:].mean()))

    # Perlindungan menahan koreksi; tanpa koreksi aktif, menaikkan slider tidak perlu mengubah citra.
    # Naikkan perlindungan tanpa mengaktifkan koreksi atau denoise.
    #
    # Perlindungan menahan perubahan, sehingga request netral tetap mengembalikan sumber.
    def test_manual_protection_does_not_change_neutral_requests(self):
        image = np.random.default_rng(72).integers(0, 256, (32, 48, 3), dtype=np.uint8)
        result, settings = photo_fix(image, {
            "mode": "manual", "shadow_protection": "1", "highlight_protection": "1", "denoise_strength": "0",
        })
        np.testing.assert_array_equal(result, image)
        self.assertEqual(settings["shadow_protection"], 1)

    # Jalankan scene gelap berkontras tinggi melalui service dan API tiap preset.
    #
    # Metadata perlindungan dan citra hasil perlu konsisten antara dua lapisan.
    def test_auto_dark_scene_reports_exposure_protection_for_all_three_methods(self):
        gray = np.full((64, 96), 70, np.uint8)
        gray[:, :48] = 12
        gray[:, 80:] = 210
        image = np.repeat(gray[:, :, None], 3, axis=2)
        original = image.copy()
        client = create_app().test_client()
        _, encoded = cv2.imencode(".png", image)
        for preset, method in (("balanced", "gamma"), ("smooth", "lime"), ("detail", "dual")):
            result, settings = photo_fix(image, {"preset": preset})
            self.assertEqual(settings["method"], method)
            self.assertTrue(settings["exposure_protection"]["applied"])
            self.assertLess(float(result[:, :35].mean()), 20)
            with client.post("/api/photo-fix", data={"image": (io.BytesIO(encoded.tobytes()), "night.png"), "preset": preset}) as response:
                self.assertEqual(response.status_code, 200)
                metadata = json.loads(response.headers["X-PhotoFix-Settings"])
                self.assertEqual(metadata["exposure_protection"], settings["exposure_protection"])
        np.testing.assert_array_equal(image, original)

    # Pantau pemanggilan proteksi Auto ketika menjalankan Manual.
    #
    # Manual tidak boleh ikut memakai penilaian risiko histogram milik Auto.
    def test_manual_exposure_keeps_its_existing_path(self):
        image = np.full((48, 64, 3), 30, np.uint8)
        with patch("app.services.photo_fix.protect_auto_exposure") as protect:
            _, settings = photo_fix(image, {"mode": "manual", "method": "lime", "denoise_strength": "0"})
        protect.assert_not_called()
        self.assertNotIn("exposure_protection", settings)

    # Bandingkan request denoise saja dengan request yang menonaktifkannya.
    #
    # Noise dapat diproses tanpa tone/sharpening; nilai nol harus mempertahankan sumber.
    def test_manual_noise_only_and_explicit_off(self):
        gray = np.clip(np.random.default_rng(61).normal(120, 6, (64, 96)), 0, 255).round().astype(np.uint8)
        image = np.repeat(gray[:, :, None], 3, axis=2)
        off, settings = photo_fix(image, {"mode": "manual", "denoise_strength": "0"})
        np.testing.assert_array_equal(off, image)
        self.assertFalse(settings["denoise"])
        clean, settings = photo_fix(image, {"mode": "manual", "denoise_strength": "1.25", "denoise_post": "true"})
        self.assertTrue(settings["denoise"])
        self.assertLess(float(clean.std()), float(image.std()))

    # Gabungkan exposure LIME/DUAL dengan parameter RL pilihan pengguna.
    #
    # Periksa parameter aktual dan pastikan unsharp masking tambahan tidak ikut ditumpuk.
    def test_manual_lime_dual_and_custom_restoration(self):
        gray = np.tile(np.linspace(12, 65, 96).astype(np.uint8), (64, 1))
        image = np.repeat(gray[:, :, None], 3, axis=2)
        for method in ("lime", "dual"):
            result, settings = photo_fix(image, {
                "mode": "manual", "method": method, "illumination_gamma": "0.65",
                "restoration": "richardson-lucy", "deblur_sigma": "1.8", "deblur_iterations": "16",
                "deblur_strength": "0.7", "denoise_strength": "1.25", "denoise_post": "true", "sharpen": "5",
            })
            self.assertGreater(float(result.mean()), float(image.mean()))
            self.assertEqual(settings["illumination_gamma"], 0.65)
            self.assertEqual(settings["sharpen"], 0)
            self.assertEqual(settings["deblur"]["sigma"], 1.8)
            self.assertEqual(settings["deblur"]["strength"], 0.7)
            self.assertLessEqual(settings["deblur"]["iterations"], 16)

    # Matikan kekuatan restorasi dan denoise pada setiap metode blur.
    #
    # Request tanpa koreksi lain harus identik, dengan metadata deblur tidak aktif.
    def test_manual_disabled_restoration_with_noise_off_is_exact(self):
        image = np.random.default_rng(62).integers(0, 256, (32, 48, 3), dtype=np.uint8)
        for method in ("richardson-lucy", "wiener", "cls"):
            result, settings = photo_fix(image, {
                "mode": "manual", "restoration": method, "deblur_strength": "0", "denoise_strength": "0",
            })
            np.testing.assert_array_equal(result, image)
            self.assertIsNone(settings["deblur"])

    # Jalankan Wiener/CLS dengan sigma, regularisasi, dan kekuatan eksplisit.
    #
    # Periksa metadata serta krominansi; kedua metode tidak melaporkan iterasi RL.
    def test_manual_frequency_methods_keep_custom_parameters_and_chroma(self):
        image = np.full((64, 96, 3), (60, 90, 120), np.uint8)
        image[:, 48:] = (140, 170, 200)
        image = cv2.GaussianBlur(image, (0, 0), 1.5)
        before = cv2.cvtColor(image, cv2.COLOR_BGR2YCrCb)
        for method in ("wiener", "cls"):
            result, settings = photo_fix(image, {
                "mode": "manual", "restoration": method, "deblur_sigma": "1.8",
                "deblur_regularization": "0.012", "deblur_strength": "0.7", "denoise_strength": "0", "sharpen": "5",
            })
            self.assertEqual(settings["sharpen"], 0)
            self.assertEqual(settings["deblur"]["method"], method)
            self.assertEqual(settings["deblur"]["regularization"], 0.012)
            self.assertEqual(settings["deblur"]["sigma"], 1.8)
            self.assertEqual(settings["deblur"]["strength"], 0.7)
            self.assertNotIn("iterations", settings["deblur"])
            after = cv2.cvtColor(result, cv2.COLOR_BGR2YCrCb)
            np.testing.assert_allclose(after[:, :, 1:].astype(float), before[:, :, 1:].astype(float), atol=1)

    # Jalankan tiga preset Auto pada fixture gelap yang sama.
    #
    # Pemetaan Gamma/LIME/DUAL dan perbedaan hasil diperiksa tanpa memeringkat kualitas.
    def test_dark_auto_uses_three_exposure_methods(self):
        gray = np.tile(np.linspace(8, 70, 96).astype(np.uint8), (64, 1))
        image = np.repeat(gray[:, :, None], 3, axis=2)
        original = image.copy()
        results = []
        for preset, method in (("balanced", "gamma"), ("smooth", "lime"), ("detail", "dual")):
            result, settings = photo_fix(image, {"preset": preset})
            self.assertEqual(settings["method"], method)
            self.assertFalse(settings["stretch"])
            self.assertGreater(float(result.mean()), float(image.mean()))
            results.append(result)
        for first, second in ((0, 1), (0, 2), (1, 2)):
            self.assertGreater(float(np.abs(results[first].astype(float) - results[second]).mean()), 1)
        np.testing.assert_array_equal(image, original)

    # Pantau pass denoise awal dan sesudah exposure.
    #
    # Pass kedua harus menerima hasil penerangan serta memakai batas h pascapenerangan.
    def test_dark_auto_denoises_after_exposure_for_all_three_results(self):
        gray = np.clip(np.random.default_rng(41).normal(22, 2, (64, 96)), 0, 255).round().astype(np.uint8)
        image = np.repeat(gray[:, :, None], 3, axis=2)
        for preset in ("balanced", "smooth", "detail"):
            with patch("app.services.photo_fix._reduce_noise", wraps=_reduce_noise) as reduce:
                _, settings = photo_fix(image, {"preset": preset})
            self.assertEqual(reduce.call_count, 2)
            self.assertGreater(float(reduce.call_args_list[1].args[0].mean()), float(reduce.call_args_list[0].args[0].mean()))
            self.assertEqual(reduce.call_args_list[1].kwargs["max_h"], 16)
            self.assertTrue(settings["denoise_post"])

    # Tambahkan noise pada pola berulang dengan acuan bersih.
    #
    # Periksa error terhadap acuan dan pemisahan intensitas pola agar denoise tidak sekadar meratakan gambar.
    def test_denoising_preserves_repeated_detail_and_reduces_error(self):
        clean = np.full((96, 128), 100.0)
        clean[:, (np.arange(128) // 4) % 2 == 1] = 150
        noisy = np.clip(clean + np.random.default_rng(31).normal(0, 6, clean.shape), 0, 255).round().astype(np.uint8)
        result = _reduce_noise(noisy, 6)
        self.assertLess(float(np.square(result.astype(float) - clean).mean()), float(np.square(noisy.astype(float) - clean).mean()))
        dark = result[:, (np.arange(128) // 4) % 2 == 0].mean()
        light = result[:, (np.arange(128) // 4) % 2 == 1].mean()
        self.assertGreater(float(light - dark), 40)

    # Jalankan penajaman kuat pada batas dua intensitas.
    #
    # Periksa overshoot yang dibatasi dan area datar jauh dari tepi yang tetap.
    def test_sharpening_limits_halos_using_local_contrast(self):
        image = np.full((64, 96, 3), 90, np.uint8)
        image[:, 48:] = 160
        result, _ = photo_fix(image, {"mode": "manual", "sharpen": "5", "radius": "3"})
        self.assertGreaterEqual(int(result.min()), 83)
        self.assertLessEqual(int(result.max()), 167)
        self.assertLess(int(result.min()), 90)
        self.assertGreater(int(result.max()), 160)
        np.testing.assert_array_equal(result[:, :30], image[:, :30])
        np.testing.assert_array_equal(result[:, 66:], image[:, 66:])

    # Tambahkan noise terpisah pada kanal krominansi.
    #
    # Periksa penurunan sebaran gangguan serta mean kanal dalam toleransi, dengan tone normal dipertahankan.
    def test_auto_reduces_chroma_noise_without_recoloring_flat_regions(self):
        rng = np.random.default_rng(32)
        color = np.full((96, 128, 3), 120, np.uint8)
        color[:, :, 1] = rng.normal(145, 6, (96, 128)).round().astype(np.uint8)
        color[:, :, 2] = rng.normal(110, 6, (96, 128)).round().astype(np.uint8)
        image = cv2.cvtColor(color, cv2.COLOR_YCrCb2BGR)
        original = image.copy()
        before = cv2.cvtColor(image, cv2.COLOR_BGR2YCrCb)
        for preset in ("smooth", "balanced", "detail"):
            result, settings = photo_fix(image, {"preset": preset})
            after = cv2.cvtColor(result, cv2.COLOR_BGR2YCrCb)
            self.assertTrue(settings["denoise"])
            self.assertEqual(settings["gamma"], 1)
            self.assertFalse(settings["stretch"])
            self.assertLess(abs(float(after[:, :, 0].mean()) - float(before[:, :, 0].mean())), 1)
            for channel in (1, 2):
                self.assertLess(float(after[:, :, channel].std()), float(before[:, :, channel].std()))
                self.assertLess(abs(float(after[:, :, channel].mean()) - float(before[:, :, channel].mean())), 1)
        np.testing.assert_array_equal(image, original)

    # Uji beberapa brightness normal dan kontras cukup pada tiap preset.
    #
    # Gamma global harus netral dan stretching tidak diaktifkan hanya untuk memaksa perubahan.
    def test_auto_normal_brightness_and_contrast_skip_global_tone_corrections(self):
        for mean in (85, 91, 120, 185):
            image = np.full((64, 128, 3), mean - 40, np.uint8)
            image[:, 64:] = mean + 40
            for preset in ("smooth", "balanced", "detail"):
                result, settings = photo_fix(image, {"preset": preset})
                self.assertEqual(settings["gamma"], 1, (mean, preset))
                self.assertEqual(settings["method"], "gamma")
                self.assertFalse(settings["denoise_post"])
                self.assertFalse(settings["stretch"], (mean, preset))
                self.assertLess(abs(float(result.mean()) - mean), 1)

    # Jalankan semua metode Auto pada input yang sama.
    #
    # Sigma harus sama antarkandidat; metadata membedakan solver dan pengaturan aktualnya.
    def test_auto_blur_presets_use_different_methods_with_the_same_estimated_psf(self):
        gray = np.tile(np.linspace(30, 210, 160).astype(np.uint8), (80, 1))
        image = np.repeat(gray[:, :, None], 3, axis=2)
        sigmas = []
        for preset, method in (("balanced", "richardson-lucy"), ("smooth", "wiener"), ("detail", "cls")):
            result, settings = photo_fix(image, {"preset": preset})
            self.assertEqual(settings["sharpen"], 0)
            sigmas.append(settings["deblur"]["sigma"])
            self.assertGreaterEqual(sigmas[-1], 0.6)
            self.assertLessEqual(sigmas[-1], 2.8)
            self.assertIn(settings["deblur"]["sigma_estimation"]["source"], ("edge-spread", "fallback"))
            self.assertEqual(settings["deblur"]["method"], method)
            self.assertEqual(settings["deblur"]["strength"], 0.85)
            self.assertEqual(settings["denoise_strength"], 1.25)
            if method == "richardson-lucy":
                self.assertLessEqual(settings["deblur"]["iterations"], 20)
            else:
                self.assertIn("regularization", settings["deblur"])
                self.assertNotIn("iterations", settings["deblur"])
            self.assertEqual(settings["preset"], preset)
            self.assertEqual(settings["gamma"], 1)
            self.assertFalse(settings["stretch"])
            self.assertEqual(result.shape, image.shape)
        self.assertEqual(sigmas, [sigmas[0]] * 3)

    # Bandingkan komponen warna serta metadata service dan respons API.
    #
    # Decode JPG untuk memeriksa dimensi, bukan menuntut piksel JPEG identik dengan array sebelum encoding.
    def test_auto_blur_preserves_chroma_and_download_metadata(self):
        image = np.full((80, 128, 3), (60, 90, 120), np.uint8)
        image[:, 64:] = (140, 170, 200)
        image = cv2.GaussianBlur(image, (0, 0), 1.5, borderType=cv2.BORDER_REFLECT)
        original = image.copy()
        before = cv2.cvtColor(image, cv2.COLOR_BGR2YCrCb)
        client = create_app().test_client()
        _, encoded = cv2.imencode(".png", image)
        for preset, method in (("balanced", "richardson-lucy"), ("smooth", "wiener"), ("detail", "cls")):
            result, settings = photo_fix(image, {"preset": preset})
            after = cv2.cvtColor(result, cv2.COLOR_BGR2YCrCb)
            np.testing.assert_allclose(after[:, :, 1:].astype(float), before[:, :, 1:].astype(float), atol=1)
            self.assertLess(abs(float(after[:, :, 0].mean()) - float(before[:, :, 0].mean())), 1)
            self.assertEqual(settings["gamma"], 1)
            self.assertFalse(settings["stretch"])
            self.assertAlmostEqual(settings["deblur"]["sigma"], 1.5, delta=0.4)
            self.assertEqual(settings["deblur"]["method"], method)
            with client.post("/api/photo-fix", data={"image": (io.BytesIO(encoded.tobytes()), "blur.png"), "preset": preset}) as response:
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.mimetype, "image/jpeg")
                deblur = json.loads(response.headers["X-PhotoFix-Settings"])["deblur"]
                self.assertEqual(deblur["sigma"], settings["deblur"]["sigma"])
                self.assertEqual(deblur["sigma_estimation"], settings["deblur"]["sigma_estimation"])
                self.assertEqual(deblur["method"], method)
                decoded = cv2.imdecode(np.frombuffer(response.data, np.uint8), cv2.IMREAD_COLOR)
                self.assertEqual(decoded.shape, image.shape)
        np.testing.assert_array_equal(image, original)

    # Uji nilai kontras di sekitar ambang pemeriksaan kualitas.
    #
    # Keputusan stretching harus konsisten dengan kategori kualitas yang digunakan Auto.
    def test_auto_contrast_correction_uses_the_quality_checker_boundary(self):
        for spread in (37, 38):
            image = np.full((64, 128, 3), 120 - spread, np.uint8)
            image[:, 64:] = 120 + spread
            _, settings = photo_fix(image, {})
            self.assertEqual(settings["stretch"], spread < 38)
            self.assertEqual(settings["gamma"], 1)

    # Kirim request Manual netral tanpa koreksi aktif.
    #
    # Array service harus identik dengan asli; assertion ini mendahului kompresi JPEG pada route.
    def test_manual_neutral_preserves_original_exactly(self):
        image = np.random.default_rng(7).integers(0, 256, (48, 64, 3), dtype=np.uint8)
        result, settings = photo_fix(image, {"mode": "manual"})
        np.testing.assert_array_equal(result, image)
        self.assertIsNot(result, image)
        self.assertEqual(settings["gamma"], 1)
        self.assertEqual(settings["brightness"], 0)
        self.assertEqual(settings["contrast"], 0)

    # Uji nilai positif dan negatif pada brightness/contrast.
    #
    # Periksa arah perubahan serta nilai pengaturan yang dilaporkan.
    def test_manual_brightness_and_contrast_work_in_both_directions(self):
        gray = np.tile(np.arange(80, 177, dtype=np.uint8), (32, 1))
        image = np.repeat(gray[:, :, None], 3, axis=2)
        original = image.copy()
        brighter, _ = photo_fix(image, {"mode": "manual", "brightness": "20"})
        darker, _ = photo_fix(image, {"mode": "manual", "brightness": "-20"})
        stronger, _ = photo_fix(image, {"mode": "manual", "contrast": "50"})
        softer, _ = photo_fix(image, {"mode": "manual", "contrast": "-50"})
        self.assertGreater(float(brighter.mean()), float(image.mean()))
        self.assertLess(float(darker.mean()), float(image.mean()))
        self.assertGreater(float(stronger.std()), float(image.std()))
        self.assertLess(float(softer.std()), float(image.std()))
        for value, expected in (("-100", 0), ("100", 255)):
            result, _ = photo_fix(image, {"mode": "manual", "brightness": value})
            self.assertTrue(np.all(result == expected))
        np.testing.assert_array_equal(image, original)

    # Uji arah transformasi intensitas dan perilaku endpoint.
    #
    # Pembanding sumber dipakai untuk memastikan percobaan tidak memodifikasi input.
    def test_gamma_and_log_direction_endpoints_and_no_mutation(self):
        image = np.repeat(np.arange(256, dtype=np.uint8)[None, :, None], 3, axis=2)
        original = image.copy()
        brighter, _ = photo_fix(image, {"mode": "manual", "gamma": "2"})
        darker, _ = photo_fix(image, {"mode": "manual", "gamma": "0.5"})
        logarithmic, _ = photo_fix(image, {"mode": "manual", "method": "log"})
        self.assertGreater(int(brighter[0, 64, 0]), 64)
        self.assertLess(int(darker[0, 128, 0]), 128)
        self.assertGreater(int(logarithmic[0, 64, 0]), 64)
        for result in (brighter, darker, logarithmic):
            self.assertEqual(result[0, 0, 0], 0)
            self.assertEqual(result[0, -1, 0], 255)
            self.assertTrue(np.all(np.diff(result[0, :, 0].astype(int)) >= 0))
        np.testing.assert_array_equal(image, original)

    # Gunakan fixture gelap, terang, dan intensitas ekstrem konstan.
    #
    # Periksa arah koreksi serta penanganan input yang tidak mempunyai rentang detail.
    def test_auto_adjusts_dark_and_bright_and_handles_flat_extremes(self):
        for value in (30, 220):
            result, settings = photo_fix(np.full((30, 40, 3), value, np.uint8), {})
            self.assertLess(abs(float(result.mean()) - 128), abs(value - 128))
            self.assertEqual(settings["sharpen"], 0)
        for value in (0, 255):
            image = np.full((1, 1, 3), value, np.uint8)
            result, _ = photo_fix(image, {})
            np.testing.assert_array_equal(image, result)

    # Bandingkan stretching pada rentang sempit dan input konstan.
    #
    # Rentang dapat diperluas, sedangkan kasus high=low harus aman tanpa pembagian nol.
    def test_stretch_low_contrast_and_flat_guard(self):
        gray = np.tile(np.arange(100, 151, dtype=np.uint8), (30, 1))
        image = np.repeat(gray[:, :, None], 3, axis=2)
        result, settings = photo_fix(image, {})
        self.assertTrue(settings["stretch"])
        self.assertGreater(float(result.std()), float(image.std()))
        flat = np.full((16, 16, 3), 80, np.uint8)
        result, _ = photo_fix(flat, {"mode": "manual", "stretch": "true"})
        np.testing.assert_array_equal(flat, result)

    # Berikan batas intensitas sebagai struktur yang dapat dipertegas.
    #
    # Periksa perubahan kontras tepi dan keluaran uint8 yang tetap dalam rentang.
    def test_sharpen_increases_edge_contrast_without_overflow(self):
        image = np.full((40, 40, 3), 90, np.uint8)
        image[:, 20:] = 160
        result, _ = photo_fix(image, {"mode": "manual", "sharpen": "1"})
        self.assertLess(int(result[20, 19, 0]), 90)
        self.assertGreater(int(result[20, 20, 0]), 160)
        self.assertEqual(result.dtype, np.uint8)

    # Sisipkan highlight kecil pada citra gelap.
    #
    # Periksa agar koreksi tidak mengabaikan pembatas bagian terang pada fixture.
    def test_auto_dark_correction_preserves_sparse_highlight_detail(self):
        image = np.full((100, 100, 3), 45, np.uint8)
        image[20:80, 20:80] = 90
        image[45:48, 35:65] = 160
        result, settings = photo_fix(image, {})
        self.assertFalse(settings["stretch"])
        self.assertGreater(int(result[46, 40, 0]) - int(result[30, 30, 0]), 40)

    # Bandingkan radius dan kekuatan pada tepi lembut yang sama.
    #
    # Parameter harus memengaruhi penajaman dan tercatat pada metadata hasil.
    def test_manual_sharpen_radius_and_strength_affect_soft_edges(self):
        image = np.full((48, 96, 3), 90, np.uint8)
        image[:, 48:] = 160
        image = cv2.GaussianBlur(image, (0, 0), 3)
        original = image.copy()
        fine, _ = photo_fix(image, {"mode": "manual", "sharpen": "2", "radius": "0.5"})
        wide, settings = photo_fix(image, {"mode": "manual", "sharpen": "2", "radius": "3"})
        strong, _ = photo_fix(image, {"mode": "manual", "sharpen": "5", "radius": "3"})
        self.assertGreater(float(np.abs(wide.astype(float) - image).mean()), float(np.abs(fine.astype(float) - image).mean()))
        self.assertGreater(float(np.abs(strong.astype(float) - image).mean()), float(np.abs(wide.astype(float) - image).mean()))
        self.assertEqual(settings["radius"], 3)
        self.assertEqual(strong.shape, image.shape)
        self.assertEqual(strong.dtype, np.uint8)
        np.testing.assert_array_equal(image, original)

    # Gunakan input lembut yang memenuhi cabang restorasi Auto.
    #
    # Periksa efek restorasi dan sumber yang tidak berubah untuk percobaan berikutnya.
    def test_auto_restores_soft_input_without_mutating_original(self):
        gray = np.tile(np.linspace(80, 120, 128).astype(np.uint8), (64, 1))
        image = np.repeat(gray[:, :, None], 3, axis=2)
        original = image.copy()
        result, settings = photo_fix(image, {})
        self.assertEqual(settings["sharpen"], 0)
        self.assertEqual(settings["deblur"]["method"], "richardson-lucy")
        self.assertEqual(result.shape, image.shape)
        self.assertEqual(result.dtype, np.uint8)
        np.testing.assert_array_equal(image, original)

    # Gabungkan noise dengan struktur tepi dan variasikan amount.
    #
    # Periksa penahanan gangguan tanpa menghilangkan seluruh efek penajaman pada tepi.
    def test_manual_sharpen_limits_noise_while_preserving_edges(self):
        gray = np.full((96, 128), 90.0)
        gray[:, 64:] = 160
        gray += np.random.default_rng(21).normal(0, 6, gray.shape)
        image = np.repeat(np.clip(gray, 0, 255).round().astype(np.uint8)[:, :, None], 3, axis=2)
        original = image.copy()
        base = image.astype(np.float32)
        for amount in (1, 2, 5):
            result, settings = photo_fix(image, {"mode": "manual", "sharpen": str(amount), "radius": "2"})
            unprotected = np.clip(base + amount * (base - cv2.GaussianBlur(base, (0, 0), 2)), 0, 255)
            smooth = np.s_[16:80, 16:48, 0]
            self.assertLess(float(result[smooth].std()), float(unprotected[smooth].std()), amount)
            self.assertGreater(float(result[16:80, 80:112].mean()) - float(result[16:80, 16:48].mean()), 60)
            self.assertEqual(settings["sharpen"], amount)
        np.testing.assert_array_equal(image, original)

    # Buat gambar hampir konstan dengan variasi yang didominasi noise.
    #
    # Stretching tidak boleh memperbesar rentang tersebut sebagai detail yang bermakna.
    def test_auto_does_not_stretch_noise_in_a_nearly_uniform_photo(self):
        gray = np.random.default_rng(22).normal(120, 6, (96, 128)).round().astype(np.uint8)
        image = np.repeat(gray[:, :, None], 3, axis=2)
        result, settings = photo_fix(image, {})
        self.assertFalse(settings["stretch"])
        self.assertLess(float(result.std()), float(image.std()))
        self.assertLess(abs(float(result.mean()) - 120), 2)

    # Bandingkan request netral dengan koreksi brightness pada input noisy.
    #
    # Periksa perilaku kompatibilitas jalur netral dan denoise pada jalur koreksi.
    def test_manual_brightness_also_reduces_noise_and_neutral_stays_exact(self):
        gray = np.random.default_rng(23).normal(120, 6, (96, 128)).round().astype(np.uint8)
        image = np.repeat(gray[:, :, None], 3, axis=2)
        neutral, _ = photo_fix(image, {"mode": "manual"})
        result, _ = photo_fix(image, {"mode": "manual", "brightness": "20"})
        np.testing.assert_array_equal(neutral, image)
        self.assertGreater(float(result.mean()), float(image.mean()))
        self.assertLess(float(result.std()), float(image.std()))

    # Decode kembali biner respons dan baca header JSON; gambar dan metadata dikirim melalui bagian HTTP berbeda.
    # Kirim multipart melalui test client dengan pilihan valid dan tidak valid.
    #
    # Periksa status HTTP, format biner, metadata, decoding hasil, serta penolakan batas/NaN/infinity.
    def test_api_binary_download_settings_and_validation(self):
        client = create_app().test_client()
        ok, encoded = cv2.imencode(".png", np.full((32, 48, 3), 40, np.uint8))
        self.assertTrue(ok)

        # Kirim satu request PhotoFix dengan fixture encoded yang sedang aktif.
        #
        # Args:
        #     options: Dictionary parameter request untuk digabung dengan field image.
        #
        # Returns:
        #     Respons test client Flask yang dapat dibaca status, header, dan body-nya.
        #
        # Notes:
        #     Closure memakai client dan encoded dari test induk. BytesIO baru dibuat
        #     setiap request karena stream upload sebelumnya dapat sudah dikonsumsi/ditutup.
        def post(options):
            return client.post("/api/photo-fix", data={"image": (io.BytesIO(encoded.tobytes()), "photo.png"), **options})

        for mode in ("auto", "manual"):
            with post({"mode": mode, "gamma": "1.5", "stretch": "true", "sharpen": "0.4", "brightness": "-20", "contrast": "-30", "radius": "3"}) as response:
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.mimetype, "image/jpeg")
                self.assertEqual(response.headers["Cache-Control"], "no-store")
                self.assertIn("attachment", response.headers["Content-Disposition"])
                settings = json.loads(response.headers["X-PhotoFix-Settings"])
                self.assertEqual(settings["mode"], mode)
                if mode == "manual":
                    self.assertEqual(settings["brightness"], -20)
                    self.assertEqual(settings["contrast"], -30)
                    self.assertEqual(settings["radius"], 3)
                decoded = cv2.imdecode(np.frombuffer(response.data, np.uint8), cv2.IMREAD_COLOR)
                self.assertEqual(decoded.shape, (32, 48, 3))
        with post({"mode": "auto", "preset": "unknown"}) as response:
            self.assertEqual(response.status_code, 400)
        for preset in ("smooth", "balanced", "detail"):
            with post({"mode": "auto", "preset": preset}) as response:
                self.assertEqual(response.status_code, 200)
                settings = json.loads(response.headers["X-PhotoFix-Settings"])
                self.assertEqual(settings["preset"], preset)
                self.assertEqual(settings["method"], {"balanced": "gamma", "smooth": "lime", "detail": "dual"}[preset])
                self.assertIsInstance(settings["denoise_post"], bool)
        for options in ({"mode": "unknown"}, {"gamma": "nan"}, {"gamma": "inf"}, {"gamma": "0"}, {"gamma": "3.1"}, {"sharpen": "-1"}, {"sharpen": "inf"}, {"gamma": "abc"}, {"method": "unknown"}, {"stretch": "yes"}):
            with post({"mode": "manual", **options}) as response:
                self.assertEqual(response.status_code, 400, options)
                self.assertEqual(response.get_json()["status"], "error")
        for key, invalid_values in {
            "brightness": ("-101", "101", "nan", "inf", "abc"),
            "contrast": ("-101", "101", "nan", "inf", "abc"),
            "radius": ("0.4", "5.1", "nan", "inf", "abc"),
            "sharpen": ("5.1",),
            "illumination_gamma": ("0.2", "1.1", "nan", "inf"),
            "denoise_strength": ("-1", "2.1", "nan", "inf"),
            "deblur_sigma": ("0.4", "3.1", "nan", "inf"),
            "deblur_iterations": ("3", "25", "12.5", "nan", "inf"),
            "deblur_strength": ("-0.1", "1.1", "nan", "inf"),
            "deblur_regularization": ("0", "0.0009", "0.101", "nan", "inf", "abc"),
            "shadow_protection": ("-0.01", "1.01", "nan", "inf", "abc"),
            "highlight_protection": ("-0.01", "1.01", "nan", "inf", "abc"),
            "denoise_post": ("yes",),
            "restoration": ("unknown",),
        }.items():
            for value in invalid_values:
                with post({"mode": "manual", key: value}) as response:
                    self.assertEqual(response.status_code, 400, (key, value))
        with post({"mode": "manual", "method": "lime", "illumination_gamma": "0.65", "restoration": "richardson-lucy", "deblur_sigma": "1.8", "deblur_iterations": "16", "deblur_strength": "0.7", "denoise_strength": "1.25", "denoise_post": "true"}) as response:
            self.assertEqual(response.status_code, 200)
            settings = json.loads(response.headers["X-PhotoFix-Settings"])
            self.assertEqual(settings["method"], "lime")
            self.assertEqual(settings["restoration"], "richardson-lucy")
            self.assertEqual(settings["illumination_gamma"], 0.65)
        for strength in ("0", "0.5", "1"):
            with post({"mode": "manual", "gamma": "2", "shadow_protection": strength, "highlight_protection": strength}) as response:
                self.assertEqual(response.status_code, 200)
                settings = json.loads(response.headers["X-PhotoFix-Settings"])
                self.assertEqual(settings["shadow_protection"], float(strength))
                self.assertEqual(settings["highlight_protection"], float(strength))
        gray = np.tile(np.linspace(30, 210, 96).astype(np.uint8), (64, 1))
        _, encoded = cv2.imencode(".png", np.repeat(gray[:, :, None], 3, axis=2))
        for method in ("wiener", "cls"):
            for value in ("0.001", "0.1"):
                with post({"mode": "manual", "restoration": method, "deblur_regularization": value}) as response:
                    self.assertEqual(response.status_code, 200)
                    settings = json.loads(response.headers["X-PhotoFix-Settings"])
                    self.assertEqual(settings["deblur"]["method"], method)
                    self.assertEqual(settings["deblur"]["regularization"], float(value))
        self.assertEqual(client.post("/api/photo-fix").status_code, 400)
        with client.post("/api/photo-fix", data={"image": (io.BytesIO(b"corrupt"), "bad.png")}) as response:
            self.assertEqual(response.status_code, 400)


if __name__ == "__main__":
    unittest.main()
