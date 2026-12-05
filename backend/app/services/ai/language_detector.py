import re
from typing import Optional

MARATHI_MARKERS = ("आहे", "आहेत", "नाही", "मध्ये", "त्यामुळे", "म्हणजे", "आपण", "कसे", "केले", "करतो", "होते")
HINDI_MARKERS = ("है", "हैं", "नहीं", "में", "इसलिए", "क्योंकि", "हम", "कैसे", "करते", "होता", "गया")

SUPPORTED_LANGUAGE_NAMES: dict[str, str] = {
    "en": "English",
    "mr": "Marathi",
    "hi": "Hindi",
    "gu": "Gujarati",
    "ta": "Tamil",
    "te": "Telugu",
    "bn": "Bengali",
    "kn": "Kannada",
    "ml": "Malayalam",
    "pa": "Punjabi",
    "es": "Spanish",
    "fr": "French",
    "de": "German",
    "ja": "Japanese",
    "ko": "Korean",
    "zh": "Chinese",
    "ar": "Arabic",
    "pt": "Portuguese",
}


def get_language_name(code: str) -> str:
    return SUPPORTED_LANGUAGE_NAMES.get((code or "en").lower().split("-")[0], code)


def detect_language(text: str, hint: Optional[str] = None) -> str:
    """
    Detect language from transcript text using Unicode script analysis and lexical markers,
    supporting Marathi, Hindi, Gujarati, Tamil, Telugu, Bengali, Kannada, Malayalam, Punjabi,
    and major global languages.
    """
    sample = (text or "").strip()
    if not sample:
        return (hint or "en").lower().split("-")[0]

    # Script character counts
    if re.search(r"[\u0A80-\u0AFF]", sample):
        return "gu"
    if re.search(r"[\u0B80-\u0BFF]", sample):
        return "ta"
    if re.search(r"[\u0C00-\u0C7F]", sample):
        return "te"
    if re.search(r"[\u0980-\u09FF]", sample):
        return "bn"
    if re.search(r"[\u0C80-\u0CFF]", sample):
        return "kn"
    if re.search(r"[\u0D00-\u0D7F]", sample):
        return "ml"
    if re.search(r"[\u0A00-\u0A7F]", sample):
        return "pa"
    if re.search(r"[\u0600-\u06FF]", sample):
        return "ar"
    if re.search(r"[\u3040-\u30FF]", sample):
        return "ja"
    if re.search(r"[\uAC00-\uD7AF]", sample):
        return "ko"
    if re.search(r"[\u4E00-\u9FFF]", sample):
        return "zh"

    # Devanagari: distinguish Marathi vs Hindi
    if re.search(r"[\u0900-\u097F]", sample):
        if "ळ" in sample:
            return "mr"
        mr_hits = sum(1 for m in MARATHI_MARKERS if m in sample)
        hi_hits = sum(1 for h in HINDI_MARKERS if h in sample)
        if mr_hits > hi_hits:
            return "mr"
        if hi_hits > 0:
            return "hi"
        if hint and hint.lower().startswith(("mr", "hi")):
            return hint.lower().split("-")[0]
        return "hi"

    if hint:
        return hint.lower().split("-")[0]
    return "en"
