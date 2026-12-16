// Satu modul mengirim pengaturan PhotoFix, DocuClear, dan StencilMaker, lalu mengelola preview dan
// unduhannya.
"use strict";
(() => {
    // Controller menandai proses aktif; blob URL menyimpan hasil sementara di memori browser.
    let activeRequest;
    let resultUrls = [];
    let autoResults = [];
    // Kode preset menghubungkan respons, radio, dan pane; label layar tidak menentukan metode numerik.
    const autoVariants = [
        {preset: "balanced", label: "Hasil 1", pane: "afterPane", image: "resultPreview", choice: "chooseBalanced"},
        {preset: "smooth", label: "Hasil 2", pane: "smoothPane", image: "smoothPreview", choice: "chooseSmooth"},
        {preset: "detail", label: "Hasil 3", pane: "detailPane", image: "detailPreview", choice: "chooseDetail"}
    ];
    // Hubungkan kontrol JavaScript ke ID yang ditetapkan di template Editor.
    const get = id => document.getElementById(id);
    const form = get("manualFixForm");
    const documentForm = get("docuClearForm");
    const stencilForm = get("stencilForm");
    const status = get("photoFixStatus");
    const number = new Intl.NumberFormat("id-ID", {maximumFractionDigits: 2});
    const coefficientNumber = new Intl.NumberFormat("id-ID", {maximumFractionDigits: 4});
    const restorationNames = {"richardson-lucy": "Richardson–Lucy", wiener: "Wiener", cls: "CLS (Tikhonov)"};

    // Batalkan request dan sembunyikan hasil serta unduhan. Foto sebelum koreksi dikelola terpisah oleh
    // modul upload.
    function clearResult() {
        // Batalkan proses lama sebelum melepas URL agar hasilnya tidak muncul lagi setelah reset.
        activeRequest?.abort();
        activeRequest = null;
        get("autoFix").disabled = false;
        get("manualFix").disabled = false;
        get("applyDocuClear").disabled = false;
        get("applyStencil").disabled = false;
        for (const variant of autoVariants) {
            get(variant.pane).hidden = true;
            get(variant.pane).classList.remove("is-selected");
            get(variant.image).removeAttribute("src");
            get(variant.choice).checked = false;
            get(variant.choice + "Label").hidden = true;
        }
        get("previewKind").textContent = "Asli";
        get("previewStage").classList.remove("has-result");
        get("previewStage").setAttribute("aria-busy", "false");
        get("downloadResult").hidden = true;
        get("downloadResult").removeAttribute("href");
        get("appliedSettings").hidden = true;
        // Revoke melepaskan memori hasil; File dan preview asli dikelola terpisah oleh upload.js.
        resultUrls.forEach(url => URL.revokeObjectURL(url));
        resultUrls = [];
        autoResults = [];
    }

    // Gunakan gambar yang sama untuk preview dan unduhan. Ringkasan dibaca dari pengaturan yang dilaporkan
    // server.
    function updateDownload(result, file, tool) {
        // Gunakan metadata server agar nama metode/ringkasan sesuai hasil yang benar-benar dibuat.
        const {url, settings, preset} = result;
        const variant = autoVariants.find(item => item.preset === preset);
        const extension = tool === "PhotoFix" ? "jpg" : "png";
        const download = get("downloadResult");
        download.href = url;
        download.download = file.name.replace(/\.[^.]+$/, "") + "-" + tool.toLowerCase() +
            (preset ? "-" + preset : "") + "." + extension;
        download.textContent = preset ? "Download " + variant.label + " JPG" : "Download hasil " + extension.toUpperCase();
        download.hidden = false;
        const applied = get("appliedSettings");
        if (tool === "StencilMaker") {
            applied.textContent = "Threshold " + number.format(settings.threshold) + " · Negatif " + (settings.negative ? "aktif" : "nonaktif");
        } else if (tool === "DocuClear") {
            applied.textContent = (settings.mode === "binary" ? "Hitam-putih adaptif" : "Grayscale") + " · Pengurangan noise " + (settings.denoise ? "aktif" : "nonaktif");
        } else {
            let transformation = {log: "Logaritmik", lime: "LIME", dual: "DUAL"}[settings.method] || "Gamma " + number.format(settings.gamma);
            if (settings.illumination_gamma != null) transformation += " · Gamma iluminasi " + number.format(settings.illumination_gamma);
            let restoration = "Sharpening " + number.format(settings.sharpen) + " · Radius " + number.format(settings.radius) + " px";
            if (settings.deblur) {
                const deblur = settings.deblur;
                restoration = restorationNames[deblur.method] + " · Blur σ " + number.format(deblur.sigma) + " px" +
                    (deblur.method === "richardson-lucy" ? " · Iterasi " + number.format(deblur.iterations) :
                        " · Regularisasi " + coefficientNumber.format(deblur.regularization)) +
                    " · Kekuatan " + number.format(100 * (deblur.strength ?? 1)) + "%";
            } else if (restorationNames[settings.restoration]) {
                restoration = restorationNames[settings.restoration] + " · Tanpa perubahan";
            }
            const noise = settings.denoise ? "aktif (" + number.format(settings.denoise_strength ?? 1) + ")" : "nonaktif";
            applied.textContent = (preset ? "Auto Fix · " + variant.label : "Manual Fix") + " · " +
                transformation +
                " · Contrast stretching " + (settings.stretch ? "aktif" : "nonaktif") +
                " · " + restoration +
                (preset ? "" : " · Kecerahan " + number.format(settings.brightness) + " · Kontras " + number.format(settings.contrast)) +
                " · Pengurangan noise " + noise;
            if (!preset && (settings.shadow_protection > 0 || settings.highlight_protection > 0)) {
                applied.textContent += " · Perlindungan bayangan " + number.format(100 * (settings.shadow_protection ?? 0)) + "%" +
                    " · Perlindungan highlight " + number.format(100 * (settings.highlight_protection ?? 0)) + "%";
            }
        }
        applied.hidden = false;
    }

    // Pilih salah satu hasil Auto yang sudah tersedia dan arahkan tautan unduh ke pilihan itu.
    function selectAutoResult(preset) {
        // Hasil sudah tersedia: memilih radio hanya mengganti tautan download, tanpa proses ulang.
        const result = autoResults.find(item => item.preset === preset);
        if (!result) return;
        for (const variant of autoVariants) {
            const selected = variant.preset === preset;
            get(variant.choice).checked = selected;
            get(variant.pane).classList[selected ? "add" : "remove"]("is-selected");
        }
        updateDownload(result, window.claritylab.file, "PhotoFix");
    }

    // Tampilkan hanya pengaturan yang relevan dengan metode pilihan. Kontrol yang tersembunyi tetap
    // menyimpan nilainya.
    function updateControls() {
        // Iterasi hanya untuk RL; Wiener/CLS memakai regularisasi. Nilai kontrol tetap tersimpan.
        const method = get("intensityMethod").value;
        const illumination = method === "lime" || method === "dual";
        const restoration = get("restorationMethod").value;
        const deblur = restoration !== "sharpen";
        get("gammaInput").disabled = method !== "gamma";
        get("gammaField").hidden = illumination;
        get("illuminationGammaField").hidden = !illumination;
        get("illuminationGammaInput").disabled = !illumination;
        get("logHelp").hidden = method !== "log";
        for (const field of ["sharpen", "radius"]) {
            get(field + "Field").hidden = deblur;
            get(field + "Input").disabled = deblur;
        }
        for (const field of ["deblurSigma", "deblurStrength"]) {
            get(field + "Field").hidden = !deblur;
            get(field + "Input").disabled = !deblur;
        }
        for (const [field, visible] of [
            ["deblurIterations", restoration === "richardson-lucy"],
            ["deblurRegularization", restoration === "wiener" || restoration === "cls"]
        ]) {
            get(field + "Field").hidden = !visible;
            get(field + "Input").disabled = !visible;
        }
        get("denoiseStrengthInput").disabled = !get("denoiseEnabled").checked;
        get("postDenoiseInput").disabled = !get("denoiseEnabled").checked;
        get("gammaOutput").textContent = number.format(Number(get("gammaInput").value));
        get("brightnessOutput").textContent = number.format(Number(get("brightnessInput").value));
        get("contrastOutput").textContent = number.format(Number(get("contrastInput").value));
        get("sharpenOutput").textContent = number.format(Number(get("sharpenInput").value));
        get("radiusOutput").textContent = number.format(Number(get("radiusInput").value));
        for (const field of ["illuminationGamma", "deblurSigma", "deblurIterations", "denoiseStrength"]) {
            get(field + "Output").textContent = number.format(Number(get(field + "Input").value));
        }
        get("deblurStrengthOutput").textContent = number.format(Number(get("deblurStrengthInput").value)) + "%";
        for (const field of ["shadowProtection", "highlightProtection"]) {
            get(field + "Output").textContent = number.format(Number(get(field + "Input").value)) + "%";
        }
        get("deblurRegularizationOutput").textContent = coefficientNumber.format(Number(get("deblurRegularizationInput").value));
        get("thresholdOutput").textContent = number.format(Number(get("thresholdInput").value));
    }

    // Navigasi antaralat membersihkan preview tanpa mengatur ulang pilihan pengguna.
    function clearProcessing() {
        clearResult();
        status.dataset.state = "idle";
        status.textContent = "";
    }
    window.claritylab.clearProcessing = clearProcessing;

    // Foto baru mengembalikan semua form ke nilai awal agar pengaturan lama tidak ikut terbawa.
    window.claritylab.resetProcessing = () => {
        clearProcessing();
        form.reset();
        documentForm.reset();
        stencilForm.reset();
        updateControls();
        get("photoFixControls").disabled = !window.claritylab.file;
        get("docuClearControls").disabled = !window.claritylab.file;
        get("stencilControls").disabled = !window.claritylab.file;
    };

    // Jalankan alat dari foto sebelum koreksi sampai hasil siap. Auto menunggu tiga kandidat, sedangkan alat
    // lain menampilkan satu hasil per proses.
    async function applyFix(mode, tool = "PhotoFix") {
        // 1. Ambil foto kerja yang sama seperti pada preview awal. Percobaan berikutnya tidak memakai hasil
        // sebelumnya.
        const file = window.claritylab.file;
        if (!file) return;
        const isDocument = tool === "DocuClear";
        const isStencil = tool === "StencilMaker";
        const isAuto = tool === "PhotoFix" && mode === "auto";
        const extension = tool === "PhotoFix" ? "jpg" : "png";
        const endpoint = {PhotoFix: "/api/photo-fix", DocuClear: "/api/docu-clear", StencilMaker: "/api/stencil-maker"}[tool];
        clearResult();
        const controller = new AbortController();
        activeRequest = controller;
        get("autoFix").disabled = true;
        get("manualFix").disabled = true;
        get("applyDocuClear").disabled = true;
        get("applyStencil").disabled = true;
        status.dataset.state = "loading";
        status.textContent = "Memproses " + tool + "…";
        get("previewStage").setAttribute("aria-busy", "true");
        // Tahan URL hasil sementara sampai seluruh gambar siap. URL ini masih harus dicabut jika proses
        // batal atau gagal.
        const pendingUrls = [];
        let timedOut = false;
        const timeout = setTimeout(() => { timedOut = true; controller.abort(); }, 30000);

        // Siapkan satu permintaan ke server. Setelah respons diterima, pastikan gambar bisa dibuka sebelum
        // menampilkannya.
        async function loadResult(preset) {
            // 2. Masukkan foto dan pengaturan sesuai alat. Auto menambahkan kode preset untuk setiap
            // kandidat.
            const data = new FormData();
            data.append("image", file);
            if (isStencil) {
                data.append("threshold", get("thresholdInput").value);
                data.append("negative", String(get("negativeInput").checked));
            } else {
                data.append("mode", mode);
            }
            if (isAuto) data.append("preset", preset);
            if (isDocument) {
                data.append("denoise", String(get("documentDenoise").checked));
            } else if (!isStencil && mode === "manual") {
                // Baca nilai secara eksplisit, termasuk checkbox noise; backend tetap memvalidasinya.
                data.append("method", get("intensityMethod").value);
                data.append("gamma", get("gammaInput").value);
                data.append("brightness", get("brightnessInput").value);
                data.append("contrast", get("contrastInput").value);
                // Slider perlindungan memakai persen. Bagi 100 karena API menerima angka 0–1.
                data.append("shadow_protection", String(Number(get("shadowProtectionInput").value) / 100));
                data.append("highlight_protection", String(Number(get("highlightProtectionInput").value) / 100));
                data.append("sharpen", get("sharpenInput").value);
                data.append("radius", get("radiusInput").value);
                data.append("stretch", String(get("stretchInput").checked));
                data.append("illumination_gamma", get("illuminationGammaInput").value);
                data.append("restoration", get("restorationMethod").value);
                data.append("deblur_sigma", get("deblurSigmaInput").value);
                data.append("deblur_iterations", get("deblurIterationsInput").value);
                data.append("deblur_strength", String(Number(get("deblurStrengthInput").value) / 100));
                data.append("deblur_regularization", get("deblurRegularizationInput").value);
                data.append("denoise_strength", get("denoiseEnabled").checked ? get("denoiseStrengthInput").value : "0");
                data.append("denoise_post", String(get("denoiseEnabled").checked && get("postDenoiseInput").checked));
            }
            // 3. Kirim permintaan ke Flask. Body respons berisi gambar, sedangkan header berisi pengaturan
            // aktual.
            const response = await fetch(endpoint, {method: "POST", body: data, signal: controller.signal});
            if (!response.ok) {
                let error;
                try { error = await response.json(); } catch { /* The hosting gateway may return an HTML error. */ }
                throw new Error(error?.message || (response.status === 413 ? "Ukuran gambar atau hasil terlalu besar. Perkecil gambar lalu coba lagi." : tool + " gagal. Silakan coba lagi."));
            }
            if (!response.headers.get("Content-Type")?.startsWith(extension === "png" ? "image/png" : "image/jpeg")) throw new Error("Server tidak mengirim hasil " + extension.toUpperCase() + " yang valid. Coba lagi.");
            // Body adalah biner gambar; parameter aktual datang dari header JSON. Keduanya harus dibaca terpisah.
            const settings = JSON.parse(response.headers.get("X-" + tool + "-Settings"));
            const blob = await response.blob();
            // Periksa lagi permintaan mana yang aktif. Respons yang terlanjur selesai masih bisa datang
            // setelah pengguna mengganti foto.
            if (controller !== activeRequest || controller.signal.aborted) return null;
            const url = URL.createObjectURL(blob);
            pendingUrls.push(url);
            const image = new Image();
            image.src = url;
            await image.decode();
            return {url, settings, preset};
        }

        try {
            const presets = isAuto ? autoVariants.map(item => item.preset) : [null];
            // 4. Tunggu semua kandidat siap bersama. Jika satu gagal, proses masuk ke penanganan error.
            const results = await Promise.all(presets.map(loadResult));
            if (controller !== activeRequest || controller.signal.aborted) return;
            // Simpan URL hasil yang sudah siap agar blok finally hanya mencabut URL yang belum dipakai.
            resultUrls = pendingUrls.splice(0);
            get("resultPreview").src = results[0].url;
            get("resultPreview").alt = "Hasil pengolahan " + tool;
            get("afterLabel").textContent = isAuto ? "Sesudah · " + autoVariants[0].label : "Sesudah · " + tool;
            get("previewKind").textContent = isAuto ? "Asli + 3 hasil" : "Asli + " + tool;
            get("afterPane").hidden = false;
            get("previewStage").classList.add("has-result");
            if (isAuto) {
                autoResults = results;
                for (const variant of autoVariants) {
                    get(variant.image).src = results.find(item => item.preset === variant.preset).url;
                    get(variant.pane).hidden = false;
                    get(variant.choice + "Label").hidden = false;
                }
                // Pilih Hasil 1 sebagai pilihan awal. Pengguna tetap bisa membandingkan dan memilih kandidat
                // lain.
                selectAutoResult("balanced");
            } else {
                updateDownload(results[0], file, tool);
            }
            status.dataset.state = "success";
            status.textContent = tool + " selesai.";
            get("previewStage").scrollIntoView({block: "nearest"});
        } catch (error) {
            // Jika satu kandidat gagal, batalkan grup agar preview tidak menampilkan set parsial.
            controller.abort();
            if (controller !== activeRequest) return;
            status.dataset.state = "error";
            status.textContent = timedOut ? "Proses terlalu lama. Coba jalankan " + tool + " lagi." :
                error.name === "TypeError" ? "Tidak dapat terhubung ke server. Periksa koneksi lalu coba lagi." :
                tool + " belum berhasil. " + error.message;
        } finally {
            clearTimeout(timeout);
            // 5. Bersihkan URL sementara yang belum dipakai. Hanya proses aktif yang boleh mengubah kembali
            // tombol Editor.
            pendingUrls.forEach(url => URL.revokeObjectURL(url));
            if (controller === activeRequest) {
                activeRequest = null;
                get("previewStage").setAttribute("aria-busy", "false");
                get("autoFix").disabled = false;
                get("manualFix").disabled = false;
                get("applyDocuClear").disabled = false;
                get("applyStencil").disabled = false;
            }
        }
    }

    // Tombol Auto meminta semua kandidat lewat jalur pengolahan bersama.
    get("autoFix").addEventListener("click", () => applyFix("auto"));
    for (const variant of autoVariants) {
        // Handler pilihan hanya mengambil kandidat siap pakai; abaikan radio yang tidak terpilih.
        get(variant.choice).addEventListener("change", () => {
            if (get(variant.choice).checked) selectAutoResult(variant.preset);
        });
    }
    // Ambil pengaturan Manual saat pengguna menekan Terapkan dan cegah form memuat ulang halaman.
    form.addEventListener("submit", event => { event.preventDefault(); applyFix("manual"); });
    // Perubahan slider membersihkan hasil lama. Proses baru menunggu tombol Terapkan.
    form.addEventListener("input", () => {
        // Slider hanya mengubah pengaturan; pemrosesan menunggu tombol Terapkan Manual Fix.
        clearResult();
        updateControls();
        status.dataset.state = "idle";
        status.textContent = "Pengaturan berubah. Terapkan Manual Fix.";
    });
    // Submit DocuClear memakai pipeline request/preview bersama dengan mode dokumen yang dipilih.
    documentForm.addEventListener("submit", event => {
        event.preventDefault();
        applyFix(get("documentMode").value, "DocuClear");
    });
    // Perubahan dokumen menghapus hasil bersama supaya download tidak menunjuk parameter lama.
    documentForm.addEventListener("input", () => {
        clearResult();
        status.dataset.state = "idle";
        status.textContent = "Pengaturan berubah. Terapkan DocuClear.";
    });
    // StencilMaker mengirim threshold/negative; mode null tidak dipakai oleh endpoint stencil.
    stencilForm.addEventListener("submit", event => {
        event.preventDefault();
        applyFix(null, "StencilMaker");
    });
    // Sinkronkan output threshold dan batalkan hasil lama; pemrosesan menunggu submit pengguna.
    stencilForm.addEventListener("input", () => {
        clearResult();
        updateControls();
        status.dataset.state = "idle";
        status.textContent = "Pengaturan berubah. Buat stencil lagi.";
    });
    // Reset hanya berlaku untuk alat yang dibuka. Pengaturan alat lain tetap bisa dipakai lagi.
    for (const [button, controls] of [
        ["resetFix", form], ["resetDocument", documentForm], ["resetStencil", stencilForm]
    ]) {
        get(button).addEventListener("click", () => {
            clearProcessing();
            controls.reset();
            updateControls();
        });
    }
})();
