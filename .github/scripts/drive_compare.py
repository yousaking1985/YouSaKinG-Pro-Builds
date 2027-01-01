# Real screenshots of BOTH apps on the same CI emulator at 360dp (Nexus 5), same states.
# Pro is driven by accessibility nodes; main is a WebView that exposes none, so its states are replayed
# with the coordinates recorded while driving Pro (both apps share the same 360dp layout).
import subprocess, time, os, re, tempfile

os.makedirs("shots", exist_ok=True)
MAIN = "com.YouSaKinG.app"
PRO = "com.yousaking.pro.debug"
ACTS = {MAIN: MAIN + "/com.YouSaKinG.app.MainActivity",
        PRO: PRO + "/com.yousaking.pro.MainActivity"}
C = {}   # coordinates recorded on Pro, replayed on main
SECTION = os.environ.get("SECTION", "")   # "", "songs" or "rest": the emulator dies after ~5 minutes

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

def center(b):
    return ((b[0] + b[2]) // 2, (b[1] + b[3]) // 2)

def tapxy(x, y, wait=2.0):
    sh("adb", "shell", "input", "tap", str(int(x)), str(int(y)))
    time.sleep(wait)

LONG_PRESS = {"on": False}   # main's WebView ignores a short synthetic tap; a held touch works

def tap(b, wait=2.0):
    x, y = center(b)
    if LONG_PRESS["on"]:
        sh("adb", "shell", "input", "swipe", str(int(x)), str(int(y)), str(int(x)), str(int(y)), "90")
        time.sleep(wait)
    else:
        tapxy(x, y, wait)

def scroll(px=800, wait=1.5):
    sh("adb", "shell", "input", "swipe", "540", "1500", "540", str(1500 - px), "300")
    time.sleep(wait)

def shot(tag):
    """Screenshot with a retry: a 0-byte or missing file silently broke a whole comparison run."""
    path = "shots/%s.png" % tag
    for attempt in range(4):
        sh("adb", "shell", "screencap", "-p", "/sdcard/%s.png" % tag)
        r = sh("adb", "pull", "/sdcard/%s.png" % tag, path)
        size = os.path.getsize(path) if os.path.exists(path) else 0
        if size > 20000:
            break
        print("shot retry", tag, attempt, size, (r.stderr or "").strip()[:200], flush=True)
        time.sleep(2)
    size = os.path.getsize(path) if os.path.exists(path) else -1
    print("SHOT", tag, size, "fg=%s" % ("pro" if foreground(PRO) else ("main" if foreground(MAIN) else "other")), flush=True)
    dump(tag)

def screen_size():
    out = sh("adb", "shell", "wm", "size").stdout
    m = re.search(r"(\d+)x(\d+)", out or "")
    return (int(m.group(1)), int(m.group(2))) if m else (540, 1140)


def lime_button():
    """Find the accent-coloured button on screen (main's «يلا نبدأ») from a screenshot and tap its centre.

    main's welcome card is a WebView: uiautomator exposes nothing and a blind tap at a guessed height missed,
    so the button is located from the pixels themselves. Returns True when a lime block was found and tapped.
    """
    from PIL import Image
    sh("adb", "shell", "screencap", "-p", "/sdcard/find.png")
    sh("adb", "pull", "/sdcard/find.png", "/tmp/find.png")
    try:
        im = Image.open("/tmp/find.png").convert("RGB")
    except Exception:
        return False
    w, h = im.size
    px = im.load()
    xs = []
    ys = []
    for y in range(h // 2, h, 3):
        for x in range(0, w, 3):
            r, g, b = px[x, y]
            if 140 < r < 240 and g > 220 and b < 100:
                xs.append(x); ys.append(y)
    if len(xs) < 200:
        return False
    xs.sort(); ys.sort()
    cx, cy = xs[len(xs) // 2], ys[len(ys) // 2]
    print("lime button at", cx, cy, "of", w, h, "px", len(xs), flush=True)
    sh("adb", "shell", "input", "tap", str(cx), str(cy))
    time.sleep(2.5)
    return True

def clear_obstacles():
    w, h = screen_size()
    # an ANR dialog («Pixel Launcher isn't responding») once ended up in a library screenshot.
    labels = ("يلا نبدأ", "Let's start", "Start", "انتظر", "Wait", "موافق", "Allow",
              "حسناً", "حسنا", "لاحقًا", "لاحقا", "سماح", "OK",
              "Close app", "إغلاق التطبيق", "إغلاق")
    for step in range(14):
        xml = dump()
        p = re.search(r'package="([^"]+)"', xml or "")
        if p and p.group(1) == "com.android.settings":
            sh("adb", "shell", "input", "keyevent", "4"); time.sleep(2); continue
        hit = None
        for label in labels:
            b = find(xml, label)
            if b:
                hit = b; break
        if hit:
            print("dismiss", hit, flush=True)
            tap(hit, 2.5); continue
        if find(xml, "الأغاني", "Songs", "راديو", "Radio"):
            return
        nav = find(xml, "أونلايد", "Online", "أونلاين")
        if nav:
            tap(nav, 4); continue
        # main's welcome button: find it in the pixels, fall back to the drawn position
        if not lime_button():
            tapxy(w * 0.5, h * 0.79, 2.5)

def foreground(pkg):
    """True when the focused window belongs to pkg (the launch extra is easy to get wrong)."""
    r = sh("adb", "shell", "dumpsys", "window", "windows")
    out = (r.stdout or "") + (r.stderr or "")
    m = re.search(r'mCurrentFocus=[^\n]*', out)
    return bool(m) and (pkg in m.group(0))

def open_app(pkg):
    sh("adb", "shell", "am", "force-stop", pkg)
    sh("adb", "shell", "am", "start", "-W", "-n", ACTS[pkg], "--es", "tab", "online")
    time.sleep(20 if pkg == MAIN else 14)
    if pkg == MAIN:
        # main's own code: `if(!ls0('yk-wel')){$('wel').hidden=false;ls('yk-wel',1)}` — the welcome card is
        # shown once and flagged straight away, so a second launch never shows it. Taps into its WebView were
        # being ignored, so relaunching is the reliable way past it.
        sh("adb", "shell", "am", "force-stop", pkg)
        time.sleep(1)
        sh("adb", "shell", "am", "start", "-W", "-n", ACTS[pkg], "--es", "tab", "online")
        time.sleep(18)
        # The card can still be up if the relaunch was too quick; tap its lime button until it is gone.
        for _ in range(4):
            if not lime_button():
                break
            time.sleep(2)
    clear_obstacles()

def _safe(fn):
    try:
        fn()
    except Exception as e:
        import traceback; traceback.print_exc()
        print("section failed:", e, flush=True)


def run_pro():
    """Drive Pro by nodes and record every coordinate it needs for the replay on main."""
    open_app(PRO)
    if SECTION == "rest":
        run_pro_rest()
        return
    nav = find(dump(), "أونلاين", "Online")
    if nav:
        C["nav"] = nav
        tap(nav, 4)
    shot("pro-songs")

    b = find(dump(), "المصادر", "Sources", "مصادر")
    if b:
        C["sources"] = b
        tap(b, 2); shot("pro-sources"); tap(b, 1)

    b = find(dump(), "راديو", "Radio")
    if b: C["radio"] = b
    b2 = find(dump(), "مكتبة", "Library")
    if b2: C["library"] = b2

    # Results: the debug build reads the proof query from /sdcard/ykq.txt on start, so the Arabic search
    # «حماق» runs by itself (Albumaty answers it; the Latin spelling only returns its site-search page).
    qfile = os.path.join(tempfile.gettempdir(), "ykq.txt")
    open(qfile, "w", encoding="utf-8").write("\u062d\u0645\u0627\u0642")
    print("push ykq:", sh("adb", "push", qfile, "/sdcard/Android/data/com.yousaking.pro.debug/files/ykq.txt").stdout.strip(), flush=True)
    sh("adb", "shell", "am", "force-stop", PRO)
    sh("adb", "shell", "am", "start", "-W", "-n", ACTS[PRO], "--es", "tab", "online")
    time.sleep(18)
    xml = dump()
    print("ykq in screen:", "\u062d\u0645\u0627\u0642" in (xml or ""), flush=True)
    if "\u062d\u0645\u0627\u0642" not in (xml or ""):
        print("arabic query did not load; typing the latin one instead", flush=True)
        inp = None
        for n in nodes(xml or ""):
            h = n["b"][3] - n["b"][1]
            if 40 < h < 90 and n["b"][2] - n["b"][0] > 300 and n["b"][1] > 300:
                inp = n["b"]; break
        if inp:
            C["input"] = inp
            tap(inp, 1.5)
            sh("adb", "shell", "input", "text", "fairuz")
            time.sleep(1)
            b = find(dump(), "بحث", "Search")
            if b: tap(b, 1)
    # the emulator dies a few minutes in, so the songs-only run shoots sooner
    time.sleep(20 if SECTION == "songs" else 28)
    # Why a search comes back empty: the app logs its query (YKQ) and we test the network from the device.
    print("logcat YKQ:", sh("adb", "logcat", "-d", "-s", "YKQ").stdout.strip()[-800:], flush=True)
    print("net test:", sh("adb", "shell", "ping", "-c", "2", "www.albumaty.com").stdout.strip()[:300], flush=True)
    print("http test:", sh("adb", "shell", "curl", "-s", "-o", "/dev/null", "-w", "%{http_code}", "https://www.albumaty.com/search.php?q=%D8%AD%D9%85%D8%A7%D9%82").stdout.strip()[:120], flush=True)
    clear_obstacles()
    shot("pro-results")

    # main shows its player card the moment a result plays; tap the first row's play button and capture it.
    if SECTION == "songs":
        b = None
        for n in nodes(dump() or ""):
            if n["desc"] in ("تشغيل", "Play"):
                b = n["b"]; break
        if b:
            tap(b, 10)
            shot("pro-playing")
        else:
            print("no play button found in the results", flush=True)

    # a search, so the results state is captured too
    inp = None
    for n in nodes(dump()):
        h = n["b"][3] - n["b"][1]
        if 40 < h < 90 and n["b"][2] - n["b"][0] > 300 and n["b"][1] > 300:
            inp = n["b"]; break
    if inp:
        C["input"] = inp
        tap(inp, 1.5)
        sh("adb", "shell", "input", "text", "fairuz")
        time.sleep(1)
        b = find(dump(), "بحث", "Search")
        if b: tap(b, 1)
        time.sleep(14)
        sh("adb", "shell", "input", "keyevent", "4")
        time.sleep(1)
        shot("pro-results")

def run_pro_rest():
    """Radio, library and the two library dialogs — a fresh boot, because the emulator does not survive the whole pass."""
    C["radio"] = [489, 276, 592, 366]
    C["library"] = [126, 276, 258, 366]
    C["reciter"] = [540, 1026, 600, 1062]
    C["riwaya"] = [80, 1026, 520, 1062]
    tap(C["radio"], 3)
    shot("pro-radio")
    scroll(800); shot("pro-radio2")
    for label in ("قرآن", "أخبار", "دراما", "ماسبيرو", "موسيقى ومنوعات"):
        c = find(dump(), label)
        if c:
            C["cat"] = c; tap(c, 3); break
    st = None
    for n in nodes(dump()):
        if n["desc"].startswith("تشغيل ") or n["desc"].startswith("Play "):
            st = n["b"]; break
    if st:
        C["play"] = st
        tap(st, 8)
        shot("pro-radio-playing")
    tap(C["library"], 3)
    shot("pro-library")
    if C.get("reciter"):
        tap(C["reciter"], 3); shot("pro-dlg-reciter")
        sh("adb", "shell", "input", "keyevent", "4"); time.sleep(1.5)
    if C.get("riwaya"):
        tap(C["riwaya"], 3); shot("pro-dlg-riwayat")


def run_main():
    """Replay the same states on main with the coordinates Pro recorded."""
    open_app(MAIN)
    # main's WebView exposes no nodes, so its Online tab is opened by the coordinate Pro reported.
    LONG_PRESS["on"] = True     # every tap on main is a held touch from here on
    if C.get("nav"):
        tap(C["nav"], 4)
    shot("main-songs")
    if C.get("sources"):
        tap(C["sources"], 2); shot("main-sources"); tap(C["sources"], 1)
    if C.get("input"):
        tap(C["input"], 1.5)
        sh("adb", "shell", "input", "text", "fairuz")
        time.sleep(1)
        sh("adb", "shell", "input", "keyevent", "66")
        time.sleep(14)
        sh("adb", "shell", "input", "keyevent", "4")
        time.sleep(1)
        shot("main-results")
    if C.get("radio"):
        tap(C["radio"], 3)
        shot("main-radio")
        scroll(800); shot("main-radio2")
        if C.get("cat"):
            tap(C["cat"], 3)
        if C.get("play"):
            tap(C["play"], 8)
            shot("main-radio-playing")
    if C.get("library"):
        tap(C["library"], 3)
        shot("main-library")
        if C.get("reciter"):
            tap(C["reciter"], 3); shot("main-dlg-reciter")
            if C.get("close"): tap(C["close"], 2)
        if C.get("riwaya"):
            tap(C["riwaya"], 3); shot("main-dlg-riwayat")
            if C.get("close"): tap(C["close"], 2)

for p in ("android.permission.READ_EXTERNAL_STORAGE", "android.permission.READ_MEDIA_AUDIO",
          "android.permission.POST_NOTIFICATIONS"):
    sh("adb", "shell", "pm", "grant", PRO, p)
    sh("adb", "shell", "pm", "grant", MAIN, p)
# The AVD profile reports its own density, which came out ~456dp wide — not the 360dp of Joe's phone.
# Pin 1080x1920 at 480dpi so every screenshot is a true 360dp render.
sh("adb", "shell", "wm", "size", "1080x2460")
sh("adb", "shell", "wm", "density", "480")
# The AVD also ships a raised font scale, which inflates every sp label while fixed-dp boxes stay put —
# that is what made Pro's text look bigger than main's. Joe's phone is at the default.
sh("adb", "shell", "settings", "put", "system", "font_scale", "1.0")
sh("adb", "shell", "settings", "put", "system", "font_scale_2", "1.0")
sh("adb", "shell", "am", "broadcast", "-a", "android.intent.action.CONFIGURATION_CHANGED")
time.sleep(3)
print("FONT_SCALE:", sh("adb", "shell", "settings", "get", "system", "font_scale").stdout.strip(), flush=True)
print("WM:", sh("adb", "shell", "wm", "size").stdout.strip(), sh("adb", "shell", "wm", "density").stdout.strip(), flush=True)

_safe(run_pro)
print("COORDS", C, flush=True)
# compare.yml does not set SHOOT, and main is exactly what it needs: default to capturing both apps.
if "main" in (os.environ.get("SHOOT") or "main"):
    _safe(run_main)
print("DONE", flush=True)
