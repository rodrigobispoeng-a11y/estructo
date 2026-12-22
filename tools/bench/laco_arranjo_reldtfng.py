"""Bitola do negativo de cada apoio: RELDTFNG.LST do TQS × duas regras de escolha na tabela de arranjos (D-2563, VI.11d2r).

Lê os negativos com e sem As′ (o `bitola_predim_reldtfng.py` só lê os sem), com o Mk listado, e refaz a escolha:
  - «direta» (D-2490): a 1.ª linha que cobre 0,97·As com o CG dela mesma;
  - «laço» (D-2563, a do código): a As com o CG da linha da passada anterior, só avançando na tabela.
A bitola do apoio é a maior dos dois lados (D-2436). Conta independente do código do Estructo (kgf/cm², D-2429).

Uso: python tools/bench/laco_arranjo_reldtfng.py "<obras>/*/VIGAS/RELDTFNG.LST"
Imprime por obra [apoios, iguais pela direta, iguais pelo laço] e os apoios em que as duas regras diferem (dados das obras:
não colar no repositório). Obras com outra tabela de bitolas não servem de prova: os dois números saem baixos.
"""
import collections
import glob
import math
import re
import sys

PADRAO=sys.argv[1]
AR={8:.5,10:.785,12.5:1.227,16:2.011,20:3.1416,25:4.909}
FI={0.8:8,1.0:10,1.2:12.5,1.6:16,2.0:20,2.5:25,.6:6.3,.63:6.3}
T=[(2,8.0),(2,10.0),(3,10.0),(2,12.5),(4,10.0),(3,12.5),(2,16.0),(4,12.5),(3,16.0),(2,20.0),(4,16.0),(3,20.0),(5,16.0),(4,20.0),(3,25.0),(5,20.0),(4,25.0)]+[(n,25.0) for n in range(5,12)]
def cg(n,phi,b,c,fe=.5):
    d=phi/10;ah=max(2,d);av=max(2,d);L=b-2*(c+fe);k=1
    while (k+1)*d+k*ah+2<L: k+=1
    s=0;r=n;i=0
    while r>0:
        m=min(k,r);s+=m*(c+fe+d/2+i*(d+av));r-=m;i+=1
    return s/n
def As(b,h,M,dl,fck,dc,simples=False):
    fc=.85*fck/1.4/100;fy=4.348;Md=1.4*M;d=h-dl
    a=d*d-2*Md/(fc*b); x=(d-math.sqrt(a)) if a>0 else 9e9
    if simples: return (fc*b*x/fy,0) if a>0 else (9e9,0)
    xl=.8*.45*d
    if x<=xl: return fc*b*x/fy,0
    m1=fc*b*xl*(d-xl/2);d2=(Md-m1)/(fy*(d-dc))
    return fc*b*xl/fy+d2,d2
def dados():
    for f in sorted(glob.glob(PADRAO)):
        t=open(f,encoding='cp850').read()
        for bl in re.split(r'\n\s+VIGA =',t)[1:]:
            nome=re.match(r'\s*\d+ - (\S+)',bl).group(1)
            geo={}
            g=bl[bl.find('Geometria dos v'):]
            for m in re.finditer(r'^\s+(\d+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+[\d.]+\s+[\d.]+\s+[\d.]+\s+[\d.]+',g,re.M):
                geo.setdefault(int(m[1]),(float(m[3]),float(m[4])))
            fck=re.search(r'fck=\s*([\d.]+)',bl)
            if not fck:
                continue
            fck=float(fck[1])
            L={}
            for s in re.split(r'\n (?=ESQUERDA DO V|DIREITA DO V)',bl)[1:]:
                h=re.match(r'(\w+) DO V.O -\s*(\d+)',s)
                mm=re.search(r'M dimensiona/=\s*([-\d.]+)',s)
                if not h or not mm: continue
                a=re.findall(r'Dimensionamento - As=\s*([\d.]+) cm2\s+Asl =\s*([\d.]+)',s)
                p=re.findall(r'fi=\s*([\d.]+) cm - N.*?bar=\s*(\d+)\s*-\s*ycg,ant=\s*([\d.]+) cm\s*-\s*ycg,atual=\s*([\d.]+)',s)
                if not p or 'devido ao valor' in s: continue
                v=int(h[2]);ap=v-1 if h[1][0]=='E' else v
                L.setdefault(ap,[]).append((h[1][0],v,float(mm[1]),geo.get(v),FI.get(float(p[-1][0]), 0),int(p[-1][1]),float(a[-1][0]),float(a[-1][1]),float(p[0][2]),float(p[-1][3]),fck,(float(a[0][0]),float(a[0][1]))))
            for ap,ls in L.items(): yield re.split(r'[/\\]',f)[-4]+' '+re.split(r'[/\\]',f)[-3]+' '+nome+' ap%d'%ap,ls
def direta(b,h,M,fck,dl0,tol):
    for n,p in T:
        a,l=As(b,h,M,max(cg(n,p,b,3.0),dl0),fck,dl0)
        if n*AR[p]>=(1-tol)*a-1e-9: return p
def laco(b,h,M,fck,dl0,tol):
    i=-1;c=dl0
    while True:
        a,l=As(b,h,M,c,fck,dl0)
        j=next((k for k,(n,p) in enumerate(T) if n*AR[p]>=(1-tol)*a-1e-9),None)
        if j is None: return 25.
        if j<=i: return T[i][1]
        i=j;c=max(cg(*T[i],b,3.0),dl0)
c=collections.defaultdict(lambda:[0,0,0]);dif=[]
for k,ls in dados():
    e=k.split()[0]
    try: d,a=[max(f(*s[3],s[2],s[10],s[8],.03) or 25. for s in ls) for f in (direta,laco)]
    except Exception as x: continue
    q=c[e];q[0]+=1;q[1]+=d==ls[0][4];q[2]+=a==ls[0][4]
    if d!=a: dif.append((k,'TQS',ls[0][4],'direta',d,'laco',a,[(s[2],s[3],s[5],s[7]) for s in ls]))
for e,q in sorted(c.items()): print(e,q)
print(sum(q[0] for q in c.values()),sum(q[1] for q in c.values()),sum(q[2] for q in c.values()))
for x in dif: print(x)
