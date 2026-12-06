// Modul input: validasi browser -> decode preview -> simpan File asli -> buka Editor -> panggil API analisis.
"use strict";
(() => {
    const input = document.getElementById("imageInput");
    const error = document.getElementById("uploadError");
    const fileStatus = document.getElementById("fileStatus");
    let selection = 0;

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
            if (file.size > 3 * 1024 * 1024) throw new Error("Ukuran gambar maksimal 3 MB. Silakan pilih gambar yang lebih kecil.");
            url = URL.createObjectURL(file);
            // Blob URL menunjuk memori browser; belum ada file yang disimpan di server.
            const image = new Image();
            image.src = url;
            try { await image.decode(); }
            catch { throw new Error("File tidak dapat dibaca sebagai gambar. Silakan pilih JPG atau PNG yang valid."); }
            if (image.naturalWidth > 2048 || image.naturalHeight > 2048) {
                throw new Error("Resolusi gambar maksimal 2048 × 2048 piksel. Perkecil gambar terlebih dahulu.");
            }
            if (current !== selection) return;
            const state = window.claritylab;
            // Ganti state setelah validasi selesai supaya file gagal tidak menghapus sesi sebelumnya.
            if (state.previewUrl) URL.revokeObjectURL(state.previewUrl);
            state.file = file;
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
                image.naturalWidth + " × " + image.naturalHeight + " px · " +
                new Intl.NumberFormat("id-ID", {maximumFractionDigits: 2}).format(file.size / (1024 * 1024)) + " MB";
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
