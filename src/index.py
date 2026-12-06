# Entry point WSGI untuk hosting: objek app diekspor tanpa menjalankan server debug.
from app import create_app

app = create_app()
