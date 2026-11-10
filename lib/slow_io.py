"""Reading folders that may never answer.

A project folder on Google Drive (streamed, not mirrored) can leave a
read waiting for as long as Drive takes to fetch the file, or forever if
it is offline. Anything that reads the project folder from the app goes
through here: it runs in a background thread, the app stops waiting after
a time limit, and the thread is a daemon, so a read Drive never answers
can neither freeze the page nor keep the app from closing.
"""

import asyncio
import threading


class DriveTimeout(Exception):
    """A folder or file did not answer in time. The message says which."""


def call_with_timeout(fn, *args, timeout: float, what: str = ""):
    """``fn(*args)``, or :class:`DriveTimeout` after ``timeout`` seconds.
    For code already running in a background thread."""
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


async def run_with_timeout(fn, *args, timeout: float, what: str = ""):
    """``await``-able :func:`call_with_timeout`, for the app's event loop."""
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
