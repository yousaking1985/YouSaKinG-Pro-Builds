# Measures what Pro's audio chain does to a KNOWN signal. A 440 Hz sine at -12 dBFS is written as a WAV,
# pushed into the emulator's music folder, played from Pro's library, and the processor logs the level it
# receives and the level it outputs. If the two differ, the chain is attenuating; if they match, Pro's PCM
# path is unity and the loudness difference must sit outside it.
import subprocess, time, os, re, math, struct, tempfile, wave

PRO = "com.yousaking.pro.debug"
ACT = PRO + "/com.yousaking.pro.MainActivity"
os.makedirs("shots", exist_ok=True)

def sh(*a):
    return subprocess.run(a, capture_output=True, text=True)

def dump():
    for _ in range(4):
        r = sh("adb", "shell", "uiautomator", "dump", "/sdcard/ui.xml")
        if "dumped" in (r.stdout or "") + (r.stderr or ""):
            t = sh("adb", "shell", "cat", "/sdcard/ui.xml").stdout
            if t.strip():
                return t
        time.sleep(1)
    return ""

def nodes(xml):
    out = []
    for m in re.finditer(r'<node[^>]*>', xml or ""):
        t = m.group(0)
        b = re.search(r'bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', t)
        if not b: continue
        txt = re.search(r'text="([^"]*)"', t)
        desc = re.search(r'content-desc="([^"]*)"', t)
        out.append(dict(b=[int(x) for x in b.groups()], text=(txt.group(1) if txt else ""),
                        desc=(desc.group(1) if desc else ""), click=('clickable="true"' in t)))
    return out

def find(xml, *names):
    for n in nodes(xml):
        for w in names:
            if w and (w == n["text"] or w == n["desc"]): return n["b"]
    return None

def tapxy(x, y, wait=2.0):
    sh("adb", "shell", "input", "tap", str(int(x)), str(int(y)))
    print("tap", int(x), int(y), flush=True)
    time.sleep(wait)

def tap(b, wait=2.0):
    tapxy((b[0]+b[2])//2, (b[1]+b[3])//2, wait)

def shot(tag):
    p = "shots/%s.png" % tag
    sh("adb", "shell", "screencap", "-p", "/sdcard/%s.png" % tag)
    sh("adb", "pull", "/sdcard/%s.png" % tag, p)
    print("SHOT", tag, os.path.getsize(p) if os.path.exists(p) else -1, flush=True)

# ---- the known signal: 10 s of 440 Hz at -12 dBFS, stereo 44.1 kHz
sr, secs, amp = 44100, 10, 10 ** (-12 / 20.0)
wav = os.path.join(tempfile.gettempdir(), "leveltest.wav")
with wave.open(wav, "w") as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(sr)
    frames = bytearray()
    for i in range(sr * secs):
        v = int(amp * 32767 * math.sin(2 * math.pi * 440 * i / sr))
        frames += struct.pack("<hh", v, v)
    w.writeframes(bytes(frames))
print("wav written", wav, os.path.getsize(wav), "expected RMS -12.0 dBFS", flush=True)

sh("adb", "shell", "wm", "size", "1080x2460")
sh("adb", "shell", "wm", "density", "480")
sh("adb", "shell", "setprop", "log.tag.YKRMS", "INFO")
sh("adb", "shell", "setprop", "log.tag.YKAUD", "INFO")
for g in ["android.permission.READ_MEDIA_AUDIO", "android.permission.READ_EXTERNAL_STORAGE",
          "android.permission.POST_NOTIFICATIONS"]:
    sh("adb", "shell", "pm", "grant", PRO, g)

sh("adb", "push", wav, "/sdcard/Music/leveltest.wav")
sh("adb", "shell", "am", "broadcast", "-a", "android.intent.action.MEDIA_SCANNER_SCAN_FILE",
   "-d", "file:///sdcard/Music/leveltest.wav")
time.sleep(4)
print("files:", (sh("adb", "shell", "ls", "-l", "/sdcard/Music").stdout or "").strip().replace("\n", " | "), flush=True)

# open the library tab and play the first song
for attempt in range(4):
    sh("adb", "shell", "am", "force-stop", PRO)
    time.sleep(1)
    sh("adb", "shell", "am", "start", "-W", "-n", ACT, "--es", "tab", "library")
    time.sleep(8)
    xml = dump()
    lib = find(xml, "مكتبة", "Library")
    if lib: tap(lib, 3)
    xml = dump()
    cands = [n for n in nodes(xml) if n["text"] and len(n["text"]) > 2 and 500 < n["b"][1] < 2200]
    print("library rows:", [(n["text"][:28], n["b"]) for n in cands[:5]], flush=True)
    if cands:
        tap(cands[0]["b"], 4)
        break
shot("level-library")
time.sleep(12)
print("RMS LOG:", (sh("adb", "shell", "logcat", "-d", "-s", "YKRMS:*", "YKAUD:*").stdout or "").strip().replace("\n", " || ")[-3000:], flush=True)
shot("level-playing")
