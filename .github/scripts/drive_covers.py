# Just the one thing left to prove on the emulator: the album cover on the Deezer rows. Piped answers first
# and fills the list, so the list is scrolled down to the Deezer band. Every shot is pushed to the branch as
# soon as it is taken - the last run lost two good shots when the emulator died before the publish step.
import subprocess, time, os, re, tempfile

os.makedirs("shots", exist_ok=True)
PRO = "com.yousaking.pro.debug"
ACT = PRO + "/com.yousaking.pro.MainActivity"
TOKEN = os.environ.get("GH_PAT", "")
REPO = "yousaking1985/YouSaKinG-Pro-Builds"
BRANCH = "pro-covers"

def sh(*a):
    return subprocess.run(a, capture_output=True, text=True)

def push(tag):
    """Force-push the shots taken so far to the branch, so a crash cannot lose them."""
    d = tempfile.mkdtemp()
    url = "https://x-access-token:%s@github.com/%s.git" % (TOKEN, REPO)
    sh("git", "init", "-q", d)
    for f in sorted(os.listdir("shots")):
        if f.endswith(".png"):
            sh("cp", "shots/" + f, d + "/" + f)
    sh("git", "-C", d, "config", "user.email", "a@b.c")
    sh("git", "-C", d, "config", "user.name", "ci")
    sh("git", "-C", d, "add", "-A")
    sh("git", "-C", d, "commit", "-q", "-m", "covers " + tag)
    r = sh("git", "-C", d, "push", "-f", url, "HEAD:refs/heads/" + BRANCH)
    print("PUSH", tag, (r.stdout or "").strip()[-200:], (r.stderr or "").strip()[-200:], flush=True)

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

def tapxy(x, y, wait=2.0):
    sh("adb", "shell", "input", "tap", str(int(x)), str(int(y)))
    print("tap", int(x), int(y), flush=True)
    time.sleep(wait)

def tap(b, wait=2.0):
    x, y = center(b)
    tapxy(x, y, wait)

def shot(tag):
    path = "shots/%s.png" % tag
    for attempt in range(3):
        sh("adb", "shell", "screencap", "-p", "/sdcard/%s.png" % tag)
        sh("adb", "pull", "/sdcard/%s.png" % tag, path)
        if os.path.exists(path) and os.path.getsize(path) > 20000:
            break
        print("shot retry", tag, attempt, flush=True)
        time.sleep(2)
    print("SHOT", tag, os.path.getsize(path) if os.path.exists(path) else -1, flush=True)
    push(tag)

def focus():
    r = sh("adb", "shell", "dumpsys", "window")
    m = re.search(r'mCurrentFocus=[^\n]*', (r.stdout or "") + (r.stderr or ""))
    return m.group(0) if m else ""

sh("adb", "shell", "wm", "size", "1080x2460")
# switch on the level logs the app only writes when its tag is enabled
sh("adb", "shell", "setprop", "log.tag.YKRMS", "INFO")
sh("adb", "shell", "setprop", "log.tag.YKAUD", "INFO")
sh("adb", "shell", "density", "480")
for g in ["android.permission.READ_MEDIA_AUDIO", "android.permission.POST_NOTIFICATIONS",
          "android.permission.READ_EXTERNAL_STORAGE"]:
    sh("adb", "shell", "pm", "grant", PRO, g)

# the accent Joe's phone uses, and the proof query, through the debug build's one-shot seeds
def seed(name, text, ext_dir=False):
    p = os.path.join(tempfile.gettempdir(), name)
    open(p, "w", encoding="utf-8").write(text)
    tmp = "/data/local/tmp/" + name
    sh("adb", "push", p, tmp)
    sh("adb", "shell", "run-as", PRO, "mkdir", "-p", "files")
    r = sh("adb", "shell", "run-as", PRO, "cp", tmp, "files/" + name)
    print("seed", name, (r.stderr or "").strip(), flush=True)

seed("ykth.txt", "4FD1E0")
# Joe searches in Arabic; adb cannot type Arabic, so the query goes in through the debug seed file
# (getExternalFilesDir/ykq.txt) and the app searches it on start.
QF = os.path.join(tempfile.gettempdir(), "ykq.txt")
open(QF, "w", encoding="utf-8").write("\u062d\u0645\u0627\u0642\u064a")

def online_ok():
    """The online tab is the only one with the search row (بحث beside the field)."""
    xml = dump()
    return find(xml, "بحث", "Search") is not None

def launch():
    # the start-up extra does not always land on the online tab - the last run came up on the player, so
    # the capture was the player card. Tap the nav item and check for the search row before going on.
    for attempt in range(5):
        sh("adb", "shell", "am", "force-stop", PRO)
        time.sleep(1)
        seed("ykth.txt", "4FD1E0")
        sh("adb", "shell", "am", "start", "-W", "-n", ACT, "--es", "tab", "online")
        time.sleep(8)
        for label in ("يلا يبدأ", "يلا نبدأ", "حسناً", "حسنا", "لاحقًا", "OK"):
            bb = find(dump(), label)
            if bb:
                tap(bb, 2)
        if online_ok():
            print("online up, attempt", attempt + 1, flush=True)
            return True
        nav = find(dump(), "أونلاين", "Online")
        if nav:
            tap(nav, 4)
        else:
            tapxy(735, 2289, 4)
        if online_ok():
            print("online up after nav tap, attempt", attempt + 1, flush=True)
            return True
        print("attempt", attempt + 1, "not on online:", focus(), flush=True)
    return False

launch()
ext = "/sdcard/Android/data/%s/files" % PRO
r = sh("adb", "push", QF, ext + "/ykq.txt")
print("query push:", (r.stdout or "").strip(), (r.stderr or "").strip(), flush=True)
launch()
shot("c0-online")

# the query: type it into the field (Latin, adb cannot type Arabic) and press بحث
xml = dump()
sb = find(xml, "بحث", "Search")
print("SEARCH", sb, flush=True)
if sb:
    y = (sb[1] + sb[3]) // 2
    # no typing and no clear tap: the Arabic query is already in the field from the seed, and tapping the
    # × wipes it (that is what emptied the previous capture - بحث then ran on an empty box).
    tap(sb, 1)
    time.sleep(30)
shot("c1-results")
# play the first source row so the audio chain actually runs, then read the level it produces: the debug
# build logs the PCM level at the input and at the output of the processing chain in dBFS.
print("log tags:", (sh("adb", "shell", "getprop", "log.tag.YKRMS").stdout or "").strip(), (sh("adb", "shell", "getprop", "log.tag.YKAUD").stdout or "").strip(), flush=True)
cands = [n for n in nodes(dump()) if n["text"] and len(n["text"]) > 3 and n["b"][1] > 640 and n["b"][3] < 2200
         and not n["text"].startswith("يوتيوب") and n["text"] not in ("ألبوماتي",)]
print("row candidates:", [(n["text"][:24], n["b"]) for n in cands[:4]], flush=True)
# the first candidate may be the Albumaty SINGER row, whose play button opens the singer instead of
# playing, so a second row (a song) is preferred when there is one.
row = cands[1] if len(cands) > 1 else (cands[0] if cands else None)
if row:
    y = (row["b"][1] + row["b"][3]) // 2
    print("tapping play at", 264, y, "for", row["text"][:30], flush=True)
    tapxy(264, y, 3)
time.sleep(15)
print("RMS LOG:", (sh("adb", "shell", "logcat", "-d", "-s", "YKRMS:*", "YKAUD:*").stdout or "").strip().replace("\n", " || ")[-3000:], flush=True)
print("APP LOG:", (sh("adb", "shell", "logcat", "-d", "-s", "YKALB:*").stdout or "").strip().replace("\n", " || ")[-3000:], flush=True)
# main keeps the six chips behind the filter button; open them so the capture matches Joe's photo
xml = dump()
sb = find(xml, "بحث", "Search")
if sb:
    tapxy(sb[0] + 246, (sb[1] + sb[3]) // 2, 2)
shot("c2-chips")
# Scrolling with `input swipe` has now killed the emulator twice (it stops answering right after), so the
# Deezer rows are brought to the top instead: Piped, Audius and Archive are switched off by tapping their
# own labels, Deezer stays on, and the search runs again.
xml = dump()
for lbl in ("Internet Archive", "Audius", "\u064a\u0648\u062a\u064a\u0648\u0628 (Piped)"):
    bb = find(xml, lbl)
    if bb:
        tap(bb, 1.5)
    else:
        print("chip not found:", lbl, flush=True)
shot("c3-chips-off")
sb = find(dump(), "\u0628\u062d\u062b", "Search")
if sb:
    tap(sb, 1)
time.sleep(25)
sb = find(dump(), "\u0628\u062d\u062b", "Search")
if sb:
    tapxy(sb[0] + 246, (sb[1] + sb[3]) // 2, 2)     # close the panel so the list has the height
time.sleep(2)
shot("c4-deezer")
print("DONE", flush=True)
