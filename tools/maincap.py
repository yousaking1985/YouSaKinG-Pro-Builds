import json, subprocess, time, base64, urllib.request, sys, os

MAIN = "com.YouSaKinG.app"

def adb(*a):
    return subprocess.run(["adb", *a], capture_output=True, text=True).stdout or ""

def shot(name):
    open(name, "wb").write(subprocess.run(["adb","exec-out","screencap","-p"], capture_output=True).stdout)

MEASURE = r"""
(function(){
  var out={};
  function box(e){var b=e.getBoundingClientRect(),cs=getComputedStyle(e);
    return {x:+b.x.toFixed(2),y:+b.y.toFixed(2),w:+b.width.toFixed(2),h:+b.height.toFixed(2),
      fs:cs.fontSize,lh:cs.lineHeight,radius:cs.borderRadius,border:cs.borderTopWidth,color:cs.color,
      shadow:(cs.boxShadow||'').slice(0,60),t:(e.textContent||'').trim().slice(0,40)};}
  function all(sel,name,limit){try{out[name]=[].slice.call(document.querySelectorAll(sel)).slice(0,limit||14).map(box);}catch(e){out[name]='ERR'}}
  var tab=window.__capTab||'play';
  all('header, header *','header',8);
  all('nav, nav button','nav',7);
  all('#t-'+tab+' .card','cards',12);
  all('#t-'+tab+' button','buttons',18);
  if(tab==='lib'){all('#t-lib #list li','rows',6);all('#t-lib #list li .n b','titles',3);all('#t-lib #list li .n small','artists',3);all('#so, #q, #lmenu','libTop',4);all('#t-lib .card > .pick, #t-lib #cnt','picks',4);}
  if(tab==='snd'){all('#curve, .band, .band input, #pre, #bands','eq',8);}
  if(tab==='look'){all('#t-look .card','lookCards',8);}
  return JSON.stringify(out);
})()
"""

def main():
    pid = adb("shell","pidof",MAIN).strip()
    print("pid", pid)
    if not pid:
        print("MAIN not running"); return
    adb("forward","tcp:9222","localabstract:webview_devtools_remote_%s" % pid.split()[0])
    time.sleep(1)
    try:
        pages = json.load(urllib.request.urlopen("http://127.0.0.1:9222/json", timeout=15))
    except Exception as e:
        print("no devtools:", e); return
    print("pages", [p.get("url","")[:60] for p in pages])
    page = None
    for p in pages:
        if "index.html" in p.get("url","") or p.get("type")=="page":
            page = p; break
    if not page:
        print("no page"); return
    import websocket
    ws = websocket.create_connection(page["webSocketDebuggerUrl"], timeout=40, suppress_origin=True)
    mid = [0]
    def cmd(method, **params):
        mid[0]+=1
        ws.send(json.dumps({"id":mid[0],"method":method,"params":params}))
        while True:
            m = json.loads(ws.recv())
            if m.get("id")==mid[0]: return m
    def js(expr):
        r = cmd("Runtime.evaluate", expression=expr, returnByValue=True)
        return r.get("result",{}).get("result",{}).get("value")
    cmd("Runtime.enable"); cmd("Page.enable")
    print("ready:", js("document.readyState"))
    print("skip welcome:", js("try{localStorage.setItem('yk-wel','1');}catch(e){};var w=document.getElementById('wel');if(w)w.hidden=true;'ok'"))
    time.sleep(1)
    for tab in ("play","lib","snd","look"):
        js("try{window.__capTab='%s';}catch(e){};var b=document.querySelector('nav button[data-t=%s]');if(b)b.click();'ok'" % (tab, tab))
        time.sleep(2)
        data = js(MEASURE)
        if data:
            open("main-%s.json" % tab, "w").write(data)
        r = cmd("Page.captureScreenshot", format="png")
        b64 = r.get("result",{}).get("data")
        if b64:
            open("main-%s.png" % tab, "wb").write(base64.b64decode(b64))
        print("captured", tab, len(data or ""))
    ws.close()

if __name__ == "__main__":
    main()
