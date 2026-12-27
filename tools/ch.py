"""Chrome-on-the-emulator harness.

The published الأساسي is a WebView and the emulator's WebView swallows injected touches and its
devtools socket never answers, so only the player screen was reachable. Chrome on the emulator is
the same Blink at the same Chromium version and it is drivable over CDP, so the same index.html can
be opened there, every tab clicked from JS, and the DOM read.

Fidelity is not assumed: the harness first measures the player screen and the bottom bar, which are
the two screens already measured from the real app on the same emulator.
"""
import json, os, re, subprocess, sys, time, urllib.request, base64

MAIN = "com.YouSaKinG.app"
CHROME = "com.android.chrome"
PORT = 8000
CDP = 9223


def adb(*a):
    return subprocess.run(["adb", *a], capture_output=True, text=True)


def sh(*a):
    return (adb("shell", *a).stdout or "")


def shot(name):
    open(name, "wb").write(subprocess.run(["adb", "exec-out", "screencap", "-p"], capture_output=True).stdout)


MEASURE = r"""
(function(){
  var out={};
  function box(e){var b=e.getBoundingClientRect(),cs=getComputedStyle(e);
    return {x:+b.x.toFixed(2),y:+b.y.toFixed(2),w:+b.width.toFixed(2),h:+b.height.toFixed(2),
      fs:cs.fontSize,fw:cs.fontWeight,radius:cs.borderRadius,border:cs.borderTopWidth,color:cs.color,
      bg:cs.backgroundImage.slice(0,40),t:(e.textContent||'').trim().slice(0,40)};}
  function all(sel,name,limit){try{out[name]=[].slice.call(document.querySelectorAll(sel)).slice(0,limit||14).map(box);}catch(e){out[name]='ERR'}}
  var tab=window.__capTab||'play';
  all('header, header *','header',8);
  all('nav button','nav',7);
  all('#t-'+tab+' .card','cards',12);
  all('#t-'+tab+' button','buttons',18);
  if(tab==='lib'){all('#t-lib #list li','rows',6);all('#t-lib .card','libCards',4);all('#so, #q, #lmenu','libTop',4);}
  if(tab==='snd'){all('#t-snd .card','sndCards',8);all('#curve, .band, #pre','eq',8);}
  if(tab==='look'){all('#t-look .card','lookCards',10);}
  out.inner=[window.innerWidth,window.innerHeight,window.devicePixelRatio];
  return JSON.stringify(out);
})()
"""


def main():
    log = open("chrome.txt", "w")

    def note(*a):
        line = " ".join(str(x) for x in a)
        print(line)
        log.write(line + "\n")
        log.flush()

    # 1) the app's own files, straight out of the published APK
    subprocess.run(["rm", "-rf", "/tmp/www"], check=False)
    subprocess.run(["unzip", "-o", "-q", "main.apk", "assets/www/*", "-d", "/tmp/www"], check=False)
    if not os.path.exists("/tmp/www/assets/www/index.html"):
        note("CH no assets in apk"); return
    note("CH assets:", sorted(os.listdir("/tmp/www/assets/www"))[:8])

    # 2) serve them on the device's own loopback, so localStorage works like a normal origin
    srv = subprocess.Popen([sys.executable, "-m", "http.server", str(PORT), "--directory", "/tmp/www/assets/www"],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(2)
    adb("reverse", "tcp:%d" % PORT, "tcp:%d" % PORT)
    url = "http://127.0.0.1:%d/index.html" % PORT

    # 3) Chrome on a fresh profile shows a first-run dialog; the command-line file skips it
    sh("echo 'chrome --disable-fre --no-first-run --no-default-browser-check --disable-fre --enable-remote-debugging' > /data/local/tmp/chrome-command-line")
    adb("shell", "am", "set-debug-app", "--persistent", CHROME)
    adb("shell", "am", "force-stop", CHROME)
    time.sleep(1)
    adb("shell", "am", "start", "-a", "android.intent.action.VIEW", "-d", url, "-p", CHROME)
    time.sleep(10)
    shot("ch-launch.png")
    note("CH launched", url)

    # 4) drive it over CDP
    adb("forward", "tcp:%d" % CDP, "localabstract:chrome_devtools_remote")
    time.sleep(1)
    try:
        pages = json.load(urllib.request.urlopen("http://127.0.0.1:%d/json" % CDP, timeout=15))
    except Exception as e:
        note("CH cdp /json failed:", e); shot("ch-nocdp.png"); srv.terminate(); return
    note("CH pages:", [p.get("url", "")[:70] for p in pages])
    page = None
    for p in pages:
        if "index.html" in p.get("url", ""):
            page = p; break
    if not page:
        note("CH no index.html page"); shot("ch-nopage.png"); srv.terminate(); return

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
    note("CH welcome off:", js("try{localStorage.setItem('yk-wel','1');}catch(e){};var w=document.getElementById('wel');if(w)w.hidden=true;'ok'"))
    time.sleep(1)
    # the two screens already measured from the real app on this emulator
    js("var b=document.querySelector('nav button[data-t=play]');if(b)b.click();'ok'")
    time.sleep(2)
    shot("ch-player.png")
    data = js(MEASURE)
    if data:
        open("ch-player.json", "w").write(data)
    note("CH player measured", len(data or ""))

    for tab in ("lib", "snd", "look", "online"):
        js("var b=document.querySelector('nav button[data-t=%s]');if(b)b.click();'ok'" % tab)
        time.sleep(2)
        shot("ch-%s.png" % tab)
        d = js(MEASURE)
        if d:
            open("ch-%s.json" % tab, "w").write(d)
        note("CH", tab, "measured", len(d or ""))
    ws.close()
    srv.terminate()


if __name__ == "__main__":
    main()
