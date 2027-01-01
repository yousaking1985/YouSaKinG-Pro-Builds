# Pro's online tab, the four states that matter: default, sources panel, favourites panel, results.
# The previous version guessed coordinates and never got past the welcome card («يلا يبدأ»), so every shot
# was the same player screen. This one drives Pro the way drive_compare.py does: dump the accessibility tree,
# dismiss whatever is on top, then tap the nodes.
import subprocess, time, os, re, tempfile

os.makedirs("shots", exist_ok=True)
PRO = "com.yousaking.pro.debug"
ACT = PRO + "/com.yousaking.pro.MainActivity"
S = 3

def sh(*a):
    return subprocess.run(a, capture_output=True, text=True)

def dump(tag=""):
    for _ in range(4):
        r = sh("adb", "shell", "uiautomator", "dump", "/sdcard/ui.xml")
        if "dumped" in (r.stdout or "") + (r.stderr or ""):
            txt = sh("adb", "shell", "cat", "/sdcard/ui.xml").stdout
            if txt.strip():
                if tag:
                    open("shots/%s.xml" % tag, "w", encoding="utf-8").write(txt)
                return txt
        time.sleep(1)
    return ""

def nodes(xml):
    out = []
    for m in re.finditer(r'<node[^>]*>', xml or ""):
        t = m.group(0)
        b = re.search(r'bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', t)
        if not b:
            continue
        desc = re.search(r'content-desc="([^"]*)"', t)
        txt = re.search(r'text="([^"]*)"', t)
        out.append(dict(b=[int(x) for x in b.groups()],
                        desc=(desc.group(1) if desc else ""),
                        text=(txt.group(1) if txt else ""),
                        click=('clickable="true"' in t)))
    return out

def find(xml, *names):
    for n in nodes(xml):
        for w in names:
            if w and (w == n["text"] or w == n["desc"]):
                return n["b"]
    return None

def center(b):
    return ((b[0] + b[2]) // 2, (b[1] + b[3]) // 2)

def tapxy(x, y, wait=2.5):
    sh("adb", "shell", "input", "tap", str(int(x)), str(int(y)))
    print("tap", int(x), int(y), flush=True)
    time.sleep(wait)

def tap(b, wait=2.5):
    x, y = center(b)
    tapxy(x, y, wait)

def shot(tag):
    path = "shots/%s.png" % tag
    for attempt in range(4):
        sh("adb", "shell", "screencap", "-p", "/sdcard/%s.png" % tag)
        sh("adb", "pull", "/sdcard/%s.png" % tag, path)
        size = os.path.getsize(path) if os.path.exists(path) else 0
        if size > 20000:
            break
        print("shot retry", tag, attempt, size, flush=True)
        time.sleep(2)
    print("SHOT", tag, os.path.getsize(path) if os.path.exists(path) else -1, flush=True)
    dump(tag)

def focus():
    r = sh("adb", "shell", "dumpsys", "window", "windows")
    m = re.search(r'mCurrentFocus=[^\n]*', (r.stdout or "") + (r.stderr or ""))
    return m.group(0) if m else ""

def clear():
    """Whatever is on top: the welcome card, a permission dialog, an ANR sheet."""
    labels = ("يلا يبدأ", "يلا نبدأ", "Let's start", "Start", "انتظر", "Wait", "موافق",
              "Allow", "حسناً", "حسنا", "لاحقًا", "لاحقا", "سماح", "OK", "إغلاق")
    for step in range(10):
        xml = dump()
        hit = None
        for label in labels:
            b = find(xml, label)
            if b:
                hit = b
                break
        if hit:
            print("dismiss", hit, flush=True)
            tap(hit, 2.5)
            continue
        if find(xml, "الأغاني", "مكتبة", "المصادر"):
            return True
        return False
    return False

sh("adb", "shell", "wm", "size", "1080x2460")
sh("adb", "shell", "wm", "density", "480")
sh("adb", "shell", "settings", "put", "system", "font_scale", "1.0")
sh("adb", "shell", "settings", "put", "system", "font_scale_2", "1.0")
sh("adb", "shell", "am", "broadcast", "-a", "android.intent.action.CONFIGURATION_CHANGED")
time.sleep(3)
print("WM:", sh("adb", "shell", "wm", "size").stdout.strip(), sh("adb", "shell", "wm", "density").stdout.strip(), flush=True)
for g in ["android.permission.READ_MEDIA_AUDIO", "android.permission.READ_MEDIA_IMAGES",
          "android.permission.READ_MEDIA_VIDEO", "android.permission.POST_NOTIFICATIONS",
          "android.permission.READ_EXTERNAL_STORAGE"]:
    sh("adb", "shell", "pm", "grant", PRO, g)

def open_online():
    sh("adb", "shell", "am", "force-stop", PRO)
    sh("adb", "shell", "am", "start", "-W", "-n", ACT, "--es", "tab", "online")
    time.sleep(14)
    print("focus:", focus(), flush=True)
    clear()
    xml = dump()
    nav = find(xml, "أونلاين", "Online")
    if nav:
        tap(nav, 4)
    else:
        tapxy(245 * S, 763 * S, 4)
    return dump("pro-online")

open_online()
shot("pro-online")

# The search row is laid out LTR (بحث, filter, heart, field): take the clickable nodes that share the
# «بحث» button's band and order them by x, instead of guessing 71/117 again.
xml = dump()
sb = find(xml, "بحث", "Search")
row = []
if sb:
    for n in nodes(xml):
        if n["click"] and abs(n["b"][1] - sb[1]) < 30 and n["b"][2] - n["b"][0] > 20:
            row.append(n["b"])
row.sort(key=lambda b: b[0])
print("SEARCH", sb, "ROW", row, flush=True)

def button(i):
    return row[i] if len(row) > i else None

flt, hrt = button(1), button(2)
if flt:
    tap(flt, 2.5)
    shot("pro-sources")
    tap(flt, 2)
else:
    print("no filter button found", flush=True)
if hrt:
    tap(hrt, 2.5)
    shot("pro-fav")
    tap(hrt, 2)
else:
    print("no heart button found", flush=True)

# Results: the debug build reads the proof query from its files dir on start.
qfile = os.path.join(tempfile.gettempdir(), "ykq.txt")
open(qfile, "w", encoding="utf-8").write("\u062d\u0645\u0627\u0642")
print("push ykq:", sh("adb", "push", qfile, "/sdcard/Android/data/%s/files/ykq.txt" % PRO).stdout.strip(), flush=True)
open_online()
sb = find(dump(), "بحث", "Search")
if sb:
    tap(sb, 1)
time.sleep(20)
shot("pro-results")
time.sleep(8)
shot("pro-results2")
print("DONE", flush=True)
