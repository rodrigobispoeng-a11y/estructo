"""Blocos da linha da interface enquanto os cartões da Central de critérios entram aos poucos, com a obra aberta no
modelador (frente JA, 20/12/2026): 1,5 s com a janela parada e depois rolando página a página até o fim. Um temporizador de 0 ms marca cada volta da tela; o intervalo entre duas marcas é
o tempo em que a tela ficou sem responder. Mede também quanto cada `_continuar` (um cartão) gasta por dentro: o
resto do bloco é o Qt refazendo o layout e pintando.

Uso: xvfb-run -a python medir_cartoes_central.py <raiz> <obra.estr> [n=3] [comando=projeto.criterios]
Variáveis: TUDO=1 monta todos os cartões antes de rolar (mede só a rolagem); PERFIL=1 imprime o cProfile das voltas (próprio); ESPERA_MS (12000) depois de abrir a obra; PAV=<parte do nome> escolhe o pavimento."""
import cProfile, os, pstats, sys, time
RAIZ, ARQ = sys.argv[1:3]
N = int(sys.argv[3]) if len(sys.argv) > 3 else 3
IDENT = sys.argv[4] if len(sys.argv) > 4 else "projeto.criterios"
sys.path.insert(0, RAIZ); os.chdir(RAIZ)
os.environ.setdefault("ESTRUCTO_SEM_VIGIA", "1")
os.environ.setdefault("ESTRUCTO_PREPARO_FOLHAS", "0")
from PySide6.QtCore import QEvent, QEventLoop, QTimer
from PySide6.QtWidgets import QApplication, QDialog
app = QApplication.instance() or QApplication([])
from estructo_ui.tema.qt import aplicar_tema
aplicar_tema(app, "claro")
from estructo_ui import prioridade_tela; prioridade_tela.instalar()
from estructo_ui import coleta_lixo
coleta_lixo.instalar(app)
coleta_lixo.congelar_projetos()
from estructo_ui import pre_carga
pre_carga.iniciar()
from estructo.modelo import arquivo
from estructo_ui.janela_principal import JanelaPrincipal
from estructo_ui.janelas import criterios_cartoes as cc

DENTRO: list[float] = []
_cont = cc.PainelCartoes._continuar


def _continuar(self, g):
    t = time.perf_counter()
    _cont(self, g)
    DENTRO.append((time.perf_counter() - t) * 1000)


cc.PainelCartoes._continuar = _continuar


def bombear(ms):
    fim = time.perf_counter() + ms / 1000
    while time.perf_counter() < fim:
        app.processEvents(QEventLoop.ProcessEventsFlag.AllEvents, 5)
        app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        time.sleep(0.002)


def _exec(self, *_a):
    """Mostra a janela, espera 1,5 s parada e depois rola página a página até o fim (uma página a cada 80 ms, até
    não faltar cartão), marcando as voltas da tela o tempo todo."""
    self.show()
    marcas = [time.perf_counter()]
    pulso = QTimer(self)
    pulso.setInterval(0)
    pulso.timeout.connect(lambda: marcas.append(time.perf_counter()))
    pulso.start()
    painel = getattr(self, "cartoes", None)
    perfil = cProfile.Profile() if os.environ.get("PERFIL") else None
    if perfil:
        perfil.enable()
    inicio = time.perf_counter()
    while time.perf_counter() - inicio < 1.5:
        app.processEvents(QEventLoop.ProcessEventsFlag.AllEvents, 5)
    if os.environ.get("TUDO") and painel is not None:     # só a rolagem, com todos os cartões já montados
        painel.completar()
        t0 = time.perf_counter()
        while time.perf_counter() - t0 < 1.0:
            app.processEvents(QEventLoop.ProcessEventsFlag.AllEvents, 5)
    parada = len(marcas)
    montados_parada = len(painel._linhas) if painel is not None else 0
    barra = painel.verticalScrollBar() if painel is not None else None
    proxima = time.perf_counter()
    while barra is not None and time.perf_counter() - inicio < 30:
        app.processEvents(QEventLoop.ProcessEventsFlag.AllEvents, 5)
        if time.perf_counter() >= proxima:
            if barra.value() >= barra.maximum() and not painel._pendentes:
                break
            barra.setValue(barra.value() + barra.pageStep())
            proxima = time.perf_counter() + 0.08
    pulso.stop()
    if os.environ.get("DEPURAR") and painel is not None:
        print('  fim:', barra.value(), barra.maximum(), len(painel._pendentes), painel._agendado, painel._pintado)
    if perfil:
        perfil.disable()
        pstats.Stats(perfil).sort_stats("tottime").print_stats(20)
    gaps_parada = sorted(((b - a) * 1000 for a, b in zip(marcas[:parada], marcas[1:parada])), reverse=True)
    gaps_rolando = sorted(((b - a) * 1000 for a, b in zip(marcas[parada - 1:], marcas[parada:])), reverse=True)
    RES.append((gaps_parada, gaps_rolando, montados_parada, (time.perf_counter() - inicio - 1.5) * 1000))
    self.reject()
    return 0


RES: list = []

if __name__ == "__main__":
    projeto = arquivo.abrir(ARQ)
    janela = JanelaPrincipal()
    janela.resize(1600, 900); janela.show(); app.processEvents()
    janela.definir_projeto(projeto, ARQ)
    ed = projeto.edificios[0]
    alvo = os.environ.get("PAV", "")
    pav = (next((p for p in ed.pavimentos if alvo.upper() in p.nome.upper()), None) if alvo else None) or \
        max(ed.pavimentos, key=lambda p: len(p.vigas) + len(p.lajes))
    janela.configuracoes.setValue("interface/arranjo", "Só planta")
    janela.abrir_modelador(("pavimento", ed.id, pav.id))
    bombear(int(os.environ.get("ESPERA_MS", "12000")))
    QDialog.exec = _exec
    for k in range(N):
        DENTRO.clear()
        janela.registro.executar(IDENT)
        bombear(400)
        parada, rolando, montados, t_rolar = RES[-1]
        dentro = sorted(DENTRO, reverse=True)
        print(f"{k + 1}ª: parada 1,5 s: {montados} linhas montadas, maiores blocos {[round(x) for x in parada[:5]]} ms"
              f" (> 50 ms: {sum(g > 50 for g in parada)}); rolando até o fim ({t_rolar:.0f} ms): maiores blocos "
              f"{[round(x) for x in rolando[:5]]} ms (> 50 ms: {sum(g > 50 for g in rolando)}); {len(DENTRO)} cartões"
              f" aos poucos, dentro do _continuar maiores {[round(x) for x in dentro[:4]]} (soma {sum(DENTRO):.0f})",
              flush=True)
