// Modul input: validasi file, siapkan foto kerja, lalu buka Editor dan panggil analisis.
"use strict";
(() => {
    const input = document.getElementById("imageInput");
    const error = document.getElementById("uploadError");
    const fileStatus = document.getElementById("fileStatus");
    const maxSourceBytes = 10_000_000;
    const maxUploadBytes = 4 * 1024 * 1024;
    const maxSide = 3072;
    const maxPixels = 2048 ** 2;
    let selection = 0;

    // Satu salinan kerja dipakai oleh preview dan semua request agar perbandingannya memakai piksel yang sama.
    async function prepareImage(file, image) {
        const {naturalWidth: width, naturalHeight: height} = image;
        let scale = Math.min(1, maxSide / Math.max(width, height), Math.sqrt(maxPixels / (width * height)));
        if (scale === 1 && file.size <= maxUploadBytes) return {file, width, height};

        const canvas = document.createElement("canvas");
        const context = canvas.getContext("2d", {alpha: false});
        if (!context) throw new Error("Browser tidak bisa menyiapkan gambar ini.");
        try {
            // Sisakan ruang untuk multipart dan kurangi resolusi lagi hanya jika JPEG masih terlalu besar.
            for (let attempt = 0; attempt < 3; attempt++, scale *= 0.8) {
                canvas.width = Math.max(1, Math.floor(width * scale));
                canvas.height = Math.max(1, Math.floor(height * scale));
                context.fillStyle = "#fff";
                context.fillRect(0, 0, canvas.width, canvas.height);
                context.drawImage(image, 0, 0, canvas.width, canvas.height);
                for (const quality of [0.92, 0.82, 0.7]) {
                    const blob = await new Promise(resolve => canvas.toBlob(resolve, "image/jpeg", quality));
                    if (!blob || blob.type !== "image/jpeg") throw new Error("Gambar tidak dapat dikompres sebagai JPG.");
                    if (blob.size <= maxUploadBytes) {
                        const name = file.name.replace(/\.[^.]+$/, ".jpg");
                        return {file: new File([blob], name, {type: blob.type}), width: canvas.width, height: canvas.height};
                    }
                }
            }
            throw new Error("Gambar masih terlalu besar untuk diproses. Coba gambar lain.");
        } finally {
            canvas.width = canvas.height = 0;
        }
    }

    // Validasi file browser lalu ganti state hanya setelah preview dapat didekode.
    // @param {File|undefined} file Satu JPG/PNG hasil picker atau drop.
    // @returns {Promise<void>} Kesalahan validasi ditampilkan tanpa membuang file aktif.
    // Selection counter menolak decode lama; blob sementara dilepas jika tidak dipakai.
    // Validasi browser membantu pengguna, tetapi backend tetap memvalidasi isi request.
    async function upload(file) {
        if (!file) return;
        const current = ++selection;
        // Nomor pilihan mencegah decode file lama menimpa file yang baru dipilih.
        let url;
        error.hidden = true;
        fileStatus.textContent = "Memeriksa file gambar…";
        try {
            if (!/\.(jpe?g|png)$/i.test(file.name) || (file.type && !["image/jpeg", "image/png"].includes(file.type))) {
                throw new Error("Format gambar harus JPG, JPEG, atau PNG. Silakan pilih file lain.");
            }
            if (!file.size) throw new Error("File gambar kosong. Silakan pilih file lain.");
            if (file.size > maxSourceBytes) throw new Error("Ukuran gambar maksimal 10 MB. Silakan pilih gambar yang lebih kecil.");
            url = URL.createObjectURL(file);
            // Blob URL menunjuk memori browser; belum ada file yang disimpan di server.
            const image = new Image();
            image.src = url;
            try { await image.decode(); }
            catch { throw new Error("File tidak dapat dibaca sebagai gambar. Silakan pilih JPG atau PNG yang valid."); }
            if (current !== selection) return;
            const prepared = await prepareImage(file, image);
            if (current !== selection) return;
            const resized = prepared.file !== file;
            if (resized) {
                const preparedUrl = URL.createObjectURL(prepared.file);
                URL.revokeObjectURL(url);
                url = preparedUrl;
            }
            const state = window.claritylab;
            // Ganti state setelah validasi selesai supaya file gagal tidak menghapus sesi sebelumnya.
            if (state.previewUrl) URL.revokeObjectURL(state.previewUrl);
            state.file = prepared.file;
            state.resetProcessing();
            state.previewUrl = url;
            // Alihkan kepemilikan URL ke state.previewUrl; finally hanya boleh melepas URL lokal yang belum diadopsi.
            url = null;
            const preview = document.getElementById("imagePreview");
            preview.src = state.previewUrl;
            preview.hidden = false;
            document.getElementById("beforePane").hidden = false;
            document.getElementById("emptyPreview").hidden = true;
            document.getElementById("fileName").textContent = file.name;
            document.getElementById("imageDetails").textContent =
                prepared.width + " × " + prepared.height + " px · " +
                new Intl.NumberFormat("id-ID", {maximumFractionDigits: 2}).format(prepared.file.size / 1_000_000) + " MB" +
                (resized ? " · Disesuaikan" : "");
            state.showView("editor", true);
            fileStatus.textContent = "Gambar dibuka di Editor.";
            state.analyze();
        } catch (problem) {
            if (current !== selection) return;
            error.textContent = problem.message;
            error.hidden = false;
            fileStatus.textContent = "";
            error.scrollIntoView({block: "nearest"});
        // Blok ini berjalan juga saat validasi gagal atau decode menjadi usang, sehingga URL percobaan tidak bocor.
        } finally {
            if (url) URL.revokeObjectURL(url);
        }
    }

    // Semua tombol upload membuka picker yang sama; file tetap diproses lewat satu fungsi upload.
    document.querySelectorAll("[data-upload]").forEach(button => {
        button.addEventListener("click", () => input.click());
    });
    // Kosongkan input setelah mengambil File agar pemilihan ulang nama file yang sama tetap memicu change.
    input.addEventListener("change", () => {
        const file = input.files[0];
        input.value = "";
        upload(file);
    });
    document.querySelectorAll(".drop-zone").forEach(zone => {
        // Event drag juga muncul pada anak elemen; depth menjaga highlight zona tidak berkedip saat melintasinya.
        let depth = 0;
        // Dragenter menandai keberadaan drag di dalam zona; preventDefault membantu menerima aksi drop.
        zone.addEventListener("dragenter", event => {
            event.preventDefault();
            depth++;
            zone.classList.add("is-dragging");
        });
        // Dragover perlu dibatalkan agar browser mengizinkan drop, bukan menolak file pada zona.
        zone.addEventListener("dragover", event => event.preventDefault());
        // Hapus penanda setelah keluar dari seluruh kedalaman zona, bukan setiap kali melewati anak elemen.
        zone.addEventListener("dragleave", () => {
            if (--depth <= 0) zone.classList.remove("is-dragging");
        });
        // Drop mengakhiri state drag dan menerima tepat satu File; input yang salah tidak mengganti sesi.
        zone.addEventListener("drop", event => {
            event.preventDefault();
            depth = 0;
            zone.classList.remove("is-dragging");
            if (event.dataTransfer.files.length !== 1) {
                error.textContent = "Pilih satu gambar dalam satu waktu.";
                error.hidden = false;
                return;
            }
            upload(event.dataTransfer.files[0]);
        });
    });
    // Cegah browser membuka file sebagai halaman baru jika dijatuhkan di luar area upload.
    window.addEventListener("dragover", event => event.preventDefault());
    window.addEventListener("drop", event => event.preventDefault());
})();
