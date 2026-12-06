# Route halaman mengirim HTML; route API pada image_api.py menerima/mengirim data gambar.

from flask import Blueprint, render_template

pages_bp = Blueprint("pages", __name__)


# Render dokumen bersama untuk URL Beranda.
#
# Returns:
#     HTML hasil render index.html; bagian awal yang terlihat mengikuti request.path.
#
# Notes:
#     CSS/JavaScript dimuat dari public. Pengolahan gambar memakai route API terpisah.
@pages_bp.route("/")
def home():
    return render_template("index.html")


# Render URL Editor melalui template yang mewarisi index.html.
#
# Returns:
#     HTML dokumen bersama dengan workspace Editor sebagai tampilan awal.
#
# Notes:
#     Navigasi langsung tidak memulihkan File dari kunjungan sebelumnya;
#     state browser hanya bertahan saat perpindahan tanpa reload.
@pages_bp.route("/editor")
def editor():
    return render_template("editor.html")
