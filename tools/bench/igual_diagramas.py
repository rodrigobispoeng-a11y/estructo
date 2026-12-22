"""VE.1–VE.3 (16/12/2026; VE.18: e os rótulos): igualdade dos diagramas do visualizador de esforços entre dois ramos. Grava, para o pórtico
e as grelhas guardados por `medir_visualizador_esforcos.py` (GUARDAR=<arq.pk>), o hash de todos os arrays de cada ator
(`atores_diagramas`: pontos, células, valores, cores, opacidade) e da cena (`ve.cena`, com e sem filtros) em várias
grandezas, combinações e escalas de cor. Comparar as saídas dos dois ramos com `diff`. VE.21 (22/12/2026): as cores
(escalares dos atores) entram pelo que o VTK entrega à placa (`MapScalars` com a opacidade do ator), em float ou em
bytes; para comparar com um ramo anterior ao VE.21, rodar esta versão do roteiro nos dois.

Uso: python igual_diagramas.py <raiz> <obra.estr> <modelos.pk> <saida.json>"""
import sys, os, pickle, hashlib, json
RAIZ=sys.argv[1]; sys.path.insert(0,RAIZ); os.chdir(RAIZ)
os.environ.setdefault("ESTRUCTO_SEM_VIGIA","1")
import numpy as np
from vtkmodules.util.numpy_support import vtk_to_numpy
from estructo.modelo import arquivo
from estructo.analitico import visualizador_esforcos as ve, visualizador_grelha as vg
from estructo_ui.janelas import visualizador_esforcos as vz
proj=arquivo.abrir(sys.argv[2]); ed=proj.edificios[0]
g=pickle.load(open(sys.argv[3],"rb"))
out={}
def valores_da_cena(c):
    """O conteúdo da cena pelos valores (float), não pelo tipo dos números (numpy ou Python)."""
    def f(x):
        return None if x is None else tuple(float(v) for v in x)
    return [(b, d.tipo, d.elemento_id, [(float(p.t), f(p.base), float(p.valor), f(p.direcao), f(p.deslocado))
                                         for p in d.pontos]) for b, d in c.diagramas.items()]
def assin(atores):
    r={}
    for k,lista in sorted(atores.items()):
        for a in lista:
            m=a.GetMapper()
            if not hasattr(m,"GetInput") or m.GetInput() is None:
                # VE.18: rótulos (texto, posição, prioridade) pela entrada da hierarquia; outros atores 2D só marcados
                alg=m.GetInputAlgorithm() if hasattr(m,"GetInputAlgorithm") and m.GetNumberOfInputPorts() else None
                pd=alg.GetInputDataObject(0,0) if alg is not None and alg.GetNumberOfInputPorts() else None
                if pd is None:
                    r[k]="2d"; continue
                h=hashlib.sha256(vtk_to_numpy(pd.GetPoints().GetData()).tobytes())
                pdd=pd.GetPointData()
                h.update("\x00".join(pdd.GetAbstractArray("rotulos").GetValue(i)
                                      for i in range(pd.GetNumberOfPoints())).encode())
                h.update(vtk_to_numpy(pdd.GetArray("prioridade")).astype(np.int64).tobytes())
                r[k]="rot "+h.hexdigest()[:16]; continue
            pd=m.GetInput(); h=hashlib.sha256()
            if pd.GetPoints() is not None: h.update(vtk_to_numpy(pd.GetPoints().GetData()).tobytes())
            for cel in ("GetPolys","GetLines"):
                c=getattr(pd,cel)()
                if c.GetNumberOfCells():
                    h.update(vtk_to_numpy(c.GetOffsetsArray()).astype(np.int64).tobytes()); h.update(vtk_to_numpy(c.GetConnectivityArray()).astype(np.int64).tobytes())
            pdd=pd.GetPointData()
            sc=pdd.GetScalars()
            for i in range(pdd.GetNumberOfArrays()):
                arr=pdd.GetArray(i)
                # VE.21: as cores (os escalares) só pelo que vai à placa, abaixo (em float64 ou já em bytes)
                if arr is not None and arr is not sc: h.update(vtk_to_numpy(arr).astype(np.float64).tobytes())
            if sc is not None:
                # VE.21: as cores como o VTK as entrega à placa (RGBA em bytes, com a opacidade do ator)
                op=a.GetProperty().GetOpacity()
                h.update(b"S"+vtk_to_numpy(m.MapScalars(op)).tobytes())
            r[k]=h.hexdigest()[:16]+f" op={a.GetProperty().GetOpacity() if hasattr(a,'GetProperty') else ''}"
    return r
for chave,(snap,res,combs,av) in g.items():
    aval=ve.avaliador(snap,res)
    envs=vg.envoltorias(combs)
    for gr in ("My","Vz","N","D"):
        for nome,c in [("env0",envs[0]),("comb1",combs[1]),("caso",vg.combinacao_do_caso(snap.casos[0].id))]:
            for escala in ("tqs","viridis"):
                cena=ve.cena(snap,res,c,gr,divisoes=6,avaliador=aval)
                out[f"{chave}|{gr}|{nome}|{escala}|cena"]=hashlib.sha256(repr((cena.combinacao,cena.grandeza,float(cena.maximo),float(cena.minimo),cena.deformada_de,valores_da_cena(cena))).encode()).hexdigest()[:16]
                sub=set(list(b.id for b in snap.barras)[::7])
                c2=ve.cena(snap,res,c,gr,divisoes=4,barras=sub,direcoes={"X","Z"},tipos=("viga","pilar"),avaliador=aval)
                out[f"{chave}|{gr}|{nome}|{escala}|cena2"]=hashlib.sha256(repr(valores_da_cena(c2)).encode()).hexdigest()[:16]
                c3=ve.cena(snap,res,c,gr,divisoes=6)
                out[f"{chave}|{gr}|{nome}|{escala}|cena3"]=hashlib.sha256(repr(valores_da_cena(c3)).encode()).hexdigest()[:16]
                sel=frozenset(list(cena.diagramas)[:3])
                out[f"{chave}|{gr}|{nome}|{escala}"]=assin(vz.atores_diagramas(cena,0.5,True,"extremos",11,sel,escala_cor=escala))
                out[f"{chave}|{gr}|{nome}|{escala}|mono"]=assin(vz.atores_diagramas(cena,0.5,False,"todos",11,sel,escala_cor=escala))
json.dump(out,open(sys.argv[4],"w"),indent=0,sort_keys=True)
print(len(out))
