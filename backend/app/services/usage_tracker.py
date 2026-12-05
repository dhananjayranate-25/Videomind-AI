import logging
import queue
import threading
from typing import Optional

from app.core import database as db_module
from app.models.api_usage_log import APIUsageLog

logger = logging.getLogger(__name__)

_LOG_QUEUE: queue.Queue[dict] = queue.Queue(maxsize=2000)
_WORKER_STARTED = False
_WORKER_LOCK = threading.Lock()


def _usage_writer_loop() -> None:
    while True:
        item = _LOG_QUEUE.get()
        db = None
        try:
            db = db_module.SessionLocal()
            entry = APIUsageLog(**item)
            db.add(entry)
            db.commit()
        except Exception as exc:
            logger.debug("Skipping API usage log write: %s", exc)
        finally:
            if db is not None:
                db.close()
            _LOG_QUEUE.task_done()


def _ensure_writer_started() -> None:
    global _WORKER_STARTED
    if _WORKER_STARTED:
        return
    with _WORKER_LOCK:
        if not _WORKER_STARTED:
            t = threading.Thread(target=_usage_writer_loop, daemon=True)
            t.start()
            _WORKER_STARTED = True


def record_api_usage(
    provider: str,
    model_name: str,
    operation: str,
    input_tokens: int = 0,
    output_tokens: int = 0,
    total_tokens: int = 0,
    status: str = "success",
    error_detail: Optional[str] = None,
) -> None:
    """Enqueue an API usage event non-blockingly so caller DB transactions never contend."""
    try:
        _ensure_writer_started()
        computed_total = total_tokens or (input_tokens + output_tokens)
        _LOG_QUEUE.put_nowait(
            {
                "provider": provider,
                "model_name": model_name,
                "operation": operation,
                "requests_count": 1,
                "input_tokens": max(0, int(input_tokens)),
                "output_tokens": max(0, int(output_tokens)),
                "total_tokens": max(0, int(computed_total)),
                "status": status,
                "error_detail": (error_detail[:500] if error_detail else None),
            }
        )
    except Exception as exc:
        logger.debug("Skipping API usage enqueue: %s", exc)
