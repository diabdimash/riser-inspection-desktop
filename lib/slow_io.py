"""Reads from folders that may never answer.

A streamed Google Drive folder can hang a read forever if Drive is offline.
So reads run in daemon threads with a time limit: a stuck one can't freeze
the page or stop the app from closing.
"""

import asyncio
import threading


class DriveTimeout(Exception):
    """A folder or file did not answer in time. The message says which."""


def call_with_timeout(fn, *args, timeout: float, what: str = ""):
    """fn(*args), or DriveTimeout after `timeout` seconds. For code already off the UI thread."""
    box: dict = {}
    finished = threading.Event()

    def target():
        try:
            box["result"] = fn(*args)
        except BaseException as e:  # handed to the caller below
            box["error"] = e
        finally:
            finished.set()

    threading.Thread(target=target, daemon=True, name=f"read {what}").start()
    if not finished.wait(timeout):
        raise DriveTimeout(what or getattr(fn, "__name__", "read"))
    if "error" in box:
        raise box["error"]
    return box["result"]


def parallel_map(fn, items, workers: int = 4) -> list:
    """[fn(item) for item in items], a few at a time, results in order.

    Used for a joint's photos so Drive fetches them together. `fn` should
    handle its own errors; one that escapes is raised after everything finishes.
    """
    items = list(items)
    results: list = [None] * len(items)
    errors: list = []
    next_index = [0]
    lock = threading.Lock()

    def worker():
        while True:
            with lock:
                i = next_index[0]
                if i >= len(items):
                    return
                next_index[0] += 1
            try:
                results[i] = fn(items[i])
            except BaseException as e:
                errors.append(e)

    threads = [threading.Thread(target=worker, daemon=True, name="read photo")
               for _ in range(max(1, min(workers, len(items))))]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    if errors:
        raise errors[0]
    return results


async def run_with_timeout(fn, *args, timeout: float, what: str = ""):
    """Async call_with_timeout, for the app's event loop."""
    loop = asyncio.get_running_loop()
    future = loop.create_future()

    def settle(result, error):
        if future.done():  # gave up waiting already
            return
        if error is not None:
            future.set_exception(error)
        else:
            future.set_result(result)

    def target():
        try:
            outcome = (fn(*args), None)
        except BaseException as e:
            outcome = (None, e)
        try:
            loop.call_soon_threadsafe(settle, *outcome)
        except RuntimeError:
            pass  # the app closed while Drive was still answering

    threading.Thread(target=target, daemon=True, name=f"read {what}").start()
    try:
        return await asyncio.wait_for(future, timeout)
    except asyncio.TimeoutError:
        raise DriveTimeout(what or getattr(fn, "__name__", "read")) from None
