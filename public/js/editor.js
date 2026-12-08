// Editor mengatur navigasi dan menyimpan foto kerja yang dipakai modul lain.
"use strict";
// Simpan foto kerja dan alamat preview di memori agar keduanya tetap tersedia saat berpindah halaman.
window.claritylab = {
    file: null,
    previewUrl: null,
    // Tampilkan Beranda atau Editor, sesuaikan judul halaman, lalu pindahkan fokus bila diperlukan.
    showView(view, push = false, focus = true) {
        const editor = view === "editor";
        document.getElementById("homeView").hidden = editor;
        document.getElementById("editorView").hidden = !editor;
        // Tandai tautan halaman aktif agar pembaca layar tahu posisi pengguna.
        document.querySelectorAll("nav [data-view]").forEach(link => {
            if (link.dataset.view === view) link.setAttribute("aria-current", "page");
            else link.removeAttribute("aria-current");
        });
        document.title = editor ? "Editor — ClarityLab" : "ClarityLab — Kenali kualitas gambarmu";
        const path = editor ? "/editor" : "/";
        // Perbarui URL tanpa reload supaya foto yang sudah dipilih tetap tersedia.
        if (push && location.pathname !== path) history.pushState({view}, "", path);
        if (focus) {
            document.getElementById(editor ? "editorTitle" : "homeTitle").focus();
            window.scrollTo(0, 0);
        }
    }
};
// Tangani klik biasa di dalam dokumen. Tautan tetap bisa dibuka di tab baru seperti tautan lain.
document.querySelectorAll("[data-view]").forEach(link => {
    link.addEventListener("click", event => {
        // Pertahankan perilaku native klik tombol lain/modifier, misalnya membuka tautan pada tab baru.
        if (event.button !== 0 || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
        event.preventDefault();
        window.claritylab.showView(link.dataset.view, true);
    });
});
// Saat pengguna menekan Kembali atau Maju, pakai URL yang sudah dipilih browser.
window.addEventListener("popstate", () => {
    window.claritylab.showView(location.pathname === "/editor" ? "editor" : "home");
});
// Saat pertama dibuka, tampilkan bagian sesuai URL tanpa mengubah riwayat atau merebut fokus.
window.claritylab.showView(location.pathname === "/editor" ? "editor" : "home", false, false);
