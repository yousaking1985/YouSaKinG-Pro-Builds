# Pro's online tab, the four states that matter: default, sources panel, favourites panel, results.
import subprocess, time, os, tempfile

os.makedirs("shots", exist_ok=True)
PRO = "com.yousaking.pro.debug"
ACT = PRO + "/com.yousaking.pro.MainActivity"
S = 3

def sh(*a):
    return subprocess.run(a, capture_output=True, text=True)

def shot(name):
    with open("shots/%s.png" % name, "wb") as f:
        subprocess.run(["adb", "exec-out", "screencap", "-p"], stdout=f)
    print("shot", name, flush=True)

def tap(x_dp, y_dp, wait=2.5):
    sh("adb", "shell", "input", "tap", str(int(x_dp * S)), str(int(y_dp * S)))
    print("tap", x_dp, y_dp, flush=True)
    time.sleep(wait)

sh("adb", "shell", "wm", "size", "1080x2460")
sh("adb", "shell", "wm", "density", "480")
sh("adb", "shell", "settings", "put", "system", "font_scale", "1.0")
sh("adb", "shell", "settings", "put", "system", "font_scale_2", "1.0")
sh("adb", "shell", "am", "broadcast", "-a", "android.intent.action.CONFIGURATION_CHANGED")
time.sleep(3)
for g in ["android.permission.READ_MEDIA_AUDIO", "android.permission.POST_NOTIFICATIONS",
          "android.permission.READ_EXTERNAL_STORAGE"]:
    sh("adb", "shell", "pm", "grant", PRO, g)

sh("adb", "shell", "am", "force-stop", PRO)
sh("adb", "shell", "am", "start", "-n", ACT, "--es", "tab", "online")
time.sleep(12)
# the tab extra alone left the app on the player, so walk the bottom nav (أونلاين, 4th from the left)
tap(245, 792, 3)
shot("pro-online")

tap(91, 160)                      # the filter button (sources panel)
shot("pro-sources")
tap(91, 160)                      # close it again

tap(137, 160)                     # the heart button (favourites panel)
shot("pro-fav")
tap(137, 160)

# results: the debug build reads the proof query from its files dir on start
qfile = os.path.join(tempfile.gettempdir(), "ykq.txt")
open(qfile, "w", encoding="utf-8").write("\u062d\u0645\u0627\u0642")
sh("adb", "push", qfile, "/sdcard/Android/data/%s/files/ykq.txt" % PRO)
sh("adb", "shell", "am", "force-stop", PRO)
sh("adb", "shell", "am", "start", "-n", ACT, "--es", "tab", "online")
time.sleep(16)
tap(245, 792, 3)
time.sleep(8)
shot("pro-results")
time.sleep(6)
shot("pro-results2")
print("DONE", flush=True)
