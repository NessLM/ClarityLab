// Peta modul: editor menyimpan state; upload membuka File; quality meminta analisis; photo-fix meminta hasil.
"use strict";
// State bersama menyimpan File asli saat berpindah tampilan; refresh membuat state baru.
window.claritylab = {
    file: null,
    previewUrl: null,
    // Tampilkan Beranda/Editor sambil mempertahankan File dan hasil dalam memori.
    // @param {string} view Nama tampilan; editor membuka workspace.
    // @param {boolean} push Tambah riwayat hanya untuk navigasi pengguna.
    // @param {boolean} focus Pindahkan fokus/jendela; dimatikan pada inisialisasi.
    // @returns {void} Memperbarui DOM, judul dokumen, dan bila perlu URL.
    showView(view, push = false, focus = true) {
        const editor = view === "editor";
        document.getElementById("homeView").hidden = editor;
        document.getElementById("editorView").hidden = !editor;
        // Callback menandai link halaman aktif untuk navigasi; tautan lain kehilangan aria-current.
        document.querySelectorAll("nav [data-view]").forEach(link => {
            if (link.dataset.view === view) link.setAttribute("aria-current", "page");
            else link.removeAttribute("aria-current");
        });
        document.title = editor ? "Editor — ClarityLab" : "ClarityLab — Kenali kualitas gambarmu";
        const path = editor ? "/editor" : "/";
        // History API mengganti URL tanpa memuat dokumen baru, sehingga File tetap tersedia.
        if (push && location.pathname !== path) history.pushState({view}, "", path);
        if (focus) {
            document.getElementById(editor ? "editorTitle" : "homeTitle").focus();
            window.scrollTo(0, 0);
        }
    }
};
// Daftarkan navigasi internal setelah elemen tersedia melalui pemuatan script defer.
document.querySelectorAll("[data-view]").forEach(link => {
    link.addEventListener("click", event => {
        // Pertahankan perilaku native klik tombol lain/modifier, misalnya membuka tautan pada tab baru.
        if (event.button !== 0 || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
        event.preventDefault();
        window.claritylab.showView(link.dataset.view, true);
    });
});
// Callback Back/Forward mengikuti URL yang sudah berubah; push=false mencegah penambahan riwayat berulang.
window.addEventListener("popstate", () => {
    // Tombol Back/Forward menyesuaikan tampilan dengan URL, tanpa menambah riwayat lagi.
    window.claritylab.showView(location.pathname === "/editor" ? "editor" : "home");
});
// Inisialisasi dari URL tanpa menambah riwayat atau memindahkan fokus sebelum interaksi pengguna.
window.claritylab.showView(location.pathname === "/editor" ? "editor" : "home", false, false);
