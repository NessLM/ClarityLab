# Jalankan lokal dengan python run.py; impor objek Flask yang sama seperti entry point hosting.

from src.index import app

if __name__ == "__main__":
    app.run(debug=True)
