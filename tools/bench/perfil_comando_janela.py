"""Perfil de UM comando que abre uma janela, dentro da janela principal com a obra aberta no modelador (frente JA,
19/12/2026): o `exec`/`show` da janela vira «mostrar, uma volta de eventos, fechar», medido sem perfilador (P50) e,
com PERFIL=1, um cProfile da última vez (próprio e cumulativo; PERFIL=1a: da 1ª). Complementa `perfil_janela.py` (janela solta), que
não vê o custo de montar a janela sobre a principal (folha de estilos, pai, sinais do projeto).

Uso: xvfb-run -a python perfil_comando_janela.py <raiz> <obra.estr> <id do comando> [n=5]
Variáveis: CLASSE=<modulo:Classe> separa o construtor dessa janela (P50 do `__init__`) do resto; ESPERA_MS (12000) depois de abrir a obra; PAV=<parte do nome> escolhe o pavimento; WIDGETS=1 conta os
widgets vivos e os objetos do gc depois de cada abertura."""
import cProfile, os, pstats, sys, time
RAIZ, ARQ, IDENT = sys.argv[1:4]
N = int(sys.argv[4]) if len(sys.argv) > 4 else 5
sys.path.insert(0, RAIZ); os.chdir(RAIZ)
os.environ.setdefault("ESTRUCTO_SEM_VIGIA", "1")
os.environ.setdefault("ESTRUCTO_PREPARO_FOLHAS", "0")
from PySide6.QtCore import QEvent, QEventLoop
from PySide6.QtWidgets import QApplication, QDialog
app = QApplication.instance() or QApplication([])
from estructo_ui.tema.qt import aplicar_tema
aplicar_tema(app, "claro")
from estructo_ui import prioridade_tela; prioridade_tela.instalar()
from estructo_ui import coleta_lixo
coleta_lixo.instalar(app)
from estructo_ui import pre_carga                 # como o app.py
pre_carga.iniciar()
from estructo.modelo import arquivo
from estructo_ui.janela_principal import JanelaPrincipal


def bombear(ms):
    fim = time.perf_counter() + ms / 1000
    while time.perf_counter() < fim:
        app.processEvents(QEventLoop.ProcessEventsFlag.AllEvents, 5)
        app.sendPostedEvents(None, QEvent.Type.DeferredDelete)     # o processEvents não apaga os do deleteLater
        time.sleep(0.002)


def _exec(self, *_a):
    self.show()
    app.processEvents()
    self.reject()
    return 0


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
    construtor = []
    if os.environ.get("CLASSE"):                   # JA.15: quanto do tempo é o construtor da janela
        import importlib
        mod, cls = os.environ["CLASSE"].split(":")
        C = getattr(importlib.import_module(mod), cls)
        init0 = C.__init__

        def init_medido(self, *a, **k):
            t0 = time.perf_counter()
            init0(self, *a, **k)
            construtor.append((time.perf_counter() - t0) * 1000)
        C.__init__ = init_medido
    tempos = []
    for k in range(N):
        k_perfil = 0 if os.environ.get("PERFIL") == "1a" else N - 1    # JA.19: PERFIL=1a perfila a 1ª abertura
        perfil = cProfile.Profile() if os.environ.get("PERFIL") and k == k_perfil else None
        t = time.perf_counter()
        if perfil:
            perfil.enable()
        janela.registro.executar(IDENT)
        if perfil:
            perfil.disable()
            perfil_feito = perfil
        tempos.append((time.perf_counter() - t) * 1000)
        bombear(400)
        if os.environ.get("WIDGETS"):              # quantos widgets vivos depois de cada abertura (vazamento)
            import gc
            print(f"  {k + 1}ª: {len(app.allWidgets())} widgets, {len(gc.get_objects())} objetos no gc")
    tempos_ord = sorted(tempos)
    print(f"{IDENT}: P50 {tempos_ord[len(tempos) // 2]:.0f} ms (1ª {tempos[0]:.0f}; todas {[round(x) for x in tempos]})")
    if construtor:
        print(f"  construtor {os.environ['CLASSE']}: P50 {sorted(construtor)[len(construtor) // 2]:.0f} ms "
              f"(todas {[round(x) for x in construtor]})")
    if os.environ.get("PERFIL"):
        st = pstats.Stats(perfil_feito)
        st.sort_stats("tottime").print_stats(25)
        st.sort_stats("cumulative").print_stats(45)
