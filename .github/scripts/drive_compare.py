# Real screenshots of BOTH apps on the same CI emulator at 360dp (Nexus 5), same states.
# main = the published الأساسي 5.4.7 APK, pro = the Pro build under review.
import subprocess, time, os, re, sys

os.makedirs("shots", exist_ok=True)
MAIN = "com.YouSaKinG.app"
PRO = "com.yousaking.pro.debug"
ACTS = {MAIN: MAIN + "/com.YouSaKinG.app.MainActivity",
        PRO: PRO + "/com.yousaking.pro.MainActivity"}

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

def screen_size():
    out = sh("adb", "shell", "wm", "size").stdout
    m = re.search(r"(\d+)x(\d+)", out or "")
    return (int(m.group(1)), int(m.group(2))) if m else (540, 1140)

def clear_obstacles(tag):
    """Dismiss the welcome card and any system/ask dialogs, then land on the Online tab.

    main's welcome lives in a WebView: uiautomator sometimes sees no nodes at all there, so the button is
    also tapped where it is drawn (the middle of the card, ~79% down the screen).
    """
    w, h = screen_size()
    labels = ("يلا نبدأ", "Let's start", "Let\u2019s start", "Start", "انتظر", "Wait", "موافق", "Allow",
              "حسناً", "حسنا", "لاحقًا", "لاحقا", "سماح", "OK")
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
            return xml
        nav = find(xml, "أونلاين", "Online")
        if nav:
            tap(nav, 4); continue
        # nothing recognisable: the welcome button sits at ~79% height, centred
        tapxy(w * 0.5, h * 0.79, 2.5)
    return dump()

def capture(pkg, prefix):
    sh("adb", "shell", "am", "force-stop", pkg)
    sh("adb", "shell", "am", "start", "-W", "-n", ACTS[pkg], "--es", "tab", "online")
    time.sleep(20 if pkg == MAIN else 14)
    clear_obstacles(prefix)
    shot(prefix + "-songs")

    xml = dump()
    inp = None
    for n in nodes(xml):
        h = n["b"][3] - n["b"][1]
        if 40 < h < 90 and n["b"][2] - n["b"][0] > 300 and n["b"][1] > 300:
            inp = n["b"]; break
    if inp:
        tap(inp, 1.5)
        sh("adb", "shell", "input", "text", "fairuz")
        time.sleep(1)
        b = find(dump(), "بحث", "Search")
        if b: tap(b, 1)
        time.sleep(14)
        sh("adb", "shell", "input", "keyevent", "4")
        time.sleep(1)
        shot(prefix + "-results")

    # the sources panel, open, in the same state for both apps
    b = find(dump(), "المصادر", "Sources", "مصادر")
    if b:
        tap(b, 2); shot(prefix + "-sources"); tap(b, 1)

    b = find(dump(), "راديو", "Radio")
    if b:
        tap(b, 3)
        shot(prefix + "-radio")
        scroll(800); shot(prefix + "-radio2")
        # open the first category and start the first station, so the playing strip is captured too
        for label in ("قرآن", "أخبار", "دراما", "ماسبيرو", "موسيقى ومنوعات"):
            c = find(dump(), label)
            if c:
                tap(c, 3)
                break
        st = None
        for n in nodes(dump()):
            if n["desc"].startswith("تشغيل ") or n["desc"].startswith("Play "):
                st = n["b"]; break
        if st:
            tap(st, 8)
            shot(prefix + "-radio-playing")

    b = find(dump(), "مكتبة", "Library")
    if b:
        tap(b, 3)
        shot(prefix + "-library")
        # the two library dialogs: the reciter picker and the riwaya list
        for n in nodes(dump()):
            if n["desc"].startswith("اختر") or "الشاطري" in n["text"] or "القارئ" in n["text"]:
                tap(n["b"], 3); shot(prefix + "-dlg-reciter")
                c = find(dump(), "إغلاق", "Close")
                if c: tap(c, 2)
                break
        for n in nodes(dump()):
            if "حفص" in n["text"] or "عاصم" in n["text"] or n["desc"].startswith("الروايات"):
                tap(n["b"], 3); shot(prefix + "-dlg-riwayat")
                c = find(dump(), "إغلاق", "Close")
                if c: tap(c, 2)
                break

for p in ("android.permission.READ_EXTERNAL_STORAGE", "android.permission.READ_MEDIA_AUDIO",
          "android.permission.POST_NOTIFICATIONS"):
    sh("adb", "shell", "pm", "grant", PRO, p)
    sh("adb", "shell", "pm", "grant", MAIN, p)
print("WM:", sh("adb", "shell", "wm", "size").stdout.strip(), sh("adb", "shell", "wm", "density").stdout.strip(), flush=True)
print("PKGS:", sh("adb", "shell", "pm", "list", "packages").stdout, flush=True)

capture(MAIN, "main")
capture(PRO, "pro")
print("DONE", flush=True)
