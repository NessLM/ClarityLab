# Pengujian service dan API PhotoFix: parameter, piksel sintetis, metadata, validasi, dan format download.
import io
import json
import unittest
from unittest.mock import patch

import cv2
import numpy as np

from app import create_app
from app.services.photo_fix import _reduce_noise, photo_fix


# Periksa keputusan Auto dan pengaturan Manual dengan gambar buatan. Tes API di bagian akhir
# juga memeriksa file unduhan dan metadata.
class PhotoFixTests(unittest.TestCase):
    # Gunakan beberapa tingkat intensitas untuk memeriksa bagian mana yang ditahan oleh slider
    # bayangan dan highlight.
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

    # Periksa bahwa perlindungan tonal tidak mengubah gambar saat pengaturan koreksi lainnya
    # netral.
    def test_manual_protection_does_not_change_neutral_requests(self):
        image = np.random.default_rng(72).integers(0, 256, (32, 48, 3), dtype=np.uint8)
        result, settings = photo_fix(image, {
            "mode": "manual", "shadow_protection": "1", "highlight_protection": "1", "denoise_strength": "0",
        })
        np.testing.assert_array_equal(result, image)
        self.assertEqual(settings["shadow_protection"], 1)

    # Buat foto gelap dengan rentang tonal lebar untuk memeriksa catatan perlindungan pada
    # ketiga kandidat Auto.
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

    # Pastikan pilihan exposure Manual tetap mengikuti pengaturan pengguna tanpa proteksi
    # histogram Auto.
    def test_manual_exposure_keeps_its_existing_path(self):
        image = np.full((48, 64, 3), 30, np.uint8)
        with patch("app.services.photo_fix.protect_auto_exposure") as protect:
            _, settings = photo_fix(image, {"mode": "manual", "method": "lime", "denoise_strength": "0"})
        protect.assert_not_called()
        self.assertNotIn("exposure_protection", settings)

    # Bandingkan denoise saja dengan pengurangan noise yang dimatikan secara eksplisit.
    def test_manual_noise_only_and_explicit_off(self):
        gray = np.clip(np.random.default_rng(61).normal(120, 6, (64, 96)), 0, 255).round().astype(np.uint8)
        image = np.repeat(gray[:, :, None], 3, axis=2)
        off, settings = photo_fix(image, {"mode": "manual", "denoise_strength": "0"})
        np.testing.assert_array_equal(off, image)
        self.assertFalse(settings["denoise"])
        clean, settings = photo_fix(image, {"mode": "manual", "denoise_strength": "1.25", "denoise_post": "true"})
        self.assertTrue(settings["denoise"])
        self.assertLess(float(clean.std()), float(image.std()))

    # Periksa bahwa Manual dapat memakai LIME atau DUAL bersama pengaturan restorasi pilihan
    # pengguna.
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

    # Bandingkan piksel hasil dengan sumber saat restorasi dan denoise dimatikan.
    def test_manual_disabled_restoration_with_noise_off_is_exact(self):
        image = np.random.default_rng(62).integers(0, 256, (32, 48, 3), dtype=np.uint8)
        for method in ("richardson-lucy", "wiener", "cls"):
            result, settings = photo_fix(image, {
                "mode": "manual", "restoration": method, "deblur_strength": "0", "denoise_strength": "0",
            })
            np.testing.assert_array_equal(result, image)
            self.assertIsNone(settings["deblur"])

    # Pastikan Wiener dan CLS menerima pengaturan Manual yang dipilih dan menjaga krominansi
    # dalam toleransi tes.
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

    # Kirim satu foto gelap ke tiga preset dan cek metode pencahayaan yang dipilih
    # masing-masing.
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

    # Periksa apakah ketiga hasil Auto pada gambar uji mencatat peredaman noise sesudah
    # pencahayaan.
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

    # Gunakan pola berulang dengan bintik tambahan untuk membandingkan gangguan dan detail
    # terhadap pola acuan.
    def test_denoising_preserves_repeated_detail_and_reduces_error(self):
        clean = np.full((96, 128), 100.0)
        clean[:, (np.arange(128) // 4) % 2 == 1] = 150
        noisy = np.clip(clean + np.random.default_rng(31).normal(0, 6, clean.shape), 0, 255).round().astype(np.uint8)
        result = _reduce_noise(noisy, 6)
        self.assertLess(float(np.square(result.astype(float) - clean).mean()), float(np.square(noisy.astype(float) - clean).mean()))
        dark = result[:, (np.arange(128) // 4) % 2 == 0].mean()
        light = result[:, (np.arange(128) // 4) % 2 == 1].mean()
        self.assertGreater(float(light - dark), 40)

    # Gunakan batas gelap-terang untuk melihat apakah penajaman menambah garis terang atau gelap
    # yang berlebihan.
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

    # Tambahkan bintik warna pada area rata untuk memeriksa peredaman warna tanpa pergeseran
    # warna yang besar.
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

    # Gunakan foto dengan kecerahan dan kontras cukup untuk memeriksa bahwa Auto melewati
    # koreksi tonal global.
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

    # Periksa ketiga metode deblur Auto dan pastikan estimasi sigma tetap sama saat metodenya
    # berbeda.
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

    # Periksa perubahan warna pada restorasi serta metadata yang ikut dikirim bersama gambar
    # unduhan.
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

    # Gunakan gambar di kedua sisi ambang kontras agar keputusan koreksi selaras dengan hasil
    # analisis.
    def test_auto_contrast_correction_uses_the_quality_checker_boundary(self):
        for spread in (37, 38):
            image = np.full((64, 128, 3), 120 - spread, np.uint8)
            image[:, 64:] = 120 + spread
            _, settings = photo_fix(image, {})
            self.assertEqual(settings["stretch"], spread < 38)
            self.assertEqual(settings["gamma"], 1)

    # Pastikan pengaturan Manual yang netral memberi piksel yang sama dengan sumber sebelum
    # dikemas oleh API.
    def test_manual_neutral_preserves_original_exactly(self):
        image = np.random.default_rng(7).integers(0, 256, (48, 64, 3), dtype=np.uint8)
        result, settings = photo_fix(image, {"mode": "manual"})
        np.testing.assert_array_equal(result, image)
        self.assertIsNot(result, image)
        self.assertEqual(settings["gamma"], 1)
        self.assertEqual(settings["brightness"], 0)
        self.assertEqual(settings["contrast"], 0)

    # Uji arah positif dan negatif pada brightness dan kontras agar kedua slider terasa bekerja
    # ke arah yang tepat.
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

    # Periksa arah Gamma, efek Log, dan nilai ujung 0–255. Pastikan pemeriksaan tidak menemukan
    # perubahan pada masukan.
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

    # Gunakan foto gelap, terang, dan datar untuk memeriksa cabang pencahayaan serta kasus tanpa
    # variasi.
    def test_auto_adjusts_dark_and_bright_and_handles_flat_extremes(self):
        for value in (30, 220):
            result, settings = photo_fix(np.full((30, 40, 3), value, np.uint8), {})
            self.assertLess(abs(float(result.mean()) - 128), abs(value - 128))
            self.assertEqual(settings["sharpen"], 0)
        for value in (0, 255):
            image = np.full((1, 1, 3), value, np.uint8)
            result, _ = photo_fix(image, {})
            np.testing.assert_array_equal(image, result)

    # Uji stretching pada rentang sempit dan piksel seragam. Piksel seragam tidak memberi
    # rentang yang bisa diperlebar.
    def test_stretch_low_contrast_and_flat_guard(self):
        gray = np.tile(np.arange(100, 151, dtype=np.uint8), (30, 1))
        image = np.repeat(gray[:, :, None], 3, axis=2)
        result, settings = photo_fix(image, {})
        self.assertTrue(settings["stretch"])
        self.assertGreater(float(result.std()), float(image.std()))
        flat = np.full((16, 16, 3), 80, np.uint8)
        result, _ = photo_fix(flat, {"mode": "manual", "stretch": "true"})
        np.testing.assert_array_equal(flat, result)

    # Periksa bahwa penajaman menambah beda intensitas di tepi tanpa membuat nilai keluar dari
    # rentang gambar.
    def test_sharpen_increases_edge_contrast_without_overflow(self):
        image = np.full((40, 40, 3), 90, np.uint8)
        image[:, 20:] = 160
        result, _ = photo_fix(image, {"mode": "manual", "sharpen": "1"})
        self.assertLess(int(result[20, 19, 0]), 90)
        self.assertGreater(int(result[20, 20, 0]), 160)
        self.assertEqual(result.dtype, np.uint8)

    # Gunakan foto gelap dengan sedikit area terang untuk memeriksa apakah variasi di area
    # tersebut masih terlihat setelah koreksi.
    def test_auto_dark_correction_preserves_sparse_highlight_detail(self):
        image = np.full((100, 100, 3), 45, np.uint8)
        image[20:80, 20:80] = 90
        image[45:48, 35:65] = 160
        result, settings = photo_fix(image, {})
        self.assertFalse(settings["stretch"])
        self.assertGreater(int(result[46, 40, 0]) - int(result[30, 30, 0]), 40)

    # Ubah radius dan kekuatan satu per satu untuk melihat pengaruhnya pada tepi yang lembut.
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

    # Periksa perubahan hasil pada input buram dan bandingkan foto masukan dengan salinan
    # sebelum proses.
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

    # Periksa apakah penajaman Manual tetap menegaskan tepi ketika gambar juga memiliki bintik
    # noise.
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

    # Pastikan Auto tidak memperlebar perbedaan kecil pada foto hampir polos ketika perbedaannya
    # didominasi noise.
    def test_auto_does_not_stretch_noise_in_a_nearly_uniform_photo(self):
        gray = np.random.default_rng(22).normal(120, 6, (96, 128)).round().astype(np.uint8)
        image = np.repeat(gray[:, :, None], 3, axis=2)
        result, settings = photo_fix(image, {})
        self.assertFalse(settings["stretch"])
        self.assertLess(float(result.std()), float(image.std()))
        self.assertLess(abs(float(result.mean()) - 120), 2)

    # Pastikan koreksi terang dapat diikuti denoise, dan bandingkan dengan pengaturan netral.
    def test_manual_brightness_also_reduces_noise_and_neutral_stays_exact(self):
        gray = np.random.default_rng(23).normal(120, 6, (96, 128)).round().astype(np.uint8)
        image = np.repeat(gray[:, :, None], 3, axis=2)
        neutral, _ = photo_fix(image, {"mode": "manual"})
        result, _ = photo_fix(image, {"mode": "manual", "brightness": "20"})
        np.testing.assert_array_equal(neutral, image)
        self.assertGreater(float(result.mean()), float(image.mean()))
        self.assertLess(float(result.std()), float(image.std()))

    # Periksa respons JPG, metadata pengaturan, dan pesan API untuk nilai Manual yang tidak sah.
    def test_api_binary_download_settings_and_validation(self):
        client = create_app().test_client()
        ok, encoded = cv2.imencode(".png", np.full((32, 48, 3), 40, np.uint8))
        self.assertTrue(ok)

        # Kirim gambar dan pengaturan Manual Fix ke API untuk memeriksa kasus yang ditolak.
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
