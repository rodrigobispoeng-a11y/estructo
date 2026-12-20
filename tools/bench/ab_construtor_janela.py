"""A/B alternado no mesmo processo do construtor de UMA janela (frente JA, 20/12/2026): duas versões da mesma classe
(ex.: a da main copiada para um módulo à parte com `git show origin/main:<arquivo> > <pacote>/<nome>_antes.py`),
montadas sobre a janela principal com a obra aberta (mesma folha de estilos e pai do uso real), uma de cada vez,
N vezes cada. Mede o construtor e «construtor + show + 1ª volta de eventos» (P50), sem perfilador, com a coleta de
lixo como o app.py. Com PERFIL=1, um cProfile (próprio e cumulativo) de mais uma montagem da versão B. A e B podem
ser a mesma classe (só medir).

Uso: xvfb-run -a -s "-screen 0 1920x1080x24" python ab_construtor_janela.py <raiz> <obra.estr> <modA:Classe>
         <modB:Classe> "<expressão com C, p, ed, pai>" [n=9]"""
import importlib, os, sys, time  # noqa: E401
RAIZ, ARQ, ALVO_A, ALVO_B, EXPR = sys.argv[1:6]
N = int(sys.argv[6]) if len(sys.argv) > 6 else 9
sys.path.insert(0, RAIZ); os.chdir(RAIZ)
os.environ.setdefault("ESTRUCTO_SEM_VIGIA", "1")
os.environ.setdefault("ESTRUCTO_PREPARO_FOLHAS", "0")
from PySide6.QtCore import QEvent, QEventLoop
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from estructo_ui.tema.qt import aplicar_tema
aplicar_tema(app, "claro")
from estructo_ui import prioridade_tela; prioridade_tela.instalar()
from estructo_ui import coleta_lixo
coleta_lixo.instalar(app)
from estructo.modelo import arquivo
from estructo_ui.janela_principal import JanelaPrincipal


def bombear(ms):
    fim = time.perf_counter() + ms / 1000
    while time.perf_counter() < fim:
        app.processEvents(QEventLoop.ProcessEventsFlag.AllEvents, 5)
        app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        time.sleep(0.002)


def classe(alvo):
    mod, cls = alvo.split(":")
    return getattr(importlib.import_module(mod), cls)


if __name__ == "__main__":
    p = arquivo.abrir(ARQ); ed = p.edificios[0]
    pai = JanelaPrincipal(); pai.resize(1600, 900); pai.show(); app.processEvents()
    pai.definir_projeto(p, ARQ); bombear(3000)
    coleta_lixo.congelar_projetos()
    versoes = {"A": classe(ALVO_A), "B": classe(ALVO_B)}
    tempos = {k: ([], []) for k in versoes}
    for i in range(N + 1):                      # a 1ª volta aquece (imports, caches) e não conta
        for k in (("A", "B") if i % 2 else ("B", "A")):
            C = versoes[k]
            t = time.perf_counter(); j = eval(EXPR); t1 = time.perf_counter()
            j.show(); app.processEvents(); t2 = time.perf_counter()
            if i:
                tempos[k][0].append((t1 - t) * 1000); tempos[k][1].append((t2 - t) * 1000)
            j.hide(); j.deleteLater(); bombear(300)
    if os.environ.get("PERFIL"):
        import cProfile, pstats
        C = versoes["B"]; perfil = cProfile.Profile(); perfil.enable(); j = eval(EXPR); perfil.disable()
        st = pstats.Stats(perfil); st.sort_stats("tottime").print_stats(20); st.sort_stats("cumulative").print_stats(40)
    med = lambda v: sorted(v)[len(v) // 2]
    for k, alvo in (("A", ALVO_A), ("B", ALVO_B)):
        c, m = tempos[k]
        print(f"{k} {alvo}: construtor P50 {med(c):.0f} ms | com show e 1ª volta P50 {med(m):.0f} ms "
              f"(construtor {[round(x) for x in c]})")
    os._exit(0)
