# Factory Flask: satukan halaman Jinja, file public, konfigurasi, dan endpoint API.

from flask import Flask
from config import Config


# Rakit aplikasi Flask untuk server lokal, hosting, dan tes.
# Setiap pemanggilan membuat aplikasi baru dengan konfigurasi, halaman, dan API yang sama.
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
