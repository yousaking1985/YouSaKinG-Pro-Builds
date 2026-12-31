# Radio tab, both apps, same CI emulator at 360dp. The main app is a WebView: it exposes no accessibility
# nodes, so it is driven by fixed coordinates (its layout is deterministic at 360dp). A plain `input tap`
# turned out to be swallowed by the WebView, so every press is a 120ms touch and is retried until the
# screenshot actually changes.
import subprocess, time, os

os.makedirs("shots", exist_ok=True)
MAIN = "com.YouSaKinG.app"
PRO = "com.yousaking.pro.debug"
ACTS = {MAIN: MAIN + "/com.YouSaKinG.app.MainActivity",
        PRO: PRO + "/com.yousaking.pro.MainActivity"}
S = 3  # 1080px / 360dp

def sh(*a):
    return subprocess.run(a, capture_output=True, text=True)

def cap():
    return subprocess.run(["adb", "exec-out", "screencap", "-p"], capture_output=True).stdout

def save(name, data):
    with open("shots/%s.png" % name, "wb") as f:
        f.write(data)
    print("shot", name, flush=True)

def press(x_dp, y_dp, ms=120, wait=3.0):
    px, py = int(x_dp * S), int(y_dp * S)
    sh("adb", "shell", "input", "swipe", str(px), str(py), str(px), str(py), str(ms))
    print("press", x_dp, y_dp, flush=True)
    time.sleep(wait)

def press_until(name, points, tries=3, wait=4.0):
    prev = cap()
    for t in range(tries):
        for (x, y) in points:
            press(x, y, 120, wait)
            cur = cap()
            if cur != prev:
                save(name, cur)
                print("changed on", (x, y), "try", t + 1, flush=True)
                return True
            prev = cur
    save(name, prev)
    print("NO CHANGE for", name, flush=True)
    return False

sh("adb", "shell", "wm", "size", "1080x1920")
sh("adb", "shell", "wm", "density", "480")
sh("adb", "shell", "settings", "put", "system", "font_scale", "1.0")
sh("adb", "shell", "settings", "put", "system", "font_scale_2", "1.0")
sh("adb", "shell", "am", "broadcast", "-a", "android.intent.action.CONFIGURATION_CHANGED")
time.sleep(3)
print("WM:", sh("adb", "shell", "wm", "size").stdout.strip(), sh("adb", "shell", "wm", "density").stdout.strip(), flush=True)
print("FONT:", sh("adb", "shell", "settings", "get", "system", "font_scale").stdout.strip(), flush=True)

# --- الأساسي 5.4.7 ---
sh("adb", "shell", "am", "force-stop", MAIN)
sh("adb", "shell", "am", "start", "-W", "-n", ACTS[MAIN])
time.sleep(20)
save("main-1-launch", cap())
print("focus:", sh("adb", "shell", "dumpsys", "window", "|", "grep", "-i", "mCurrentFocus").stdout.strip(), flush=True)

# a fresh install opens a welcome card with «يلا يبدأ» in the middle
ok = press_until("main-1b-after-welcome", [(180, 505), (180, 500), (150, 505), (210, 505)])
if not ok:
    sh("adb", "shell", "input", "keyevent", "4")
    time.sleep(4)
    save("main-1c-back", cap())

# bottom nav: أونلاين is the 4th button from the left in Arabic (x 212..278), the 2nd in LTR
press_until("main-2-online", [(245, 588), (107, 588)])
# online tabs: مكتبة | راديو | الأغاني - راديو is the middle one either way
press_until("main-3-radio", [(180, 132), (180, 130)])
time.sleep(3)
save("main-4-radio", cap())
print("focus2:", sh("adb", "shell", "dumpsys", "window", "|", "grep", "-i", "mCurrentFocus").stdout.strip(), flush=True)

# --- البرو ---
sh("adb", "shell", "am", "force-stop", PRO)
sh("adb", "shell", "am", "start", "-W", "-n", ACTS[PRO], "--es", "tab", "online")
time.sleep(14)
save("pro-1-online", cap())
press_until("pro-radio", [(180, 116)])
time.sleep(2)
save("pro-radio2", cap())
print("DONE", flush=True)
