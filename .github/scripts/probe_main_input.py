# Why do synthetic touches not reach الأساسي's WebView? Try every injection route and record what changes.
import subprocess, time, os, io
from PIL import Image, ImageChops

os.makedirs("shots", exist_ok=True)
MAIN = "com.YouSaKinG.app"
ACT = MAIN + "/com.YouSaKinG.app.MainActivity"
S = 3

def sh(*a):
    return subprocess.run(a, capture_output=True, text=True)

def cap():
    return subprocess.run(["adb", "exec-out", "screencap", "-p"], capture_output=True).stdout

def save(name, data):
    open("shots/%s.png" % name, "wb").write(data)
    print("shot", name, flush=True)

def content_diff(a, b):
    ia = Image.open(io.BytesIO(a)).convert("L").crop((0, 120, 1080, 1920))
    ib = Image.open(io.BytesIO(b)).convert("L").crop((0, 120, 1080, 1920))
    d = ImageChops.difference(ia, ib)
    h = d.histogram()
    big = sum(h[25:])
    return round(big / (ia.size[0] * ia.size[1]) * 100, 2)

sh("adb", "shell", "wm", "size", "1080x1920")
sh("adb", "shell", "wm", "density", "480")
sh("adb", "shell", "settings", "put", "system", "font_scale", "1.0")
sh("adb", "shell", "am", "broadcast", "-a", "android.intent.action.CONFIGURATION_CHANGED")
time.sleep(3)
sh("adb", "shell", "am", "force-stop", MAIN)
sh("adb", "shell", "am", "start", "-W", "-n", ACT)
time.sleep(22)

base = cap()
save("p0-base", base)
print("focus:", sh("adb", "shell", "dumpsys", "window", "|", "grep", "-i", "mCurrentFocus").stdout.strip(), flush=True)
print("inputdev:", sh("adb", "shell", "getevent", "-pl").stdout[:400].replace("\n", " "), flush=True)

steps = []
steps.append(("p1-back", ["shell", "input", "keyevent", "4"], 4))
steps.append(("p2-tap", ["shell", "input", "tap", "540", "1515"], 4))
steps.append(("p3-touch", ["shell", "input", "touchscreen", "tap", "540", "1515"], 4))
steps.append(("p4-swipe", ["shell", "input", "swipe", "540", "1515", "540", "1515", "300"], 4))
steps.append(("p5-enter", ["shell", "input", "keyevent", "66"], 4))
steps.append(("p6-dpad", ["shell", "input", "keyevent", "20"], 2))
steps.append(("p6b-enter", ["shell", "input", "keyevent", "66"], 4))
steps.append(("p7-body", ["shell", "input", "tap", "540", "900"], 4))

prev = base
for name, cmd, wait in steps:
    r = sh("adb", *cmd)
    time.sleep(wait)
    cur = cap()
    save(name, cur)
    print(name, "diff%:", content_diff(prev, cur), "stderr:", (r.stderr or "").strip()[:120], flush=True)
    prev = cur

print("focus_end:", sh("adb", "shell", "dumpsys", "window", "|", "grep", "-i", "mCurrentFocus").stdout.strip(), flush=True)
print("DONE", flush=True)
