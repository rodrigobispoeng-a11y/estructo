import json, sys, numpy as np
pref=sys.argv[1]
j=json.load(open(pref+"_comps.json")); lab=np.load(pref+"_lab.npy")
cx,cy=j["cx"],j["cy"]
X=lambda x:10**np.polyval(cx,x); Y=lambda y:10**np.polyval(cy,y)
for i,(k,n,x0,x1,y0,y1) in enumerate(j["comps"]):
    yy,xx=np.nonzero(lab==k)
    top=(xx[yy==yy.min()].mean(),yy.min()); bot=(xx[yy==yy.max()].mean(),yy.max())
    lef=(xx.min(),yy[xx==xx.min()].mean()); rig=(xx.max(),yy[xx==xx.max()].mean())
    f=lambda p:f"({X(p[0]):.3f};{Y(p[1]):.2f})"
    print(i,n,"top",f(top),"bot",f(bot),"left",f(lef),"right",f(rig))
