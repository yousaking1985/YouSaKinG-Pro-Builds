# Real screenshots of the Pro app's Online section, taken on the CI emulator at 360dp (Nexus 5).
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

def scroll(px=800, wait=1.5):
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
sh("adb", "shell", "run-as", PRO, "rm", "-f", "files/crash.txt")
print("WM:", sh("adb", "shell", "wm", "size").stdout.strip(), sh("adb", "shell", "wm", "density").stdout.strip(), flush=True)

sh("adb", "shell", "logcat", "-c")
sh("adb", "shell", "am", "force-stop", PRO)
sh("adb", "shell", "am", "start", "-W", "-n", PRO + "/com.yousaking.pro.MainActivity", "--es", "tab", "online")
time.sleep(14)

# clear the welcome card, the background ask and any system page in the way
for step in range(10):
    xml = dump("s%d" % step)
    p = re.search(r'package="([^"]+)"', xml or "")
    if p and p.group(1) == "com.android.settings":
        sh("adb", "shell", "input", "keyevent", "4"); time.sleep(2); continue
    hit = None
    for label in ("Wait", "انتظر", "يلا نبدأ", "موافق", "لاحقًا", "حسناً", "سماح", "Allow"):
        b = find(xml, label)
        if b: hit = b; break
    if hit:
        tap(hit, 2); continue
    if find(xml, "الأغاني", "راديو", "مكتبة"):
        break
    nav = find(xml, "أونلاين", "Online")
    if nav:
        tap(nav, 4); continue
    time.sleep(2)

xml = dump("online")
if not find(xml, "الأغاني", "Songs"):
    nav = find(xml, "أونلاين", "Online")
    if nav:
        tap(nav, 4)
        xml = dump("online2")

shot("online-songs")

# a search, so the results state is captured too
inp = None
for n in nodes(xml):
    if n["b"][3] - n["b"][1] < 90 and n["b"][3] - n["b"][1] > 40 and n["b"][2] - n["b"][0] > 300 and n["b"][1] > 300:
        inp = n["b"]; break
if inp:
    tap(inp, 1.5)
    sh("adb", "shell", "input", "text", "fairuz")
    time.sleep(1)
    b = find(dump("q"), "بحث", "Search")
    if b: tap(b, 1)
    time.sleep(9)
    sh("adb", "shell", "input", "keyevent", "4")
    time.sleep(1)
    shot("online-results")
    scroll(800); shot("online-results-2")

b = find(dump("r"), "راديو", "Radio")
if b:
    tap(b, 3)
    shot("online-radio")
    scroll(800); shot("online-radio-2")

b = find(dump("l"), "مكتبة", "Library")
if b:
    tap(b, 3)
    shot("online-library")
