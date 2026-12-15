"""Ferros em 3D (frente JA, 15/12/2026, «senti perda de desempenho na vista 3D com armaduras»): abrir a janela
«Ferros em 3D» de detalhes reais, girar (órbita como o arrasto do mouse) e aproximar (zoom no centro, com as nervuras
realistas refeitas quando a câmera para). Sem perfilador. Serve para A/B entre versões (roda em commits antigos: só
usa `abrir_documento_do_projeto`, `abrir_3d` e a câmera VTK).

Uso: xvfb-run -a python medir_armaduras3d.py <raiz> <obra.estr> <saida.json> [tipos=pilar,viga,laje,bloco] [n_giros=40]
Na nuvem o OpenGL é por software (llvmpipe): os números absolutos são maiores que no notebook; vale a comparação."""
import sys, time, os, json
RAIZ, ARQ, SAIDA = sys.argv[1:4]
TIPOS = (sys.argv[4] if len(sys.argv) > 4 else "pilar,viga,laje,bloco").split(",")
NG = int(sys.argv[5]) if len(sys.argv) > 5 else 40
sys.path.insert(0, RAIZ); os.chdir(RAIZ)
os.environ.setdefault("ESTRUCTO_SEM_VIGIA", "1")
os.environ.setdefault("ESTRUCTO_PREPARO_FOLHAS", "0")
from PySide6.QtGui import QSurfaceFormat
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QEventLoop, QTimer
fmt = QSurfaceFormat.defaultFormat(); fmt.setSwapInterval(0); QSurfaceFormat.setDefaultFormat(fmt)
app = QApplication.instance() or QApplication([])
from estructo_ui.tema.qt import aplicar_tema
aplicar_tema(app, "claro")
try:
    from estructo_ui import prioridade_tela; prioridade_tela.instalar()
except Exception:  # noqa  (versões antigas)
    pass
from estructo_ui import coleta_lixo
coleta_lixo.instalar(app)
from estructo.modelo import arquivo
from estructo_ui.janela_principal import JanelaPrincipal

R = {"main": os.popen(f"git -C {RAIZ} rev-parse --short HEAD").read().strip(), "obra": os.path.basename(ARQ)}


def pq(v, q):
    v = sorted(v); k = (len(v) - 1) * q / 100.0; i = int(k); j = min(i + 1, len(v) - 1)
    return round(v[i] + (v[j] - v[i]) * (k - i), 1)


def bombear(ms=300):
    fim = time.perf_counter() + ms / 1000; maior = 0.0
    while time.perf_counter() < fim:
        t = time.perf_counter()
        app.processEvents(QEventLoop.ProcessEventsFlag.AllEvents, 5)
        maior = max(maior, (time.perf_counter() - t) * 1000)
        time.sleep(0.002)
    return maior


def gravar():
    json.dump(R, open(SAIDA, "w"), indent=1, ensure_ascii=False)


def tipo_do_doc(d):
    a = getattr(d, "aplicacao", None) or {}
    return str(a.get("tipo", "") or getattr(d, "tipo", ""))


def medir_3d(editor, rotulo):
    from estructo_ui.vista3d import widget as w3
    r = {}
    t0 = time.perf_counter()
    j = editor.abrir_3d()
    t1 = time.perf_counter()
    if j is None:
        R[rotulo] = {"erro": "abrir_3d devolveu None"}; return
    vista = getattr(j, "vista", None)
    app.processEvents(); app.processEvents()
    if vista is not None and hasattr(vista, "desenhar_agora"):
        vista.desenhar_agora()
    t2 = time.perf_counter()
    r["abrir_3d chamada ms"] = round((t1 - t0) * 1000)
    r["abrir até 1º quadro ms"] = round((t2 - t0) * 1000)
    r["ocupado depois de abrir ms"] = round(bombear(1500))
    ren = vista.renderer
    r["barras"] = len(getattr(getattr(j, "sessao", None), "barras", []) or [])
    cam = ren.ren.GetActiveCamera()

    def quadro():
        t = time.perf_counter()
        try:
            vista.desenhar_agora(completo=False)
        except TypeError:                   # versões antigas (antes do MS.4)
            vista.desenhar_agora()
        return (time.perf_counter() - t) * 1000

    # órbita como o arrasto do mouse (2° por movimento), câmera de longe (o enquadramento ao abrir)
    gs = []
    for _ in range(NG):
        getattr(vista, "_camera_andando", lambda: None)()   # o arrasto (JA.9)
        w3.orbitar_turntable(cam, 2.0, 0.0); ren.ren.ResetCameraClippingRange(); gs.append(quadro())
        app.processEvents()
    r["girar de longe quadro P50 ms"], r["girar de longe quadro P95 ms"] = pq(gs, 50), pq(gs, 95)
    # para a câmera: as nervuras (se houver) refeitas depois da espera
    t = time.perf_counter(); getattr(vista, "_camera_mudou", lambda: None)(); r["parar (nervuras) ocupado ms"] = round(bombear(1200))
    # zoom no centro em passos (roda do mouse), até perto
    zs, paradas = [], []
    for k in range(10):
        t = time.perf_counter()
        w3.zoom_no_ponto(cam, cam.GetFocalPoint(), 1.35); ren.ren.ResetCameraClippingRange()
        getattr(vista, "_camera_mudou", lambda: None)(); vista.desenhar(); app.processEvents()
        zs.append((time.perf_counter() - t) * 1000)
        paradas.append(bombear(400))
    r["zoom passo P50 ms"], r["zoom passo P95 ms"] = pq(zs, 50), pq(zs, 95)
    r["zoom depois (nervuras) P50 ms"], r["zoom depois máx ms"] = pq(paradas, 50), round(max(paradas))
    gs = []
    for _ in range(NG):
        getattr(vista, "_camera_andando", lambda: None)()   # o arrasto (JA.9)
        w3.orbitar_turntable(cam, 2.0, 0.0); ren.ren.ResetCameraClippingRange(); gs.append(quadro())
        app.processEvents()
    r["girar de perto quadro P50 ms"], r["girar de perto quadro P95 ms"] = pq(gs, 50), pq(gs, 95)
    t = time.perf_counter(); getattr(vista, "_camera_mudou", lambda: None)(); r["parar de perto ocupado ms"] = round(bombear(2000))
    nerv = getattr(ren, "nervuras", None)
    try:
        r["atores"] = ren.ren.GetActors().GetNumberOfItems()
    except Exception:  # noqa
        pass
    R[rotulo] = r
    print(rotulo, r, flush=True); gravar()
    j.close(); bombear(300)


if __name__ == "__main__":
    projeto = arquivo.abrir(ARQ)
    janela = JanelaPrincipal(); janela.resize(1600, 900); janela.show(); app.processEvents()
    janela.definir_projeto(projeto, ARQ); bombear(4000)
    ed = projeto.edificios[0]
    escolhidos = []
    for tipo in TIPOS:
        docs = [d for d in ed.documentos if tipo in tipo_do_doc(d).lower()]
        if docs:
            escolhidos.append((tipo, max(docs, key=lambda d: (len(d.objetos), d.nome))))
    R["escolhidos"] = [(t, d.nome, len(d.objetos)) for t, d in escolhidos]
    print(R["escolhidos"], flush=True)
    for tipo, doc in escolhidos:
        estado = {}

        def dentro(tipo=tipo, doc=doc, estado=estado):
            editores = [w for w in app.topLevelWidgets() if w.isVisible() and hasattr(w, "abrir_3d")]
            if not editores:
                estado["n"] = estado.get("n", 0) + 1
                if estado["n"] < 200:
                    QTimer.singleShot(50, dentro)
                return
            ed_ = editores[0]
            try:
                medir_3d(ed_, f"{tipo} {doc.nome}")
            except Exception:  # noqa
                import traceback; R[f"{tipo} {doc.nome}"] = {"erro": traceback.format_exc()[-800:]}; gravar()
                print(R[f"{tipo} {doc.nome}"], flush=True)
            ed_.reject()
        QTimer.singleShot(300, dentro)
        t = time.perf_counter()
        janela.abrir_documento_do_projeto(ed, doc.id)
        bombear(500)
    print("FIM", flush=True); os._exit(0)
