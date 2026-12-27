"""Chrome-on-the-emulator harness.

The published الأساسي is a WebView whose devtools socket never answers and whose content ignores
injected touches, so only its player screen was reachable on the emulator. Chrome on the emulator is
the same Blink at the same Chromium version and it is drivable, so the app's own index.html is served
from the runner over adb reverse and opened there.

Fidelity is checked, not assumed: the player card's height and the bottom bar are measured here and
compared with the same measurements taken from the real app on the same emulator.
"""
import json, os, re, subprocess, sys, time, urllib.request

CHROME = "com.android.chrome"
PORT = 8000
CDP = 9223
RIM = (154, 157, 163)


def adb(*a):
    return subprocess.run(["adb", *a], capture_output=True, text=True)


def sh(*a):
    return adb("shell", *a).stdout or ""


def shot(name):
    open(name, "wb").write(subprocess.run(["adb", "exec-out", "screencap", "-p"], capture_output=True).stdout)


def nodes(xml):
    out = []
    for m in re.finditer(r'<node[^>]*?(?:text="([^"]*)"|content-desc="([^"]*)")[^>]*?bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', xml):
        out.append(((m.group(1) or m.group(2) or ""), *map(int, m.groups()[2:])))
    return out


def dismiss(log, limit=6):
    """Chrome's first-run dialogs are native views, so uiautomator can name them."""
    words = ("No thanks", "لا شكرًا", "Continue", "متابعة", "Got it", "Accept & continue",
             "Not now", "ليس الآن", "Turn on", "OK", "موافق")
    for _ in range(limit):
        got = nodes(adb("exec-out", "uiautomator", "dump", "/dev/tty").stdout or "")
        hit = None
        for t, x1, y1, x2, y2 in got:
            if t in words:
                hit = ((x1 + x2) // 2, (y1 + y2) // 2, t); break
        if not hit:
            return
        log("CH dismiss", hit[2], hit[0], hit[1])
        adb("shell", "input", "tap", str(hit[0]), str(hit[1]))
        time.sleep(2)


def main():
    log = open("chrome.txt", "w")

    def note(*a):
        line = " ".join(str(x) for x in a)
        print(line)
        log.write(line + "\n")
        log.flush()

    subprocess.run(["python3", "-m", "pip", "install", "--quiet", "pillow", "numpy", "websocket-client"], capture_output=True)
    subprocess.run(["rm", "-rf", "/tmp/www"], check=False)
    subprocess.run(["unzip", "-o", "-q", "main.apk", "assets/www/*", "-d", "/tmp/www"], check=False)
    if not os.path.exists("/tmp/www/assets/www/index.html"):
        note("CH no assets in apk"); return

    srv = subprocess.Popen([sys.executable, "-m", "http.server", str(PORT), "--directory", "/tmp/www/assets/www"],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(2)
    adb("reverse", "tcp:%d" % PORT, "tcp:%d" % PORT)
    url = "http://127.0.0.1:%d/index.html" % PORT

    # a debug app reads /data/local/tmp/chrome-command-line, which is how the socket gets enabled
    sh("echo 'chrome --disable-fre --no-first-run --no-default-browser-check --remote-debugging-port=%d' > /data/local/tmp/chrome-command-line" % CDP)
    sh("chmod 644 /data/local/tmp/chrome-command-line")
    adb("shell", "am", "set-debug-app", "--persistent", CHROME)
    adb("shell", "am", "force-stop", CHROME)
    time.sleep(1)
    adb("shell", "am", "start", "-a", "android.intent.action.VIEW", "-d", url, "-p", CHROME)
    time.sleep(10)
    shot("ch-launch.png")
    dismiss(note)
    time.sleep(3)
    shot("ch-clean.png")
    # the page can still be painting right after a dialog closes: give it a second look
    import numpy as _np
    from PIL import Image as _Im
    if float(_np.array(_Im.open("ch-clean.png").convert("L")).mean()) < 8:
        time.sleep(6)
        shot("ch-clean.png")
        note("CH retook the frame after a blank first shot")
    note("CH launched", url)

    # pixels first: the nav bar and the player card, same measurements as the app on this emulator
    import numpy as np
    from PIL import Image
    a = np.array(Image.open("ch-clean.png").convert("RGB")).astype(int)
    note("CH mean brightness:", round(float(a.mean()), 1))
    h, w = a.shape[0], a.shape[1]
    note("CH frame", w, h)
    note("CH webview:", [l.strip() for l in sh("dumpsys package com.google.android.webview").splitlines() if "versionName" in l][:1])
    col = a[:, int(10.5 * 3)]
    d = np.abs(col - np.array(RIM)).sum(axis=1)
    idx = np.where(d < 26)[0]
    runs = []
    if len(idx):
        s = p = idx[0]
        for i in idx[1:]:
            if i - p > 6:
                runs.append((s, p)); s = i
            p = i
        runs.append((s, p))
    note("CH card rims(dp):", [(round(s / 3, 1), round(e / 3, 1), round((e - s) / 3, 1)) for s, e in runs if e - s > 60])
    r, g, b = a[:, :, 0], a[:, :, 1], a[:, :, 2]
    lime = (g > 170) & (b < 130) & (r > 120)
    w2 = lime[int(h * 0.85):, :]
    ys, xs = np.where(w2)
    note("CH lime in bottom 15%:", (ys.min() + int(h * 0.85), ys.max() + int(h * 0.85), xs.min(), xs.max()) if len(ys) else None)

    # then CDP, so the tabs can be clicked and the DOM read
    adb("forward", "tcp:%d" % CDP, "localabstract:chrome_devtools_remote")
    time.sleep(1)
    try:
        pages = json.load(urllib.request.urlopen("http://127.0.0.1:%d/json" % CDP, timeout=15))
    except Exception as e:
        note("CH cdp /json failed:", e); srv.terminate(); return
    note("CH pages:", [p.get("url", "")[:70] for p in pages])
    page = None
    for p in pages:
        if "index.html" in p.get("url", ""):
            page = p; break
    if not page:
        note("CH no index.html page"); srv.terminate(); return
    import websocket
    ws = websocket.create_connection(page["webSocketDebuggerUrl"].replace("localhost", "127.0.0.1"),
                                     timeout=60, suppress_origin=True, enable_multithread=False)
    mid = [0]

    def cmd(method, **params):
        mid[0] += 1
        ws.send(json.dumps({"id": mid[0], "method": method, "params": params}))
        while True:
            m = json.loads(ws.recv())
            if m.get("id") == mid[0]:
                return m

    def js(expr):
        r = cmd("Runtime.evaluate", expression=expr, returnByValue=True)
        return r.get("result", {}).get("result", {}).get("value")

    note("CH ready:", js("document.readyState + '|' + document.title"))
    note("CH inner:", js("JSON.stringify([innerWidth,innerHeight,devicePixelRatio])"))
    note("CH nav style:", js("(function(){var b=document.querySelector('nav button:not(.on)');if(!b)return 'no nav';var c=getComputedStyle(b);return [c.borderTopWidth,c.borderTopColor,c.borderRadius,c.backgroundImage.slice(0,30),c.color,c.fontSize].join(' | ')})()"))
    note("CH skin:", js("document.documentElement.getAttribute('data-skin')+'|'+localStorage.getItem('yk-skin')"))
    for tab in ("play", "lib", "snd", "look", "online"):
        js("try{localStorage.setItem('yk-wel','1');}catch(e){};var w=document.getElementById('wel');if(w)w.hidden=true;var b=document.querySelector('nav button[data-t=%s]');if(b)b.click();'ok'" % tab)
        time.sleep(2)
        shot("ch-%s.png" % tab)
        note("CH", tab, "shot")
    ws.close()
    srv.terminate()


if __name__ == "__main__":
    main()
