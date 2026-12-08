
import cv2
import numpy as np


# Ukur terang, kontras, dan respons tepi dari gambar grayscale. Hasilnya berisi angka dan status
# yang ditampilkan di Editor.
# Status memakai angka sebelum pembulatan. Ambangnya aturan ClarityLab, dan noise atau minimnya
# tekstur dapat memengaruhi skor.
def analyze_quality(image):
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

    # Rata-rata intensitas menentukan apakah Auto Fix perlu mengoreksi exposure.
    brightness = float(np.mean(gray))

    # Rentang 85–185 dianggap normal oleh aplikasi; ini bukan standar semua jenis foto.
    if brightness < 85:
        brightness_status = "Terlalu Gelap"
    elif brightness > 185:
        brightness_status = "Cenderung Terang"
    else:
        brightness_status = "Normal"

    # Simpangan baku mengukur sebaran intensitas, bukan kualitas estetika foto.
    contrast = float(np.std(gray))

    if contrast < 38:
        contrast_status = "Kontras Rendah"
    else:
        contrast_status = "Cukup"

    # Laplacian peka terhadap tepi sekaligus noise; status buram tetap perkiraan.
    laplacian = cv2.Laplacian(gray, cv2.CV_64F)
    sharpness = float(laplacian.var())

    # Langit polos bisa bernilai rendah; noise justru bisa menaikkan nilai tanpa detail asli.
    if sharpness < 65:
        sharpness_status = "Berpotensi Buram"
    else:
        sharpness_status = "Cukup Tajam"

    return {
        "brightness": {
            "value": round(brightness, 2),
            "status": brightness_status
        },
        "contrast": {
            "value": round(contrast, 2),
            "status": contrast_status
        },
        "sharpness": {
            "value": round(sharpness, 2),
            "status": sharpness_status
        }
    }
