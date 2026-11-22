import json, numpy as np
j=json.load(open('f4_comps.json')); lab=np.load('f4_lab.npy'); cx,cy=j['cx'],j['cy']
import calib
g=json.load(open('f4_grid.json'))
X,Y,_,_=calib.eixos(cx,cy,[float(np.mean(p)) for p in g['cols']],[float(np.mean(p)) for p in g['rows']])
cadeias={2.2:[0],2.1:[1],2.0:[2],1.9:[3],1.8:[4],1.7:[5],1.6:[6],1.5:[7],1.4:[16,8],1.3:[10],1.2:[25,21,13,9],
         1.1:[23,20,17,12],1.0:[26,15,11],0.9:[28,22,18,14],0.8:[29,24,19],0.7:[27]}
out={}
for ca,ids in cadeias.items():
    pts=[]
    for i in ids:
        k=j['comps'][i][0]; yy,xx=np.nonzero(lab==k)
        # centro por coluna (curvas em U) e por linha (curvas íngremes): usa colunas, mediana dos y
        for x in np.unique(xx):
            ys=yy[xx==x]
            if ys.max()-ys.min()<=12: pts.append((float(np.log10(X(x))),float(np.log10(Y(np.median(ys))))))
        for y in np.unique(yy):
            xs=xx[yy==y]
            if xs.max()-xs.min()<=12: pts.append((float(np.log10(X(np.median(xs)))),float(np.log10(Y(y)))))
    out[str(ca)]=pts
    print(ca,len(pts))
json.dump(out,open('f4_curvas.json','w'))
