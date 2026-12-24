"""Quem pede cada pintura ao abrir uma folha: os eventos do Qt em ordem, da montagem da aba até a tela parada (GD.28).
uso: eventos_folha.py <raiz> <obra.estr>. No Windows, em janela real; na nuvem, com xvfb e QT_QPA_PLATFORM=xcb.
Antes de abrir a obra, conta também o custo de cada família de fonte que a folha pede (a 1ª que falta no Windows custa
a varredura dos apelidos de todas as fontes) e diz qual fonte o Qt põe no lugar."""
import sys, os
RAIZ, ARQ = sys.argv[1], sys.argv[2]
sys.path.insert(0, RAIZ); os.chdir(RAIZ)
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
from PySide6.QtWidgets import QApplication, QWidget
app = QApplication([])
from estructo_ui.tema.qt import aplicar_tema
aplicar_tema(app, "claro")
from PySide6.QtCore import QObject, QEvent, QEventLoop, QTimer
from PySide6.QtGui import QWindow
from estructo.modelo import arquivo
from estructo_ui.janela_principal import JanelaPrincipal
import time, re, traceback, warnings; warnings.simplefilter('ignore')
from PySide6.QtGui import QFont, QFontInfo, QFontDatabase
for fam in (app.font().family(), "Segoe UI", "DejaVu Sans", "DejaVu Sans", "Outra Que Nao Existe"):
    t = time.perf_counter(); q = QFont(fam); q.setPixelSize(100); i = QFontInfo(q); i.family(); dt = time.perf_counter() - t
    print(f"fonte {fam}: {dt * 1000:.1f} ms, instalada {QFontDatabase.hasFamily(fam)}, usa {i.family()} {i.styleName()}")
print('plataforma', app.platformName(), 'tela', app.primaryScreen().refreshRate())
projeto = arquivo.abrir(ARQ); ed = projeto.edificios[0]
j = JanelaPrincipal(); j.resize(1600, 900); j.show(); j.definir_projeto(projeto, ARQ)
def espera(ms):
    l = QEventLoop(); QTimer.singleShot(ms, l.quit); l.exec()
espera(4000)
E = QEvent.Type
QUER = {E.Resize, E.Move, E.Show, E.Hide, E.UpdateRequest, E.LayoutRequest, E.Expose, E.WindowActivate, E.WindowDeactivate, E.FocusIn, E.FocusOut,
        E.PaletteChange, E.StyleChange, E.UpdateLater, E.WinIdChange, E.PlatformSurface, E.ParentChange, E.PolishRequest, E.ScreenChangeInternal, E.DevicePixelRatioChange, E.ActivationChange}
LOG = []; VISTO = [False]; T0 = [0.0]
class F(QObject):
    def eventFilter(self, o, e):
        if not LIGADO[0]: return False
        t = e.type()
        if t == E.Paint and type(o).__name__ == 'QWidget' and o.parent() is not None and type(o.parent()).__name__ == '_CanvasFolha':
            LOG.append(('PINTA FOLHA', e.region().boundingRect().getRect(), ' <- '.join(f'{q.name}:{q.lineno}' for q in traceback.extract_stack()[:-1][::-1][:5])))
        elif t in QUER:
            if t in (E.WindowActivate, E.WindowDeactivate) and isinstance(o, QWidget) and not o.isWindow(): return False    # um por filho
            if t == E.UpdateLater and type(o).__name__ not in ('_CanvasFolha', 'AbaFolha', 'VistaFolha', 'QStackedWidget', 'JanelaPrincipal'): return False
            extra = ''
            if t in (E.Resize,) and hasattr(e, 'oldSize'): extra = (e.oldSize().toTuple(), e.size().toTuple())
            elif t == E.Move: extra = (e.oldPos().toTuple(), e.pos().toTuple())
            elif t == E.Expose: extra = e.region().boundingRect().getRect()
            vis = o.isVisible() if hasattr(o, 'isVisible') else ''
            pai = o.parent() if not isinstance(o, QWindow) else None
            LOG.append((t.name, type(o).__name__, o.objectName(), vis, 'TOPO' if isinstance(o, QWidget) and o.isWindow() else (type(pai).__name__ + ':' + pai.objectName() if pai is not None else ''), extra, 'nat' if isinstance(o, QWidget) and o.internalWinId() else ''))
        return False
LIGADO = [False]
f = F(); app.installEventFilter(f)
fs = [x for x in ed.folhas if re.search('locação|fôrmas', x.titulo or '')][:3]
for x in fs:
    LOG.clear(); LIGADO[0] = True
    aba = j.abrir_folha(ed.id, x.id); LOG.append(('--- ABRIR VOLTOU',))
    app.processEvents(); LOG.append(('--- processEvents VOLTOU',)); espera(300); LIGADO[0] = False
    print('=====', x.titulo, 'pinturas', sum(l[0] == 'PINTA FOLHA' for l in LOG))
    ks = [k for k, l in enumerate(LOG) if l[0] == 'PINTA FOLHA']
    ini = next(k for k, l in enumerate(LOG) if l[0].startswith('--- ABRIR'))
    for l in LOG[max(0, (ks[0] if ks else ini) - 25 if (ks and ks[0] < ini) else ini - 5):(ks[-1] + 60 if ks else None)][:400]: print('  ', *l)
    for i in range(j.abas_centrais.count() - 1, 0, -1): j._remover_aba(i)
    espera(300)
sys.stdout.flush(); os._exit(0)
