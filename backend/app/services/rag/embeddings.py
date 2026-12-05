import hashlib
import math
import re
from typing import Sequence

import httpx

from app.core.config import get_settings
from app.services.usage_tracker import record_api_usage

EMBED_DIM = 256
WORD_RE = re.compile(r"[a-zA-Z0-9_\u0900-\u097F]+")


def _local_hashed_embedding(text: str, dim: int = EMBED_DIM) -> list[float]:
    """Deterministic L2-normalized word + 3-gram feature hash embedding for fast local semantic search."""
    vec = [0.0] * dim
    tokens = WORD_RE.findall((text or "").lower())
    if not tokens:
        return vec

    for tok in tokens:
        idx = int(hashlib.md5(tok.encode("utf-8")).hexdigest(), 16) % dim
        vec[idx] += 1.0
        if len(tok) >= 4:
            for i in range(len(tok) - 2):
                gram = tok[i : i + 3]
                g_idx = int(hashlib.md5(gram.encode("utf-8")).hexdigest(), 16) % dim
                vec[g_idx] += 0.35

    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [round(v / norm, 6) for v in vec]


def compute_embedding(text: str, use_remote: bool = False) -> list[float]:
    """Compute vector embedding locally in <1ms for fast 10h+ chunk indexing, or remotely when requested."""
    settings = get_settings()
    clean = (text or "").strip()[:6000]
    if not clean:
        return [0.0] * EMBED_DIM

    if use_remote and settings.OPENAI_API_KEY.strip():
        try:
            with httpx.Client(timeout=15.0) as client:
                resp = client.post(
                    "https://api.openai.com/v1/embeddings",
                    headers={"Authorization": f"Bearer {settings.OPENAI_API_KEY.strip()}"},
                    json={"model": "text-embedding-3-small", "input": clean},
                )
            if resp.status_code == 200:
                body = resp.json()
                usage = body.get("usage") or {}
                record_api_usage(
                    provider="openai",
                    model_name="text-embedding-3-small",
                    operation="embedding",
                    input_tokens=int(usage.get("prompt_tokens", 0)),
                    total_tokens=int(usage.get("total_tokens", 0)),
                    status="success",
                )
                return body["data"][0]["embedding"]
        except Exception:
            pass

    if use_remote and settings.GEMINI_API_KEY.strip():
        try:
            with httpx.Client(timeout=15.0) as client:
                resp = client.post(
                    "https://generativelanguage.googleapis.com/v1beta/models/text-embedding-004:embedContent",
                    params={"key": settings.GEMINI_API_KEY.strip()},
                    json={"content": {"parts": [{"text": clean}]}},
                )
            if resp.status_code == 200:
                record_api_usage("gemini", "text-embedding-004", "embedding", status="success")
                return resp.json()["embedding"]["values"]
        except Exception:
            pass

    return _local_hashed_embedding(clean)


def cosine_similarity(a: Sequence[float], b: Sequence[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0.0 or nb == 0.0:
        return 0.0
    return dot / (na * nb)
