# Why does الأساسي's WebView ignore injected touches? Try the remaining routes and record pixel diffs.
import subprocess, time, os, io, re
from PIL import Image, ImageChops

os.makedirs("shots", exist_ok=True)
MAIN = "com.YouSaKinG.app"
ACT = MAIN + "/com.YouSaKinG.app.MainActivity"

def sh(*a):
    return subprocess.run(a, capture_output=True, text=True)

def cap():
    return subprocess.run(["adb", "exec-out", "screencap", "-p"], capture_output=True).stdout

def save(n, d):
    open("shots/%s.png" % n, "wb").write(d); print("shot", n, flush=True)

def diff(a, b):
    ia = Image.open(io.BytesIO(a)).convert("L").crop((0, 120, 1080, 2460))
    ib = Image.open(io.BytesIO(b)).convert("L").crop((0, 120, 1080, 2460))
    h = ImageChops.difference(ia, ib).histogram()
    return round(sum(h[25:]) / (ia.size[0] * ia.size[1]) * 100, 2)

def step(name, cmd, wait=3.5, prev=None):
    r = sh("adb", *cmd)
    time.sleep(wait)
    cur = cap(); save(name, cur)
    print(name, "diff%:", diff(prev, cur) if prev else "-", "err:", (r.stderr or "").strip()[:100], flush=True)
    return cur

sh("adb", "shell", "wm", "size", "1080x2460")
sh("adb", "shell", "wm", "density", "480")
sh("adb", "shell", "settings", "put", "system", "font_scale", "1.0")
sh("adb", "shell", "settings", "put", "global", "block_untrusted_touches", "0")
sh("adb", "shell", "settings", "put", "secure", "block_untrusted_touches", "0")
for g in ["android.permission.READ_MEDIA_AUDIO", "android.permission.POST_NOTIFICATIONS",
          "android.permission.READ_EXTERNAL_STORAGE"]:
    sh("adb", "shell", "pm", "grant", MAIN, g)
sh("adb", "shell", "am", "force-stop", MAIN)
sh("adb", "shell", "am", "start", "-n", ACT)
time.sleep(20)
print("focus:", sh("adb", "shell", "dumpsys", "window", "|", "grep", "-i", "mCurrentFocus").stdout.strip(), flush=True)

base = cap(); save("q0-base", base)

# 1. touch blocked by an overlay?
print("obscured:", sh("adb", "shell", "dumpsys", "window", "windows", "|", "grep", "-iE", "obscur", "|", "head", "-5").stdout.strip(), flush=True)

cur = step("q1-d0", ["shell", "input", "-d", "0", "tap", "540", "1515"], 4, base)
cur = step("q2-block0", ["shell", "input", "tap", "540", "1515"], 4, cur)

# 2. raw event injection (needs root; the emulator image allows it)
print("root:", sh("adb", "root").stdout.strip(), flush=True)
time.sleep(4)
devs = sh("adb", "shell", "ls", "/dev/input/").stdout.split()
print("devices:", devs, flush=True)
dev = None
for d in devs:
    info = sh("adb", "shell", "getevent", "-pl", "/dev/input/" + d).stdout
    if "ABS_MT_POSITION_X" in info and "32767" in info:
        dev = "/dev/input/" + d
        print("touch dev:", d, flush=True)
        break
if dev:
    def ev(t, c, v):
        sh("adb", "shell", "sendevent", dev, str(t), str(c), str(v))
    x = int(540 * 32767 / 1080); y = int(1515 * 32767 / 1920)
    ev(3, 57, 1); ev(3, 53, x); ev(3, 54, y); ev(1, 330, 1); ev(0, 0, 0)
    time.sleep(0.15)
    ev(3, 57, -1); ev(1, 330, 0); ev(0, 0, 0)
    time.sleep(4)
    cur2 = cap(); save("q3-sendevent", cur2)
    print("q3-sendevent diff%:", diff(cur, cur2), flush=True)
    cur = cur2

# 3. what does logcat say while a tap happens?
sh("adb", "logcat", "-c")
sh("adb", "shell", "input", "tap", "540", "1515")
time.sleep(3)
lg = sh("adb", "logcat", "-d", "-v", "brief").stdout
keep = [l for l in lg.splitlines() if re.search(r"(?i)touch|motion|input|webview", l)][-25:]
print("logcat:", " | ".join(keep)[:1800], flush=True)
print("DONE", flush=True)
