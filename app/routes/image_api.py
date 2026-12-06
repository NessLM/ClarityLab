
import io
import json

import cv2
from flask import Blueprint, jsonify, request, send_file

from app.services.image_utils import read_uploaded_image
from app.services.quality_checker import analyze_quality
from app.services.recommendation import get_recommendations
from app.services.photo_fix import photo_fix
from app.services.docu_clear import docu_clear
from app.services.stencil_maker import stencil_maker


image_api_bp = Blueprint(
    "image_api",
    __name__,
    url_prefix="/api"
)


# Kembalikan respons sederhana bahwa route Flask dapat dipanggil.
#
# Returns:
#     Respons JSON status/application/message dengan HTTP 200.
#
# Notes:
#     Tidak memeriksa mutu algoritma gambar, kapasitas hosting, atau seluruh dependency.
@image_api_bp.route("/health", methods=["GET"])
def health_check():
    return jsonify({
        "status": "success",
        "application": "ClarityLab",
        "message": "Flask API is running"
    })


# Terima gambar asli dan kembalikan ukuran kualitas serta saran dalam JSON.
#
# Returns:
#     Respons JSON HTTP 200 berisi filename, dimensi, quality, recommendations;
#     pasangan respons JSON/HTTP 400 jika validasi melempar ValueError.
#
# Notes:
#     Input multipart memakai field image dari request.files. Route tidak memperbaiki
#     gambar. Status panel berasal dari citra asli, bukan hasil PhotoFix.
#     Batas request Flask dapat menolak payload sebelum route ini dijalankan.
@image_api_bp.route("/quality", methods=["POST"])
def check_quality():
    upload = request.files.get("image")

    try:
        image = read_uploaded_image(upload)

        quality = analyze_quality(image)
        recommendations = get_recommendations(quality)

        height, width = image.shape[:2]

        return jsonify({
            "status": "success",
            "filename": upload.filename,
            "width": width,
            "height": height,
            "quality": quality,
            "recommendations": recommendations
        })

    except ValueError as error:
        return jsonify({
            "status": "error",
            "message": str(error)
        }), 400


# Jembatani request multipart dengan service photo_fix dan hasil JPG kualitas 90.
#
# Returns:
#     Respons biner HTTP 200 dengan attachment, no-store, dan header
#     X-PhotoFix-Settings berisi JSON pengaturan. Error yang ditangani:
#     HTTP 400 untuk ValueError, 413 untuk hasil di atas 4 MiB, dan 500 jika
#     encoder mengembalikan kegagalan.
#
# Notes:
#     File dibaca dari request.files['image']; parameter berasal dari request.form.
#     Service menghasilkan array, kemudian cv2.imencode membuat byte gambar.
#     BytesIO menyediakan file di RAM untuk send_file, tanpa menulis hasil ke disk.
#     Body respons adalah gambar; metadata JSON terpisah di header, bukan body.
#     Ukuran upload juga dapat ditolak Flask sebelum masuk route. Exception lain
#     tidak otomatis ditangkap oleh blok except ValueError di fungsi ini.
@image_api_bp.route("/photo-fix", methods=["POST"])
def transform_photo():
    try:
        image = read_uploaded_image(request.files.get("image"))
        result, settings = photo_fix(image, request.form)
        # JPG yang dikirim ini dipakai langsung untuk preview dan download di browser.
        ok, encoded = cv2.imencode(".jpg", result, [cv2.IMWRITE_JPEG_QUALITY, 90])
        if not ok:
            return jsonify(status="error", message="Hasil gambar tidak dapat dibuat. Coba lagi."), 500
        # Batasi payload biner agar sesuai anggaran respons hosting yang direncanakan.
        if encoded.nbytes > 4 * 1024 * 1024:
            return jsonify(status="error", message="Hasil terlalu besar. Perkecil resolusi gambar lalu coba lagi."), 413
        response = send_file(io.BytesIO(encoded.tobytes()), mimetype="image/jpeg", as_attachment=True, download_name="claritylab-photofix.jpg", max_age=0)
        response.headers["Cache-Control"] = "no-store"
        # Header menjelaskan parameter aktual; isi respons tetap biner gambar, bukan JSON.
        response.headers["X-PhotoFix-Settings"] = json.dumps(settings)
        return response
    except ValueError as error:
        return jsonify(status="error", message=str(error)), 400


# Jembatani request multipart dengan service docu_clear dan hasil PNG.
#
# Returns:
#     Respons biner HTTP 200 dengan attachment, no-store, dan header
#     X-DocuClear-Settings berisi JSON pengaturan. Error yang ditangani:
#     HTTP 400 untuk ValueError, 413 untuk hasil di atas 4 MiB, dan 500 jika
#     encoder mengembalikan kegagalan.
#
# Notes:
#     File dibaca dari request.files['image']; parameter berasal dari request.form.
#     Service menghasilkan array, kemudian cv2.imencode membuat byte gambar.
#     BytesIO menyediakan file di RAM untuk send_file, tanpa menulis hasil ke disk.
#     Body respons adalah gambar; metadata JSON terpisah di header, bukan body.
#     Ukuran upload juga dapat ditolak Flask sebelum masuk route. Exception lain
#     tidak otomatis ditangkap oleh blok except ValueError di fungsi ini.
@image_api_bp.route("/docu-clear", methods=["POST"])
def transform_document():
    try:
        image = read_uploaded_image(request.files.get("image"))
        result, settings = docu_clear(image, request.form)
        ok, encoded = cv2.imencode(".png", result)
        if not ok:
            return jsonify(status="error", message="Hasil dokumen tidak dapat dibuat. Coba lagi."), 500
        if encoded.nbytes > 4 * 1024 * 1024:
            return jsonify(status="error", message="Hasil terlalu besar. Perkecil resolusi gambar lalu coba lagi."), 413
        response = send_file(io.BytesIO(encoded.tobytes()), mimetype="image/png", as_attachment=True, download_name="claritylab-docuclear.png", max_age=0)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-DocuClear-Settings"] = json.dumps(settings)
        return response
    except ValueError as error:
        return jsonify(status="error", message=str(error)), 400


# Jembatani request multipart dengan service stencil_maker dan hasil PNG.
#
# Returns:
#     Respons biner HTTP 200 dengan attachment, no-store, dan header
#     X-StencilMaker-Settings berisi JSON pengaturan. Error yang ditangani:
#     HTTP 400 untuk ValueError, 413 untuk hasil di atas 4 MiB, dan 500 jika
#     encoder mengembalikan kegagalan.
#
# Notes:
#     File dibaca dari request.files['image']; parameter berasal dari request.form.
#     Service menghasilkan array, kemudian cv2.imencode membuat byte gambar.
#     BytesIO menyediakan file di RAM untuk send_file, tanpa menulis hasil ke disk.
#     Body respons adalah gambar; metadata JSON terpisah di header, bukan body.
#     Ukuran upload juga dapat ditolak Flask sebelum masuk route. Exception lain
#     tidak otomatis ditangkap oleh blok except ValueError di fungsi ini.
@image_api_bp.route("/stencil-maker", methods=["POST"])
def transform_stencil():
    try:
        image = read_uploaded_image(request.files.get("image"))
        result, settings = stencil_maker(image, request.form)
        ok, encoded = cv2.imencode(".png", result)
        if not ok:
            return jsonify(status="error", message="Hasil stencil tidak dapat dibuat. Coba lagi."), 500
        if encoded.nbytes > 4 * 1024 * 1024:
            return jsonify(status="error", message="Hasil terlalu besar. Perkecil resolusi gambar lalu coba lagi."), 413
        response = send_file(io.BytesIO(encoded.tobytes()), mimetype="image/png", as_attachment=True, download_name="claritylab-stencilmaker.png", max_age=0)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-StencilMaker-Settings"] = json.dumps(settings)
        return response
    except ValueError as error:
        return jsonify(status="error", message=str(error)), 400
