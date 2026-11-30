"""Screen grabber: captures one monitor rect on a worker thread and emits QImages."""
from __future__ import annotations

import logging
import threading
import time

from PySide6.QtCore import QObject, Qt, QThread, Signal
from PySide6.QtGui import QImage

FPS = 24
INTERVAL = 1.0 / FPS
MAX_SIDE = 1280
MAX_FAILURES = 30      # consecutive failed grabs before the worker gives up (~1.25 s at 24 fps)

log = logging.getLogger(__name__)


class _Worker(QThread):
    grabbed = Signal(QImage)
    failed = Signal(str)

    def __init__(self, grabber: "ScreenGrabber") -> None:
        super().__init__()
        self._g = grabber

    def run(self) -> None:
        import mss  # created in this thread: mss objects are not thread-safe

        try:
            sct = mss.mss()
        except Exception as exc:
            log.exception("Screen capture could not start")
            self.failed.emit(f"Screen capture could not start: {exc}")
            return
        failures = 0
        with sct:
            next_t = time.monotonic()
            while not self.isInterruptionRequested():
                x, y, w, h = self._g._target()
                if w > 0 and h > 0:
                    try:
                        shot = sct.grab({"left": x, "top": y, "width": w, "height": h})
                        img = QImage(bytes(shot.bgra), shot.width, shot.height,
                                     shot.width * 4, QImage.Format_RGB32).copy()
                        if max(img.width(), img.height()) > MAX_SIDE:
                            img = img.scaled(MAX_SIDE, MAX_SIDE, Qt.KeepAspectRatio,
                                             Qt.SmoothTransformation)
                        self.grabbed.emit(img)
                        failures = 0
                    except Exception as exc:
                        failures += 1
                        if failures == 1:
                            log.warning("Screen grab failed: %s", exc)
                        if failures >= MAX_FAILURES:   # monitor gone / secure desktop: stop, tell the UI
                            log.error("Screen capture stopped after %d failed grabs", failures)
                            self.failed.emit(f"Screen capture stopped: {exc}")
                            return
                next_t += INTERVAL
                delay = next_t - time.monotonic()
                if delay > 0:
                    self.msleep(int(delay * 1000))
                else:
                    next_t = time.monotonic()  # slow grab: skip, never queue


class ScreenGrabber(QObject):
    frame = Signal(QImage)
    failed = Signal(str)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._lock = threading.Lock()
        self._rect = (0, 0, 0, 0)
        self._worker: _Worker | None = None
        self._zombies: list[_Worker] = []

    def _target(self) -> tuple[int, int, int, int]:
        with self._lock:
            return self._rect

    def set_target(self, x: int, y: int, w: int, h: int) -> None:
        with self._lock:
            self._rect = (int(x), int(y), int(w), int(h))

    @property
    def running(self) -> bool:
        return self._worker is not None

    def start(self) -> None:
        if self._worker is not None:
            return
        w = _Worker(self)
        # Queued connection delivers frames on the thread that owns this QObject (GUI).
        w.grabbed.connect(self._on_frame, Qt.QueuedConnection)
        w.failed.connect(self._on_failed, Qt.QueuedConnection)
        self._worker = w
        w.start()

    def stop(self) -> None:
        w, self._worker = self._worker, None
        if w is None:
            return
        for sig in (w.grabbed, w.failed):
            try:
                sig.disconnect()
            except (RuntimeError, TypeError):
                pass
        w.requestInterruption()
        if not w.wait(2000):
            # Still running: keep a reference so Qt never destroys a live QThread.
            self._zombies.append(w)
            w.finished.connect(lambda w=w: self._zombies.remove(w) if w in self._zombies else None)

    def _on_frame(self, img: QImage) -> None:
        if self._worker is not None:
            self.frame.emit(img)

    def _on_failed(self, message: str) -> None:
        if self._worker is not None:
            self.stop()          # worker already exited; free it so start() can retry later
            self.failed.emit(message)


WALL_FPS = 5
WALL_INTERVAL = 1.0 / WALL_FPS
THUMB_MAX_SIDE = 640


class _MultiWorker(QThread):
    grabbed = Signal(str, QImage)
    failed = Signal(str)

    def __init__(self, grabber: "MultiGrabber") -> None:
        super().__init__()
        self._g = grabber

    def run(self) -> None:
        import mss  # created in this thread: mss objects are not thread-safe

        try:
            sct = mss.mss()
        except Exception as exc:
            log.exception("Screen capture could not start")
            self.failed.emit(f"Screen capture could not start: {exc}")
            return
        failures = 0
        failing: set[str] = set()
        with sct:
            next_t = time.monotonic()
            while not self.isInterruptionRequested():
                targets = self._g.targets()
                failing &= set(targets)
                ok = 0
                last_exc: Exception | None = None
                for device, (x, y, w, h) in targets.items():
                    if self.isInterruptionRequested():
                        return
                    try:
                        shot = sct.grab({"left": x, "top": y, "width": w, "height": h})
                        img = QImage(bytes(shot.bgra), shot.width, shot.height,
                                     shot.width * 4, QImage.Format_RGB32).copy()
                        if max(img.width(), img.height()) > THUMB_MAX_SIDE:
                            img = img.scaled(THUMB_MAX_SIDE, THUMB_MAX_SIDE, Qt.KeepAspectRatio,
                                             Qt.FastTransformation)
                        self.grabbed.emit(device, img)
                        ok += 1
                        if device in failing:
                            failing.discard(device)
                            log.info("Grab recovered for %s", device)
                    except Exception as exc:
                        last_exc = exc
                        if device not in failing:
                            failing.add(device)
                            log.warning("Grab failed for %s: %s", device, exc)
                if ok:
                    failures = 0
                elif targets:
                    failures += 1
                    if failures >= MAX_FAILURES:
                        log.error("Screen capture stopped after %d failed ticks", failures)
                        self.failed.emit(f"Screen capture stopped: {last_exc}")
                        return
                next_t += WALL_INTERVAL
                delay = next_t - time.monotonic()
                if delay > 0:
                    self.msleep(int(delay * 1000))
                else:
                    next_t = time.monotonic()  # slow grab: skip, never queue


class MultiGrabber(QObject):
    frame = Signal(str, QImage)
    failed = Signal(str)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._lock = threading.Lock()
        self._targets: dict[str, tuple[int, int, int, int]] = {}
        self._worker: _MultiWorker | None = None
        self._zombies: list[_MultiWorker] = []

    def set_targets(self, targets: dict[str, tuple[int, int, int, int]]) -> None:
        clean = {}
        for k, (x, y, w, h) in targets.items():
            if int(w) > 0 and int(h) > 0:
                clean[k] = (int(x), int(y), int(w), int(h))
        with self._lock:
            self._targets = clean

    def targets(self) -> dict[str, tuple[int, int, int, int]]:
        with self._lock:
            return dict(self._targets)

    @property
    def running(self) -> bool:
        return self._worker is not None

    def start(self) -> None:
        if self._worker is not None:
            return
        w = _MultiWorker(self)
        w.grabbed.connect(self._on_frame, Qt.QueuedConnection)
        w.failed.connect(self._on_failed, Qt.QueuedConnection)
        self._worker = w
        w.start()

    def stop(self) -> None:
        w, self._worker = self._worker, None
        if w is None:
            return
        for sig in (w.grabbed, w.failed):
            try:
                sig.disconnect()
            except (RuntimeError, TypeError):
                pass
        w.requestInterruption()
        if not w.wait(2000):
            self._zombies.append(w)
            w.finished.connect(lambda w=w: self._zombies.remove(w) if w in self._zombies else None)

    def _on_frame(self, device: str, img: QImage) -> None:
        if self._worker is not None:
            self.frame.emit(device, img)

    def _on_failed(self, message: str) -> None:
        if self._worker is not None:
            self.stop()
            self.failed.emit(message)
