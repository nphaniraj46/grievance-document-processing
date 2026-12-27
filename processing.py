import io
import os
import re
import unicodedata
from pathlib import Path


def tesseract_command():
    """Prefer the process override, then an untracked project-local setting."""
    if command := os.getenv("TESSERACT_CMD"):
        return command
    config = Path(__file__).resolve().parent / "runtime/tesseract-path.txt"
    if config.is_file():
        return config.read_text(encoding="utf-8-sig").strip() or "tesseract"
    return "tesseract"


def clean(text):
    text = unicodedata.normalize("NFKC", text)
    return " ".join(re.sub(r"[^\w\s.,!?'\-]", " ", text).split())


def local_summary(text):
    sentences = re.split(r"(?<=[.!?])\s+|\n+", text)
    useful = [clean(s) for s in sentences if len(clean(s).split()) >= 4]
    result = " ".join(useful[:2]) or clean(text)
    return result if len(result) <= 280 else result[:277].rsplit(" ", 1)[0] + "..."


def preprocess(data):
    import cv2
    import numpy as np
    from PIL import Image, ImageOps

    if not data or len(data) > 5 * 1024**2:
        raise ValueError("Choose a nonempty image up to 5 MiB.")
    try:
        with Image.open(io.BytesIO(data), formats=["PNG", "JPEG"]) as img:
            if img.width * img.height > 12_000_000:
                raise ValueError("Image exceeds 12 megapixels. Resize it first.")
            gray = np.array(ImageOps.exif_transpose(img).convert("L"))
    except (OSError, SyntaxError, Image.DecompressionBombError) as exc:
        raise ValueError("Cannot decode this image. Use an intact PNG or JPEG.") from exc
    blurred = cv2.GaussianBlur(gray, (3, 3), 0)
    return cv2.threshold(blurred, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[1]


def extract(data):
    try:
        import pytesseract
        image = preprocess(data)
    except ImportError as exc:
        raise ValueError("OCR dependencies missing. Check OpenCV, Pillow and pytesseract or type the text.") from exc
    try:
        pytesseract.pytesseract.tesseract_cmd = tesseract_command()
        text = pytesseract.image_to_string(image, lang="eng", config="--psm 6", timeout=20)
    except (OSError, RuntimeError) as exc:
        raise ValueError("OCR failed. Check Tesseract, English data and TESSERACT_CMD, or type the text.") from exc
    if not text.strip():
        raise ValueError("No text detected. Try a clearer scan or enter text manually.")
    if len(text) > 6000:
        raise ValueError("OCR exceeds 6000 characters. Crop the page and retry.")
    return text.strip()
