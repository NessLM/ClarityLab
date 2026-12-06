import cv2


# Ubah citra menjadi stencil hitam-putih dengan opsi pembalikan intensitas.
#
# Args:
#     image: ndarray BGR uint8 (H, W, 3), sudah divalidasi.
#     options: Mapping threshold berupa integer 0–255 dan negative berupa teks true/false.
#
# Returns:
#     Tuple (result, settings): biner uint8 (H, W) dan threshold/negative aktual.
#
# Raises:
#     ValueError: Threshold tidak dapat dibaca sebagai integer/diluar rentang,
#         atau negative bukan true/false.
#
# Notes:
#     Threshold bersifat global: I>T menjadi 255, I<=T menjadi 0. Negative
#     menukar hasil melalui 255-I. Encoding PNG menjadi tanggung jawab route.
#     Tidak mengubah array input.
def stencil_maker(image, options):
    try:
        threshold = int(options.get("threshold", "128"))
    except (ValueError, TypeError):
        raise ValueError("Threshold harus berupa bilangan bulat antara 0 dan 255.") from None
    if not 0 <= threshold <= 255:
        raise ValueError("Threshold harus berada antara 0 dan 255.")
    negative = options.get("negative", "false")
    if negative not in {"true", "false"}:
        raise ValueError("Image negative harus true atau false.")

    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    # Threshold global: hasil 255 jika I > threshold, selain itu 0; piksel yang sama dengan batas menjadi hitam.
    _, result = cv2.threshold(gray, threshold, 255, cv2.THRESH_BINARY)
    if negative == "true":
        # Pada uint8, image negative setara 255 - I: putih dan hitam bertukar.
        result = cv2.bitwise_not(result)
    return result, {"threshold": threshold, "negative": negative == "true"}
