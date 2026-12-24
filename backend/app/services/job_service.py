"""Background job runner so long audio processing never blocks HTTP requests.

Uses a bounded ``ThreadPoolExecutor`` inside the Flask process for simple
deployments. For heavy production workloads on Render, document and swap the
submission hook for a dedicated worker queue (e.g. Celery or RQ) via
``app.config['JOB_EXECUTOR_SUBMIT']``.
"""

from __future__ import annotations

import logging
import threading
import uuid
from concurrent.futures import Future, ThreadPoolExecutor
from typing import Any, Callable

from flask import current_app


logger = logging.getLogger(__name__)

_lock = threading.Lock()
_executor: ThreadPoolExecutor | None = None
_active_futures: dict[str, Future[Any]] = {}


def _get_executor(max_workers: int = 2) -> ThreadPoolExecutor:
    global _executor
    with _lock:
        if _executor is None:
            _executor = ThreadPoolExecutor(
                max_workers=max(1, max_workers),
                thread_name_prefix="podvision-worker",
            )
        return _executor


def submit_background_job(
    *,
    fn: Callable[..., Any],
    kwargs: dict[str, Any],
    max_workers: int = 2,
    job_id: str | None = None,
) -> str:
    """Schedule ``fn(**kwargs)`` to run asynchronously and return a ``job_id``."""
    resolved_job_id = job_id or uuid.uuid4().hex

    # Allow deployments or tests to override job execution (e.g. Celery, RQ, or sync runner).
    try:
        custom_submit = current_app.config.get("JOB_EXECUTOR_SUBMIT")
        app_obj = current_app._get_current_object()  # type: ignore[attr-defined]
    except RuntimeError:
        custom_submit = None
        app_obj = None

    if callable(custom_submit):
        custom_submit(job_id=resolved_job_id, fn=fn, kwargs=kwargs)
        return resolved_job_id

    def _run_with_context() -> None:
        try:
            if app_obj is not None:
                with app_obj.app_context():
                    fn(**kwargs)
            else:
                fn(**kwargs)
        except Exception:
            logger.exception("Unhandled exception in background job %s", resolved_job_id)
        finally:
            with _lock:
                _active_futures.pop(resolved_job_id, None)

    executor = _get_executor(max_workers=max_workers)
    future = executor.submit(_run_with_context)
    with _lock:
        _active_futures[resolved_job_id] = future
    return resolved_job_id


def wait_for_job(job_id: str, timeout: float = 10.0) -> bool:
    """Wait for an in-process job future to finish (useful in automated tests)."""
    with _lock:
        future = _active_futures.get(job_id)
    if future is None:
        return True
    future.result(timeout=timeout)
    return True
