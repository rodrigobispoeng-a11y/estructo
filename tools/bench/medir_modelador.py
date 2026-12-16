"""3ª volta: comandos do modelador em séries (P50/P95), até o quadro na tela, e o maior bloqueio depois.
Fases: comando (chamada), eventos (processEvents logo depois), quadro (repaint da vista) => total; depois = maior
bloqueio da linha da interface nos `pos` ms seguintes; «1o quadro» = fim da 1ª pintura. Sem perfilador. SO="apagar viga,grip" filtra as séries.
VIGA=<nome> escolhe a viga das séries de viga; ESTICAR=1 faz o grip esticar 5 cm na mesma reta (IU.F118);
CRON="modulo:funcao,modulo:Classe.metodo" soma o tempo de cada uma até o 1º quadro («1a») e com o depois («tudo»).
SEM_MINIATURA=1: a miniatura da planta nunca anda; MINIATURA=1: pedida antes de cada série; QUEM=1: quem trava o «depois»; ENTRADA=0: comando sem aviso de entrada.
Uso: medir_modelador.py <raiz> <obra.estr> <saida.json> <planta|3d> <pav1,pav2,...|-> [n]"""
import sys, time, os, json
RAIZ, ARQ, SAIDA, ARR, PAVS = sys.argv[1:6]
N = int(sys.argv[6]) if len(sys.argv) > 6 else 12
sys.path.insert(0, RAIZ); os.chdir(RAIZ)
os.environ.setdefault("ESTRUCTO_SEM_VIGIA", "1")
from PySide6.QtGui import QSurfaceFormat
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QPointF, Qt, QPoint, QEventLoop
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
T3 = {}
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
            t0 = time.perf_counter(); acao(); t1 = time.perf_counter()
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
    R[f"{tag} | itens na cena"] = len(cv.scene().items())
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
    serie(tag, "zoom (1 passo da roda)", lambda: planta.zoom_em(QPointF(vp.rect().center()), 1.1), n=N, pos=100)
    planta.enquadrar(); bombear(300)
    serie(tag, "pan (1 passo)", lambda: planta.arrastar(17, 11), n=N, pos=100)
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
