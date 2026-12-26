"""Tempo de abrir cada tipo de folha no editor, até o quadro pintado. uso: raiz obra.estr saida.json [n_por_tipo] [perfil]"""
import sys, os, time, json, re, statistics, cProfile, pstats, io
for _s in (sys.stdout, sys.stderr): _s.reconfigure(encoding='utf-8', errors='replace')   # console do Windows em cp1252
RAIZ = sys.argv[1]; sys.path.insert(0, RAIZ); os.chdir(RAIZ)
ARQ, SAIDA = sys.argv[2], sys.argv[3]
N = int(sys.argv[4]) if len(sys.argv) > 4 else 5
PERFIL = len(sys.argv) > 5 and sys.argv[5] == "perfil"
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from estructo_ui.tema.qt import aplicar_tema
aplicar_tema(app, "claro")
if os.environ.get('PRIORIDADE', '1') == '1':
    from estructo_ui import prioridade_tela; prioridade_tela.instalar()
LEVADOS = [0, 0]
if os.environ.get('NATIVOS'):
    from estructo_ui.folha import desenho_vista as _dvn
    from PySide6.QtWidgets import QGraphicsScene as _QS, QGraphicsLineItem as _QL, QGraphicsPathItem as _QPI, QGraphicsPolygonItem as _QPO
    from PySide6.QtGui import QPainterPath as _PP
    _RASC = _QS(); _RASC.setItemIndexMethod(_QS.ItemIndexMethod.NoIndex)
    LINHA_CAMINHO = os.environ.get('NATIVOS') == '2'
    from PySide6.QtCore import Qt as _Qn
    _SEMP = (_Qn.BrushStyle.NoBrush, _Qn.BrushStyle.SolidPattern)
    def _copias_n(self, ceder=None):
        self.preparar()
        grupo = _dvn._Grupo()
        for k, (tipo, geo, pincel, caneta, tr, outro) in enumerate(self._receita):
            if ceder is not None and k % _dvn.ITENS_POR_CEDER_COPIA == 0: ceder()
            if tipo is None:
                _dvn._clone(outro).setParentItem(grupo); continue
            if tipo is _QL:
                if LINHA_CAMINHO:
                    pp = _PP(); pp.moveTo(geo.p1()); pp.lineTo(geo.p2()); novo = _RASC.addPath(pp, caneta)
                else:
                    novo = _RASC.addLine(geo, caneta)
            elif tipo is _QPI or (tipo.__name__ == '_CosmeticPath' and pincel.style() in _SEMP):
                novo = _RASC.addPath(geo, caneta, pincel)
            elif tipo is _QPO or (tipo.__name__ == '_CosmeticPolygon' and pincel.style() in _SEMP):
                novo = _RASC.addPolygon(geo, caneta, pincel)
            else:
                novo = tipo(geo); novo.setBrush(pincel) if pincel is not None else None; novo.setPen(caneta); _RASC.addItem(novo)
            if tr is not None: novo.setTransform(tr)
            novo.setParentItem(grupo)
        grupo.fechar(self._caixa)
        return grupo
    _dvn.Molde._copias = _copias_n
if os.environ.get('PONTO_NATIVO'):
    from estructo_ui.folha import desenho_vista as _dvp
    from ezdxf.addons.drawing.pyqt import _Point as _P
    from PySide6.QtWidgets import QGraphicsEllipseItem as _E, QGraphicsItem as _GI
    from PySide6.QtGui import QPen as _QP
    from PySide6.QtCore import Qt as _Qt
    _cl = _dvp._clone
    def _cl2(item):
        if type(item) is _P:
            r = item.radius
            novo = _E(-r, -r, 2 * r, 2 * r); novo.setPos(item.location); novo.setFlag(_GI.GraphicsItemFlag.ItemIgnoresTransformations)
            novo.setPen(_QP(_Qt.PenStyle.NoPen)); novo.setBrush(item.brush())
            if not item.transform().isIdentity(): novo.setTransform(item.transform())
            return novo
        return _cl(item)
    _dvp._clone = _cl2
if os.environ.get('HACHURA_FIXA'):
    from ezdxf.render import hatching as _hat
    class _Fixo:
        def random(self): return 0.5
    _hat.random = _Fixo()
if os.environ.get('SEM_PRONTO'):
    from estructo_ui.folha import desenho_vista as _dvs
    _dvs.Molde.aprontar = lambda self, ceder=None: False
from estructo_ui.folha import desenho_vista as _dvh
_gr = _dvh.Molde.grupo
def _gr2(self):
    LEVADOS[0 if self.tem_pronto() else 1] += 1
    return _gr(self)
_dvh.Molde.grupo = _gr2
import gc
GCT = [0.0, 0, 0]
def _gccb(fase, info):
    if fase == 'start': GCT[2] = time.perf_counter()
    else: GCT[0] += time.perf_counter() - GCT[2]; GCT[1] = max(GCT[1], info.get('generation', 0))
gc.callbacks.append(_gccb)
if os.environ.get("SEM_GC"): gc.disable()
if os.environ.get("COLETA_APP"):
    from estructo_ui import coleta_lixo as _cl; _cl.instalar(app); _cl.congelar_projetos()
from estructo.modelo import arquivo
PINT = []
from estructo_ui.desenho2d import vista as _v2d
_pe = _v2d.CanvasDesenho2D.paintEvent
TRACO = []
def _tr(frame, ev, arg):
    if ev == 'call': TRACO.append(f"{frame.f_code.co_filename.split('/')[-1]}:{frame.f_code.co_name}")
    elif ev == 'c_call': TRACO.append(f"C:{getattr(arg,'__qualname__',arg)}")
def _pe2(self, ev):
    if os.environ.get('TRACAR') and len(PINT) == 1:
        sys.setprofile(None); print('      ENTRE AS PINTURAS:', ' | '.join(dict.fromkeys(TRACO))[:6000], flush=True); TRACO.clear()
    if os.environ.get('FOTO') and len(PINT) in (0, 1):
        cena = self.scene()
        foto = [(type(i).__name__, i.pos().toTuple(), i.isVisible(), i.boundingRect().getRect(), i.zValue(), len(i.childItems()), i.isSelected(), i.opacity()) for i in cena.items() if i.parentItem() is None]
        if len(PINT) == 0: globals()['_CAN0'] = id(self); globals()['_TOD0'] = len(cena.items()); globals()['_CEN0'] = id(cena); globals()['_FOTO0'] = (foto, cena.sceneRect().getRect(), self.transform().m11(), self.horizontalScrollBar().value(), self.verticalScrollBar().value())
        else:
            f0 = globals()['_FOTO0']
            print('      FOTO dif: todos', len(cena.items()), globals().get('_TOD0'), id(self) == globals().get('_CAN0'), id(cena) == globals().get('_CEN0'), len(foto), len(f0[0]), [x for x in foto if x not in f0[0]][:5], [x for x in f0[0] if x not in foto][:5], f0[1:], (cena.sceneRect().getRect(), self.transform().m11(), self.horizontalScrollBar().value(), self.verticalScrollBar().value()), [r.getRect() for r in ev.region()], flush=True)
    t = time.perf_counter(); _pe(self, ev); PINT.append(round((time.perf_counter() - t) * 1000))
    if os.environ.get('TRACAR') and len(PINT) == 1:
        TRACO.clear(); sys.setprofile(_tr)
    if os.environ.get('QUAL_PINTURA'):
        r = ev.rect(); tr = self.transform()
        print('      pintura', PINT[-1], 'ms', self.viewport().size().toTuple(), (r.x(), r.y(), r.width(), r.height()), round(tr.m11(), 4), round(tr.dx()), round(tr.dy()), type(self).__name__, [(type(c).__name__, c.objectName(), c.isVisible(), c.geometry().getRect()) for c in self.viewport().children() + self.children() if hasattr(c,'geometry')][:8], [x.getRect() for x in ev.region()][:5], flush=True)
_v2d.CanvasDesenho2D.paintEvent = _pe2
if os.environ.get('LIMITE'):
    from estructo_ui.folha import desenho_vista as _dvl; _dvl.ORCAMENTO_BYTES = int(os.environ['LIMITE'])
projeto = arquivo.abrir(ARQ)
ed = projeto.edificios[0]
from estructo_ui.janela_principal import JanelaPrincipal
janela = JanelaPrincipal(); janela.resize(1600, 900); janela.show(); app.processEvents()
janela.definir_projeto(projeto, ARQ)
for _ in range(int(os.environ.get('ESPERA','20'))):
    app.processEvents(); time.sleep(0.05)
def rss():
    if not os.path.exists('/proc/self/status'): return 0    # Windows: sem a conta da memória
    return int([l for l in open('/proc/self/status') if l.startswith('VmRSS')][0].split()[1])//1024
print('rss antes do preparo', rss(), 'MB', flush=True)
if os.environ.get('PREPARO_ESPERAR'):
    if os.environ.get('PREPARO_SO') and os.environ.get('TIPOS'):    # GD.28: só as folhas medidas (a OBRA-7
        # inteira leva 3 min); as perspectivas sempre: `_caixas_em_fatias` espera 1 min por cada uma que faltar
        from estructo_ui.folha import preparo_folhas as _pso
        _dfo = _pso._documentos_da_folha
        _pso._documentos_da_folha = lambda e, f: _dfo(e, f) if re.search(os.environ['TIPOS'] + '|^Perspectiva', f.titulo or '') else []
    from PySide6.QtCore import QEventLoop, QTimer
    t0p = time.perf_counter()
    while True:
        # o laço de verdade (GD.28): processEvents a cada 20 ms parecia tela ocupada e a linha de fundo cedia a vez à toa
        _laco = QEventLoop(); QTimer.singleShot(300, _laco.quit); _laco.exec()
        pr = getattr(janela, '_preparo_folhas', None)
        if pr is not None and not pr.ocupado() and getattr(janela, '_caixas_gerador', None) is None and time.perf_counter() - t0p > 3: break
        if time.perf_counter() - t0p > 900: break
    from estructo_ui.folha import desenho_vista as _dv
    try:
        import resource; pico = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e3
    except ImportError: pico = 0                            # Windows
    print(f"preparo: {time.perf_counter()-t0p:.1f} s, {pr.preparados if pr else None} moldes, {_dv._peso_guardado/2**20:.0f} MB de moldes, maxrss {pico:.0f} MB, rss {rss()} MB", flush=True)
def tipo(f):
    t = re.sub(r"[\d]+$", "", (f.titulo or "").strip()).strip()
    return t or "(sem título)"
grupos = {}
for f in ed.folhas:
    grupos.setdefault(tipo(f), []).append(f)
print({k: len(v) for k, v in grupos.items()}, flush=True)
from estructo_ui.folha.vista_folha import AbaFolha
if os.environ.get('SEM_INDICE'):
    from estructo_ui.folha import vista_folha as _vf
    from PySide6.QtWidgets import QGraphicsScene as _QGS
    _vfi = _vf.VistaFolha.__init__
    def _vfi2(self, *a, **k):
        _vfi(self, *a, **k); self.cena.setItemIndexMethod(_QGS.ItemIndexMethod.NoIndex)
    _vf.VistaFolha.__init__ = _vfi2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import cronos
import importlib
ALVOS=[("estructo_ui.folha.desenho_vista","grupo_do_documento"),("estructo_ui.folha.desenho_vista","dxf_da_vista"),
 ("estructo_ui.folha.desenho_vista","grupo_do_dxf"),("estructo_ui.folha.desenho_vista","grupo_da_tarja"),
 ("estructo.desenho.folha","vistas_em_conflito"),("estructo.desenho.relacao_prancha","desenho"),("estructo.desenho.carimbo","desenhar"),
 ("estructo.desenho.carimbo","dados_do_carimbo"),("estructo.desenho.template_escritorio","carimbo"),
 ("estructo_ui.folha.vista_folha","VistaFolha._desenhar_marca_dagua"),("estructo_ui.folha.vista_folha","VistaFolha.redesenhar"),
 ("estructo_ui.folha.vista_folha","AbaFolha.__init__"),("estructo_ui.folha.vista_folha","VistaFolha.__init__"),
 ("estructo.desenho.saida_folha","dxf_da_vista"),("estructo.desenho.planta_folha","dxf_do_texto"),("estructo_ui.folha.desenho_vista","Molde.grupo"),("estructo_ui.folha.desenho_vista","chave_do_molde"),("estructo_ui.folha.desenho_vista","grupo_do_carimbo"),("estructo_ui.folha.vista_folha","AbaFolha._atualizar_avisos") if False else ("estructo_ui.folha.desenho_vista","_molde_do_dxf"),("estructo_ui.folha.vista_folha","VistaFolha._documentos"),("estructo_ui.folha.vista_folha","AbaFolha._atualizar"),("estructo_ui.folha.vista_folha","VistaFolha.avisos"),("estructo_ui.folha.vista_folha","VistaFolha.conflitos"),("estructo_ui.folha.vista_folha","VistaFolha._plano_da_folha"),("estructo_ui.folha.vista_folha","VistaFolha._redesenhar_tudo"),("estructo_ui.principal.tela_inicial","TelaInicialMixin._aplicar_perfil_de_area"),("estructo_ui.principal.tela_inicial","TelaInicialMixin._abrir_folha"),("estructo_ui.folha.vista_folha","PainelPropriedadesFolha.atualizar")]
cronos.instalar([a for a in ALVOS if hasattr(importlib.import_module(a[0]), a[1].split(".")[0])])
for nome in ("propriedades_da_folha","texto_aba_folha"):
    if hasattr(janela, nome):
        orig = getattr(janela, nome)
        def emb(*a, _o=orig, _n=nome, **k):
            t=time.perf_counter()
            try: return _o(*a, **k)
            finally: cronos.T["janela."+_n]+=time.perf_counter()-t; cronos.N["janela."+_n]+=1
        setattr(janela, nome, emb)
RES = {}
if os.environ.get('PILHA_REDESENHAR'):
    import traceback
    from estructo_ui.folha import vista_folha as _vfp
    for _nome in ('redesenhar', '_redesenhar_tudo', '_no_lugar'):
        if hasattr(_vfp.VistaFolha, _nome):
            _o = getattr(_vfp.VistaFolha, _nome)
            def _w(self, *a, _o=_o, _n=_nome, **k):
                print('      CHAMOU', _n, 'pinturas', len(PINT), ' <- '.join(f"{f.name}:{f.lineno}" for f in traceback.extract_stack()[-9:-1][::-1]), flush=True)
                return _o(self, *a, **k)
            setattr(_vfp.VistaFolha, _nome, _w)
def fechar_abas():
    for i in range(janela.abas_centrais.count() - 1, 0, -1):
        if isinstance(janela.abas_centrais.widget(i), AbaFolha):
            janela._remover_aba(i)
    app.processEvents()
FILTRO = os.environ.get('TIPOS')
_SPY = None
if os.environ.get('PYSPY'):
    import subprocess
    _SPY = subprocess.Popen([os.environ.get('PYSPY_BIN', 'py-spy'), 'record', '--native', '-r', '1000', '-f', 'raw', '-o', os.environ['PYSPY'], '-d', os.environ.get('PYSPY_S','40'), '--pid', str(os.getpid())], stdout=open(os.environ['PYSPY'] + '.log','w'), stderr=subprocess.STDOUT)
    time.sleep(2)
REABRIR = int(os.environ.get('REABRIR','0'))
for t, fs in grupos.items():
    if FILTRO and not re.search(FILTRO, t): continue
    tempos = []
    passo = max(1, len(fs) // N)
    escolhidas = fs[::passo][:N]
    if REABRIR: escolhidas = escolhidas + escolhidas
    for f in escolhidas:
        pr = cProfile.Profile() if PERFIL else None
        PINT.clear(); GCT[0] = 0.0; GCT[1] = 0; t0 = time.perf_counter(); c0 = time.thread_time()
        if pr: pr.enable()
        aba = janela.abrir_folha(ed.id, f.id)
        ta = time.perf_counter()
        if os.environ.get('QUAL_PINTURA') and aba is not None:
            _cena = aba.vista.cena
            def _mudou(rs, _c=_cena):
                for r in rs[:4]:
                    its = _c.items(r)
                    print('      mudou cena', [round(v,1) for v in r.getRect()], len(its), [ (type(i).__name__, round(i.zValue(),1)) for i in its[:4]], flush=True)
            _cena.changed.connect(_mudou)
        if os.environ.get('PINTA_PERF') and aba is not None:
            import cProfile as _cp
            _pp = _cp.Profile(); _pp.enable(); aba.vista.canvas.viewport().repaint(); _pp.disable()
            _s = io.StringIO(); _st=pstats.Stats(_pp, stream=_s); _st.sort_stats("tottime").print_stats(6); _st.print_callers("sleep"); print(_s.getvalue()[:4000])
        if os.environ.get('CAIXAS') and aba is not None:
            cena = aba.vista.cena; t1=time.perf_counter(); its = cena.items(); t2=time.perf_counter()
            from collections import Counter
            tipos = Counter(type(i).__name__ for i in its)
            t3=time.perf_counter()
            from collections import defaultdict
            por=defaultdict(float)
            for passo in (1,2):
                for i in its:
                    q=time.perf_counter(); i.boundingRect(); por[(passo,type(i).__name__)]+=time.perf_counter()-q
            print('   ', {k:round(v*1000) for k,v in sorted(por.items())}, flush=True)
            t3=time.perf_counter()
            for i in its: i.boundingRect()
            t4=time.perf_counter()
            for i in its: i.sceneBoundingRect()
            t5=time.perf_counter()
            print(f"   itens {len(its)} items() {1000*(t2-t1):.0f} ms, boundingRect {1000*(t4-t3):.0f} ms, sceneBR {1000*(t5-t4):.0f} ms", dict(tipos.most_common(6)), flush=True)
            ta = time.perf_counter()
        app.processEvents()
        tb = time.perf_counter(); cb = time.thread_time()
        if aba is not None:
            aba.vista.canvas.viewport().repaint()
        app.processEvents()
        tc = time.perf_counter()
        if pr: pr.disable()
        # GD.28: o tempo é até a folha pintada; a repintura forçada acima sai à parte («repintar»), pois ninguém a pede
        dt = tb - t0; cpu = cb - c0
        if os.environ.get('GRAB') and aba is not None:
            import hashlib
            img = aba.vista.canvas.viewport().grab().toImage()
            if os.environ.get('GRAB_SALVAR') and f.id[:8] in os.environ['GRAB_SALVAR']:
                img.save(os.environ.get('GRAB_PASTA', '.') + f"/grab-{os.environ.get('ROT','x')}-{f.id[:8]}.png")
            print('    GRAB', f.titulo, f.id[:8], 'pronto' if LEVADOS[0] else 'copia', hashlib.sha1(bytes(img.constBits())).hexdigest()[:12], flush=True)
        import threading; vivas = [t.name for t in threading.enumerate()]
        tempos.append(dt)
        if pr:
            s = io.StringIO(); pstats.Stats(pr, stream=s).sort_stats("cumulative").print_stats(70)
            s2 = io.StringIO(); pstats.Stats(pr, stream=s2).sort_stats("tottime").print_stats(25)
            RES.setdefault("perfis", {})[f"{t} | {f.titulo}"] = s.getvalue() + s2.getvalue()
        print(f"{t} | {f.titulo}: {dt*1000:.0f} ms pinturas {PINT} (cpu da tela {cpu*1000:.0f}; abrir {1000*(ta-t0):.0f}, eventos {1000*(tb-ta):.0f}, repintar {1000*(tc-tb):.0f}) {len(vivas)} linhas prontos/copias {LEVADOS} gc {GCT[0]*1000:.0f} ms ger {GCT[1]}", flush=True); LEVADOS[:] = [0, 0]
        print('   ', cronos.relatorio(), flush=True)
        fechar_abas()
        cronos.relatorio()
        if os.environ.get('PAUSA'):        # como quem abre uma folha, olha e abre outra: as cópias levadas já voltaram
            from estructo_ui.folha import preparo_folhas as _pfl
            from PySide6.QtCore import QEventLoop, QTimer
            laco, relogio, fim = QEventLoop(), QTimer(), time.perf_counter() + 20
            relogio.timeout.connect(lambda: laco.quit() if _pfl._linha_prontos is None or time.perf_counter() > fim else None)
            relogio.start(50); laco.exec(); relogio.stop()      # o laço de verdade: a tela fica parada, e não ocupada
    ts = sorted(tempos)
    RES[t] = {"n": len(ts), "p50": statistics.median(ts), "p95": ts[min(len(ts)-1, int(round(0.95*(len(ts)-1))))], "max": ts[-1], "tempos": tempos}
    json.dump(RES, open(SAIDA, "w"), indent=1)
if _SPY is not None:
    _SPY.wait(120)
print("FIM rss", rss(), flush=True)
os._exit(0)
