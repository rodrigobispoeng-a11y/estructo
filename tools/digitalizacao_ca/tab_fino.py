import json, sys, numpy as np
N_X = int(sys.argv[1]) if len(sys.argv) > 1 else 49   # pontos em ℓ1/ℓ2; h/ℓ1 com o mesmo passo
from scipy.interpolate import griddata, RegularGridInterpolator
XG=[0.25,0.3,0.4,0.5,0.6,0.7,0.8,0.9,1.0,1.5,2.0,2.5,3.0,3.5,4.0]
YG={'f4':[0.5,0.6,0.7,0.8,0.9,1.0,1.5,2.0,2.5,3.0,4.0,5.0,6.0,7.0,8.0,9.0,10,15,20,25,30,35,40],
    'f5':[0.5,0.6,0.7,0.8,0.9,1.0,1.5,2.0,2.5,3.0,4.0,5.0,6.0]}
res={}
for f in ('f4','f5'):
    c=json.load(open(f+'_curvas.json'))
    P=np.array([p for k in c for p in c[k]]); V=np.array([float(k) for k in c for p in c[k]])
    gx=np.linspace(np.log10(0.25),np.log10(4.0),N_X); passo=gx[1]-gx[0]
    gy=np.linspace(np.log10(0.5),np.log10(YG[f][-1]),int(round((np.log10(YG[f][-1])-np.log10(0.5))/passo))+1)
    GX,GY=np.meshgrid(gx,gy,indexing='ij')
    T=griddata(P,V,(GX,GY),method='linear')
    Tn=griddata(P,V,(GX,GY),method='nearest')
    nan=np.isnan(T); nan0=int(nan.sum())
    for d in (0.005,0.01,0.02,0.03):
        if not nan.any(): break
        cxm,cym=gx.mean(),gy.mean()
        SX=GX+np.sign(cxm-GX)*d; SY=GY+np.sign(cym-GY)*d
        T2=griddata(P,V,(SX,SY),method='linear'); T[nan]=T2[nan]; nan=np.isnan(T)
    print(f,'nan inicial',nan0,'restantes',int(nan.sum()), [(round(10**GX[i,j],2),round(10**GY[i,j],2)) for i,j in zip(*np.nonzero(nan))][:40])
    while np.isnan(T).any():
      Tf=T.copy()
      for i,j in zip(*np.nonzero(np.isnan(T))):
        viz=[Tf[a,b] for a,b in ((i-1,j),(i+1,j),(i,j-1),(i,j+1)) if 0<=a<T.shape[0] and 0<=b<T.shape[1] and not np.isnan(Tf[a,b])]
        if viz: T[i,j]=max([Tn[i,j]]+viz)   # fora dos contornos: o maior vizinho (conservador)
    T=np.round(T,3)
    it=RegularGridInterpolator((gx,gy),T)
    erros=[]
    for k in c:
        pts=np.array(c[k]); ok=(pts[:,0]>=gx[0])&(pts[:,0]<=gx[-1])&(pts[:,1]>=gy[0])&(pts[:,1]<=gy[-1])
        if not ok.any(): continue
        e=it(pts[ok])-float(k); erros.append((k,round(float(np.abs(e).max()),3),round(float(np.abs(e).mean()),3)))
    print(f,'nan preenchidos',int(nan.sum()),erros)
    res[f]={'log_l1_l2':[round(v,6) for v in gx],'log_h_l1':[round(v,6) for v in gy],'ca':[[round(float(v),3) for v in linha] for linha in T]}
json.dump(res,open('tabelas.json','w'))
