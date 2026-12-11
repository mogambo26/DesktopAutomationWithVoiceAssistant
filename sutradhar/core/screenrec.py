"""Built-in screen recorder: no OBS, no setup.  mss grabs frames, ffmpeg (bundled with imageio-ffmpeg) encodes H.264.

Frames are paced against the wall clock (repeating the last frame if the grab is slow), so a 2-minute recording
is 2 minutes long on playback.  Audio capture is not included (Windows needs a loopback driver for that); use OBS
if you need system audio.
"""
from __future__ import annotations

import subprocess
import threading
import time
from pathlib import Path


class RecorderUnavailable(Exception):
    pass


def available() -> bool:
    try:
        import imageio_ffmpeg  # noqa: F401
        import mss  # noqa: F401
        return True
    except ImportError:
        return False


class ScreenRecorder:
    def __init__(self, out_dir: Path, fps: int = 15, grab=None, monitor: int = 1):
        self.out_dir, self.fps, self.monitor = out_dir, fps, monitor
        self._grab = grab                         # injectable for tests: () -> (width, height, bgra_bytes)
        self.path: Path | None = None
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._proc: subprocess.Popen | None = None
        self.frames = 0
        self.error: str | None = None

    @property
    def active(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def _frames(self):
        if self._grab:
            while True:
                yield self._grab()
        import mss
        with mss.mss() as sct:
            mon = sct.monitors[min(self.monitor, len(sct.monitors) - 1)]
            while True:
                shot = sct.grab(mon)
                yield shot.width, shot.height, shot.bgra

    def start(self) -> Path:
        try:
            import imageio_ffmpeg
            exe = imageio_ffmpeg.get_ffmpeg_exe()
        except ImportError as exc:
            raise RecorderUnavailable("imageio-ffmpeg") from exc
        if not self._grab:
            try:
                import mss  # noqa: F401
            except ImportError as exc:
                raise RecorderUnavailable("mss") from exc
        self.out_dir.mkdir(parents=True, exist_ok=True)
        self.path = self.out_dir / time.strftime("Screen_%Y%m%d_%H%M%S.mp4")
        self._stop.clear()
        ready = threading.Event()
        self._thread = threading.Thread(target=self._run, args=(exe, ready), daemon=True, name="Sutradhar-ScreenRec")
        self._thread.start()
        ready.wait(5)
        if self.error:
            raise RecorderUnavailable(self.error)
        return self.path

    def _run(self, exe: str, ready: threading.Event):
        try:
            frames = self._frames()
            w, h, data = next(frames)
            cmd = [exe, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{w}x{h}", "-r", str(self.fps),
                   "-i", "-", "-an", "-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2", "-c:v", "libx264", "-preset", "ultrafast",
                   "-crf", "27", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(self.path)]
            flags = 0x08000000 if hasattr(subprocess, "CREATE_NO_WINDOW") else 0
            self._proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=flags)
            ready.set()
            t0, last = time.perf_counter(), data
            while not self._stop.is_set():
                due = int((time.perf_counter() - t0) * self.fps) + 1
                if self.frames < due:
                    try:
                        w2, h2, data = next(frames)
                        if (w2, h2) == (w, h):
                            last = data
                    except StopIteration:
                        pass
                    while self.frames < due:                 # catch up by repeating the newest frame
                        self._proc.stdin.write(last)
                        self.frames += 1
                else:
                    time.sleep(0.004)
        except Exception as exc:
            self.error = f"{type(exc).__name__}: {exc}"
            ready.set()
        finally:
            try:
                if self._proc and self._proc.stdin:
                    self._proc.stdin.close()
                if self._proc:
                    self._proc.wait(timeout=30)
            except Exception:
                pass

    def stop(self) -> Path | None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=40)
        return self.path if self.path and self.path.exists() else None
