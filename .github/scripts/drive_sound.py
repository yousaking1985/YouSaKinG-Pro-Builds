# Real screenshots of the Pro app's Sound section, taken on the CI emulator.
import subprocess, time, os, re

os.makedirs("shots", exist_ok=True)
PRO = "com.yousaking.pro.debug"

def sh(*a):
    return subprocess.run(a, capture_output=True, text=True)

def dump(tag):
    for _ in range(4):
        r = sh("adb", "shell", "uiautomator", "dump", "/sdcard/ui.xml")
        if "dumped" in (r.stdout or "") + (r.stderr or ""):
            txt = sh("adb", "shell", "cat", "/sdcard/ui.xml").stdout
            if txt.strip():
                open("shots/%s.xml" % tag, "w", encoding="utf-8").write(txt)
                return txt
        time.sleep(1)
    return ""

def nodes(xml):
    out = []
    for m in re.finditer(r'<node[^>]*>', xml):
        t = m.group(0)
        b = re.search(r'bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', t)
        if not b: continue
        desc = re.search(r'content-desc="([^"]*)"', t)
        txt = re.search(r'text="([^"]*)"', t)
        out.append(dict(b=[int(x) for x in b.groups()],
                        desc=(desc.group(1) if desc else ""),
                        text=(txt.group(1) if txt else "")))
    return out

def find(xml, *names):
    for n in nodes(xml):
        for w in names:
            if w and (w == n["text"] or w == n["desc"]):
                return n["b"]
    return None

def tapxy(x, y, wait=2.0):
    sh("adb", "shell", "input", "tap", str(int(x)), str(int(y)))
    time.sleep(wait)

def tap(box, wait=2.0):
    tapxy((box[0] + box[2]) // 2, (box[1] + box[3]) // 2, wait)

def scroll(px=900, wait=1.5):
    sh("adb", "shell", "input", "swipe", "540", "1500", "540", str(1500 - px), "300")
    time.sleep(wait)

def shot(tag):
    sh("adb", "shell", "screencap", "-p", "/sdcard/%s.png" % tag)
    sh("adb", "pull", "/sdcard/%s.png" % tag, "shots/%s.png" % tag)
    dump(tag)
    print("SHOT", tag, flush=True)

sh("adb", "install", "-r", "pro.apk")
for p in ("android.permission.READ_EXTERNAL_STORAGE", "android.permission.READ_MEDIA_AUDIO",
          "android.permission.POST_NOTIFICATIONS"):
    sh("adb", "shell", "pm", "grant", PRO, p)

for f in ("welcome.xml", "bgask.xml", "capture.xml"):
    sh("adb", "push", f, "/data/local/tmp/" + f)
    sh("adb", "shell", "run-as", PRO, "sh", "-c",
       "mkdir -p shared_prefs; cp /data/local/tmp/%s shared_prefs/%s" % (f, f))

sh("adb", "shell", "run-as", PRO, "rm", "-f", "files/crash.txt")

def launch():
    sh("adb", "shell", "logcat", "-c")
    sh("adb", "shell", "am", "force-stop", PRO)
    r = sh("adb", "shell", "am", "start", "-W", "-n", PRO + "/com.yousaking.pro.MainActivity", "--es", "tab", "sound")
    print("AM START:", (r.stdout or "")[:200], (r.stderr or "")[:200], flush=True)
    time.sleep(15)
    return dump("launch")

xml = launch()
if not find(xml, "إكوالايزر", "Equalizer", "الصوت", "Sound"):
    # the launch landed on the system App Info page — the app died. Keep the evidence and try once more.
    sh("adb", "shell", "screencap", "-p", "/sdcard/dead.png")
    sh("adb", "pull", "/sdcard/dead.png", "shots/dead.png")
    cf = sh("adb", "shell", "run-as", PRO, "cat", "files/crash.txt")
    open("shots/app-crash.txt", "w", encoding="utf-8").write((cf.stdout or "") + (cf.stderr or ""))
    print("APP CRASH FILE:", (cf.stdout or "")[:1500], flush=True)
    sh("adb", "shell", "am", "force-stop", PRO)
    time.sleep(2)
    xml = launch()

log = sh("adb", "shell", "logcat", "-d", "-v", "brief").stdout or ""
open("shots/logcat.txt", "w", encoding="utf-8").write(log[-200000:])
crash = [l for l in log.splitlines() if "FATAL EXCEPTION" in l or ("AndroidRuntime" in l and "yousaking" in l)]
open("shots/crash.txt", "w", encoding="utf-8").write("\n".join(crash[:200]))
print("CRASH LINES:", len(crash), flush=True)

# dismiss the welcome / permission dialogs if they still come up
for _ in range(6):
    xml = dump("w")
    hit = None
    for label in ("يلا نبدأ", "موافق", "لاحقًا", "حسناً", "إغلاق", "ابدأ", "سماح", "Allow"):
        b = find(xml, label)
        if b:
            hit = b
            break
    if not hit:
        break
    tap(hit, 1.5)

xml = dump("sound")
if not find(xml, "إكوالايزر", "Equalizer"):
    # the launch landed somewhere else: reach the sound tab from the bottom nav
    b = find(xml, "الصوت", "Sound")
    if b:
        tap(b, 4)
        xml = dump("sound2")

shot("sound-eq-top")
scroll(700); shot("sound-eq-bands")
scroll(900); shot("sound-eq-presets")

b = find(dump("t"), "النغمة", "Tone")
if b:
    tap(b, 3); shot("sound-tone-top"); scroll(900); shot("sound-tone-2")

b = find(dump("e"), "تحسين الصوت", "Enhance")
if b:
    tap(b, 3); shot("sound-enh-top"); scroll(900); shot("sound-enh-2"); scroll(900); shot("sound-enh-3")

b = find(dump("r"), "الصدى", "Reverb")
if b:
    tap(b, 3); shot("sound-reverb-top"); scroll(900); shot("sound-reverb-2")
