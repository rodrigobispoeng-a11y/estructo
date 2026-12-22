"""IU.F115 (15/12/2026): o clique que seleciona viga ou pilar na planta, até o 1º quadro, fase por fase.

Fases (ms, tempo de parede, sem perfilador): «press» (mousePress: elemento no pixel, trecho), «release» (soltar: a seleção
na árvore, painel, grips, trecho), «eventos» (o que roda até a 1ª pintura), «pintura» e «1o quadro» (do clique ao fim da
1ª pintura). As funções da lista CRON são cronometradas e somadas só até o 1º quadro. Bench como o app.py (coleta de lixo,
prioridade da tela); rodar com xvfb (QT_QPA_PLATFORM=xcb).

Uso: medir_selecao.py <raiz> <obra.estr> <saida.json> <pav1,pav2,...> [n]
SO="viga,pilar,viga longa" filtra as séries. Antes de clicar, espera as linhas de fundo (recorte 3D, preparo das
folhas) pararem, até ESPERA_MAX s (padrão 600); ESTRUCTO_PREPARO_FOLHAS=1 ESPERA_MAX=0 mede o clique no meio delas."""
import collections
import inspect
import json
import os
import statistics
import sys
import time

RAIZ, ARQ, SAIDA, PAVS = sys.argv[1:5]
N = int(sys.argv[5]) if len(sys.argv) > 5 else 12
SO = {s.strip() for s in os.environ.get("SO", "").split(",") if s.strip()}
sys.path.insert(0, RAIZ)
os.chdir(RAIZ)
os.environ.setdefault("ESTRUCTO_SEM_VIGIA", "1")
os.environ.setdefault("ESTRUCTO_PREPARO_FOLHAS", "0")     # o preparo das folhas disputa a CPU (=1 e ESPERA_MAX=0: IU.F117)
from PySide6.QtCore import QEventLoop, QPoint, QPointF, Qt  # noqa: E402
from PySide6.QtGui import QSurfaceFormat  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

fmt = QSurfaceFormat.defaultFormat()
fmt.setSwapInterval(0)
QSurfaceFormat.setDefaultFormat(fmt)
app = QApplication.instance() or QApplication([])
from estructo_ui import coleta_lixo  # noqa: E402

coleta_lixo.instalar(app)
coleta_lixo.congelar_projetos()
from estructo_ui.tema.qt import aplicar_tema  # noqa: E402

aplicar_tema(app, "claro")
from estructo_ui import prioridade_tela  # noqa: E402

prioridade_tela.instalar()
from estructo.modelo import arquivo  # noqa: E402
from estructo_ui.desenho2d import imagem_guardada as _ig  # noqa: E402
from estructo_ui.janela_principal import JanelaPrincipal  # noqa: E402

TF = collections.defaultdict(float)
CORTE: dict = {}
_pe0 = _ig.ImagemGuardada.paintEvent


def _pe(self, ev):
    t = time.perf_counter()
    try:
        return _pe0(self, ev)
    finally:
        if "fim" not in CORTE:
            CORTE["fim"] = time.perf_counter()
            CORTE["pintura"] = (CORTE["fim"] - t) * 1000
            b = ev.region().boundingRect()
            CORTE["regiao"] = (ev.region().rectCount(), b.width(), b.height())
            CORTE["tf"] = dict(TF)


_ig.ImagemGuardada.paintEvent = _pe


def cron(classe, nome, rotulo=None):
    rotulo = rotulo or f"{getattr(classe, '__name__', classe)}.{nome}"
    o = getattr(classe, nome, None)
    if o is None:
        return

    def f(*a, **k):
        t = time.perf_counter()
        try:
            return o(*a, **k)
        finally:
            TF[rotulo] += (time.perf_counter() - t) * 1000

    setattr(classe, nome, f)


from estructo_ui import inspector as _insp  # noqa: E402
from estructo_ui import janela_principal as _jp  # noqa: E402
from estructo_ui import tabelas as _tab  # noqa: E402
from estructo_ui.desenho2d import anotacoes as _an  # noqa: E402
from estructo_ui.planta import comum as _co  # noqa: E402
from estructo_ui.planta import cursor as _cu  # noqa: E402
from estructo_ui.planta import desenho as _de  # noqa: E402
from estructo_ui.planta import selecao as _se  # noqa: E402
from estructo_ui.planta import vista as _vi  # noqa: E402

CRON = {
    _jp: ["_ao_clicar_no_3d", "_selecionar_do_3d", "_ao_selecionar", "_contexto_da_selecao", "_atualizar_vista",
          "_sincronizar_selecao_3d", "_mostrar_elementos", "_dado_do_elemento", "_vistas_3d"],
    _se: ["selecionar", "_mostrar_grip", "_mostrar_trecho", "elemento_em", "trecho_do_clique", "_mostrar_grips_vertice",
          "_mostrar_grips_corte", "elemento_do_grip", "_dimensao_do_grip", "ident_no_pixel", "pegar_grip",
          "pegar_grip_corte", "pegar_vertice", "linha_em", "_grip_pendente_vale", "_ids_estruturais", "poligono_do_trecho",
          "vertices_do_grip", "corte_do_grip", "largar_grip_pendente"],
    _cu: ["clique", "_titulo_no_pixel", "resolver_ponto", "cadeado_em"],
    _de: ["_estilo_selecao"],
    _vi: ["soltar_caixa"],
    _co: ["mousePressEvent", "mouseReleaseEvent"],
    _tab: ["selecionar"],
    _insp: ["mostrar", "limpar"],
    _an: ["cadeado_em"],
}
for mod, nomes in CRON.items():
    for _nm, cl in inspect.getmembers(mod, inspect.isclass):
        if cl.__module__ != mod.__name__:
            continue
        for n in nomes:
            if n in cl.__dict__:
                cron(cl, n)


cron(_co._Canvas, "items", "_Canvas.items (consulta da cena no pixel)")


def bombear(ms=300):
    fim = time.perf_counter() + ms / 1000
    while time.perf_counter() < fim:
        app.processEvents(QEventLoop.ProcessEventsFlag.AllEvents, 5)
        time.sleep(0.002)


def cpu_das_outras_linhas() -> float:
    """Segundos de CPU das linhas além da principal (Linux: /proc/self/task)."""
    import threading
    total = 0.0
    principal = threading.main_thread().native_id
    for tid in os.listdir("/proc/self/task"):
        if int(tid) == principal:
            continue
        try:
            campos = open(f"/proc/self/task/{tid}/stat").read().rsplit(")", 1)[1].split()
            total += (int(campos[11]) + int(campos[12])) / os.sysconf("SC_CLK_TCK")
        except (OSError, IndexError, ValueError):
            pass
    return total


def esperar_fundo_quieto(maximo_s=600.0) -> float:
    """Espera as linhas de fundo (recorte 3D da cena, miniatura) pararem: elas disputam o interpretador com a tela
    e o clique medido no meio delas sai 2–3× mais lento. Devolve quanto esperou (s)."""
    if not os.path.isdir("/proc/self/task"):
        return 0.0
    t0 = time.perf_counter()
    while time.perf_counter() - t0 < maximo_s:
        antes = cpu_das_outras_linhas()
        bombear(1000)
        if cpu_das_outras_linhas() - antes < 0.05:
            break
    return round(time.perf_counter() - t0, 1)


def pq(v, q):
    v = sorted(v)
    k = (len(v) - 1) * q / 100.0
    i = int(k)
    j = min(i + 1, len(v) - 1)
    return round(v[i] + (v[j] - v[i]) * (k - i), 1)


R = {"main": os.popen("git rev-parse --short HEAD").read().strip(), "obra": os.path.basename(ARQ), "n": N}
projeto = arquivo.abrir(ARQ)
janela = JanelaPrincipal()
janela.abrir_janela_insercao = lambda j: True
janela.resize(1600, 900)
janela.show()
app.processEvents()
janela.definir_projeto(projeto, ARQ)
ed = projeto.edificios[0]
janela.configuracoes.setValue("interface/arranjo", "Só planta")

for nome_pav in PAVS.split(","):
    pav = next(p for p in ed.pavimentos if nome_pav.upper() in p.nome.upper())
    janela.abrir_modelador(("pavimento", ed.id, pav.id))
    janela.definir_arranjo("Só planta")
    bombear(4000)
    planta = janela._planta_de_trabalho()
    cv = planta.canvas
    vp = cv.viewport()
    planta.enquadrar()
    bombear(800)
    R[f"{pav.nome} | espera das linhas de fundo s"] = espera = esperar_fundo_quieto(float(os.environ.get("ESPERA_MAX", "600")))
    print(f"{pav.nome}: linhas de fundo quietas depois de {espera} s", flush=True)

    def px(x, y):
        p = cv.mapFromScene(QPointF(x, y))
        return QPoint(p.x(), p.y())

    if os.environ.get("SONDA"):
        from PySide6.QtWidgets import QGraphicsItem
        todos = planta.cena.items()
        ign = [i for i in todos if i.flags() & QGraphicsItem.GraphicsItemFlag.ItemIgnoresTransformations]
        print("itens na cena", len(todos), "ignoram a transformação", len(ign),
              collections.Counter(type(i).__name__ for i in ign).most_common(6),
              collections.Counter(str(i.data(1)) + "/" + str(i.data(5)) for i in ign).most_common(8), flush=True)

    def px(x, y):
        p = cv.mapFromScene(QPointF(x, y))
        return QPoint(p.x(), p.y())

    pils = [p for p in ed.pilares if any(getattr(lc, "pavimento_id", None) == pav.id
                                         for lc in getattr(p, "lances", []))] or list(ed.pilares)
    viga = pav.vigas[len(pav.vigas) // 2]
    longa = max(pav.vigas, key=lambda v: sum(((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2) ** 0.5
                                             for a, b in zip(v.pontos, v.pontos[1:])))
    pil = pils[len(pils) // 2]

    def meio(v):
        (ax, ay), (bx, by) = v.pontos[0], v.pontos[1]
        return ((ax + bx) / 2, (ay + by) / 2)

    alvos = {"viga": meio(viga), "viga longa": meio(longa), "pilar": (pil.x, pil.y)}
    for nome, (x, y) in alvos.items():
        if SO and nome not in SO:
            continue
        S = collections.defaultdict(list)
        F = collections.defaultdict(list)
        for i in range(N + 2):
            TF.clear()
            CORTE.clear()
            p = px(x, y)
            # como a mão: o mouse chega ao elemento (o brilho aparece) e o clique vem depois
            QTest.mouseMove(vp, p + QPoint(2, 1))
            bombear(60)
            QTest.mouseMove(vp, p)
            bombear(250)
            if os.environ.get("SONDA"):
                from PySide6.QtCore import QRectF
                ts = time.perf_counter()
                planta.cena.items(QRectF(x - 0.01, y - 0.01, 0.02, 0.02))
                S["sonda cena.items (antes do clique)"].append((time.perf_counter() - ts) * 1000)
                ts = time.perf_counter()
                planta.cena.items(QRectF(x - 0.01, y - 0.01, 0.02, 0.02))
                S["sonda 2a"].append((time.perf_counter() - ts) * 1000)
            TF.clear()
            CORTE.clear()
            t0 = time.perf_counter()
            QTest.mousePress(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, p)
            t1 = time.perf_counter()
            QTest.mouseRelease(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, p)
            t2 = time.perf_counter()
            k = 0
            while "fim" not in CORTE and k < 40:
                app.processEvents(QEventLoop.ProcessEventsFlag.AllEvents, 5)
                k += 1
            sel_ok = bool(planta.selecao)
            bombear(500)
            QTest.keyClick(cv, Qt.Key.Key_Escape)
            bombear(500)
            if i < 2 or "fim" not in CORTE:
                continue
            S["press"].append((t1 - t0) * 1000)
            S["release"].append((t2 - t1) * 1000)
            S["eventos"].append((CORTE["fim"] - t2) * 1000 - CORTE["pintura"])
            S["pintura"].append(CORTE["pintura"])
            S["1o quadro"].append((CORTE["fim"] - t0) * 1000)
            S["selecionou"].append(1.0 if sel_ok else 0.0)
            if os.environ.get("LISTAS"):
                import threading
                print("  linhas", [t.name for t in threading.enumerate() if t.is_alive()], flush=True)
                print("  regiao", CORTE.get("regiao"), round(CORTE["pintura"]), flush=True)
            for kk, v in CORTE["tf"].items():
                F[kk].append(v)
        r = {k + " P50": pq(v, 50) for k, v in S.items()}
        r["1o quadro lista"] = [round(v) for v in S["1o quadro"]]
        if os.environ.get("LISTAS"):
            print({k: [round(x) for x in v] for k, v in S.items()}, flush=True)
        r["funcoes P50 (ate o 1o quadro)"] = {k: pq(v + [0.0] * (len(S["1o quadro"]) - len(v)), 50)
                                              for k, v in sorted(F.items(), key=lambda kv: -statistics.median(kv[1]))}
        R[f"{pav.nome} | {nome}"] = r
        print(f"{pav.nome[:12]:12s} {nome:10s} 1o quadro P50 {r['1o quadro P50']:6.1f} | press {r['press P50']:5.1f} "
              f"release {r['release P50']:5.1f} eventos {r['eventos P50']:5.1f} pintura {r['pintura P50']:5.1f} "
              f"| {r['1o quadro lista']}" + "".join(f" | {k} {v}" for k, v in r.items() if k.startswith("sonda")), flush=True)
        for k, v in list(r["funcoes P50 (ate o 1o quadro)"].items())[:30]:
            print(f"     {k:50s} {v:6.1f}", flush=True)
        json.dump(R, open(SAIDA, "w"), indent=1, ensure_ascii=False)
os._exit(0)
