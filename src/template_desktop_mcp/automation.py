"""Runs desktop work on one dedicated thread.

Desktop applications are driven one step at a time, and Windows COM objects may only be
used on the thread that created them. So every call that touches the desktop goes through
``AutomationThread.run``, and the MCP protocol stays responsive meanwhile.
"""

from __future__ import annotations

import asyncio
import contextvars
import queue
import sys
import threading
from collections.abc import Callable
from concurrent.futures import Future
from typing import Any

from .errors import CodedToolError, ErrorCode


class AutomationThread:
    def __init__(self, timeout_seconds: float) -> None:
        self._timeout = timeout_seconds
        self._jobs: queue.SimpleQueue[tuple[Future[Any], Callable[[], Any]]] = queue.SimpleQueue()
        self._abandoned: Future[Any] | None = None
        # A daemon thread, so a hung application cannot keep this process alive. The worker
        # kills it about half a second after closing stdin.
        threading.Thread(target=self._work, name="automation", daemon=True).start()

    async def run[T](self, function: Callable[..., T], *args: Any) -> T:
        """Run ``function(*args)`` on the automation thread, after the calls before it.

        A running call cannot be interrupted. When one takes too long, the caller gets
        TIMEOUT and later calls get BUSY until it returns.
        """
        if self._abandoned and not self._abandoned.done():
            raise CodedToolError(
                ErrorCode.BUSY, "an earlier action is still running in the application; try again later"
            )
        job: Future[T] = Future()
        context = contextvars.copy_context()
        self._jobs.put((job, lambda: context.run(function, *args)))
        try:
            return await asyncio.wait_for(asyncio.wrap_future(job), self._timeout)
        except (TimeoutError, asyncio.CancelledError) as exc:
            if isinstance(exc, TimeoutError) and job.done() and not job.cancelled():
                return job.result()  # it ended just in time, or raised TimeoutError itself
            started = not job.cancel()
            if started:
                self._abandoned = job
            if isinstance(exc, asyncio.CancelledError):
                raise
            detail = (
                "the action did not finish in time and may still complete; check before repeating it"
                if started
                else "the action was not started because earlier actions took too long"
            )
            raise CodedToolError(ErrorCode.TIMEOUT, detail) from None

    def _work(self) -> None:
        _initialize_com()
        while True:
            job, function = self._jobs.get()
            if not job.set_running_or_notify_cancel():
                continue
            try:
                job.set_result(function())
            except BaseException as exc:  # the caller re-raises it
                job.set_exception(exc)


def _initialize_com() -> None:
    """Join a single-threaded COM apartment, which most desktop applications need."""
    if sys.platform == "win32":
        import ctypes

        ctypes.windll.ole32.CoInitializeEx(None, 2)  # COINIT_APARTMENTTHREADED
