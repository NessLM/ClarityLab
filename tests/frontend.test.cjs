"use strict";
const {test} = require("node:test");
const assert = require("node:assert/strict");
const vm = require("node:vm");
const fs = require("node:fs");

// Siapkan pengujian frontend dengan elemen halaman, jaringan, dan decoder gambar tiruan. Skenario di bawah
// menguji koordinasi JavaScript tanpa menjalankan server atau browser.
function app(path = "/") {
    const nodes = new Map();
    // Buat elemen tiruan dengan properti yang dibaca aplikasi. Simpan handler agar tes bisa memicu klik atau
    // perubahan input.
    function element() {
        return {
            hidden: false, dataset: {}, textContent: "", value: "", files: [], children: [], events: {}, attributes: {},
            classList: {add() {}, remove() {}},
            // Simpan handler agar test dapat memicunya langsung; tidak meniru bubbling/capture DOM.
            addEventListener(type, handler) {this.events[type] = handler;},
            setAttribute(key, value) {this.attributes[key] = value;},
            removeAttribute(key) {delete this.attributes[key];},
            append(...children) {this.children.push(...children);},
            replaceChildren() {this.children = [];},
            // Stub ini sengaja kosong: pemanggilan tidak membuktikan fokus atau posisi scroll benar secara visual.
            focus() {}, scrollIntoView() {},
            // Tiru default form Manual secara eksplisit; harus diselaraskan jika nilai awal template berubah.
            reset() {
                get("intensityMethod").value = "gamma";
                get("gammaInput").value = "1";
                get("brightnessInput").value = "0";
                get("contrastInput").value = "0";
                get("shadowProtectionInput").value = "0";
                get("highlightProtectionInput").value = "0";
                get("sharpenInput").value = "0";
                get("radiusInput").value = "2";
                get("stretchInput").checked = false;
                get("illuminationGammaInput").value = "0.7";
                get("restorationMethod").value = "sharpen";
                get("deblurSigmaInput").value = "1.5";
                get("deblurIterationsInput").value = "12";
                get("deblurStrengthInput").value = "85";
                get("deblurRegularizationInput").value = "0.005";
                get("denoiseEnabled").checked = false;
                get("denoiseStrengthInput").value = "1.25";
                get("postDenoiseInput").checked = true;
            }
        };
    }
    // Simpan elemen per ID agar modul yang berbeda melihat keadaan elemen yang sama.
    const get = id => {if (!nodes.has(id)) nodes.set(id, element()); return nodes.get(id);};
    const navigation = ["home", "photofix", "docuclear", "stencilmaker"]
        .map(view => Object.assign(element(), {dataset: {view}}));
    const uploads = [element()];
    const zones = [element()];
    // requests merekam Promise yang belum diselesaikan, revoked merekam pelepasan URL, windowEvents menyimpan handler.
    const requests = [], revoked = [], windowEvents = {};
    const context = {
        console, Intl, AbortController, setTimeout, clearTimeout,
        location: {pathname: path},
        history: {pushState(state, title, path) {context.location.pathname = path;}},
        document: {
            getElementById: get, querySelector: get,
            createElement(tag) {
                if (tag !== "canvas") return element();
                return {
                    getContext: () => ({fillRect() {}, drawImage() {}}),
                    toBlob(callback) {callback({size: 3600000, width: this.width, height: this.height, type: "image/jpeg"});}
                };
            },
            // Kembalikan kumpulan fixture sesuai selector yang dipakai aplikasi; ini bukan mesin selector CSS umum.
            querySelectorAll(selector) {
                return selector === "[data-upload]" ? uploads : selector === ".drop-zone" ? zones : navigation;
            }
        },
        // URL hanya string deterministik berbasis nama; pencabutan direkam agar pengelolaan hasil bisa diperiksa.
        URL: {createObjectURL: file => "blob:" + file.name, revokeObjectURL: url => revoked.push(url)},
        // Image tiruan memicu decode gagal/dimensi besar berdasarkan nama fixture, tanpa membaca piksel nyata.
        Image: class {naturalWidth = 100; naturalHeight = 80; async decode() {if (this.src.includes("corrupt")) throw Error(); if (this.src.includes("wide")) {this.naturalWidth = 4032; this.naturalHeight = 3024;}}},
        File: class {constructor([blob], name, {type}) {Object.assign(this, blob, {name, type});}},
        // FormData menyimpan pasangan kunci/nilai agar payload diperiksa; tidak membentuk byte multipart nyata.
        FormData: class {values = {}; append(key, value) {this.values[key] = value;}},
        // Tahan respons fetch sampai tes menentukan kapan dan dalam urutan apa server seolah membalas.
        fetch(url, options) {
            return new Promise((resolve, reject) => {
                requests.push({url, options, resolve, reject});
                options.signal?.addEventListener("abort", () => reject(Object.assign(new Error("Aborted"), {name: "AbortError"})));
            });
        },
        scrollTo() {}, addEventListener(type, handler) {windowEvents[type] = handler;}
    };
    // Script browser membaca window/global; alias ini membuat keduanya menunjuk konteks sandbox yang sama.
    context.window = context;
    // Jalankan script frontend dalam sandbox Node dengan objek browser tiruan untuk memeriksa alur/state.
    vm.createContext(context);
    for (const name of ["editor", "quality", "photo-fix", "upload"]) vm.runInContext(fs.readFileSync("public/js/" + name + ".js", "utf8"), context);
    // Tiru pemilihan file, lalu tunggu satu giliran event loop. Respons analisis masih perlu diberikan oleh
    // tes.
    async function upload(name = "photo.png", size = 100, type = "image/png") {
        get("imageInput").files = [{name, size, type}];
        get("imageInput").events.change();
        await new Promise(setImmediate);
    }
    // Balas request analisis yang dipilih dengan JSON buatan agar tes bisa melihat angka dan rekomendasi di
    // panel.
    const success = (index, value = 40) => requests[index].resolve({
        ok: true, json: async () => ({
            status: "success", quality: {
                brightness: {value, status: "Terlalu Gelap"},
                contrast: {value: 0, status: "Kontras Rendah"},
                sharpness: {value: 0, status: "Berpotensi Buram"}
            }, recommendations: [{tool: "PhotoFix", method: "Gamma Correction", message: "<img src=x onerror=alert(1)>"}]
        })
    });
    // Balas permintaan PhotoFix dengan metadata dan gambar tiruan agar tes bisa memeriksa preview dan
    // unduhan.
    const photoSuccess = (index, settings = {mode: "auto", method: "gamma", gamma: 2, stretch: false, sharpen: 0.4, radius: 1.3, denoise: false}) => requests[index].resolve({
        ok: true,
        headers: {get: key => key === "Content-Type" ? "image/jpeg" : JSON.stringify({
            ...settings, ...(settings.mode === "auto" ? {preset: requests[index].options.body.values.preset} : {})
        })},
        blob: async () => ({name: "result-" + index + ".jpg"})
    });
    // Selesaikan tiga respons Auto sebagai satu set. Nama metode pada hasil ini adalah data tes untuk
    // memeriksa tampilan.
    const autoSuccess = start => {
        for (let index = start; index < start + 3; index++) {
            const method = ["gamma", "lime", "dual"][index - start];
            photoSuccess(index, {mode: "auto", method, gamma: method === "gamma" ? 2 : 1, stretch: false, sharpen: 0.4, radius: 1.3, denoise: true, denoise_post: true});
        }
    };
    return {context, get, requests, revoked, upload, success, photoSuccess, autoSuccess, windowEvents, navigation};
}

// Unggah dari alamat alat, lalu pastikan navbar dan riwayat memakai file kerja yang sama.
test("tool routes share the uploaded photo and cancel results when switching tools", async () => {
    const a = app("/photofix");
    assert.equal(a.get("photofixPanel").hidden, false);
    assert.equal(a.get("docuclearPanel").hidden, true);
    await a.upload();
    assert.equal(a.context.location.pathname, "/photofix");
    const file = a.context.claritylab.file;
    a.success(0);
    await new Promise(setImmediate);
    a.get("brightnessInput").value = "35";
    a.get("autoFix").events.click();
    a.navigation.find(link => link.dataset.view === "docuclear").events.click({button: 0, preventDefault() {}});
    assert.equal(a.context.location.pathname, "/docuclear");
    assert.equal(a.get("docuclearPanel").hidden, false);
    assert.equal(a.get("photofixPanel").hidden, true);
    assert.equal(a.get("analysisPanel").hidden, false);
    assert.equal(a.get("qualityReport").hidden, false);
    assert.equal(a.get("brightnessValue").textContent, "40");
    assert.equal(a.requests.filter(request => request.url === "/api/quality").length, 1);
    assert.equal(a.get("downloadResult").hidden, true);
    assert.ok(a.requests.slice(1).every(request => request.options.signal.aborted));
    assert.equal(a.context.claritylab.file, file);
    assert.equal(a.get("imagePreview").src, "blob:photo.png");
    a.get("docuClearForm").events.submit({preventDefault() {}});
    assert.equal(a.requests.at(-1).options.body.values.image, file);
    a.context.location.pathname = "/photofix";
    a.windowEvents.popstate();
    assert.equal(a.get("photofixPanel").hidden, false);
    assert.equal(a.get("brightnessInput").value, "35");
    assert.equal(a.context.claritylab.file, file);
    await new Promise(setImmediate);
});

// Periksa alur memilih foto, membaca analisis, pindah halaman, dan memilih ulang foto yang sama.
test("upload, preview, analysis, navigation, refresh and same-file reselect", async () => {
    const a = app();
    assert.equal(a.get("editorView").hidden, true);
    await a.upload();
    assert.equal(a.context.location.pathname, "/editor");
    assert.equal(a.get("imagePreview").src, "blob:photo.png");
    assert.equal(a.requests[0].url, "/api/quality");
    assert.equal(a.get("uploadStatus").dataset.state, "loading");
    a.success(0);
    await new Promise(setImmediate);
    assert.equal(a.get("qualityReport").hidden, false);
    assert.equal(a.get("brightnessValue").textContent, "40");
    assert.equal(a.get("recommendationList").children[0].children[1].textContent, "<img src=x onerror=alert(1)>");
    a.context.claritylab.showView("home", true);
    assert.equal(a.context.claritylab.file.name, "photo.png");
    a.context.location.pathname = "/editor";
    a.windowEvents.popstate();
    assert.equal(a.get("editorView").hidden, false);
    assert.equal(a.requests.length, 1);
    await a.upload();
    assert.deepEqual(a.revoked, ["blob:photo.png"]);
    assert.equal(a.get("imageInput").value, "");
    a.success(1);
    await new Promise(setImmediate);
    assert.equal(app().context.claritylab.file, null);
});

// Pastikan upload yang ditolak tidak mengganti foto aktif atau menghubungi API.
test("invalid files preserve the current image and do not reach the API", async () => {
    const a = app();
    await a.upload();
    a.success(0);
    await new Promise(setImmediate);
    for (const [name, size, type] of [
        ["bad.gif", 100, "image/gif"], ["large.png", 10000001, "image/png"],
        ["empty.png", 0, "image/png"], ["corrupt.png", 100, "image/png"]
    ]) {
        await a.upload(name, size, type);
        assert.equal(a.get("uploadError").hidden, false, name);
        assert.equal(a.context.claritylab.file.name, "photo.png");
    }
    assert.equal(a.requests.length, 1);
    assert.ok(a.revoked.includes("blob:corrupt.png"));
});

// Pastikan foto kamera besar disiapkan sebagai satu salinan untuk preview, analisis, dan tiga hasil Auto.
test("large camera photos are prepared within the shared API budget", async () => {
    const a = app();
    // 1. Pilih foto kamera 9 MB agar jalur kompresi dan perubahan resolusi ikut dipakai.
    await a.upload("wide.png", 9000000);
    assert.equal(a.requests.length, 1);
    // 2. Periksa bahwa analisis menerima salinan JPG yang memenuhi batas API dan cocok dengan preview.
    const file = a.requests[0].options.body.values.image;
    assert.equal(file.name, "wide.jpg");
    assert.ok(file.size <= 4 * 1024 * 1024);
    assert.ok(file.width > 2048 && file.width <= 3072);
    assert.ok(file.width * file.height <= 2048 ** 2);
    assert.equal(a.get("fileName").textContent, "wide.png");
    assert.equal(a.get("imagePreview").src, "blob:wide.jpg");
    assert.ok(a.revoked.includes("blob:wide.png"));
    a.success(0);
    a.get("autoFix").events.click();
    assert.equal(a.requests.length, 4);
    // 3. Pastikan semua kandidat Auto menerima foto kerja yang sama dengan analisis.
    for (const request of a.requests.slice(1)) assert.equal(request.options.body.values.image, file);
    a.autoSuccess(1);
    await new Promise(setImmediate);
});

// Balas request lama setelah foto diganti untuk memastikan laporan baru tetap tampil.
test("new image cancels older analysis; late response cannot overwrite new report", async () => {
    const a = app();
    await a.upload("first.png");
    await a.upload("second.png");
    assert.equal(a.requests[0].options.signal.aborted, true);
    a.success(1, 90);
    await new Promise(setImmediate);
    a.success(0, 20);
    await new Promise(setImmediate);
    assert.equal(a.get("brightnessValue").textContent, "90");
});

// Simulasikan gangguan jaringan dan respons yang bukan JSON. Pengguna harus bisa mencoba lagi dengan foto
// yang sama.
test("network and non-JSON errors provide retry without losing the image", async () => {
    const a = app();
    await a.upload();
    a.requests[0].reject(new TypeError("Failed to fetch"));
    await new Promise(setImmediate);
    assert.equal(a.get("retryAnalysis").hidden, false);
    assert.equal(a.get("qualityReport").hidden, true);
    a.get("retryAnalysis").events.click();
    a.requests[1].resolve({status: 413, json: async () => {throw Error();}});
    await new Promise(setImmediate);
    assert.match(a.get("uploadStatus").textContent, /terlalu besar/i);
    a.get("retryAnalysis").events.click();
    a.success(2);
    await new Promise(setImmediate);
    assert.equal(a.get("uploadStatus").dataset.state, "success");
    assert.equal(a.get(".analysis-panel").attributes["aria-busy"], "false");
});

// Bandingkan alur Auto dan Manual. Keduanya memakai foto sebelum koreksi dan mengunduh gambar yang sudah
// ditampilkan.
test("PhotoFix auto and manual use original; preview and download share the result", async () => {
    const a = app();
    await a.upload(); a.success(0);
    await new Promise(setImmediate);
    a.get("autoFix").events.click();
    assert.equal(a.requests[1].url, "/api/photo-fix");
    assert.equal(a.requests[1].options.body.values.mode, "auto");
    assert.equal(a.requests.length, 4);
    assert.deepEqual(a.requests.slice(1).map(request => request.options.body.values.preset), ["balanced", "smooth", "detail"]);
    for (const request of a.requests.slice(1)) assert.equal(request.options.body.values.image, a.context.claritylab.file);
    a.autoSuccess(1);
    await new Promise(setImmediate);
    assert.equal(a.get("afterPane").hidden, false);
    assert.equal(a.get("resultPreview").src, a.get("downloadResult").href);
    assert.equal(a.get("downloadResult").download, "photo-photofix-balanced.jpg");
    assert.equal(a.get("smoothPane").hidden, false);
    assert.equal(a.get("detailPane").hidden, false);
    assert.equal(a.get("chooseBalanced").checked, true);
    a.get("chooseSmooth").checked = true;
    a.get("chooseSmooth").events.change();
    assert.equal(a.get("chooseBalanced").checked, false);
    assert.equal(a.get("downloadResult").href, a.get("smoothPreview").src);
    assert.equal(a.get("downloadResult").download, "photo-photofix-smooth.jpg");
    assert.equal(a.requests.length, 4);
    assert.match(a.get("appliedSettings").textContent, /Auto Fix · Hasil 2/);
    assert.match(a.get("appliedSettings").textContent, /LIME/);
    a.get("chooseDetail").checked = true;
    a.get("chooseDetail").events.change();
    assert.match(a.get("appliedSettings").textContent, /DUAL/);
    assert.equal(a.get("downloadResult").href, a.get("detailPreview").src);
    assert.equal(a.get("imagePreview").src, "blob:photo.png");
    a.get("gammaInput").value = "1.5";
    a.get("brightnessInput").value = "-20";
    a.get("contrastInput").value = "30";
    a.get("sharpenInput").value = "3";
    a.get("radiusInput").value = "2.5";
    a.get("stretchInput").checked = true;
    a.get("manualFixForm").events.input();
    assert.equal(a.get("brightnessOutput").textContent, "-20");
    assert.equal(a.get("contrastOutput").textContent, "30");
    assert.equal(a.get("radiusOutput").textContent, "2,5");
    assert.equal(a.get("downloadResult").hidden, true);
    a.get("manualFixForm").events.submit({preventDefault() {}});
    const values = a.requests[4].options.body.values;
    assert.equal(values.image, a.context.claritylab.file);
    assert.equal(values.mode, "manual");
    assert.equal(values.gamma, "1.5");
    assert.equal(values.brightness, "-20");
    assert.equal(values.contrast, "30");
    assert.equal(values.sharpen, "3");
    assert.equal(values.radius, "2.5");
    assert.equal(values.stretch, "true");
    a.photoSuccess(4, {mode: "manual", method: "gamma", gamma: 1.5, stretch: true, brightness: -20, contrast: 30, sharpen: 3, radius: 2.5});
    await new Promise(setImmediate);
    assert.match(a.get("appliedSettings").textContent, /Radius 2,5 px · Kecerahan -20 · Kontras 30/);
    assert.equal(a.get("resultPreview").src, a.get("downloadResult").href);
    assert.equal(a.get("downloadResult").download, "photo-photofix.jpg");
    assert.equal(a.get("smoothPane").hidden, true);
    assert.equal(a.get("detailPane").hidden, true);
    assert.equal(a.get("chooseBalancedLabel").hidden, true);
    a.get("resetFix").events.click();
    assert.equal(a.get("gammaInput").value, "1");
    assert.equal(a.get("brightnessInput").value, "0");
    assert.equal(a.get("contrastInput").value, "0");
    assert.equal(a.get("sharpenInput").value, "0");
    assert.equal(a.get("radiusInput").value, "2");
    assert.equal(a.get("afterPane").hidden, true);
    for (const index of [1, 2, 3, 4]) assert.ok(a.revoked.includes("blob:result-" + index + ".jpg"));
});

// Ganti foto atau kontrol ketika proses berjalan. Respons lama tidak boleh memunculkan kembali hasil yang
// sudah disembunyikan.
test("replacing image or changing controls cancels PhotoFix and rejects stale results", async () => {
    const a = app();
    await a.upload(); a.success(0);
    a.get("autoFix").events.click();
    await a.upload("new.png"); a.success(4);
    for (const request of a.requests.slice(1, 4)) assert.equal(request.options.signal.aborted, true);
    a.autoSuccess(1);
    await new Promise(setImmediate);
    assert.equal(a.get("afterPane").hidden, true);
    assert.equal(a.get("downloadResult").hidden, true);
    a.get("autoFix").events.click();
    a.get("intensityMethod").value = "log";
    a.get("manualFixForm").events.input();
    assert.equal(a.get("gammaInput").disabled, true);
    for (const request of a.requests.slice(5, 8)) assert.equal(request.options.signal.aborted, true);
    a.autoSuccess(5);
    await new Promise(setImmediate);
    assert.equal(a.get("afterPane").hidden, true);
});

// Periksa bahwa kegagalan tidak menyediakan tautan unduh dan tombol bisa dipakai lagi.
test("PhotoFix errors allow retry and never expose a failed download", async () => {
    const a = app();
    await a.upload(); a.success(0);
    a.get("autoFix").events.click();
    a.requests[1].reject(new TypeError("Failed to fetch"));
    await new Promise(setImmediate);
    assert.equal(a.get("photoFixStatus").dataset.state, "error");
    assert.equal(a.get("autoFix").disabled, false);
    assert.equal(a.get("downloadResult").hidden, true);
    a.get("autoFix").events.click();
    a.requests[4].resolve({ok: false, status: 413, json: async () => {throw Error();}});
    await new Promise(setImmediate);
    assert.match(a.get("photoFixStatus").textContent, /terlalu besar/);
    a.get("autoFix").events.click(); a.autoSuccess(7);
    await new Promise(setImmediate);
    assert.equal(a.get("photoFixStatus").dataset.state, "success");
});

// Gagalkan satu kandidat Auto untuk memeriksa pembatalan grup dan pelepasan URL sementara.
test("one failed Auto Fix alternative cancels the group and releases completed blobs", async () => {
    const a = app();
    await a.upload(); a.success(0);
    a.get("autoFix").events.click();
    a.photoSuccess(1);
    await new Promise(setImmediate);
    assert.equal(a.get("afterPane").hidden, true);
    assert.equal(a.get("downloadResult").hidden, true);
    a.requests[2].reject(new TypeError("Failed to fetch"));
    await new Promise(setImmediate);
    assert.equal(a.get("photoFixStatus").dataset.state, "error");
    assert.equal(a.requests[3].options.signal.aborted, true);
    assert.ok(a.revoked.includes("blob:result-1.jpg"));
    assert.equal(a.get("previewStage").attributes["aria-busy"], "false");
    assert.equal(a.get("smoothPane").hidden, true);
    assert.equal(a.get("detailPane").hidden, true);
});

// Pastikan ringkasan metode dan tautan unduh mengikuti kandidat yang benar-benar dipilih.
test("restoration summary follows three different methods and the selected download", async () => {
    const a = app();
    await a.upload(); a.success(0);
    a.get("autoFix").events.click();
    for (const [index, method] of ["richardson-lucy", "wiener", "cls"].entries()) {
        a.photoSuccess(index + 1, {
            mode: "auto", method: "gamma", gamma: 1, stretch: false, sharpen: 0, radius: 0,
            denoise: false, deblur: {method, psf: "gaussian", sigma: 1.5,
                ...(method === "richardson-lucy" ? {iterations: 12} : {regularization: 0.005})}
        });
    }
    await new Promise(setImmediate);
    assert.match(a.get("appliedSettings").textContent, /Richardson–Lucy · Blur σ 1,5 px · Iterasi 12/);
    assert.doesNotMatch(a.get("appliedSettings").textContent, /Sharpening/);
    a.get("chooseSmooth").checked = true;
    a.get("chooseSmooth").events.change();
    assert.match(a.get("appliedSettings").textContent, /Wiener · Blur σ 1,5 px · Regularisasi 0,005/);
    assert.doesNotMatch(a.get("appliedSettings").textContent, /Iterasi/);
    a.get("chooseDetail").checked = true;
    a.get("chooseDetail").events.change();
    assert.match(a.get("appliedSettings").textContent, /CLS \(Tikhonov\) · Blur σ 1,5 px · Regularisasi 0,005/);
    assert.equal(a.get("downloadResult").href, a.get("detailPreview").src);
    assert.equal(a.requests.length, 4);
});

// Periksa kontrol yang muncul untuk metode berbeda dan pastikan reset mengembalikan preview ke dua kolom
// saat Manual dijalankan lagi.
test("Manual Fix exposes illumination, restoration, noise settings and resets to two panes", async () => {
    const a = app();
    await a.upload(); a.success(0);
    a.get("intensityMethod").value = "lime";
    a.get("illuminationGammaInput").value = "0.65";
    a.get("restorationMethod").value = "richardson-lucy";
    a.get("deblurSigmaInput").value = "1.8";
    a.get("deblurIterationsInput").value = "16";
    a.get("deblurStrengthInput").value = "70";
    a.get("denoiseEnabled").checked = true;
    a.get("manualFixForm").events.input();
    assert.equal(a.get("gammaField").hidden, true);
    assert.equal(a.get("illuminationGammaField").hidden, false);
    assert.equal(a.get("sharpenField").hidden, true);
    assert.equal(a.get("deblurSigmaInput").disabled, false);
    assert.equal(a.get("denoiseStrengthInput").disabled, false);
    a.get("manualFixForm").events.submit({preventDefault() {}});
    const values = a.requests[1].options.body.values;
    assert.equal(values.method, "lime");
    assert.equal(values.illumination_gamma, "0.65");
    assert.equal(values.restoration, "richardson-lucy");
    assert.equal(values.deblur_sigma, "1.8");
    assert.equal(values.deblur_iterations, "16");
    assert.equal(values.deblur_strength, "0.7");
    assert.equal(values.denoise_strength, "1.25");
    assert.equal(values.denoise_post, "true");
    a.photoSuccess(1, {mode: "manual", method: "lime", illumination_gamma: 0.65, gamma: 1, brightness: 0, contrast: 0, stretch: false, sharpen: 0, radius: 0,
        restoration: "richardson-lucy", deblur: {method: "richardson-lucy", sigma: 1.8, iterations: 16, strength: 0.7}, denoise: true, denoise_strength: 1.25});
    await new Promise(setImmediate);
    assert.match(a.get("appliedSettings").textContent, /LIME · Gamma iluminasi 0,65/);
    assert.match(a.get("appliedSettings").textContent, /Kekuatan 70%/);
    assert.equal(a.get("smoothPane").hidden, true);
    assert.equal(a.get("detailPane").hidden, true);
    assert.equal(a.get("downloadResult").href, a.get("resultPreview").src);
    a.get("resetFix").events.click();
    assert.equal(a.get("restorationMethod").value, "sharpen");
    assert.equal(a.get("deblurSigmaInput").disabled, true);
    assert.equal(a.get("illuminationGammaField").hidden, true);
    assert.equal(a.get("denoiseEnabled").checked, false);
    assert.equal(a.get("denoiseStrengthInput").disabled, true);
});

// Periksa bahwa kedua persentase proteksi dikirim terpisah dalam skala 0–1 dan kembali ke nol saat reset.
test("Manual Fix sends independent shadow/highlight protection and resets both to zero", async () => {
    const a = app();
    await a.upload(); a.success(0);
    a.get("shadowProtectionInput").value = "50";
    a.get("highlightProtectionInput").value = "75";
    a.get("gammaInput").value = "2";
    a.get("manualFixForm").events.input();
    assert.equal(a.get("shadowProtectionOutput").textContent, "50%");
    assert.equal(a.get("highlightProtectionOutput").textContent, "75%");
    a.get("manualFixForm").events.submit({preventDefault() {}});
    assert.equal(a.requests[1].options.body.values.shadow_protection, "0.5");
    assert.equal(a.requests[1].options.body.values.highlight_protection, "0.75");
    a.photoSuccess(1, {mode: "manual", method: "gamma", gamma: 2, brightness: 0, contrast: 0,
        stretch: false, sharpen: 0, radius: 2, shadow_protection: 0.5, highlight_protection: 0.75, denoise: false});
    await new Promise(setImmediate);
    assert.match(a.get("appliedSettings").textContent, /Perlindungan bayangan 50% · Perlindungan highlight 75%/);
    assert.equal(a.get("smoothPane").hidden, true);
    assert.equal(a.get("detailPane").hidden, true);
    assert.equal(a.get("downloadResult").href, a.get("resultPreview").src);
    a.get("resetFix").events.click();
    assert.equal(a.get("shadowProtectionInput").value, "0");
    assert.equal(a.get("highlightProtectionInput").value, "0");
    assert.equal(a.get("shadowProtectionOutput").textContent, "0%");
    assert.equal(a.get("highlightProtectionOutput").textContent, "0%");
    a.get("manualFixForm").events.submit({preventDefault() {}});
    assert.equal(a.requests[2].options.body.values.shadow_protection, "0");
    assert.equal(a.requests[2].options.body.values.highlight_protection, "0");
    a.photoSuccess(2, {mode: "manual", method: "gamma", gamma: 1, brightness: 0, contrast: 0,
        stretch: false, sharpen: 0, radius: 2, shadow_protection: 0, highlight_protection: 0, denoise: false});
    await new Promise(setImmediate);
    assert.doesNotMatch(a.get("appliedSettings").textContent, /Perlindungan/);
});

// Periksa bahwa Wiener dan CLS mengirim regularisasi dan menyembunyikan pengaturan iterasi Richardson–Lucy.
test("Manual Fix frequency controls send regularization and hide RL iterations", async () => {
    const a = app();
    await a.upload(); a.success(0);
    for (const method of ["wiener", "cls"]) {
        a.get("restorationMethod").value = method;
        a.get("deblurRegularizationInput").value = "0.012";
        a.get("manualFixForm").events.input();
        assert.equal(a.get("deblurIterationsField").hidden, true);
        assert.equal(a.get("deblurIterationsInput").disabled, true);
        assert.equal(a.get("deblurRegularizationField").hidden, false);
        assert.equal(a.get("deblurRegularizationInput").disabled, false);
        assert.equal(a.get("deblurRegularizationOutput").textContent, "0,012");
        assert.equal(a.get("sharpenField").hidden, true);
        a.get("manualFixForm").events.submit({preventDefault() {}});
        const index = a.requests.length - 1;
        assert.equal(a.requests[index].options.body.values.restoration, method);
        assert.equal(a.requests[index].options.body.values.deblur_regularization, "0.012");
        a.photoSuccess(index, {mode: "manual", method: "gamma", gamma: 1, brightness: 0, contrast: 0,
            stretch: false, sharpen: 0, radius: 0, restoration: method,
            deblur: {method, sigma: 1.5, regularization: 0.012, strength: 0.85}, denoise: false});
        await new Promise(setImmediate);
        assert.match(a.get("appliedSettings").textContent, /Regularisasi 0,012/);
        assert.doesNotMatch(a.get("appliedSettings").textContent, /Iterasi|undefined/);
        assert.equal(a.get("smoothPane").hidden, true);
        assert.equal(a.get("downloadResult").href, a.get("resultPreview").src);
    }
    a.get("resetFix").events.click();
    assert.equal(a.get("deblurRegularizationInput").value, "0.005");
    assert.equal(a.get("deblurRegularizationInput").disabled, true);
    assert.equal(a.get("deblurRegularizationField").hidden, true);
});

// Jalankan DocuClear atau StencilMaker setelah Auto Fix dan pastikan preview mengganti hasil lama dengan
// satu PNG.
test("DocuClear and StencilMaker replace all Auto Fix alternatives with one PNG result", async () => {
    const a = app();
    await a.upload(); a.success(0);
    a.get("autoFix").events.click(); a.autoSuccess(1);
    await new Promise(setImmediate);
    a.get("documentMode").value = "binary";
    const cases = [
        {form: "docuClearForm", endpoint: "/api/docu-clear", name: "docuclear", settings: {mode: "binary", denoise: false}},
        {form: "stencilForm", endpoint: "/api/stencil-maker", name: "stencilmaker", settings: {threshold: 128, negative: false}}
    ];
    for (const [index, item] of cases.entries()) {
        a.get(item.form).events.submit({preventDefault() {}});
        const request = a.requests[4 + index];
        assert.equal(request.url, item.endpoint);
        request.resolve({
            ok: true,
            headers: {get: key => key === "Content-Type" ? "image/png" : JSON.stringify(item.settings)},
            blob: async () => ({name: item.name + ".png"})
        });
        await new Promise(setImmediate);
        assert.equal(a.get("afterPane").hidden, false);
        assert.equal(a.get("smoothPane").hidden, true);
        assert.equal(a.get("detailPane").hidden, true);
        assert.equal(a.get("chooseBalancedLabel").hidden, true);
        assert.equal(a.get("resultPreview").src, a.get("downloadResult").href);
        assert.equal(a.get("downloadResult").download, "photo-" + item.name + ".png");
    }
});
