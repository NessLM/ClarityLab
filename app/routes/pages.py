# Route halaman mengirim HTML; route API pada image_api.py menerima/mengirim data gambar.

from flask import Blueprint, render_template

pages_bp = Blueprint("pages", __name__)


# Tampilkan halaman utama. Pemilihan gambar dan pengolahannya ditangani oleh JavaScript dan API.
@pages_bp.route("/")
def home():
    return render_template("index.html", view="home")


# Setiap alamat bisa dibuka langsung. Dokumen bersama membuat perpindahan lewat navbar
# tetap bisa memakai foto yang sudah tersimpan di memori browser.
@pages_bp.route("/editor", defaults={"view": "editor"})
@pages_bp.route("/photofix", defaults={"view": "photofix"})
@pages_bp.route("/docuclear", defaults={"view": "docuclear"})
@pages_bp.route("/stencilmaker", defaults={"view": "stencilmaker"})
def editor(view):
    return render_template("editor.html", view=view)
