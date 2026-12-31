# Side-by-side comparison images: الأساسي 5.4.7 on the left, Pro on the right, same state.
import os, glob
from PIL import Image, ImageDraw, ImageFont

STATES = ["songs", "sources", "results", "radio", "radio2", "radio-playing", "library",
          "dlg-reciter", "dlg-riwayat"]
LABELS = {"main": "MAIN 5.4.7", "pro": "PRO"}
font = None
for c in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
          "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
    if os.path.exists(c):
        font = ImageFont.truetype(c, 26); break

def load(p):
    return Image.open(p).convert("RGB")

for st in STATES:
    a, b = "shots/main-%s.png" % st, "shots/pro-%s.png" % st
    if not (os.path.exists(a) and os.path.exists(b)):
        print("skip", st); continue
    ia, ib = load(a), load(b)
    gap, bar = 24, 60
    W = ia.width + ib.width + gap
    H = max(ia.height, ib.height) + bar
    out = Image.new("RGB", (W, H), (18, 18, 18))
    d = ImageDraw.Draw(out)
    d.text((ia.width // 2 - 70, 16), LABELS["main"], font=font, fill=(255, 255, 255))
    d.text((ia.width + gap + ib.width // 2 - 30, 16), LABELS["pro"], font=font, fill=(255, 255, 255))
    out.paste(ia, (0, bar))
    out.paste(ib, (ia.width + gap, bar))
    d.line([(ia.width + gap // 2, 0), (ia.width + gap // 2, H)], fill=(90, 90, 90), width=2)
    out.save("shots/compare-%s.png" % st)
    print("compare-%s" % st, out.size)
