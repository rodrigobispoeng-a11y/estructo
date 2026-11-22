import json, sys, numpy as np
from PIL import Image
arq=sys.argv[1]; X0,X1,Y0,Y1=[int(v) for v in sys.argv[2:6]]
gx=json.loads(sys.argv[6]); gy=json.loads(sys.argv[7])
a=np.array(Image.open(arq).convert('L'))<140
m=a.copy()
for p in gx: m[:,p-3:p+4]=False
def cruz(y):
    if any(abs(y-p)<=3 for p in gy): return None
    lin=m[y,X0:X1]; xs=[]; i=0
    while i<len(lin):
        if lin[i]:
            j=i
            while j<len(lin) and lin[j]: j+=1
            if j-i<=14: xs.append(X0+(i+j-1)/2)
            i=j
        else: i+=1
    return xs
def seguir(x,y,passo):
    pts=[(x,y)]; vel=0.0; falhas=0; yy=y
    while Y0<=yy+passo<=Y1:
        yy+=passo; c=cruz(yy)
        if c is None: continue
        prev=pts[-1][0]+vel*(yy-pts[-1][1])
        cand=[v for v in c if abs(v-prev)<=10]
        if not cand:
            falhas+=1
            if falhas>70: break
            continue
        v=min(cand,key=lambda t:abs(t-prev)); falhas=0
        if len(pts)>=6: vel=(v-pts[-6][0])/(yy-pts[-6][1])
        pts.append((v,yy))
    return pts
if __name__=="__main__":
    y=int(sys.argv[8]); print(cruz(y))
