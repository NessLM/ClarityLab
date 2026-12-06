# Factory Flask: satukan halaman Jinja, file public, konfigurasi, dan endpoint API.

from flask import Flask
from config import Config


# Buat aplikasi Flask baru dengan konfigurasi, aset, halaman, dan API.
#
# Returns:
#     Objek Flask yang siap dipakai server lokal, entry point hosting, atau test client.
#
# Notes:
#     Tidak menjalankan app.run dan tidak memproses gambar saat dibuat. Import
#     blueprint dilakukan setelah instance/config tersedia. Setiap pemanggilan
#     menghasilkan instance tersendiri, sehingga tests dapat memiliki client baru.
def create_app():
    # template_folder mencari HTML; static_folder melayani CSS/JS/logo dari public, bukan memproses foto.
    app = Flask(
        __name__,
        template_folder="templates",
        static_folder="../public",
        static_url_path=""
    )

    # Blueprint mengelompokkan URL; create_app dipakai server lokal, hosting, dan test client.
    app.config.from_object(Config)

    # Register halaman website
    from app.routes.pages import pages_bp
    app.register_blueprint(pages_bp)

    # Register API
    from app.routes.image_api import image_api_bp
    app.register_blueprint(image_api_bp)

    return app
