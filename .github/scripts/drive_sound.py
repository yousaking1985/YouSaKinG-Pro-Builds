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
# Joe's phone is 360dp wide (1080 px at 480 dpi); the pixel_4 AVD is 393dp, so pin the density to match his screen.
sh("adb", "shell", "wm", "density", "480")
sh("adb", "shell", "wm", "size", "1080x1920")
time.sleep(3)
print("WM:", sh("adb", "shell", "wm", "size").stdout.strip(), sh("adb", "shell", "wm", "density").stdout.strip(), flush=True)
for p in ("android.permission.READ_EXTERNAL_STORAGE", "android.permission.READ_MEDIA_AUDIO",
          "android.permission.POST_NOTIFICATIONS"):
    sh("adb", "shell", "pm", "grant", PRO, p)

for f in ("welcome.xml", "bgask.xml", "capture.xml"):
    sh("adb", "push", f, "/data/local/tmp/" + f)
    sh("adb", "shell", "run-as", PRO, "sh", "-c",
       "mkdir -p shared_prefs; cp /data/local/tmp/%s shared_prefs/%s" % (f, f))

sh("adb", "shell", "run-as", PRO, "rm", "-f", "files/crash.txt")

def pkg_of(xml):
    m = re.search(r'package="([^"]+)"', xml or "")
    return m.group(1) if m else ""

def launch():
    sh("adb", "shell", "logcat", "-c")
    sh("adb", "shell", "am", "force-stop", PRO)
    r = sh("adb", "shell", "am", "start", "-W", "-n", PRO + "/com.yousaking.pro.MainActivity", "--es", "tab", "sound")
    print("AM START:", (r.stdout or "")[:200], (r.stderr or "")[:200], flush=True)
    time.sleep(14)
    return dump("launch")

xml = launch()
# clear whatever stands between us and the sound screen: the welcome card, a permission ask,
# and the system App Info page the app can land on when it asks for storage access.
for step in range(10):
    xml = dump("s%d" % step)
    p = pkg_of(xml)
    if p == "com.android.settings":
        sh("adb", "shell", "input", "keyevent", "4")
        time.sleep(2)
        continue
    hit = None
    for label in ("يلا نبدأ", "موافق", "لاحقًا", "حسناً", "سماح", "Allow", "While using the app"):
        b = find(xml, label)
        if b:
            hit = b
            break
    if hit:
        tap(hit, 2)
        continue
    if find(xml, "إكوالايزر", "Equalizer", "النغمة", "Tone"):
        break
    nav = find(xml, "الصوت", "Sound")
    if nav:
        tap(nav, 4)
        continue
    time.sleep(2)

xml = dump("sound")
if not find(xml, "إكوالايزر", "Equalizer"):
    b = find(xml, "الصوت", "Sound")
    if b:
        tap(b, 4)
        xml = dump("sound2")

def top():
    for _ in range(3):
        sh("adb", "shell", "input", "swipe", "540", "600", "540", "1900", "200")
        time.sleep(0.7)

shot("sound-eq-top")

top()
b = find(dump("tone"), "النغمة", "Tone")
if b:
    tap(b, 3)
    shot("sound-tone-top")
    scroll(900); shot("sound-tone-2")

top()
b = find(dump("enh"), "تحسين الصوت", "Enhance")
if b:
    tap(b, 3)
    shot("sound-enh-top")
    scroll(900); shot("sound-enh-2")
    scroll(900); shot("sound-enh-3")

top()
b = find(dump("rev"), "الصدى", "Reverb")
if b:
    tap(b, 3)
    shot("sound-reverb-top")
    scroll(900); shot("sound-reverb-2")

top()
b = find(dump("eq2"), "إكوالايزر", "Equalizer")
if b:
    tap(b, 3)
    scroll(700); shot("sound-eq-bands")
    scroll(900); shot("sound-eq-presets")
