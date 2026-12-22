"""3ª volta: comandos do modelador em séries (P50/P95), até o quadro na tela, e o maior bloqueio depois.
Fases: comando (chamada), eventos (processEvents logo depois), quadro (repaint da vista) => total; depois = maior
bloqueio da linha da interface nos `pos` ms seguintes; «1o quadro» = fim da 1ª pintura. Sem perfilador. SO="apagar viga,grip" filtra as séries.
VIGA=<nome> escolhe a viga das séries de viga; ESTICAR=1 faz o grip esticar 5 cm na mesma reta (IU.F118);
CRON="modulo:funcao,modulo:Classe.metodo" soma o tempo de cada uma até o 1º quadro («1a») e com o depois («tudo»).
RENDER3D=1 (3d): o «3D desenhar» por partes, os Render por comando e quem pediu cada quadro (<saida>.quem3d.txt).
FUNDO3D=1 (3d): recorte e malhas que saem noutra linha depois do comando (parede, CPU, contas, chegada à tela).
CRU=1: cada amostra da série. SEM_MINIATURA=1: a miniatura da planta nunca anda; MINIATURA=1: pedida antes de cada série; QUEM=1: quem trava o «depois»; ENTRADA=0: comando sem aviso de entrada.
Uso: medir_modelador.py <raiz> <obra.estr> <saida.json> <planta|3d> <pav1,pav2,...|-> [n]"""
import sys, time, os, json
RAIZ, ARQ, SAIDA, ARR, PAVS = sys.argv[1:6]
N = int(sys.argv[6]) if len(sys.argv) > 6 else 12
sys.path.insert(0, RAIZ); os.chdir(RAIZ)
os.environ.setdefault("ESTRUCTO_SEM_VIGIA", "1")
from PySide6.QtGui import QSurfaceFormat
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QPointF, Qt, QPoint, QEventLoop, QRectF
from PySide6.QtTest import QTest
fmt = QSurfaceFormat.defaultFormat(); fmt.setSwapInterval(0); QSurfaceFormat.setDefaultFormat(fmt)
app = QApplication.instance() or QApplication([])
from estructo_ui import coleta_lixo; coleta_lixo.instalar(app); coleta_lixo.congelar_projetos()
from estructo_ui.tema.qt import aplicar_tema
aplicar_tema(app, "claro")
from estructo_ui import prioridade_tela; prioridade_tela.instalar()
from estructo_ui import coleta_lixo
coleta_lixo.instalar(app)
from estructo.modelo import arquivo
from estructo_ui.janela_principal import JanelaPrincipal
PINT = {"n": 0, "ms": 0.0, "fim": 0.0}
from estructo_ui.desenho2d import imagem_guardada as _ig
_orig_pe = _ig.ImagemGuardada.paintEvent
REGIOES = []
def _pe(self, ev):
    t = time.perf_counter()
    if os.environ.get("REGIAO"):    # a região de cada pintura (o quadro do «depois» pintou a tela inteira?)
        b = ev.region().boundingRect(); REGIOES.append((b.width(), b.height(), ev.region().rectCount()))
    try:
        return _orig_pe(self, ev)
    finally:
        PINT["fim"] = time.perf_counter(); PINT.setdefault("primeiro", PINT["fim"]) if PINT["n"] == 0 else None; PINT["n"] += 1; PINT["ms"] += (PINT["fim"] - t) * 1000
_ig.ImagemGuardada.paintEvent = _pe
# TEXTOS=1: em cada pintura, quantos textos Romans o Qt pintou (de caneta larga e de 1 px), o tempo deles, a região e o
# tempo da pintura; no fim de cada série, as pinturas do «depois» (IU.F128)
TEXTOS = os.environ.get("TEXTOS") == "1"; PINTURAS = []
if TEXTOS:
    from estructo_ui.desenho2d import texto_romans as _tr
    _orig_tp = _tr.TextoCad.paint; _TX = {"larga": [0, 0.0], "fina": [0, 0.0]}
    def _tp(self, painter, option, widget=None):
        t = time.perf_counter()
        try:
            return _orig_tp(self, painter, option, widget)
        finally:
            v = _TX["larga" if self.espessura_papel is not None else "fina"]; v[0] += 1; v[1] += (time.perf_counter() - t) * 1000
    _tr.TextoCad.paint = _tp
    _pe2 = _ig.ImagemGuardada.paintEvent
    def _pe3(self, ev):
        for v in _TX.values():
            v[0] = 0; v[1] = 0.0
        b = ev.region().boundingRect(); t = time.perf_counter()
        try:
            return _pe2(self, ev)
        finally:
            PINTURAS.append((round((time.perf_counter() - t) * 1000, 1), b.width(), b.height(), ev.region().rectCount(),
                             _TX["larga"][0], round(_TX["larga"][1], 1), _TX["fina"][0], round(_TX["fina"][1], 1)))
    _ig.ImagemGuardada.paintEvent = _pe3
# PORTIPO=1 (com TEXTOS=1): na 1ª pintura grande do «depois» de cada série, os itens da caixa da região por classe e
# marca (data 1), cada grupo pintado sozinho de novo numa imagem com o mesmo recorte (ms de 5 vezes), para ver quem custa
PORTIPO = os.environ.get("PORTIPO") == "1"; PORTIPO_FEITO = set()
if PORTIPO:
    from PySide6.QtGui import QImage, QPainter
    from PySide6.QtWidgets import QStyleOptionGraphicsItem
    import collections as _col
    def _por_tipo(view, regiao):
        cena = view.scene(); caixa = view.mapToScene(regiao.boundingRect()).boundingRect()
        grupos = _col.defaultdict(list)
        for it in cena.items(caixa):
            if not it.isVisible():
                continue
            k = f"{type(it).__name__}/{it.data(1)}"
            grupos[k].append(it)
        vp = view.viewport(); saida = []
        opc = QStyleOptionGraphicsItem()
        for k, itens in grupos.items():
            img = QImage(vp.size(), QImage.Format.Format_ARGB32_Premultiplied)
            t = time.perf_counter()
            for _ in range(5):
                img.fill(0xffffffff); pt = QPainter(img); pt.setRenderHints(view.renderHints()); pt.setClipRegion(regiao)
                for it in itens:
                    pt.setTransform(it.sceneTransform() * view.viewportTransform()); it.paint(pt, opc, None)
                pt.end()
            ms = (time.perf_counter() - t) * 200
            area = sum(view.mapFromScene(it.sceneBoundingRect()).boundingRect().intersected(regiao.boundingRect()).width()
                       * view.mapFromScene(it.sceneBoundingRect()).boundingRect().intersected(regiao.boundingRect()).height() for it in itens)
            saida.append((round(ms, 2), k, len(itens), area // 1000))
        saida.sort(reverse=True)
        print("  PORTIPO (ms, grupo, nº, área mil px):", saida[:14], flush=True)
        # o mesmo pela pintura de verdade da vista: a região repintada com cada grupo escondido (ganho = quanto custa)
        def _rep():
            ts = []
            for _ in range(5):
                view._cena_mudou = True; t = time.perf_counter(); vp.repaint(regiao); ts.append((time.perf_counter() - t) * 1000)
            return sorted(ts)[2]
        base = _rep(); real = []
        for _ms, k, _n, _a in saida[:8]:
            for it in grupos[k]:
                it.setVisible(False)
            app.processEvents(); sem = _rep()
            for it in grupos[k]:
                it.setVisible(True)
            app.processEvents()
            real.append((k, round(base - sem, 1)))
        print(f"  PORTIPO na vista: região inteira {base:.1f} ms; ganho escondendo cada grupo:", real, flush=True)
    _CONT = {}
    def _contar(classe, nome, rot):
        orig = getattr(classe, nome); _CONT[rot] = [0, 0.0]
        def f(*a, **k):
            t = time.perf_counter()
            try:
                return orig(*a, **k)
            finally:
                v = _CONT[rot]; v[0] += 1; v[1] += (time.perf_counter() - t) * 1000
        setattr(classe, nome, f)
    from estructo_ui.planta import comum as _comum
    from estructo_ui.desenho2d import vista as _vista2d
    _contar(_comum._ItemFigura, "boundingRect", "caixa figura")
    _contar(_tr.TextoCad, "boundingRect", "caixa texto")
    _contar(_tr.TextoCad, "paint", "pintar texto")
    _contar(_vista2d.CanvasDesenho2D, "drawBackground", "fundo")
    _pe4 = _ig.ImagemGuardada.paintEvent
    def _pe5(self, ev):
        b = ev.region().boundingRect()
        if PERFIL_LIGADO[0] and b.width() > 500 and PINT["n"] >= 1:     # o índice da cena antes da pintura grande
            _c = self.mapToScene(b).boundingRect().center(); t = time.perf_counter(); self.scene().items(QRectF(_c.x(), _c.y(), 1e-6, 1e-6))
            ti = (time.perf_counter() - t) * 1000; t = time.perf_counter(); r = _pe4(self, ev)
            d1 = (time.perf_counter() - t) * 1000; c1 = {k: list(v) for k, v in _CONT.items()}
            for v in _CONT.values():
                v[0] = 0; v[1] = 0.0
            reg = QRegion(ev.region())
            def _de_novo():
                self._cena_mudou = True; t = time.perf_counter(); self.viewport().repaint(reg); d2 = (time.perf_counter() - t) * 1000
                c2 = {k: (v[0], round(v[1], 1)) for k, v in _CONT.items()}
                print(f"  PORTIPO pintura grande: índice {ti:.1f}, 1ª {d1:.1f} {[(k, v[0], round(v[1], 1)) for k, v in c1.items()]}"
                      f" | de novo {d2:.1f} {c2}", flush=True)
                for v in _CONT.values():
                    v[0] = 0; v[1] = 0.0
            from PySide6.QtCore import QTimer
            QTimer.singleShot(0, _de_novo)
            return r
        r = _pe4(self, ev)
        if PERFIL_LIGADO[0] and b.width() > 500 and SERIE_ATUAL[0] not in PORTIPO_FEITO and PINT["n"] > 1:
            PORTIPO_FEITO.add(SERIE_ATUAL[0]); _por_tipo(self, QRegion(ev.region()))
        return r
    from PySide6.QtGui import QRegion
    _ig.ImagemGuardada.paintEvent = _pe5
SERIE_ATUAL = [""]
# REFEITOS=1: no redesenho da 2ª etapa, os itens que saíram e os que entraram na cena, e quantos dos que entraram são
# iguais a um que saiu (classe, caixa, caneta, pincel, texto, z): a área deles é pintura que poderia não acontecer
if os.environ.get("REFEITOS") == "1":
    from estructo_ui.planta.vista import VistaPlanta as _VP
    from shiboken6 import getCppPointer as _ptr
    _orig_e2 = _VP._etapa2_desenhar
    def _assin(it):
        b = it.sceneBoundingRect()
        pen = it.pen() if hasattr(it, "pen") else None; br = it.brush() if hasattr(it, "brush") else None
        cam = it.path() if hasattr(it, "path") else None
        return (type(it).__name__, round(b.x(), 4), round(b.y(), 4), round(b.width(), 4), round(b.height(), 4),
                it.text() if hasattr(it, "text") else None, pen.color().rgba() if pen else None,
                pen.widthF() if pen else None, br.color().rgba() if br else None, br.style() if br else None, it.zValue(),
                cam.elementCount() if cam is not None else None, it.isVisible(), it.data(1))
    def _e2(self):
        if not PERFIL_LIGADO[0]:
            return _orig_e2(self)
        antes = {_ptr(i)[0]: i for i in self.cena.items()}
        r = _orig_e2(self)
        depois = {_ptr(i)[0]: i for i in self.cena.items()}
        sairam = [antes[k] for k in antes.keys() - depois.keys()]
        entraram = [depois[k] for k in depois.keys() - antes.keys()]
        pool = collections.Counter(_assin(i) for i in sairam)
        iguais = 0; tipos = collections.Counter(); tipos_dif = collections.Counter()
        for i in entraram:
            a = _assin(i)
            if pool[a] > 0:
                pool[a] -= 1; iguais += 1; tipos[a[0] + "/" + str(a[-1])] += 1
            else:
                tipos_dif[a[0] + "/" + str(a[-1])] += 1
        # a região só dos que mudaram (os que saíram sem par e os que entraram sem par), na tela, e quanto custa pintá-la
        if os.environ.get("REFEITOS_PINTAR") == "1":
            from PySide6.QtGui import QRegion as _QR
            pool2 = collections.defaultdict(list)
            for i in sairam:
                pool2[_assin(i)].append(i)
            mud = _QR(); cv2 = self.canvas
            def _rt(i):
                return cv2.mapFromScene(i.sceneBoundingRect()).boundingRect().adjusted(-2, -2, 2, 2)
            usados = set()
            for i in entraram:
                l = pool2.get(_assin(i))
                if l:
                    usados.add(id(l.pop()))
                else:
                    mud += _rt(i)
            for i in sairam:
                if id(i) not in usados:
                    mud += _rt(i)
            mud &= _QR(cv2.viewport().rect())
            def _medir():
                tot = _QR(cv2.viewport().rect())
                ts = {}
                for nome, rg in (("só os que mudaram", mud), ("tela inteira", tot)):
                    v = []
                    for _ in range(3):
                        cv2._cena_mudou = True; t = time.perf_counter(); cv2.viewport().repaint(rg); v.append((time.perf_counter() - t) * 1000)
                    ts[nome] = (round(sorted(v)[1], 1), rg.boundingRect().width(), rg.boundingRect().height(), rg.rectCount())
                print("  REFEITOS_PINTAR:", ts, flush=True)
            from PySide6.QtCore import QTimer
            QTimer.singleShot(30, _medir)
        print(f"  REFEITOS: saíram {len(sairam)}, entraram {len(entraram)}, iguais a um que saiu {iguais}; iguais por tipo "
              f"{tipos.most_common(8)}; diferentes {tipos_dif.most_common(8)}", flush=True)
        return r
    _VP._etapa2_desenhar = _e2
    import collections
T3 = {}
QUEM_3D = {}
# CPU=1: o CRON conta o tempo de CPU da linha (time.thread_time) em vez do relógio; a nuvem oscila ±10 ms no relógio e
# esconde ganhos de poucos ms (IU.F121)
_RELOGIO = time.thread_time if os.environ.get("CPU") == "1" else time.perf_counter
def _cron(classe, nome, rotulo):
    orig = getattr(classe, nome)
    def f(*a, **k):
        t = _RELOGIO()
        try:
            return orig(*a, **k)
        finally:
            T3[rotulo] = T3.get(rotulo, 0) + (_RELOGIO() - t) * 1000
    setattr(classe, nome, f)
if ARR == "3d":
    from estructo_ui.vista3d.widget import Vista3D
    from estructo_ui.vista3d.renderer_vtk import RendererVTK
    _cron(RendererVTK, "desenhar", "3D desenhar (VTK por software na nuvem)")
    _cron(Vista3D, "aplicar", "3D aplicar")
    _cron(RendererVTK, "_montar", "3D montar")
    _cron(RendererVTK, "colher_malhas", "3D colher")
    # RENDER3D=1: o «3D desenhar» por partes (lotes, nervuras, faixa de recorte da câmera, Render e a espera da placa
    # pelo WaitForCompletion), e os atores na cena (21/12/2026, corte do desenho do 3D)
    if os.environ.get("RENDER3D") == "1":
        def _desenhar_partes(self):
            def _p(rot, f):
                t = _RELOGIO()
                try:
                    return f()
                finally:
                    T3["3D · " + rot] = T3.get("3D · " + rot, 0) + (_RELOGIO() - t) * 1000
            _p("atualizar", self.atualizar)
            _p("nervuras", self.atualizar_nervuras)
            if self.janela is not None:
                _p("faixa da câmera", self.ren.ResetCameraClippingRange)
                _p("Render", self.janela.Render)
                T3["3D · Render (vezes, não ms)"] = T3.get("3D · Render (vezes, não ms)", 0) + 1
                if PERFIL_LIGADO[0]:      # quem pediu cada quadro (as 4 funções de cima, sem as do roteiro)
                    import traceback
                    k = " < ".join(f"{q.name}" for q in traceback.extract_stack()[-7:-2][::-1])
                    QUEM_3D[k] = QUEM_3D.get(k, 0) + 1
                _p("espera da placa", self.janela.WaitForCompletion)
                self._desenhou = True
            a = self.ren.GetActors(); a.InitTraversal(); vis = 0
            for _ in range(a.GetNumberOfItems()):
                vis += bool(a.GetNextActor().GetVisibility())
            T3["3D · atores visíveis (conta, não ms)"] = vis
        RendererVTK.desenhar = _desenhar_partes
        _orig_vd = Vista3D.desenhar
        def _vd(self):     # quem pede o quadro (o pedido que agendou o Render)
            antes = self._quadro_pendente
            r = _orig_vd(self)
            if PERFIL_LIGADO[0] and not antes and self._quadro_pendente:
                import traceback
                k = "PEDIDO " + " < ".join(f"{q.name}" for q in traceback.extract_stack()[-8:-1][::-1])
                QUEM_3D[k] = QUEM_3D.get(k, 0) + 1
            return r
        Vista3D.desenhar = _vd
        _cron(RendererVTK, "desenhar", "3D desenhar (soma das partes)")
# FUNDO3D=1 (3d): o que sai noutra linha depois do comando (MS.4): o recorte dos encontros e as malhas dos lotes, com
# o tempo de parede e de CPU de cada um, quantos prismas e lotes, e quando chegaram à tela contados do comando (IU.F159)
FUNDO = {"t0": 0.0}
if ARR == "3d" and os.environ.get("FUNDO3D") == "1":
    import threading
    from estructo import cena3d as _c3
    from estructo_ui.vista3d import renderer_vtk as _rv
    _LOCK = threading.Lock()
    def _somar(rot, v):
        with _LOCK:
            T3["3D fundo · " + rot] = T3.get("3D fundo · " + rot, 0) + v
    _orig_rec = _c3.recortar_encontros
    def _rec(prismas, somente=None, *a, **k):
        t, c = time.perf_counter(), time.thread_time()
        try:
            return _orig_rec(prismas, somente, *a, **k)
        finally:
            _somar("recorte parede", (time.perf_counter() - t) * 1000); _somar("recorte cpu", (time.thread_time() - c) * 1000)
            _somar("recorte início após cmd", (t - FUNDO["t0"]) * 1000)
            _somar("recorte fim após cmd", (time.perf_counter() - FUNDO["t0"]) * 1000)
            _somar("recorte somente (conta, não ms)", len(somente or ()))
    _c3.recortar_encontros = _rec
    _orig_mp = _rv.malha_de_prismas
    def _mp(prismas, *a, **k):
        t, c = time.perf_counter(), time.thread_time()
        try:
            return _orig_mp(prismas, *a, **k)
        finally:
            _somar("malhas parede", (time.perf_counter() - t) * 1000); _somar("malhas cpu", (time.thread_time() - c) * 1000)
            T3["3D fundo · malhas fim após cmd"] = (time.perf_counter() - FUNDO["t0"]) * 1000
            _somar("malhas lotes (conta, não ms)", 1); _somar("malhas prismas (conta, não ms)", len(prismas))
    _rv.malha_de_prismas = _mp
    _orig_cr = _c3.Cena3D.concluir_recorte
    def _cr(self, esperar=False):
        r = _orig_cr(self, esperar)
        if r:
            T3["3D fundo · recorte na tela após cmd"] = (time.perf_counter() - FUNDO["t0"]) * 1000
        return r
    _c3.Cena3D.concluir_recorte = _cr
    _orig_cm = _rv.RendererVTK.colher_malhas
    def _cm(self, esperar=False):
        r = _orig_cm(self, esperar)
        if r:
            T3["3D fundo · malhas na tela após cmd"] = (time.perf_counter() - FUNDO["t0"]) * 1000
        return r
    _rv.RendererVTK.colher_malhas = _cm
    _orig_dm = Vista3D.definir_marcadores
    def _dm(self, marcadores):
        antes = list(self.marcadores)
        r = _orig_dm(self, marcadores)
        if self.marcadores != antes:
            T3["3D fundo · marcadores da consistência após cmd"] = (time.perf_counter() - FUNDO["t0"]) * 1000
        return r
    Vista3D.definir_marcadores = _dm
    _orig_aa = Vista3D._aplicar_agora
    def _aa(self, diferenca):
        t = time.perf_counter()
        try:
            return _orig_aa(self, diferenca)
        finally:
            T3["3D fundo · diferença aplicada: início após cmd"] = (t - FUNDO["t0"]) * 1000
            T3["3D fundo · diferença aplicada: ms"] = (time.perf_counter() - t) * 1000
    Vista3D._aplicar_agora = _aa
# CRON="estructo.planta:_vigas_da_planta_guardadas,estructo_ui.planta.vista:VistaPlanta._etapa2_desenhar": tempo
# somado de cada função na série, até o 1º quadro («1a») e com o depois («tudo») (IU.F118)
for _alvo in filter(None, os.environ.get("CRON", "").split(",")):
    import importlib
    _mod, _nome = _alvo.split(":")
    _dono = importlib.import_module(_mod)
    for _parte in _nome.split(".")[:-1]:
        _dono = getattr(_dono, _parte)
    _cron(_dono, _nome.split(".")[-1], "cron " + _nome.split(".")[-1])
# PERFIL="modulo:Classe.metodo": cProfile só dentro dessa função (as chamadas das séries); no fim, as 40 linhas de
# maior tempo próprio e acumulado em <saida>.perfil.txt (IU.F121)
PERFIL = None
if os.environ.get("PERFIL"):
    import cProfile, importlib
    PERFIL = cProfile.Profile()
    _mod, _nome = os.environ["PERFIL"].split(":")
    _dono = importlib.import_module(_mod)
    for _parte in _nome.split(".")[:-1]:
        _dono = getattr(_dono, _parte)
    _orig_perf = getattr(_dono, _nome.split(".")[-1])
    def _perfilado(*a, **k):
        if not PERFIL_LIGADO[0]:
            return _orig_perf(*a, **k)
        PERFIL.enable()
        try:
            return _orig_perf(*a, **k)
        finally:
            PERFIL.disable()
    setattr(_dono, _nome.split(".")[-1], _perfilado)
PERFIL_LIGADO = [False]
# PASSOS=1: o redesenho da planta passo a passo (cada `yield` dos geradores de `_passos_do_redesenho`): o tempo entre um
# passo e o seguinte, somado pelo lugar (função:linha, os dois geradores mais de dentro) em que o passo parou (IU.F121)
PASSOS = {}; PASSOS_N = {}
if os.environ.get("PASSOS") == "1":
    from estructo_ui.planta import passos as _passos_mod, desenho as _desenho_mod
    def _esgotar_medido(gerador):
        nome = gerador.gi_code.co_name if hasattr(gerador, "gi_code") else "?"
        try:
            while True:
                t = _RELOGIO()
                try:
                    next(gerador)
                except StopIteration:      # o último passo (do último yield ao fim do gerador)
                    if PERFIL_LIGADO[0]:
                        k = f"{nome}:fim"
                        PASSOS[k] = PASSOS.get(k, 0.0) + (_RELOGIO() - t) * 1000
                        PASSOS_N[k] = PASSOS_N.get(k, 0) + 1
                    raise
                d = (_RELOGIO() - t) * 1000
                if PERFIL_LIGADO[0]:
                    g, cadeia = gerador, []
                    while g is not None and hasattr(g, "gi_frame"):
                        if g.gi_frame is not None:
                            cadeia.append(f"{g.gi_code.co_name}:{g.gi_frame.f_lineno}")
                        g = g.gi_yieldfrom
                    k = " > ".join(cadeia[-2:])
                    PASSOS[k] = PASSOS.get(k, 0.0) + d
                    PASSOS_N[k] = PASSOS_N.get(k, 0) + 1
        except StopIteration as fim:
            return fim.value
    _passos_mod.esgotar = _desenho_mod.esgotar = _esgotar_medido
# FIGURAS=1: as figuras refeitas no redesenho (tipo e nome) com o tempo de CPU de cada uma, somados por figura (IU.F126)
FIGS = {}
if os.environ.get("FIGURAS") == "1":
    from estructo_ui.planta.desenho import DesenhoPlantaMixin as _DPM
    _orig_df = _DPM._desenhar_figura
    def _df(self, f, fonte):
        t = time.thread_time()
        try:
            return _orig_df(self, f, fonte)
        finally:
            if PERFIL_LIGADO[0]:
                k = f"{f.tipo} {getattr(f, 'nome', '') or ''} {f.elemento_id}"
                v = FIGS.setdefault(k, [0.0, 0]); v[0] += (time.thread_time() - t) * 1000; v[1] += 1
    _DPM._desenhar_figura = _df
def instalar_pintura(canvas):
    pass


R = {"main": os.popen("git rev-parse --short HEAD").read().strip(), "obra": os.path.basename(ARQ), "arranjo": ARR, "n": N}
def pq(v, q):
    v = sorted(v); k = (len(v) - 1) * q / 100.0; i = int(k); j = min(i + 1, len(v) - 1)
    return round(v[i] + (v[j] - v[i]) * (k - i), 1)
CPU = {"maior cpu": 0.0}
# QUEM=1: uma linha amostra a pilha da linha da tela a cada 1 ms; no fim de cada série, as funções mais vistas dentro
# do maior bloqueio «depois» (quem trava a tela depois do comando, IU.F120)
AMOSTRAS = []; QUEM = os.environ.get("QUEM") == "1"; BLOQ = []; BLOQ_EV = []   # BLOQ_EV: do 1º quadro ao fim do «ev»
if QUEM:
    import threading, collections, sys as _sys
    _princ = threading.main_thread().ident
    def _amostrar():
        while True:
            f = _sys._current_frames().get(_princ); pilha = []
            while f is not None and len(pilha) < 40:
                pilha.append(f"{os.path.basename(f.f_code.co_filename)}:{f.f_code.co_name}"); f = f.f_back
            AMOSTRAS.append((time.perf_counter(), tuple(pilha)))
            if len(AMOSTRAS) > 200000:
                del AMOSTRAS[:100000]
            time.sleep(0.001)
    threading.Thread(target=_amostrar, daemon=True).start()
def bombear(ms=300):
    fim = time.perf_counter() + ms / 1000; maior = 0.0
    while time.perf_counter() < fim:
        t = time.perf_counter(); c = time.thread_time()
        app.processEvents(QEventLoop.ProcessEventsFlag.AllEvents, 5)
        d = (time.perf_counter() - t) * 1000
        if d > maior:
            maior = d; CPU["maior cpu"] = (time.thread_time() - c) * 1000   # CPU da linha da tela no maior bloqueio
            CPU["janela"] = (t, t + d / 1000)
        time.sleep(0.002)
    return maior
def gravar():
    json.dump(R, open(SAIDA, "w"), indent=1, ensure_ascii=False)

from estructo_ui.vista3d.widget import Vista3D
Vista3D.escondida = lambda self: not self.isVisible()
t = time.perf_counter(); projeto = arquivo.abrir(ARQ); R["arquivo.abrir s"] = round(time.perf_counter() - t, 2)
# MINIATURA=1: a obra abre como da 1ª vez (guarda de miniaturas vazia: a planta do pavimento é pedida) e a miniatura é
# pedida de novo antes de cada série; com o mouse parado do QTest, a main a refazia a cada pausa e o último passo parava
# a tela 120–190 ms no «depois» (IU.F120)
MINIATURA = os.environ.get("MINIATURA") == "1"
if MINIATURA:     # guarda vazia: a obra abre como da 1ª vez (sem miniatura guardada em disco, a planta é pedida)
    import tempfile
    from estructo_ui.principal import miniaturas_modelo as _mm
    _mm.PASTA_BASE = tempfile.mkdtemp(prefix="miniaturas-")
janela = JanelaPrincipal()
if os.environ.get("SEM_MINIATURA") == "1":     # IU.F120: a miniatura da planta do Início nunca anda (mouse sempre mexendo)
    janela.PARADA_PARA_PLANTA_S = 1e9
janela.abrir_janela_insercao = lambda j: True
janela.resize(1600, 900); janela.show(); app.processEvents()
t = time.perf_counter(); janela.definir_projeto(projeto, ARQ); R["definir_projeto s"] = round(time.perf_counter() - t, 2)
ed = projeto.edificios[0]
todos = sorted(ed.pavimentos, key=lambda p: -(len(p.vigas) + len(p.lajes)))
if PAVS == "-":
    alvos = todos[:3]
else:
    alvos = [next(p for p in ed.pavimentos if s.upper() in p.nome.upper()) for s in PAVS.split(",")]
arr = "Planta e 3D" if ARR == "3d" else "Só planta"
janela.configuracoes.setValue("interface/arranjo", arr)
t = time.perf_counter(); janela.abrir_modelador(("pavimento", ed.id, alvos[0].id)); R["abrir_modelador s"] = round(time.perf_counter() - t, 2)
R["bloqueio nos 5 s após abrir o modelador ms"] = round(bombear(5000))
janela.definir_arranjo(arr)
if ARR == "3d":
    t = time.perf_counter()
    for _ in range(900):
        bombear(200)
        vs = janela._vistas_3d()
        if vs and getattr(vs[0].cena, "exibidos", None):
            break
    R["3D pronto depois de s"] = round(time.perf_counter() - t, 1)
bombear(2500)
planta = janela._planta_de_trabalho(); cv = planta.canvas; vp = cv.viewport()
R["imagem guardada ligada"] = bool(getattr(cv, "imagem_ligada", None)); gravar(); print(R, flush=True)

def px(x, y):
    p = cv.mapFromScene(QPointF(x, y)); return QPoint(p.x(), p.y())
def clicar(x, y):
    QTest.mouseClick(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, px(x, y))
def mover_mouse(x, y):
    QTest.mouseMove(vp, px(x, y))
def tecla(k):
    QTest.keyClick(cv, k)

# ENTRADA=1 (padrão): cada ação avisa a entrada do usuário antes, como o clique ou a tecla de verdade (IU.F117: as
# linhas de fundo param 0,25 s); sem isso o comando chamado direto deixa o preparo das folhas disputar a tela (IU.F120)
ENTRADA = os.environ.get("ENTRADA", "1") == "1"

from estructo import prioridade
def serie(tag, nome, acao, desfazer=None, n=N, pos=600, aquecer=2):
    """acao() medida; desfazer() (não medida) devolve o estado. Fases em ms."""
    if os.environ.get("SO") and not any(x in nome for x in os.environ["SO"].split(",")):
        return
    S = {"comando": [], "eventos": [], "quadro": [], "total": [], "depois": []}
    SERIE_ATUAL[0] = nome
    erro = None
    if MINIATURA:     # IU.F120: a miniatura do pavimento pedida de novo (como depois de salvar) antes da série
        # só a planta: o 3D do edifício na frente da fila espera o recorte da vista 3D do Início, que escondida não anda
        # no roteiro (`Vista3D.escondida`), e a planta ficaria atrás dele
        janela._miniaturas_pedidas[:] = [o for o in janela._miniaturas_pedidas if o[0] != "edificio"]
        janela.pedir_miniatura(("pavimento", ed.id, planta.pavimento_ativo), refazer=True)
    for i in range(aquecer + n):
        PERFIL_LIGADO[0] = i >= aquecer     # PERFIL e PASSOS: só o comando medido (o desfazer fica fora)
        try:
            PINT.update(n=0, ms=0.0, fim=0.0); PINT.pop("primeiro", None); T3.clear()
            if ENTRADA:
                prioridade.entrada_do_usuario()     # o comando veio do mouse ou do teclado (IU.F117)
            t0 = FUNDO["t0"] = time.perf_counter(); acao(); t1 = time.perf_counter()
            app.processEvents(); t2 = time.perf_counter()
            k2 = 0
            while PINT["n"] == 0 and k2 < 10:      # o pedido de pintura ainda não saiu: mais uma volta de eventos
                app.processEvents(QEventLoop.ProcessEventsFlag.AllEvents, 5); k2 += 1
            t3 = max(time.perf_counter() if k2 else t2, t2)
            pint_ms, pint_n = PINT["ms"], PINT["n"]
            T1 = {"1a " + k: v for k, v in T3.items()}
        except Exception as e:  # noqa
            import traceback; erro = traceback.format_exc()[-500:]; break
        d = bombear(pos)
        if i >= aquecer:
            for k3, v3 in [*T3.items(), *T1.items()]:
                S.setdefault(k3 if k3.startswith("1a ") or not k3.startswith("cron ") else "tudo " + k3, []).append(v3)
            for k, v in (("comando", t1 - t0), ("eventos", t3 - t1), ("total", t3 - t0), ("1o quadro", PINT.get("primeiro", t3) - t0)):
                S.setdefault(k, []).append(v * 1000)
            S["quadro"].append(pint_ms); S.setdefault("pinturas", []).append(pint_n)
            S["depois"].append(d); S.setdefault("depois cpu", []).append(CPU["maior cpu"])
            if QUEM:
                a, b = CPU["janela"]; BLOQ.extend(p for tt, p in AMOSTRAS if a <= tt <= b)
                a = PINT.get("primeiro", t3); BLOQ_EV.extend(p for tt, p in AMOSTRAS if a <= tt <= t3)
        PERFIL_LIGADO[0] = False
        if desfazer:
            desfazer(); bombear(pos)
    if erro or not S["total"]:
        R[f"{tag} | {nome}"] = {"erro": erro}; print(tag, nome, "ERRO", erro, flush=True); gravar(); return
    r = {k + " P50": pq(v, 50) for k, v in S.items()}; r.update({k + " P95": pq(v, 95) for k, v in S.items() if k in ("total", "depois")})
    r.update({k + " P50": pq(v, 50) for k, v in S.items() if k.startswith(("3D", "1a ", "tudo "))})
    R[f"{tag} | {nome}"] = r
    if os.environ.get("CRU") == "1":    # CRU=1: cada amostra (total e pintura), na ordem, para ver a cauda
        print("  CRU total:", [round(x, 1) for x in S["total"]], "\n  CRU pintura:", [round(x, 1) for x in S["quadro"]], flush=True)
    for rot, lista in (("ev depois do 1º quadro", BLOQ_EV), ("depois", BLOQ)) if QUEM else ():
        if not lista:
            continue
        print(f"  QUEM [{rot}]", flush=True)
        cont = collections.Counter(); folhas = collections.Counter()
        for p in lista:
            for fn in set(p):
                cont[fn] += 1
            folhas[p[0]] += 1
        print(f"  QUEM {nome}: {len(lista)} amostras; inclusivo:", flush=True)
        for fn, k in cont.most_common(45):
            print(f"    {100 * k / len(lista):5.1f}% {fn}", flush=True)
        com_pintura = collections.Counter(p for p in lista if any("paintEvent" in fn for fn in p))
        for pilha, k in com_pintura.most_common(1):
            print("  pilha mais vista com pintura (de dentro para fora):", " < ".join(pilha[:25]), flush=True)
        if REGIOES:
            print("  regiões pintadas (larg, alt, nº de retângulos), últimas:", REGIOES[-12:], flush=True)
        print("  próprio:", ", ".join(f"{fn} {100 * k / len(lista):.0f}%" for fn, k in folhas.most_common(8)), flush=True)
        lista.clear()
    if TEXTOS:
        print("  pinturas (ms, larg, alt, retângulos, textos largos, ms, textos finos, ms), últimas:", PINTURAS[-8:], flush=True)
        PINTURAS.clear()
    print(f"{tag[:14]:14s} {nome:34s} 1o quadro {r['1o quadro P50']:6.1f} total P50 {r['total P50']:7.1f} P95 {r['total P95']:7.1f} | cmd {r['comando P50']:6.1f} ev {r['eventos P50']:6.1f} (pintura {r['quadro P50']:6.1f} x{r['pinturas P50']:.0f}) | depois P50 {r['depois P50']:6.1f} P95 {r['depois P95']:6.1f} (cpu {r['depois cpu P50']:5.1f})" + "".join(f" | {k[:40]} {v:.0f}" for k, v in r.items() if k.startswith(("3D", "1a ", "tudo "))), flush=True)
    gravar()

for k, pav in enumerate(alvos):
    tag = pav.nome
    if k:
        t0 = time.perf_counter(); janela._ir_para_pavimento(pav.id); t1 = time.perf_counter(); app.processEvents(); app.processEvents(); t2 = time.perf_counter()
        R[f"{tag} | trocar pavimento, 1ª visita"] = {"comando": round((t1 - t0) * 1000, 1), "total": round((t2 - t0) * 1000, 1), "depois": round(bombear(2500), 1)}
        print(tag, "1ª visita", R[f"{tag} | trocar pavimento, 1ª visita"], flush=True)
    planta = janela._planta_de_trabalho(); cv = planta.canvas; vp = cv.viewport(); instalar_pintura(cv)
    planta.enquadrar(); bombear(800)
    if os.environ.get("ESPERAR_PRE") == "1":    # o pré-aquecimento dos outros pavimentos acaba antes das séries
        t_pre = time.perf_counter()
        while (planta.proximo_a_pre_aquecer() is not None or getattr(planta, "_pre_aquecimento", None) is not None) \
                and time.perf_counter() - t_pre < 600:
            bombear(500)
        print(f"{tag} pré-aquecimento pronto em {time.perf_counter() - t_pre:.1f} s", flush=True)
    R[f"{tag} | itens na cena"] = len(cv.scene().items())
    # RENDER_VARIANTES=1 (3d): o Render do 3D parado, repetido, em variantes de diagnóstico (mudam a imagem; só para
    # saber onde vai o tempo na placa): como está, sem SSAO, sem MSAA, sem os dois; relógio até o fim do Render e até a
    # placa terminar (WaitForCompletion) (21/12/2026)
    if ARR == "3d" and os.environ.get("RENDER_VARIANTES") == "1":
        v3 = janela._vistas_3d()[0]; r3 = v3.renderer; jw = r3.janela
        bombear(500)
        def _medir_render(rot, n=30):
            a, b = [], []
            for _ in range(n):
                t = time.perf_counter(); jw.Render(); t1 = time.perf_counter(); jw.WaitForCompletion(); t2 = time.perf_counter()
                a.append((t1 - t) * 1000); b.append((t2 - t) * 1000)
            R[f"{tag} | Render 3D parado, {rot}"] = {"Render P50": pq(a, 50), "até a placa P50": pq(b, 50), "até a placa P95": pq(b, 95)}
            print(tag, "Render 3D parado,", rot, R[f"{tag} | Render 3D parado, {rot}"], flush=True)
        R[f"{tag} | tamanho da janela 3D"] = list(jw.GetSize()); R[f"{tag} | MSAA"] = jw.GetMultiSamples()
        _medir_render("como está")
        ms0 = jw.GetMultiSamples()
        r3.ren.UseSSAOOff(); _medir_render("sem SSAO")
        jw.SetMultiSamples(0); _medir_render("sem SSAO e sem MSAA")
        r3.ren.UseSSAOOn(); _medir_render("sem MSAA")
        jw.SetMultiSamples(ms0); _medir_render("como está (de novo)")
        gravar()
    pils = [p for p in ed.pilares if any(getattr(l, "pavimento", None) == pav.id or getattr(l, "pavimento_id", None) == pav.id for l in getattr(p, "lances", []))] or list(ed.pilares)
    vis = set(i for i in planta.ids_visiveis()) if hasattr(planta, "ids_visiveis") else None
    pil = pils[len(pils) // 2]
    viga = pav.vigas[len(pav.vigas) // 2]
    if os.environ.get("VIGA"):      # IU.F118: VIGA=V403 escolhe a viga (grip numa viga comprida do LAZER)
        viga = next(v for v in pav.vigas if v.nome == os.environ["VIGA"])
    laje = pav.lajes[len(pav.lajes) // 2] if pav.lajes else None
    xs = [p.x for p in pils]; ys = [p.y for p in pils]
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    mx, my = viga.pontos[0]; nx, ny = viga.pontos[-1]
    gx, gy = mx + 0.05, my
    if os.environ.get("ESTICAR"):   # IU.F118: o grip estica a viga 5 cm na mesma reta (em vez de +5 cm em x)
        (ax, ay), (bx, by) = viga.pontos[0], viga.pontos[1]
        d = max(((ax - bx) ** 2 + (ay - by) ** 2) ** 0.5, 1e-9)
        gx, gy = ax + (ax - bx) / d * 0.05, ay + (ay - by) / d * 0.05
    x0, y0 = min(xs) - 3.0, min(ys) - 3.0
    serie(tag, "pintar a planta inteira (repaint forçado)", lambda: vp.repaint(), n=N, pos=50)
    i = [0]
    def hover():
        i[0] += 1; mover_mouse(cx + 0.31 * (i[0] % 17), cy + 0.23 * (i[0] % 13))
    serie(tag, "passar o mouse (1 movimento)", hover, n=3 * N, pos=30)
    serie(tag, "zoom (1 passo da roda)", lambda: (planta.marcar_atividade(), planta.zoom_em(QPointF(vp.rect().center()), 1.1)), n=N, pos=100)
    planta.enquadrar(); bombear(300)
    # o passo da roda com a planta toda à vista (o pior quadro do zoom): cada amostra numa escala nova (o desfazer volta
    # ao enquadrado com um zoom pequeno diferente), como a roda de verdade, que nunca repete a escala
    kz = [0]
    def volta_ao_todo():
        kz[0] += 1; planta.enquadrar(); planta.zoom_em(QPointF(vp.rect().center()), 1.0 + 0.004 * kz[0])
    volta_ao_todo(); bombear(300)
    serie(tag, "zoom com a planta toda (1 passo)", lambda: (planta.marcar_atividade(), planta.zoom_em(QPointF(vp.rect().center()), 1.1)), volta_ao_todo, n=N, pos=100)
    planta.enquadrar(); bombear(300)
    serie(tag, "pan (1 passo)", lambda: (planta.marcar_atividade(), planta.arrastar(17, 11)), n=N, pos=100)
    planta.enquadrar(); bombear(300)
    serie(tag, "selecionar pilar (clique)", lambda: clicar(pil.x, pil.y), lambda: tecla(Qt.Key.Key_Escape), pos=400)
    serie(tag, "selecionar viga (clique)", lambda: clicar((mx + nx) / 2, (my + ny) / 2), lambda: tecla(Qt.Key.Key_Escape), pos=400)
    clicar(pil.x, pil.y); bombear(300)
    serie(tag, "Esc (limpar seleção)", lambda: tecla(Qt.Key.Key_Escape), lambda: clicar(pil.x, pil.y), pos=300)
    tecla(Qt.Key.Key_Escape); bombear(200)
    def sel(ident):
        janela._selecao_3d = frozenset([ident]); planta.selecionar(frozenset([ident]))
    sel(pil.id); bombear(300)
    serie(tag, "mover pilar 5 cm", lambda: janela._mover(planta, (pil.x, pil.y), (pil.x + 0.05, pil.y)), lambda: (janela.pilha_desfazer.undo(), sel(pil.id)))
    janela._mover(planta, (pil.x, pil.y), (pil.x + 0.05, pil.y)); bombear(600)
    serie(tag, "Ctrl+Z (mover pilar)", lambda: janela.pilha_desfazer.undo(), lambda: janela.pilha_desfazer.redo())
    serie(tag, "Ctrl+Y (mover pilar)", lambda: janela.pilha_desfazer.redo(), lambda: janela.pilha_desfazer.undo())
    janela.pilha_desfazer.undo(); bombear(600)
    sel(viga.id); bombear(300)
    serie(tag, "mover viga 5 cm", lambda: janela._mover(planta, (mx, my), (mx, my + 0.05)), lambda: (janela.pilha_desfazer.undo(), sel(viga.id)))
    serie(tag, "grip do vértice da viga", lambda: janela._mover_vertice(planta, viga.id, 0, (gx, gy)), lambda: (janela.pilha_desfazer.undo(), sel(viga.id)))
    serie(tag, "apagar viga (Delete)", lambda: janela.apagar_selecao(), lambda: (janela.pilha_desfazer.undo(), sel(viga.id)))
    if laje is not None:
        sel(laje.id); bombear(300)
        serie(tag, "apagar laje (Delete)", lambda: janela.apagar_selecao(), lambda: (janela.pilha_desfazer.undo(), sel(laje.id)))
    tecla(Qt.Key.Key_Escape); bombear(200)
    janela.iniciar_comando("modelagem.pilar"); bombear(400)
    j = [0]
    def prev():
        j[0] += 1; mover_mouse(x0 + 0.07 * (j[0] % 23), y0 + 0.05 * (j[0] % 7))
    serie(tag, "prévia do pilar (1 movimento)", prev, n=3 * N, pos=30)
    # o 1º movimento depois de um comando (as referências do snap e o índice da cena refeitos): o desfazer da série
    # move o pilar 5 cm e desfaz (dois comandos, a tela parada) e volta ao lançamento do pilar
    def depois_de_comando():
        tecla(Qt.Key.Key_Escape); bombear(100)
        janela._mover(planta, (pil.x, pil.y), (pil.x + 0.05, pil.y)); bombear(300)
        janela.pilha_desfazer.undo(); bombear(600)
        janela.iniciar_comando("modelagem.pilar"); bombear(300)
    serie(tag, "1º movimento depois de um comando", prev, depois_de_comando, pos=30)
    def desf_pilar():
        tecla(Qt.Key.Key_Escape); bombear(150); janela.pilha_desfazer.undo(); bombear(300); janela.iniciar_comando("modelagem.pilar"); bombear(200)
    serie(tag, "lançar pilar (clique)", lambda: clicar(x0, y0), desf_pilar)
    tecla(Qt.Key.Key_Escape); tecla(Qt.Key.Key_Escape); bombear(300)
    janela.iniciar_comando("modelagem.viga"); bombear(300)
    clicar(x0, y0); bombear(200)
    serie(tag, "prévia da viga (1 movimento)", prev, n=3 * N, pos=30)
    tecla(Qt.Key.Key_Escape); tecla(Qt.Key.Key_Escape); bombear(300)

# troca de pavimento, revisita (ida e volta entre os alvos) e todos os pavimentos; SEM_TROCAS=1 pula (perfil só das séries)
SEM_TROCAS = os.environ.get("SEM_TROCAS") == "1"
if len(alvos) > 1 and not SEM_TROCAS:
    seq = (alvos * 6)[: 2 * N + 2]
    S = {"total": [], "depois": []}
    for p in seq:
        t0 = time.perf_counter(); janela._ir_para_pavimento(p.id); app.processEvents(); app.processEvents(); t1 = time.perf_counter()
        S["total"].append((t1 - t0) * 1000); S["depois"].append(bombear(700))
    R["trocar pavimento, revisita"] = {"total P50": pq(S["total"], 50), "total P95": pq(S["total"], 95), "depois P50": pq(S["depois"], 50), "depois P95": pq(S["depois"], 95)}
    print("revisita", R["trocar pavimento, revisita"], flush=True)
outros = [] if SEM_TROCAS else [p for p in todos if p not in alvos]
S = {"total": [], "depois": [], "nomes": []}
for p in outros:
    t0 = time.perf_counter(); janela._ir_para_pavimento(p.id); app.processEvents(); app.processEvents(); t1 = time.perf_counter()
    S["total"].append((t1 - t0) * 1000); S["depois"].append(bombear(2000)); S["nomes"].append(p.nome)
if outros:
    R["trocar pavimento, 1ª visita, demais"] = {"total P50": pq(S["total"], 50), "total P95": pq(S["total"], 95), "total máx": round(max(S["total"])), "depois P50": pq(S["depois"], 50),
                                               "depois P95": pq(S["depois"], 95), "depois máx": round(max(S["depois"])), "pior": S["nomes"][S["total"].index(max(S["total"]))], "pior depois": S["nomes"][S["depois"].index(max(S["depois"]))]}
    print("1ª visita demais", R["trocar pavimento, 1ª visita, demais"], flush=True)
gravar()
if QUEM_3D:
    with open(SAIDA + ".quem3d.txt", "w") as _f:
        for _k, _v in sorted(QUEM_3D.items(), key=lambda kv: -kv[1]):
            _f.write(f"{_v:6d}  {_k}\n")
if PASSOS:
    _soma = sum(PASSOS.values()) or 1.0
    with open(SAIDA + ".passos.txt", "w") as _f:
        for _k, _v in sorted(PASSOS.items(), key=lambda kv: -kv[1])[:40]:
            _f.write(f"{_v:9.1f} ms {100 * _v / _soma:5.1f} % {PASSOS_N[_k]:6d}x  {_k}\n")
if FIGS:
    with open(SAIDA + ".figuras.txt", "w") as _f:
        for _k, (_v, _n) in sorted(FIGS.items(), key=lambda kv: -kv[1][0])[:60]:
            _f.write(f"{_v:9.1f} ms {_n:5d}x  {_k}\n")
if PERFIL is not None:
    import pstats, io
    _b = io.StringIO()
    _st = pstats.Stats(PERFIL, stream=_b); _st.sort_stats("tottime").print_stats(40); _st.sort_stats("cumulative").print_stats(40)
    open(SAIDA + ".perfil.txt", "w").write(_b.getvalue())
print("FIM", flush=True)
os._exit(0)
