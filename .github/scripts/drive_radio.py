# Radio tab, both apps, same CI emulator at 360dp. The main app is a WebView: it exposes no accessibility
# nodes, so it is driven by fixed coordinates (its layout is deterministic at 360dp), not by node search.
import subprocess, time, os

os.makedirs("shots", exist_ok=True)
MAIN = "com.YouSaKinG.app"
PRO = "com.yousaking.pro.debug"
ACTS = {MAIN: MAIN + "/com.YouSaKinG.app.MainActivity",
        PRO: PRO + "/com.yousaking.pro.MainActivity"}
S = 3  # 1080px / 360dp

def sh(*a):
    return subprocess.run(a, capture_output=True, text=True)

def shot(name):
    with open("shots/%s.png" % name, "wb") as f:
        subprocess.run(["adb", "exec-out", "screencap", "-p"], stdout=f)
    print("shot", name, flush=True)

def tap(x_dp, y_dp, wait=3.0):
    sh("adb", "shell", "input", "tap", str(int(x_dp * S)), str(int(y_dp * S)))
    print("tap", x_dp, y_dp, flush=True)
    time.sleep(wait)

def cap():
    return subprocess.run(["adb", "exec-out", "screencap", "-p"], capture_output=True).stdout

def tap_until(name, x_dp, y_dp, tries=5, wait=4.0):
    """Tap and keep tapping until the screen actually changes: the WebView ignores taps while it loads."""
    prev = cap()
    for i in range(tries):
        sh("adb", "shell", "input", "tap", str(int(x_dp * S)), str(int(y_dp * S)))
        time.sleep(wait)
        cur = cap()
        if cur != prev:
            open("shots/%s.png" % name, "wb").write(cur)
            print("tap_until", name, "changed on try", i + 1, flush=True)
            return True
        prev = cur
    open("shots/%s.png" % name, "wb").write(prev)
    print("tap_until", name, "NO CHANGE after", tries, flush=True)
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
shot("main-1-launch")
# a fresh install opens a welcome card with «يلا يبدأ» in the middle; without this tap every later tap
# lands on the card and the shots stay identical.
tap_until("main-1b-after-welcome", 180, 495)
# the app renders LTR until its own language button is used once: the nav came out mirrored vs Joe's phone
tap(330, 65, 4)
shot("main-1c-lang")
tap(330, 65, 4)
shot("main-1d-lang2")
# bottom nav: المشغل | المكتبة | الصوت | أونلاين | المظهر (left to right), bar 44dp tall at the bottom
tap_until("main-2-online", 245, 588)   # أونلاين
# online tabs: مكتبة | راديو | الأغاني, 39dp tall, the row starts 113dp from the top
tap_until("main-3-radio", 180, 132)    # راديو
time.sleep(3)
shot("main-4-radio")

# --- البرو ---
sh("adb", "shell", "am", "force-stop", PRO)
sh("adb", "shell", "am", "start", "-W", "-n", ACTS[PRO], "--es", "tab", "online")
time.sleep(12)
tap(180, 116, 4)          # راديو (Pro's tab row sits 16dp higher; measured, not guessed)
shot("pro-radio")
print("DONE", flush=True)
