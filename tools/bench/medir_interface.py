"""Medida da interface numa obra grande: cada operação cronometrada e com cProfile próprio (top por tempo acumulado)."""
import cProfile, pstats, io, sys, time, os, json, tempfile
RAIZ = os.environ.get("ESTRUCTO_RAIZ", os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, RAIZ); os.chdir(RAIZ)
ARQ = sys.argv[1]
SAIDA = sys.argv[2]
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from estructo_ui.tema.qt import aplicar_tema
aplicar_tema(app, "claro")
from estructo_ui import coleta_lixo
coleta_lixo.instalar(app)

RES = []
if os.environ.get("TRI"):
    import shapely
    from shapely.geometry import Polygon
    from estructo.geometria import triangulacao as _tg
    _orig = _tg.triangular
    def _rapida(contorno, furos=()):
        ext = _tg._aberto(contorno); fs = [_tg._aberto(f) for f in furos]
        pts = list(ext)
        for f in fs: pts.extend(f)
        if len(pts) < 40:
            return _orig(contorno, furos)
        ind = {}
        for i, p in enumerate(pts): ind.setdefault(p, i)
        try:
            g = shapely.constrained_delaunay_triangles(Polygon(ext, fs))
            tris = []
            for t in g.geoms:
                c = list(t.exterior.coords)[:3]
                if Polygon(c).exterior.is_ccw is False: c = c[::-1]
                tris.append(tuple(ind[(float(x), float(y))] for x, y in c))
            return pts, tris
        except Exception:
            return _orig(contorno, furos)
    _tg.triangular = _rapida
if os.environ.get("SEM3D"):
    from estructo.geometria import encontros as _en
    _en._recortar_em_3d = lambda saida, todos: None


def medir(nome, f, repetir=1):
    pr = cProfile.Profile()
    t = time.perf_counter()
    pr.enable()
    try:
        r = None
        for _ in range(repetir):
            r = f()
            app.processEvents()
        erro = None
    except Exception as e:  # noqa
        r, erro = None, repr(e)[:300]
    pr.disable()
    dt = (time.perf_counter() - t) / repetir
    s = io.StringIO()
    st = pstats.Stats(pr, stream=s)
    st.sort_stats("cumulative").print_stats(45)
    s2 = io.StringIO()
    pstats.Stats(pr, stream=s2).sort_stats("tottime").print_stats(25)
    RES.append({"nome": nome, "s": dt, "erro": erro, "cum": s.getvalue(), "tot": s2.getvalue()})
    print(f"{nome}: {dt:.3f} s" + (f"  ERRO {erro}" if erro else ""), flush=True)
    json.dump(RES, open(SAIDA, "w"), indent=1)
    return r


from estructo.modelo import arquivo
projeto = medir("abrir arquivo (arquivo.abrir)", lambda: arquivo.abrir(ARQ))
ed = projeto.edificios[0]
print({"pavimentos": len(ed.pavimentos), "pilares": len(ed.pilares), "vigas": sum(len(p.vigas) for p in ed.pavimentos),
       "lajes": sum(len(p.lajes) for p in ed.pavimentos), "documentos": len(ed.documentos),
       "folhas": len(getattr(ed, "folhas", []) or []), "vistas_folha": len(getattr(ed, "vistas_folha", []) or [])}, flush=True)

from estructo_ui.janela_principal import JanelaPrincipal
janela = medir("criar JanelaPrincipal", lambda: JanelaPrincipal())
janela.resize(1600, 900); janela.show(); app.processEvents()
medir("definir_projeto", lambda: janela.definir_projeto(projeto, ARQ))

import tempfile
def folha(tit, k=0):
    fs=[f for f in ed.folhas if f.titulo==tit]; return fs[min(k,len(fs)-1)]
alvos=[folha("Det. armadura pilares 11"),folha("Det. armadura das vigas 2",1),folha("Planta de fôrmas",3),folha("Perspectivas da estrutura"),folha("Planta de locação"),folha("Det. armadura das escadas",2)]
for f in alvos:
    medir("abrir folha: "+f.titulo, lambda f=f: janela.abrir_folha(ed.id, f.id))
dv=next(d for d in ed.documentos if d.tipo=="armadura_viga"); dp=next(d for d in ed.documentos if d.tipo=="armadura_pilar")
from PySide6.QtCore import QTimer
def fechar():
    w=app.activeModalWidget()
    if w is not None: w.reject()
tm=QTimer(); tm.timeout.connect(fechar); tm.start(1500)
medir("abrir detalhe viga (editor de armaduras)", lambda: janela.abrir_detalhe(dv.id))
medir("abrir detalhe pilar (editor de armaduras)", lambda: janela.abrir_detalhe(dp.id))
medir("redesenhar_folhas", lambda: janela.redesenhar_folhas())
medir("atualizar_pasta", lambda: janela.atualizar_pasta())
tmp=tempfile.mkdtemp()
for f in alvos:
    medir("emitir (DXF+PDF): "+f.titulo, lambda f=f: janela.emitir_folhas(tmp, [f.id], None, True))
from estructo.desenho import gerar_folhas as gf
cats={k for k,_ in gf.CATEGORIAS}
print(cats)
medir("gerar detalhamento (tudo, todos os pavimentos)", lambda: gf.gerar(ed, cats, [p.id for p in ed.pavimentos], projeto.criterios_pranchas,
      planta=lambda pav, escala=None, locacao="": janela.planta_para_folha(ed, pav, escala, locacao),
      corte=lambda pav, escala=None: janela.corte_para_folha(ed, pav, escala)))
print("FIM", flush=True)
os._exit(0)
