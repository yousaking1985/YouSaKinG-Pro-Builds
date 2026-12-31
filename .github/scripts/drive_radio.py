# Radio tab, both apps, same CI emulator at 360dp. الأساسي is a WebView with no accessibility nodes, so it
# is driven by fixed coordinates. Two things bit us: a permission dialog sat on top of the app (so every tap
# went to the dialog), and a cold start can take longer than the wait (the launcher still had focus). Both
# are handled here: permissions are pre-granted and every step waits for the app window to own the focus.
import subprocess, time, os, io
from PIL import Image, ImageChops

os.makedirs("shots", exist_ok=True)
MAIN = "com.YouSaKinG.app"
PRO = "com.yousaking.pro.debug"
ACTS = {MAIN: MAIN + "/com.YouSaKinG.app.MainActivity",
        PRO: PRO + "/com.yousaking.pro.MainActivity"}
S = 3

def sh(*a):
    return subprocess.run(a, capture_output=True, text=True)

def cap():
    return subprocess.run(["adb", "exec-out", "screencap", "-p"], capture_output=True).stdout

def save(name, data):
    open("shots/%s.png" % name, "wb").write(data)
    print("shot", name, flush=True)

def focus():
    return sh("adb", "shell", "dumpsys", "window", "|", "grep", "-i", "mCurrentFocus").stdout.strip()

def wait_focus(pkg, secs=90):
    t0 = time.time()
    while time.time() - t0 < secs:
        if pkg in focus():
            print("focus ok:", pkg, "after", int(time.time() - t0), "s", flush=True)
            return True
        time.sleep(3)
    print("focus NEVER:", pkg, "last:", focus(), flush=True)
    return False

def diff(a, b):
    ia = Image.open(io.BytesIO(a)).convert("L").crop((0, 120, 1080, 2460))
    ib = Image.open(io.BytesIO(b)).convert("L").crop((0, 120, 1080, 2460))
    d = ImageChops.difference(ia, ib)
    h = d.histogram()
    return round(sum(h[25:]) / (ia.size[0] * ia.size[1]) * 100, 2)

def press(x_dp, y_dp, ms=120, wait=3.5):
    px, py = int(x_dp * S), int(y_dp * S)
    sh("adb", "shell", "input", "swipe", str(px), str(py), str(px), str(py), str(ms))
    time.sleep(wait)

def press_until(name, points, tries=3, wait=4.0, need=2.0):
    prev = cap()
    for t in range(tries):
        for (x, y) in points:
            press(x, y, 120, wait)
            cur = cap()
            d = diff(prev, cur)
            if d >= need:
                save(name, cur)
                print(name, "changed on", (x, y), "try", t + 1, "diff%", d, flush=True)
                return True
            prev = cur
    save(name, prev)
    print(name, "NO CHANGE", flush=True)
    return False


def find_accent_button(data, ymin=1200):
    """Locate the big accent button («يلا يبدأ») instead of guessing its centre."""
    im = Image.open(io.BytesIO(data)).convert("RGB")
    w, h = im.size
    px = im.load()
    xs, ys = [], []
    for y in range(ymin, h, 4):
        for x in range(0, w, 4):
            r, g, b = px[x, y]
            if g > 200 and r < 140 and b < 120:
                xs.append(x); ys.append(y)
    if not xs:
        return None
    return (sum(xs) / len(xs) / S, sum(ys) / len(ys) / S)

GRANTS = ["android.permission.READ_MEDIA_AUDIO", "android.permission.READ_MEDIA_IMAGES",
          "android.permission.READ_MEDIA_VIDEO", "android.permission.POST_NOTIFICATIONS",
          "android.permission.READ_EXTERNAL_STORAGE", "android.permission.WRITE_EXTERNAL_STORAGE"]

sh("adb", "shell", "wm", "size", "1080x2460")
sh("adb", "shell", "wm", "density", "480")
sh("adb", "shell", "settings", "put", "system", "font_scale", "1.0")
sh("adb", "shell", "settings", "put", "system", "font_scale_2", "1.0")
sh("adb", "shell", "am", "broadcast", "-a", "android.intent.action.CONFIGURATION_CHANGED")
time.sleep(3)
print("WM:", sh("adb", "shell", "wm", "size").stdout.strip(), sh("adb", "shell", "wm", "density").stdout.strip(), flush=True)
print("FONT:", sh("adb", "shell", "settings", "get", "system", "font_scale").stdout.strip(), flush=True)

for pkg in (MAIN, PRO):
    for g in GRANTS:
        sh("adb", "shell", "pm", "grant", pkg, g)
print("grants done", flush=True)

# --- الأساسي 5.4.7 ---
sh("adb", "shell", "am", "force-stop", MAIN)
sh("adb", "shell", "am", "start", "-n", ACTS[MAIN])
wait_focus(MAIN)
time.sleep(8)
save("main-1-launch", cap())

# a fresh install opens a welcome card with «يلا يبدأ» in the middle; find the button, do not guess it
btn = find_accent_button(cap())
print("welcome button at", btn, flush=True)
pts = [btn] if btn else []
pts += [(180, 505), (180, 512), (150, 505), (210, 505)]
if not press_until("main-1b-after-welcome", pts):
    sh("adb", "shell", "input", "keyevent", "4")
    time.sleep(4)
    save("main-1c-back", cap())

# bottom nav: أونلاين is the 4th button from the left in Arabic (212..278), the 2nd in LTR (75..139)
press_until("main-2-online", [(245, 588), (107, 588)])
save("main-2b-online", cap())
# online tabs: مكتبة | راديو | الأغاني - راديو is the middle one either way
press_until("main-3-radio", [(180, 132), (180, 130)])
time.sleep(3)
save("main-4-radio", cap())
print("focus_radio:", focus(), flush=True)

# --- البرو ---
sh("adb", "shell", "am", "force-stop", PRO)
sh("adb", "shell", "am", "start", "-n", ACTS[PRO], "--es", "tab", "online")
wait_focus(PRO)
time.sleep(8)
save("pro-1-online", cap())
press_until("pro-radio", [(180, 116)])
time.sleep(2)
save("pro-radio2", cap())
print("DONE", flush=True)
