"""Hands and eyes for the adapters of `playthrough`: a window under X11 (emulator, VM, native engine) or an
Android phone or emulator through adb. Same methods, coordinates of the GAME screen."""
import shutil
import subprocess
import time


def _run(cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, **kw)
    if r.returncode:
        err = r.stderr if isinstance(r.stderr, str) else r.stderr.decode(errors="replace")
        raise RuntimeError(f"{cmd[0]}: {err.strip()[:200]}")
    return r.stdout


class _Area:
    """Where the game picture is on the display: (x, y, width, height) in display pixels."""

    def __init__(self, game_size, area):
        self.game, self.area = game_size, area

    def point(self, x, y):
        ax, ay, aw, ah = self.area
        return round(ax + (x + .5) * aw / self.game[0]), round(ay + (y + .5) * ah / self.game[1])


class X11Input(_Area):
    def __init__(self, display, game_size, area, run=_run, sleep=time.sleep):
        super().__init__(game_size, area)
        self.display, self.run, self.sleep = display, run, sleep

    def _xdotool(self, *args):
        self.run(["env", f"DISPLAY={self.display}", "xdotool", *map(str, args)])

    def move(self, x, y):
        self._xdotool("mousemove", *self.point(x, y))

    def click(self, x, y, button=1, hold=0.08):
        """Pressed for a while: old games poll the button once per step and miss an instant click."""
        self.move(x, y)
        self.sleep(hold)
        self._xdotool("mousedown", button)
        self.sleep(hold)
        self._xdotool("mouseup", button)

    def secondary(self, x, y):
        self.click(x, y, button=3)

    def drag(self, x0, y0, x1, y1, button=1, hold=0.08):
        self.move(x0, y0)
        self._xdotool("mousedown", button)
        self.sleep(hold)
        self.move(x1, y1)
        self.sleep(hold)
        self._xdotool("mouseup", button)

    def key(self, name):
        self._xdotool("key", name)

    def screenshot(self, path):
        x, y, w, h = self.area
        self.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "x11grab", "-video_size", f"{w}x{h}",
                  "-i", f"{self.display}+{x},{y}", "-frames:v", "1", path])


class AdbInput(_Area):
    LONG_PRESS_MS = 900     # above the 400-500 ms of Android's own long press

    def __init__(self, game_size, area, serial=None, adb=None, run=_run):
        super().__init__(game_size, area)
        self.cmd = [adb or shutil.which("adb") or "adb", *(["-s", serial] if serial else [])]
        self.run = run

    def _input(self, *args):
        self.run([*self.cmd, "shell", "input", *map(str, args)])

    def click(self, x, y):
        self._input("tap", *self.point(x, y))

    def secondary(self, x, y):
        """Long press: a swipe that stays on the same point."""
        p = self.point(x, y)
        self._input("swipe", *p, *p, self.LONG_PRESS_MS)

    def drag(self, x0, y0, x1, y1, ms=600):
        self._input("swipe", *self.point(x0, y0), *self.point(x1, y1), ms)

    def key(self, name):
        self._input("keyevent", name)

    def screenshot(self, path):
        with open(path, "wb") as f:
            f.write(self.run([*self.cmd, "exec-out", "screencap", "-p"]))
