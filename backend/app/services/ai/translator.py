import re
from typing import Any, Optional

import httpx

from app.services.ai.language_detector import get_language_name
from app.services.ai.llm_client import call_llm_json, is_llm_configured

# Patterns to protect during translation: inline code, function calls, acronyms, numbers with units
PROTECT_TOKEN_RE = re.compile(
    r"(`[^`]+`|\b[A-Za-z_][A-Za-z0-9_]*\(\)|\b[A-Z]{2,}[A-Z0-9_]*\b|\b[a-z]+[A-Z][A-Za-z0-9]*\b|\bO\([^)]+\)|\b\d+(?:\.\d+)?%?\b)"
)

# Built-in deterministic glossary for offline/test environments
OFFLINE_GLOSSARY: dict[tuple[str, str], dict[str, str]] = {
    ("en", "mr"): {
        "Quick Summary": "संक्षिप्त सारांश",
        "Detailed Summary": "सविस्तर सारांश",
        "Complete Summary": "संपूर्ण कालक्रमानुसार सारांश",
        "Study Notes": "अभ्यास टिपा",
        "Important Points": "महत्त्वाचे मुद्दे",
        "Interview Preparation": "मुलाखतीची तयारी",
        "Chapter": "प्रकरण",
        "Introduction": "परिचय",
        "Definition": "व्याख्या",
        "Explanation": "स्पष्टीकरण",
        "Example": "उदाहरण",
        "Practical Demonstration": "प्रत्यक्ष प्रात्यक्षिक",
        "Question": "प्रश्न",
        "Answer": "उत्तर",
        "Conclusion": "निष्कर्ष",
        "Next Topic": "पुढील विषय",
        "In this segment": "या भागामध्ये",
        "The instructor introduces": "शिक्षक परिचय करून देतात",
        "Why it matters": "हे का महत्त्वाचे आहे",
    },
    ("hi", "en"): {
        "नमस्ते": "Hello",
        "स्वागत है": "Welcome",
        "आज हम": "Today we",
        "सीखेंगे": "will learn",
        "क्या है": "what is",
        "उदाहरण": "example",
        "समझते हैं": "understand",
        "परिभाषा": "definition",
        "निष्कर्ष": "conclusion",
    },
}


def mask_technical_terms(text: str, extra_terms: Optional[list[str]] = None) -> tuple[str, dict[str, str]]:
    """Replace technical identifiers, code syntax, and numbers with placeholders before translation."""
    placeholders: dict[str, str] = {}
    counter = 0

    def _replace(match: re.Match) -> str:
        nonlocal counter
        token = match.group(0)
        key = f"__VMTERM{counter}__"
        counter += 1
        placeholders[key] = token
        return key

    masked = PROTECT_TOKEN_RE.sub(_replace, text or "")

    if extra_terms:
        for term in sorted(set(extra_terms), key=len, reverse=True):
            if term and term in masked and len(term) >= 2:
                key = f"__VMTERM{counter}__"
                counter += 1
                placeholders[key] = term
                masked = masked.replace(term, key)

    return masked, placeholders


def unmask_technical_terms(text: str, placeholders: dict[str, str]) -> str:
    result = text or ""
    for key, original in placeholders.items():
        result = result.replace(key, original)
    return result


_TRANSLATION_CACHE: dict[tuple[str, str, str], str] = {}


_NON_LATIN_SCRIPT_REGEX: dict[str, re.Pattern[str]] = {
    "mr": re.compile(r"[\u0900-\u097F]"),
    "hi": re.compile(r"[\u0900-\u097F]"),
    "ne": re.compile(r"[\u0900-\u097F]"),
    "bn": re.compile(r"[\u0980-\u09FF]"),
    "pa": re.compile(r"[\u0A00-\u0A7F]"),
    "gu": re.compile(r"[\u0A80-\u0AFF]"),
    "ta": re.compile(r"[\u0B80-\u0BFF]"),
    "te": re.compile(r"[\u0C00-\u0C7F]"),
    "kn": re.compile(r"[\u0C80-\u0CFF]"),
    "ml": re.compile(r"[\u0D00-\u0D7F]"),
    "ar": re.compile(r"[\u0600-\u06FF]"),
    "ur": re.compile(r"[\u0600-\u06FF]"),
    "ru": re.compile(r"[\u0400-\u04FF]"),
    "ja": re.compile(r"[\u3040-\u30FF\u4E00-\u9FFF]"),
    "ko": re.compile(r"[\uAC00-\uD7AF]"),
    "zh": re.compile(r"[\u4E00-\u9FFF]"),
}


def needs_retranslation(text: str, target_language: str) -> bool:
    """Return True when cached target text appears to be an untranslated or glossary-only fallback."""
    clean = (text or "").strip()
    if not clean:
        return True
    tgt = (target_language or "en").lower().split("-")[0]
    lang_label = get_language_name(tgt)
    if clean.startswith(f"[{lang_label}] "):
        return True
    pattern = _NON_LATIN_SCRIPT_REGEX.get(tgt)
    if pattern and len(clean) >= 25:
        alpha_chars = sum(1 for ch in clean if ch.isalpha())
        target_chars = len(pattern.findall(clean))
        if alpha_chars >= 20 and (target_chars / alpha_chars) < 0.15:
            return True
    if tgt == "en" and len(clean) >= 25:
        alpha_chars = sum(1 for ch in clean if ch.isalpha())
        non_ascii_alpha = sum(1 for ch in clean if ch.isalpha() and ord(ch) > 127)
        if alpha_chars >= 20 and (non_ascii_alpha / alpha_chars) > 0.20:
            return True
    return False


def _chunk_text_for_http(text: str, max_chars: int = 800) -> list[str]:
    if len(text) <= max_chars:
        return [text]
    chunks: list[str] = []
    current = ""
    for part in re.split(r"(?<=[.!?。\n])\s+", text):
        if not part:
            continue
        if len(current) + len(part) + 1 <= max_chars:
            current = f"{current} {part}".strip() if current else part
        else:
            if current:
                chunks.append(current)
            if len(part) <= max_chars:
                current = part
            else:
                for idx in range(0, len(part), max_chars):
                    chunks.append(part[idx : idx + max_chars])
                current = ""
    if current:
        chunks.append(current)
    return chunks or [text]


def translate_text(
    text: str,
    target_language: str,
    source_language: str = "en",
    preserve_terms: Optional[list[str]] = None,
    skip_llm: bool = False,
) -> str:
    """
    Translate educational text into target_language while preserving technical terminology,
    names, numbers, and programming syntax.
    """
    clean_text = (text or "").strip()
    if not clean_text:
        return ""
    if re.fullmatch(r"[\d\s.,:%+\-/*()]+", clean_text):
        return clean_text

    src = (source_language or "en").lower().split("-")[0]
    tgt = (target_language or "en").lower().split("-")[0]
    if src == tgt:
        return clean_text

    cache_key = (src, tgt, clean_text)
    if cache_key in _TRANSLATION_CACHE:
        return _TRANSLATION_CACHE[cache_key]

    masked, placeholders = mask_technical_terms(clean_text, preserve_terms)

    # 1. Preferred: Configured LLM (OpenAI / Gemini)
    if not skip_llm and is_llm_configured():
        llm_res = call_llm_json(
            system_prompt=(
                f"You are an expert technical translator from {get_language_name(src)} "
                f"to {get_language_name(tgt)}. Preserve every __VMTERM...__ placeholder verbatim."
            ),
            user_prompt=f'Translate the text and return JSON {{"translated_text": "..."}}:\n\n{masked}',
            timeout_seconds=10.0,
        )
        if llm_res and isinstance(llm_res.get("translated_text"), str) and llm_res["translated_text"].strip():
            res = unmask_technical_terms(llm_res["translated_text"], placeholders)
            _TRANSLATION_CACHE[cache_key] = res
            return res

    # 2. Public Google Translate HTTP endpoint (chunked POST so long summaries never fail URL limits)
    try:
        chunks = _chunk_text_for_http(masked, max_chars=800)
        translated_parts: list[str] = []
        with httpx.Client(timeout=6.0) as client:
            for chunk in chunks:
                resp = client.post(
                    "https://translate.googleapis.com/translate_a/single",
                    params={"client": "gtx", "sl": "auto", "tl": tgt, "dt": "t"},
                    data={"q": chunk},
                )
                if resp.status_code != 200:
                    translated_parts = []
                    break
                data = resp.json()
                if isinstance(data, list) and data and isinstance(data[0], list):
                    joined = "".join(part[0] for part in data[0] if part and part[0])
                    if joined.strip():
                        translated_parts.append(joined.strip())
                    else:
                        translated_parts = []
                        break
                else:
                    translated_parts = []
                    break
        if translated_parts:
            res = unmask_technical_terms(" ".join(translated_parts), placeholders)
            _TRANSLATION_CACHE[cache_key] = res
            return res
    except Exception:
        pass

    # 2b. MyMemory public translation API fallback (chunked <= 450 chars, fetched in parallel)
    if src != tgt:
        try:
            from concurrent.futures import ThreadPoolExecutor

            mm_chunks = _chunk_text_for_http(masked, max_chars=450)

            def _fetch_mm_chunk(chunk: str) -> Optional[str]:
                with httpx.Client(timeout=8.0) as client:
                    resp = client.get(
                        "https://api.mymemory.translated.net/get",
                        params={"q": chunk, "langpair": f"{src}|{tgt}"},
                    )
                    if resp.status_code != 200:
                        return None
                    body = resp.json()
                    if body.get("responseStatus") not in (200, "200", None):
                        return None
                    t_txt = ((body.get("responseData") or {}).get("translatedText") or "").strip()
                    if not t_txt or "MYMEMORY WARNING" in t_txt.upper():
                        return None
                    return t_txt

            with ThreadPoolExecutor(max_workers=min(4, len(mm_chunks))) as pool:
                mm_results = list(pool.map(_fetch_mm_chunk, mm_chunks))

            if mm_results and all(isinstance(part, str) and part for part in mm_results):
                res = unmask_technical_terms(" ".join(part for part in mm_results if part), placeholders)
                if not needs_retranslation(res, tgt):
                    _TRANSLATION_CACHE[cache_key] = res
                    return res
        except Exception:
            pass

    # 3. Deterministic offline fallback preserving all technical terms (never cached so future LLM/HTTP retries work)
    translated = masked
    glossary = OFFLINE_GLOSSARY.get((src, tgt), {})
    for src_phrase, tgt_phrase in glossary.items():
        translated = re.sub(re.escape(src_phrase), tgt_phrase, translated, flags=re.IGNORECASE)

    restored = unmask_technical_terms(translated, placeholders)
    if restored == clean_text:
        lang_label = get_language_name(tgt)
        restored = f"[{lang_label}] {restored}"
    return restored


def translate_batch(
    texts: list[str],
    target_language: str,
    source_language: str = "en",
    preserve_terms: Optional[list[str]] = None,
) -> list[str]:
    """Translate a list of utterances in batched LLM calls while keeping 1:1 alignment."""
    if not texts:
        return []
    src = (source_language or "en").lower().split("-")[0]
    tgt = (target_language or "en").lower().split("-")[0]
    if src == tgt:
        return list(texts)

    # Batch uncached strings into chunks of 45 and execute in parallel for fast processing
    uncached: list[str] = []
    for t in texts:
        clean = (t or "").strip()
        if clean and not re.fullmatch(r"[\d\s.,:%+\-/*()]+", clean):
            if (src, tgt, clean) not in _TRANSLATION_CACHE and clean not in uncached:
                uncached.append(clean)

    if uncached and is_llm_configured():
        from concurrent.futures import ThreadPoolExecutor

        # Group by character budget (<= 2500 chars, <= 12 items) so Gemini never times out on huge payloads
        batches: list[list[str]] = []
        cur_batch: list[str] = []
        cur_chars = 0
        for item in uncached:
            if cur_batch and (len(cur_batch) >= 12 or cur_chars + len(item) > 2500):
                batches.append(cur_batch)
                cur_batch = [item]
                cur_chars = len(item)
            else:
                cur_batch.append(item)
                cur_chars += len(item)
        if cur_batch:
            batches.append(cur_batch)

        def _run_llm_batch(batch_slice: list[str]) -> None:
            import json as _json

            # If a single item is huge (> 2500 chars), translate its 2200-char chunks in parallel for 4x speed
            if len(batch_slice) == 1 and len(batch_slice[0]) > 2500:
                orig_clean = batch_slice[0]
                masked_big, ph_big = mask_technical_terms(orig_clean, preserve_terms)
                parts = _chunk_text_for_http(masked_big, max_chars=2200)

                def _tr_part(p: str) -> Optional[str]:
                    res = call_llm_json(
                        system_prompt=(
                            f"You are an expert technical translator from {get_language_name(src)} "
                            f"to {get_language_name(tgt)}. Preserve every __VMTERM...__ placeholder verbatim."
                        ),
                        user_prompt=f'Translate this text into {get_language_name(tgt)} and return JSON {{"t": "..."}}:\n\n{p}',
                        timeout_seconds=18.0,
                    )
                    if isinstance(res, dict) and isinstance(res.get("t"), str) and res["t"].strip():
                        return res["t"].strip()
                    return None

                with ThreadPoolExecutor(max_workers=min(4, len(parts))) as part_pool:
                    translated_parts = list(part_pool.map(_tr_part, parts))
                if translated_parts and all(translated_parts):
                    joined = "\n\n".join(p for p in translated_parts if p)
                    _TRANSLATION_CACHE[(src, tgt, orig_clean)] = unmask_technical_terms(joined, ph_big)
                return

            masked_items = [mask_technical_terms(item, preserve_terms) for item in batch_slice]
            numbered = {str(idx): m_text for idx, (m_text, _ph) in enumerate(masked_items)}
            llm_res = call_llm_json(
                system_prompt=(
                    f"You are an expert technical translator. Translate all text (even if mixed English/{get_language_name(src)}) "
                    f"into natural {get_language_name(tgt)}. Preserve every __VMTERM...__ placeholder verbatim."
                ),
                user_prompt=(
                    f"Translate every value in this JSON object into {get_language_name(tgt)} "
                    "and return valid JSON with the exact same keys:\n"
                    f"{_json.dumps(numbered, ensure_ascii=False)}"
                ),
                timeout_seconds=20.0,
            )
            if isinstance(llm_res, dict):
                for idx, (orig_clean, (_m_text, ph)) in enumerate(zip(batch_slice, masked_items)):
                    val = llm_res.get(str(idx))
                    if isinstance(val, str) and val.strip():
                        _TRANSLATION_CACHE[(src, tgt, orig_clean)] = unmask_technical_terms(val, ph)

        with ThreadPoolExecutor(max_workers=min(4, len(batches))) as pool:
            list(pool.map(_run_llm_batch, batches))

    still_uncached = [
        t
        for t in uncached
        if (src, tgt, t) not in _TRANSLATION_CACHE
    ]
    if still_uncached:
        from concurrent.futures import ThreadPoolExecutor

        with ThreadPoolExecutor(max_workers=min(8, len(still_uncached))) as pool:
            list(
                pool.map(
                    lambda item: translate_text(
                        item,
                        target_language=tgt,
                        source_language=src,
                        preserve_terms=preserve_terms,
                        skip_llm=True,
                    ),
                    still_uncached,
                )
            )

    return [
        translate_text(t, target_language=tgt, source_language=src, preserve_terms=preserve_terms, skip_llm=True)
        for t in texts
    ]


def translate_structured_dict(
    payload: Any,
    target_language: str,
    source_language: str = "en",
    preserve_terms: Optional[list[str]] = None,
) -> Any:
    """Recursively translate string values inside a structured dict using a single batched pass."""
    skip_keys = {
        "start_timestamp",
        "end_timestamp",
        "start_seconds",
        "end_seconds",
        "chapter_type",
        "style_key",
        "language",
        "storage_key",
    }

    collected: list[str] = []

    def _collect(node: Any) -> None:
        if isinstance(node, str):
            if node.strip():
                collected.append(node)
        elif isinstance(node, list):
            for item in node:
                _collect(item)
        elif isinstance(node, dict):
            for k, v in node.items():
                if k not in skip_keys:
                    _collect(v)

    _collect(payload)
    if collected:
        translate_batch(collected, target_language, source_language, preserve_terms)

    def _apply(node: Any) -> Any:
        if isinstance(node, str):
            return translate_text(node, target_language, source_language, preserve_terms, skip_llm=True)
        if isinstance(node, list):
            return [_apply(item) for item in node]
        if isinstance(node, dict):
            return {
                k: (v if k in skip_keys else _apply(v))
                for k, v in node.items()
            }
        return node

    return _apply(payload)
