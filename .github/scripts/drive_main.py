"""Capture الأساسي 5.4.7 alone on the 360dp emulator.

The combined run drives Pro first and the emulator dies before the main pass finishes, so main gets its own
boot. Coordinates are the ones Pro reported in the last combined run (same 360dp layout).
"""
import subprocess, time, os, re

os.makedirs("shots", exist_ok=True)
MAIN = "com.YouSaKinG.app"
ACT = MAIN + "/com.YouSaKinG.app.MainActivity"
NAV = (324, 1763)
SRC = (273, 432)
INPUT = (770, 435)
RADIO = (540, 321)
LIBRARY = (192, 321)
CAT = (514, 543)
RECITER = (540, 1026)
RIWAYA = (290, 1026)


def sh(*a):
    return subprocess.run(a, capture_output=True, text=True)


def held(x, y, wait=2.5):
    # main's WebView ignores a short synthetic tap; a held touch works.
    sh("adb", "shell", "input", "swipe", str(int(x)), str(int(y)), str(int(x)), str(int(y)), "90")
    time.sleep(wait)


def shot(tag):
    path = "shots/%s.png" % tag
    for _ in range(4):
        sh("adb", "shell", "screencap", "-p", "/sdcard/%s.png" % tag)
        r = sh("adb", "pull", "/sdcard/%s.png" % tag, path)
        size = os.path.getsize(path) if os.path.exists(path) else 0
        if size > 20000:
            break
        print("retry", tag, size, (r.stderr or "").strip()[:160], flush=True)
        time.sleep(2)
    print("SHOT", tag, os.path.getsize(path) if os.path.exists(path) else -1, flush=True)


def lime_button():
    from PIL import Image
    sh("adb", "shell", "screencap", "-p", "/sdcard/find.png")
    sh("adb", "pull", "/sdcard/find.png", "/tmp/find.png")
    try:
        im = Image.open("/tmp/find.png").convert("RGB")
    except Exception:
        return False
    w, h = im.size
    px = im.load()
    xs, ys = [], []
    for y in range(h // 2, h, 3):
        for x in range(0, w, 3):
            r, g, b = px[x, y]
            if 140 < r < 240 and g > 220 and b < 100:
                xs.append(x); ys.append(y)
    if len(xs) < 200:
        return False
    xs.sort(); ys.sort()
    cx, cy = xs[len(xs) // 2], ys[len(ys) // 2]
    print("lime at", cx, cy, flush=True)
    sh("adb", "shell", "input", "tap", str(cx), str(cy))
    time.sleep(2.5)
    return True


sh("adb", "shell", "wm", "size", "1080x1920")
sh("adb", "shell", "wm", "density", "480")
sh("adb", "shell", "settings", "put", "system", "font_scale", "1.0")
sh("adb", "shell", "am", "force-stop", MAIN)
sh("adb", "shell", "am", "start", "-W", "-n", ACT, "--es", "tab", "online")
time.sleep(18)
# main's welcome card is a WebView overlay that ignores synthetic taps; its "seen" flag is written when it is
# shown, so a relaunch is the reliable way past it.
sh("adb", "shell", "am", "force-stop", MAIN)
time.sleep(1)
sh("adb", "shell", "am", "start", "-W", "-n", ACT, "--es", "tab", "online")
time.sleep(18)
for _ in range(3):
    if not lime_button():
        break
    time.sleep(2)

held(*NAV, wait=5)
shot("main-songs")
held(*SRC, wait=2.5)
shot("main-sources")
held(*SRC, wait=2)
held(*INPUT, wait=1.5)
sh("adb", "shell", "input", "text", "fairuz")
time.sleep(1)
sh("adb", "shell", "input", "keyevent", "66")
time.sleep(16)
sh("adb", "shell", "input", "keyevent", "4")
time.sleep(1)
shot("main-results")
held(*RADIO, wait=3.5)
shot("main-radio")
sh("adb", "shell", "input", "swipe", "540", "1500", "540", "700", "300")
time.sleep(1.5)
shot("main-radio2")
held(*CAT, wait=3.5)
shot("main-radio-playing")
held(*LIBRARY, wait=3.5)
shot("main-library")
held(*RECITER, wait=3)
shot("main-dlg-reciter")
sh("adb", "shell", "input", "keyevent", "4")
time.sleep(1.5)
held(*RIWAYA, wait=3)
shot("main-dlg-riwayat")
print("DONE", flush=True)
