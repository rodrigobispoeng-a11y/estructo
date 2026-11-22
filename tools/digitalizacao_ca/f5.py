import json, numpy as np, sys
sys.argv=['x','fig-041.png','580','1391','1323','2004','[578,615,656,707,766,844,954,984,1017,1054,1094,1146,1205,1282,1333,1392]','[1341,1389,1448,1525,1577,1636,1713,1817,1846,1883,1920,1957,2005]']
import track as t
j=json.load(open('f5_comps.json')); cx,cy=j['cx'],j['cy']
import calib
X,Y,_,_=calib.eixos(cx,cy,json.loads(sys.argv[6]),json.loads(sys.argv[7]))
curvas={}
for ca,x in zip([1.6,1.5,1.4,1.3,1.2,1.1,1.0,0.9,0.8],[584.0,625.5,672.5,731.5,799.0,919.5,1067.0,1183.0,1289.5]):
    curvas[ca]=t.seguir(x,1348,1)
curvas[0.7]=t.seguir(1223.5,1998,-1)[::-1]
out={}
for ca,p in curvas.items():
    a,b=p[0],p[-1]
    print(ca,len(p),f"({X(a[0]):.3f};{Y(a[1]):.2f}) -> ({X(b[0]):.3f};{Y(b[1]):.2f})")
    out[ca]=[(float(np.log10(X(x))),float(np.log10(Y(y)))) for x,y in p]
json.dump({str(k):v for k,v in out.items()},open('f5_curvas.json','w'))
