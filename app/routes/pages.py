# Route halaman mengirim HTML; route API pada image_api.py menerima/mengirim data gambar.

from flask import Blueprint, render_template

pages_bp = Blueprint("pages", __name__)


# Tampilkan halaman utama. Pemilihan gambar dan pengolahannya ditangani oleh JavaScript dan API.
@pages_bp.route("/")
def home():
    return render_template("index.html")


# Buka dokumen yang sama dengan Editor sebagai tampilan awal. Memuat ulang halaman tidak
# mengembalikan foto yang sebelumnya hanya ada di memori browser.
@pages_bp.route("/editor")
def editor():
    return render_template("editor.html")
