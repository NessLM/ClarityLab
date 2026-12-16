// Alur upload: pilih gambar, siapkan foto kerja, tampilkan preview, lalu minta analisis.
"use strict";
(() => {
    const input = document.getElementById("imageInput");
    const error = document.getElementById("uploadError");
    const fileStatus = document.getElementById("fileStatus");
    // Browser menerima sampai 10 MB. Salinan ke API dibatasi 4 MiB agar ada ruang untuk data multipart.
    const maxSourceBytes = 10_000_000;
    const maxUploadBytes = 4 * 1024 * 1024;
    const maxSide = 3072;
    const maxPixels = 2048 ** 2;
    let selection = 0;

    // Gunakan file asli jika muat. Jika perlu disesuaikan, satu salinan dipakai bersama untuk preview,
    // analisis, dan pengolahan.
    async function prepareImage(file, image) {
        const {naturalWidth: width, naturalHeight: height} = image;
        // Pilih skala terkecil yang memenuhi batas sisi dan jumlah piksel. Rasio lebar dan tinggi foto tetap
        // dijaga.
        let scale = Math.min(1, maxSide / Math.max(width, height), Math.sqrt(maxPixels / (width * height)));
        if (scale === 1 && file.size <= maxUploadBytes) return {file, width, height};

        const canvas = document.createElement("canvas");
        const context = canvas.getContext("2d", {alpha: false});
        if (!context) throw new Error("Browser tidak bisa menyiapkan gambar ini.");
        try {
            // Turunkan kualitas JPEG terlebih dahulu. Kecilkan ukuran gambar lagi hanya jika hasilnya masih
            // melewati batas.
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

    // Ganti foto yang sedang dibuka setelah foto baru selesai diperiksa. Kalau gagal, beri pesan dan biarkan
    // sesi lama tersedia.
    async function upload(file) {
        if (!file) return;
        const current = ++selection;
        // Nomor pilihan membedakan foto terbaru dari foto yang masih selesai dibaca di latar.
        let url;
        error.hidden = true;
        fileStatus.textContent = "Memeriksa file gambar…";
        try {
            // 1. Periksa format dan ukuran sebelum mencoba membuka gambar.
            if (!/\.(jpe?g|png)$/i.test(file.name) || (file.type && !["image/jpeg", "image/png"].includes(file.type))) {
                throw new Error("Format gambar harus JPG, JPEG, atau PNG. Silakan pilih file lain.");
            }
            if (!file.size) throw new Error("File gambar kosong. Silakan pilih file lain.");
            if (file.size > maxSourceBytes) throw new Error("Ukuran gambar maksimal 10 MB. Silakan pilih gambar yang lebih kecil.");
            url = URL.createObjectURL(file);
            // 2. Buka gambar dari URL sementara di browser untuk memeriksa isi dan membaca dimensinya.
            const image = new Image();
            image.src = url;
            try { await image.decode(); }
            catch { throw new Error("File tidak dapat dibaca sebagai gambar. Silakan pilih JPG atau PNG yang valid."); }
            if (current !== selection) return;
            // 3. Siapkan foto kerja. Cek lagi nomor pilihan setelah menunggu agar foto lama tidak mengambil
            // alih preview.
            const prepared = await prepareImage(file, image);
            if (current !== selection) return;
            const resized = prepared.file !== file;
            if (resized) {
                const preparedUrl = URL.createObjectURL(prepared.file);
                URL.revokeObjectURL(url);
                url = preparedUrl;
            }
            const state = window.claritylab;
            // 4. Ganti foto dan bersihkan hasil alat sebelumnya. Tahap ini baru dijalankan setelah foto
            // kerja siap.
            if (state.previewUrl) URL.revokeObjectURL(state.previewUrl);
            state.file = prepared.file;
            state.resetProcessing();
            state.previewUrl = url;
            // Alamat preview sekarang disimpan di Editor. Kosongkan variabel lokal agar blok finally tidak
            // mencabut alamat yang masih dipakai.
            url = null;
            const preview = document.getElementById("imagePreview");
            preview.src = state.previewUrl;
            preview.hidden = false;
            document.getElementById("beforePane").hidden = false;
            document.getElementById("emptyPreview").hidden = true;
            document.getElementById("workspaceActions").hidden = false;
            document.getElementById("fileName").textContent = file.name;
            document.getElementById("imageDetails").textContent =
                prepared.width + " × " + prepared.height + " px · " +
                new Intl.NumberFormat("id-ID", {maximumFractionDigits: 2}).format(prepared.file.size / 1_000_000) + " MB" +
                (resized ? " · Disesuaikan" : "");
            // 5. Dari Beranda, lanjut ke pemeriksaan kualitas. Unggahan di alat tetap di halaman itu.
            if (state.view === "home") state.showView("editor", true);
            fileStatus.textContent = "Gambar siap digunakan.";
            state.analyze();
        } catch (problem) {
            if (current !== selection) return;
            error.textContent = problem.message;
            error.hidden = false;
            fileStatus.textContent = "";
            error.scrollIntoView({block: "nearest"});
        // Blok ini berjalan juga saat validasi gagal atau decode menjadi usang, sehingga URL percobaan tidak bocor.
        } finally {
            // Lepas alamat sementara ketika gambar gagal dibuka atau sudah digantikan pilihan yang lebih
            // baru.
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
    // Pakai jalur upload yang sama ketika pengguna menarik foto ke Beranda atau ruang kerja.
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
