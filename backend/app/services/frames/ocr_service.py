import shutil
from pathlib import Path
from typing import Optional

from PIL import Image


def is_tesseract_available() -> bool:
    return shutil.which("tesseract") is not None


def extract_text_offline_ocr(image_path: Path) -> Optional[str]:
    """
    Extract visible text from a video frame locally using Tesseract OCR
    when external Vision-Language Model API keys are not configured.
    Returns None cleanly if tesseract binary is not installed or no text is detected.
    """
    if not image_path.exists() or not is_tesseract_available():
        return None
    try:
        import pytesseract

        with Image.open(image_path) as img:
            gray = img.convert("L")
            text = pytesseract.image_to_string(gray)
            cleaned = (text or "").strip()
            return cleaned or None
    except Exception:
        return None
