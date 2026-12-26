import sys, json
from PIL import Image, ImageDraw, ImageFont
import numpy as np
from scipy import ndimage as nd
arq, pref = sys.argv[1], sys.argv[2]
xs = json.loads(sys.argv[3]); ys = json.loads(sys.argv[4])   # [[pixel, valor], ...]
X0, X1, Y0, Y1 = [int(v) for v in sys.argv[5:9]]               # região útil
a = np.array(Image.open(arq).convert('L')) < 140
px = np.array([p for p, v in xs]); vx = np.log10([v for p, v in xs])
py = np.array([p for p, v in ys]); vy = np.log10([v for p, v in ys])
cx = np.polyfit(px, vx, 1); cy = np.polyfit(py, vy, 1)
print("res x", np.round(np.polyval(cx, px) - vx, 4)); print("res y", np.round(np.polyval(cy, py) - vy, 4))
m = a.copy()
m[:, :X0] = False; m[:, X1:] = False; m[:Y0, :] = False; m[Y1:, :] = False
for p, _ in xs: m[:, p - 3:p + 4] = False
for p, _ in ys: m[p - 3:p + 4, :] = False
lab, n = nd.label(nd.binary_dilation(m, iterations=int(sys.argv[9]) if len(sys.argv)>9 else 4))
lab = lab * m
comps = []
for k in range(1, n + 1):
    yy, xx = np.nonzero(lab == k)
    if len(yy) < int(sys.argv[10]) if len(sys.argv)>10 else 400: continue
    comps.append((k, len(yy), int(xx.min()), int(xx.max()), int(yy.min()), int(yy.max())))
img = Image.open(arq).convert('RGB'); d = ImageDraw.Draw(img)
cores = [(230,25,75),(60,180,75),(0,130,200),(245,130,48),(145,30,180),(70,240,240),(240,50,230),(128,128,0),(0,128,128),(170,110,40),(128,0,0),(0,0,128)]
for i, (k, npx, x0, x1, y0, y1) in enumerate(comps):
    yy, xx = np.nonzero(lab == k)
    c = cores[i % len(cores)]
    for y, x in zip(yy[::3], xx[::3]): d.point((x, y), fill=c)
    d.text((int(xx.mean()) + 6, int(yy.mean())), str(i), fill=c, font=ImageFont.load_default(size=28))
img.crop((X0 - 20, Y0 - 20, X1 + 20, Y1 + 20)).save(pref + "_comps.png")
np.save(pref + "_lab.npy", lab)
json.dump({"cx": list(cx), "cy": list(cy), "comps": comps}, open(pref + "_comps.json", "w"))
print(len(comps), [(i, c[1]) for i, c in enumerate(comps)])
