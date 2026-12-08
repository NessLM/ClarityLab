// Minta analisis ke Flask dan isi panel kualitas di Editor dari respons JSON.
"use strict";
(() => {
    let activeRequest;
    const status = document.getElementById("uploadStatus");
    const report = document.getElementById("qualityReport");
    const retry = document.getElementById("retryAnalysis");
    const panel = document.querySelector(".analysis-panel");
    const number = new Intl.NumberFormat("id-ID", {maximumFractionDigits: 2});

    // Analisis foto sebelum koreksi. Batalkan permintaan lama jika analisis baru dimulai.
    window.claritylab.analyze = async function () {
        // Ambil foto kerja yang sedang terbuka. Panel ini mengacu pada foto sebelum diproses oleh alat.
        const file = this.file;
        if (!file) return;
        activeRequest?.abort();
        const controller = new AbortController();
        activeRequest = controller;
        report.hidden = true;
        retry.hidden = true;
        panel.setAttribute("aria-busy", "true");
        status.dataset.state = "loading";
        status.textContent = "Menganalisis kualitas gambar…";
        // 1. Kirim foto sebagai file multipart yang bisa dibaca endpoint /api/quality.
        const form = new FormData();
        form.append("image", file);
        let timedOut = false;
        // Flag timeout membedakan pembatalan karena batas waktu dari pembatalan ketika gambar diganti.
        const timeout = setTimeout(() => { timedOut = true; controller.abort(); }, 30000);
        try {
            const response = await fetch("/api/quality", {method: "POST", body: form, signal: controller.signal});
            // Flask biasanya mengirim JSON. Hosting bisa mengembalikan halaman error, jadi siapkan pesan
            // ketika isi respons tidak bisa dibaca.
            let data;
            try { data = await response.json(); }
            catch { throw new Error(response.status === 413 ? "Gambar terlalu besar untuk diproses. Coba gambar lain." : "Respons server tidak dapat dibaca. Coba analisis lagi."); }
            if (!response.ok || data.status !== "success") throw new Error(data.message || "Analisis gagal. Coba lagi.");
            // Respons lama boleh tiba setelah upload baru; hanya proses aktif yang boleh tampil.
            if (controller !== activeRequest) return;
            // 2. Tampilkan angka dan status dari server. Browser hanya memformat angka dan menandai status
            // yang perlu diperhatikan.
            const labels = {brightness: ["Normal"], contrast: ["Cukup"], sharpness: ["Cukup Tajam"]};
            for (const key of Object.keys(labels)) {
                const metric = data.quality[key];
                document.getElementById(key + "Value").textContent = number.format(metric.value);
                const badge = document.getElementById(key + "Status");
                badge.textContent = metric.status;
                badge.dataset.warning = String(!labels[key].includes(metric.status));
            }
            // 3. Susun kembali daftar rekomendasi agar saran lama tidak tertinggal.
            const list = document.getElementById("recommendationList");
            // Masukkan rekomendasi sebagai teks biasa agar isi respons tidak dianggap markup.
            list.replaceChildren();
            for (const item of data.recommendations) {
                const li = document.createElement("li");
                const title = document.createElement("strong");
                title.textContent = item.tool === "None" ? "Tidak perlu penyesuaian khusus" : item.method;
                const text = document.createElement("p");
                text.textContent = item.message;
                li.append(title, text);
                list.append(li);
            }
            status.dataset.state = "success";
            status.textContent = "Analisis selesai. Ini hasil pemeriksaan gambarmu.";
            report.hidden = false;
        } catch (error) {
            if (controller !== activeRequest) return;
            status.dataset.state = "error";
            status.textContent = timedOut ? "Server belum merespons. Coba analisis lagi." :
                error.name === "TypeError" ? "Tidak dapat terhubung ke server. Periksa koneksi, lalu coba lagi." : error.message;
            // Tampilkan tombol coba lagi ketika permintaan aktif gagal. Foto yang sudah dipilih tetap
            // tersedia.
            retry.hidden = false;
        // Selalu bersihkan timer; hanya controller aktif yang boleh mengakhiri indikator sibuk panel.
        } finally {
            clearTimeout(timeout);
            if (controller === activeRequest) panel.setAttribute("aria-busy", "false");
        }
    };
    // Saat tombol coba lagi ditekan, ambil foto yang sedang aktif ketika itu.
    retry.addEventListener("click", () => window.claritylab.analyze());
})();
