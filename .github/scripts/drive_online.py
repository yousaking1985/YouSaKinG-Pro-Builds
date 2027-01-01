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

def rows(xml, ymin=900):
    ns = [n for n in nodes(xml) if n["text"] and len(n["text"]) > 2 and n["b"][1] > ymin and n["b"][3] < 2250]
    ns.sort(key=lambda n: n["b"][1])
    return ns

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
    for cmd in (["dumpsys", "window"], ["dumpsys", "activity", "activities"]):
        r = sh("adb", "shell", *cmd)
        out = (r.stdout or "") + (r.stderr or "")
        m = re.search(r'(mCurrentFocus|mFocusedApp|mResumedActivity|topResumedActivity)=[^\n]*', out)
        if m:
            return m.group(0)
    return ""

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

def wait_focus(secs=90):
    t0 = time.time()
    while time.time() - t0 < secs:
        f = focus()
        if PRO in f:
            print("focus ok after", int(time.time() - t0), "s:", f, flush=True)
            return True
        time.sleep(3)
    print("focus NEVER:", focus(), flush=True)
    return False

def open_online():
    # The first launch after `adb install -r` has twice come up on the launcher instead of the app, so the
    # launch is retried until Pro's own online screen answers with its nodes.
    for attempt in range(4):
        sh("adb", "shell", "am", "force-stop", PRO)
        time.sleep(1)
        sh("adb", "shell", "am", "start", "-W", "-n", ACT, "--es", "tab", "online")
        ok = wait_focus(45)
        time.sleep(6)
        clear()
        xml = dump()
        if ok and find(xml, "الأغاني", "راديو") and not find(xml, "يلا يبدأ", "يلا نبدأ"):
            print("online screen up, attempt", attempt + 1, flush=True)
            break
        print("launch attempt", attempt + 1, "did not land on online:", focus(), flush=True)
    for _ in range(3):
        xml = dump()
        if find(xml, "الأغاني", "راديو") and not find(xml, "يلا يبدأ", "يلا نبدأ"):
            break
        nav = find(xml, "أونلاين", "Online")
        if nav:
            tap(nav, 4)
        else:
            print("nav node missing, dumping clickables", flush=True)
            for n in nodes(xml):
                if n["click"] and n["b"][1] > 2200:
                    print("  nav?", n["b"], n["text"], n["desc"], flush=True)
            tapxy(245 * S, 763 * S, 4)
    return dump("pro-online")

# Debug builds read a one-shot favourites seed from files/ykfav.txt (see SongsTab), so the panel can be
# captured with rows in it instead of the empty line.
favfile = os.path.join(tempfile.gettempdir(), "ykfav.txt")
open(favfile, "w", encoding="utf-8").write("s|fav1|\u062d\u0645\u0648 \u0627\u0644\u0642\u0645\u0627\u0634\ns|fav2|\u0645\u062d\u0645\u0648\u062f \u0627\u0644\u0634\u0627\u0639\u0631\n")
def seed(name, path, text):
    """Stage a seed in /data/local/tmp and copy it into the app's files dir with run-as."""
    tmp = "/data/local/tmp/" + name
    open(path, "w", encoding="utf-8").write(text)
    print("push " + name + ":", sh("adb", "push", path, tmp).stdout.strip(), sh("adb", "push", path, tmp).stderr.strip(), flush=True)
    # the app keeps its state in shared_prefs and never creates files/, so the copy needs the dir made first
    mk = sh("adb", "shell", "run-as", PRO, "mkdir", "-p", "files")
    print("mkdir files:", (mk.stdout or "").strip(), (mk.stderr or "").strip(), flush=True)
    r = sh("adb", "shell", "run-as", PRO, "cp", tmp, "files/" + name)
    print("run-as cp " + name + ":", (r.stdout or "").strip(), (r.stderr or "").strip(), flush=True)
    # say whether the file really landed - the favourites panel has been coming up empty because the copy
    # was failing silently.
    ls = sh("adb", "shell", "run-as", PRO, "ls", "-l", "files/")
    print("files after " + name + ":", (ls.stdout or "").strip().replace("\n", " | "), (ls.stderr or "").strip(), flush=True)

seed("ykfav.txt", favfile, "s|fav1|\u062d\u0645\u0648 \u0627\u0644\u0642\u0645\u0627\u0634\ns|fav2|\u0645\u062d\u0645\u0648\u062f \u0627\u0644\u0634\u0627\u0639\u0631\ng|fav3|\u0639\u0644\u0649 \u0641\u0631\u0627\u0643\u0643|\u0645\u062d\u0645\u062f \u062d\u0645\u0627\u0642\u064a\ng|fav4|\u0631\u0627\u062c\u0639 \u062d\u0633\u0627\u0628\u0627\u062a\u0643|\u0645\u062d\u0645\u062f \u062d\u0645\u0627\u0642\u064a\n")
# Joe's phone runs الأساسي on the «محيط» accent (#4FD1E0): the capture has to use the same colour or the
# colours cannot be compared. Debug builds read this one-shot seed.
seed("ykth.txt", os.path.join(tempfile.gettempdir(), "ykth.txt"), "4FD1E0")
open_online()
shot("pro-online")
# Joe wants to know whether the online search really works on the emulator, so say what the network does
# and what the app itself logged while searching, instead of guessing from the screenshot.
print("NET ping:", (sh("adb", "shell", "ping", "-c", "2", "-W", "2", "8.8.8.8").stdout or "").strip().replace("\n", " | ")[-300:], flush=True)
print("NET dns:", (sh("adb", "shell", "ping", "-c", "1", "-W", "2", "itunes.apple.com").stdout or "").strip().replace("\n", " | ")[-300:], flush=True)

# The search row is laid out LTR (بحث, filter, heart, field): take the clickable nodes that share the
# «بحث» button's band and order them by x, instead of guessing 71/117 again.
xml = dump()
sb = find(xml, "بحث", "Search")
print("SEARCH", sb, flush=True)
flt = hrt = None
if sb:
    y = (sb[1] + sb[3]) // 2
    # from the row's left edge: بحث is 56 wide, then 6 gap + 40 filter, 6 gap + 40 heart
    flt = (sb[0] + 246, y)
    hrt = (sb[0] + 246 + 138, y)
    print("FILTER", flt, "HEART", hrt, flush=True)
if flt:
    tapxy(flt[0], flt[1], 2.5)
    shot("pro-sources")
    # The chips are laid out RTL: the bottom-left one is iTunes. Turning it off must leave its label white
    # (main only paints the selected chips with the accent), so both states are captured.
    if sb:
        off_x = 210
        off_y = sb[1] + 337
        tapxy(off_x, off_y, 2.5)
        shot("pro-sources-off")
        tapxy(off_x, off_y, 1.5)
    tapxy(flt[0], flt[1], 2)
else:
    print("no filter button found", flush=True)
if hrt:
    tapxy(hrt[0], hrt[1], 2.5)
    shot("pro-fav")
    tapxy(hrt[0], hrt[1], 2)
else:
    print("no heart button found", flush=True)

# Results, deterministic: leave only ألبوماتي switched on, so the results are the Albumaty list - the rows
# Joe's phone shows - instead of whichever provider answers first.
if flt:
    tapxy(flt[0], flt[1], 2.5)          # the panel was closed again above, so open it first
    xml = dump()
    keep = "ألبوماتي"
    chips = [n for n in nodes(xml) if n["click"] and n["text"] and n["b"][1] > sb[1] + 100]
    print("CHIPS", [(n["text"], n["b"]) for n in chips], flush=True)
    # Joe, 1/1: turning sources off by blind taps left Albumaty itself off, so the results came back
    # empty and the capture proved nothing. Leave every source on and just search.
    print("chips left as they are:", [n["text"] for n in chips], flush=True)
    xml = dump()
    print("sources now:", [n["text"] for n in nodes(xml) if n["click"] and n["text"] and n["b"][1] > sb[1] + 100], flush=True)
    tapxy(flt[0], flt[1], 1.5)          # close the panel again before searching

# Results: the debug build reads the proof query from its files dir on start.
qfile = os.path.join(tempfile.gettempdir(), "ykq.txt")
open(qfile, "w", encoding="utf-8").write("fairuz")
# The query seed is read from the app's EXTERNAL files dir (getExternalFilesDir), not the internal one.
# run-as cannot create /sdcard/Android, but adb push as the shell user can write inside the app's own dir
# once the app has created it on its first launch.
ext = "/sdcard/Android/data/%s/files" % PRO
r = sh("adb", "push", qfile, ext + "/ykq.txt")
print("ext push:", (r.stdout or "").strip(), (r.stderr or "").strip(), flush=True)
print("ext ls:", (sh("adb", "shell", "ls", "-l", ext).stdout or "").strip().replace("\n", " | "), flush=True)
# The debug build searches on its own at start, through the Albumaty path - the same list Joe's phone
# shows. Pressing «بحث» again would run every source and lose the Albumaty card, so the run waits for the
# automatic search instead.
open_online()
# Do not rely on the app's own start-up search: type the query into the field and press «بحث», so the
# capture proves the search path itself. Latin text because adb cannot type Arabic.
xmlq = dump()
sbq = find(xmlq, "\u0628\u062d\u062b", "Search")
# The field is the wide box on the same band as the «بحث» button, to its inline end (the right in RTL).
field = None
if sbq:
    yc = (sbq[1] + sbq[3]) // 2
    field = (800, yc - 20, 1000, yc + 20)
print("FIELD", field, "SEARCHBTN", sbq, flush=True)
if field:
    # the app starts with the seeded query already in the field, so the field is emptied first - otherwise
    # the typed text lands on top of it («fairuzfairuz» searched nothing).
    for _ in range(3):
        clr = find(dump(), "\u0645\u0633\u062d", "Clear")
        if clr:
            tap(clr, 1)
        else:
            break
    tap(field, 1.5)
    sh("adb", "shell", "input", "text", "fairuz")
    time.sleep(1)
    if sbq:
        tap(sbq, 1)
    else:
        sh("adb", "shell", "input", "keyevent", "66")
    time.sleep(25)
# main's own photo of the results (Joe, 1000163423) has the six source chips open above the list, because
# main keeps them behind the filter button (#onsrc is display:none until #yk-sctl gets .yk-so). Pro has the
# same button, so open it here - otherwise the capture looks like the chips are missing.
sb5 = find(dump(), "\u0628\u062d\u062b", "Search")
if sb5:
    tapxy(sb5[0] + 246, (sb5[1] + sb5[3]) // 2, 3)
shot("pro-results")
# The covers only exist on the Deezer and iTunes rows, and Piped answers first, so the list is scrolled
# down to the Deezer band instead of switching sources off (blind chip taps have burned this run before).
sb6 = find(dump(), "\u0628\u062d\u062b", "Search")
if sb6:
    tapxy(sb6[0] + 246, (sb6[1] + sb6[3]) // 2, 2)   # close the chips panel so the list has the height
for i in range(3):
    sh("adb", "shell", "input", "swipe", "540", "2000", "540", "1000", "400")
    time.sleep(3)
    shot("pro-results-scroll%d" % i)
time.sleep(10)
shot("pro-results2")
print("APP LOG:", (sh("adb", "shell", "logcat", "-d", "-s", "YKALB:*").stdout or "").strip().replace("\n", " || ")[-3000:], flush=True)

# Favourites through the UI: find the hearts by their content description in the a11y dump and tap the first
# two, then open the favourites panel so it is captured with rows in it. No file seed, no guessed x.
def heart_nodes(xml):
    return [n for n in nodes(xml) if n["desc"] in ("\u0642\u0644\u0628 \u0645\u0637\u0631\u0628", "\u0642\u0644\u0628 \u0623\u063a\u0646\u064a\u0629")]

xml = dump()
hs = heart_nodes(xml)
print("HEARTS found", len(hs), [(n["desc"], n["b"]) for n in hs[:4]], flush=True)
for n in hs[:2]:
    tap(n["b"], 2)
hs2 = heart_nodes(dump())
print("HEARTS after", len(hs2), flush=True)
sb4 = find(dump(), "\u0628\u062d\u062b", "Search")
if sb4:
    tapxy(sb4[0] + 246 + 138, (sb4[1] + sb4[3]) // 2, 3)
    shot("pro-fav-full")
    # Joe: tapping a singer in the favourites must close the panel and put the results in its place.
    # The first row's play button sits at the card's inline end (the left in RTL), ~150px in, mid-card.
    tapxy(150, 851, 4)
    shot("pro-fav-singer")
    tapxy(sb4[0] + 246 + 138, (sb4[1] + sb4[3]) // 2, 2)

# the singer drill-down: the row whose subtitle says «فنان · اضغط لعرض الأغاني», tap the title above it.
xml = dump()
singer = None
for n in nodes(xml):
    if "\u0641\u0646\u0627\u0646" in n["text"] and "\u0627\u0636\u063a\u0637" in n["text"]:
        singer = n
        break
if singer:
    b = singer["b"]
    tapxy((b[0] + b[2]) // 2, max(60, b[1] - 40), 16)
    shot("pro-drill")
    # the sources panel open on the results line, with nothing playing: the 9dp gap on its own
    sb3 = find(dump(), "\u0628\u062d\u062b", "Search")
    if sb3:
        tapxy(sb3[0] + 246, (sb3[1] + sb3[3]) // 2, 3)
        shot("pro-drill-sources")
        tapxy(sb3[0] + 246, (sb3[1] + sb3[3]) // 2, 2)
else:
    print("no singer row", flush=True)

# start a song so the player card and the playing row exist
xml = dump()
play = [n for n in nodes(xml) if n["text"] and "\u0641\u0646\u0627\u0646" not in n["text"]
        and "\u0646\u062a\u0627\u0626\u062c \u0627\u0644\u0628\u062d\u062b" not in n["text"]
        and n["b"][1] > 900 and len(n["text"]) > 3]
play.sort(key=lambda n: n["b"][1])
print("PLAY", [(n["text"][:20], n["b"]) for n in play[:3]], flush=True)
if play:
    tap(play[0]["b"], 22)
    shot("pro-playing")
# Radio is the next section: capture its tab in the state it is in now, so the first comparison against
# Joe's phone has a starting point instead of a fresh run.
rd = find(dump(), "\u0631\u0627\u062f\u064a\u0648", "Radio")
if rd:
    tap(rd, 5)
    shot("pro-radio")
    xmlr = dump()
    print("RADIO nodes:", [(n["text"][:24], n["b"]) for n in nodes(xmlr) if n["text"]][:12], flush=True)
else:
    print("no radio tab", flush=True)
print("logcat YKALB:", sh("adb", "logcat", "-d", "-s", "YKALB").stdout.strip()[-1200:], flush=True)
print("DONE", flush=True)
