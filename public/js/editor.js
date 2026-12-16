// Editor mengatur navigasi dan menyimpan foto kerja yang dipakai modul lain.
"use strict";
const workspaceViews = ["editor", "photofix", "docuclear", "stencilmaker"];
let workspaceView;

// Simpan foto kerja dan alamat preview di memori agar keduanya tetap tersedia saat berpindah halaman.
window.claritylab = {
    view: "home",
    file: null,
    previewUrl: null,
    // Semua alamat alat memakai satu dokumen. Hanya judul dan panel milik halaman aktif yang tampil.
    showView(view, push = false, focus = true) {
        const home = view === "home";
        const heading = document.getElementById(view + "Title");
        this.view = view;
        document.getElementById("homeView").hidden = !home;
        document.getElementById("editorView").hidden = home;
        if (!home && workspaceView !== view) {
            // Bersihkan hasil atau proses alat sebelumnya tanpa mengubah foto atau nilai kontrol.
            this.clearProcessing?.();
            workspaceView = view;
            for (const name of workspaceViews) {
                document.getElementById(name + "Heading").hidden = name !== view;
                if (name !== "editor") document.getElementById(name + "Panel").hidden = name !== view;
            }
            document.getElementById("editorTools").hidden = view !== "editor";
            document.getElementById("toolSettingsJump").hidden = view === "editor";
        }
        // Tandai tautan halaman aktif agar pembaca layar tahu posisi pengguna.
        document.querySelectorAll("nav [data-view]").forEach(link => {
            if (link.dataset.view === view) link.setAttribute("aria-current", "page");
            else link.removeAttribute("aria-current");
        });
        document.title = home ? "ClarityLab — Kenali kualitas gambarmu" : heading.textContent + " — ClarityLab";
        const path = home ? "/" : "/" + view;
        // Perbarui URL tanpa reload supaya foto yang sudah dipilih tetap tersedia.
        if (push && location.pathname !== path) history.pushState({view}, "", path);
        if (focus) {
            heading.focus({preventScroll: true});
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
// Di layar sempit, pengguna bisa melompati deretan preview dan langsung mengatur alat.
document.getElementById("toolSettingsJump").addEventListener("click", () => {
    const settings = document.getElementById(window.claritylab.view + "Settings");
    settings.focus({preventScroll: true});
    settings.scrollIntoView({block: "start"});
});
// Alamat pada kunjungan langsung dan riwayat browser memakai aturan yang sama.
function viewFromPath() {
    const path = location.pathname.slice(1);
    return workspaceViews.includes(path) ? path : "home";
}
window.addEventListener("popstate", () => window.claritylab.showView(viewFromPath()));
window.claritylab.showView(viewFromPath(), false, false);
