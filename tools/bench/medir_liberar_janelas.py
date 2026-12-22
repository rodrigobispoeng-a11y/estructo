"""Tempo da limpeza das janelas fechadas (IU.F22, `JanelaPrincipal._liberar_janelas_fechadas`) depois de cada comando
que abre uma janela, com a obra aberta no modelador (frente JA, 20/12/2026). A limpeza roda no sinal `executado` do
registro, logo depois de a janela fechar: o tempo dela é a «trava» que o usuário sente ao fechar a janela.

Uso: xvfb-run -a python medir_liberar_janelas.py <raiz> <obra.estr> <id1,id2,...> [n=5]
Variáveis: ESPERA_MS (12000) depois de abrir a obra; PAV=<parte do nome> escolhe o pavimento.
Imprime, por comando, o P50 da limpeza e quantas janelas ela apagou; no fim confere que nenhuma janela guardada em
atributo da principal foi apagada."""
import os, sys, time
RAIZ, ARQ, IDS = sys.argv[1:4]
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
coleta_lixo.congelar_projetos()                  # como o app.py (M11)
from estructo_ui import pre_carga                 # como o app.py
pre_carga.iniciar()
from estructo.modelo import arquivo
from estructo_ui import janela_principal as jp

TEMPOS: list[float] = []
_original = jp.JanelaPrincipal._liberar_janelas_fechadas


def _medido(self, *a):
    t = time.perf_counter()
    _original(self, *a)
    TEMPOS.append((time.perf_counter() - t) * 1000)


jp.JanelaPrincipal._liberar_janelas_fechadas = _medido     # antes de criar a janela: o sinal liga o método da classe


def bombear(ms):
    fim = time.perf_counter() + ms / 1000
    while time.perf_counter() < fim:
        app.processEvents(QEventLoop.ProcessEventsFlag.AllEvents, 5)
        app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        time.sleep(0.002)


def _exec(self, *_a):
    self.show()
    app.processEvents()
    self.reject()
    return 0


if __name__ == "__main__":
    projeto = arquivo.abrir(ARQ)
    janela = jp.JanelaPrincipal()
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
    import gc
    print(f"objetos no gc: {len(gc.get_objects())} (congelados {gc.get_freeze_count()})")
    for ident in IDS.split(","):
        TEMPOS.clear()
        apagadas = 0
        for _ in range(N):
            antes = len(janela.findChildren(QDialog))
            janela.registro.executar(ident)
            bombear(300)
            apagadas += antes + 1 - len(janela.findChildren(QDialog))
        ts = sorted(TEMPOS)
        print(f"{ident}: limpeza P50 {ts[len(ts) // 2]:.1f} ms (todas {[round(x, 1) for x in TEMPOS]}); "
              f"janelas soltas ao fim: {len(janela.findChildren(QDialog))}", flush=True)
    vivas = [v for v in vars(janela).values() if isinstance(v, QDialog)]
    import shiboken6
    print("janelas guardadas em atributo ainda válidas:", all(shiboken6.isValid(v) for v in vivas), len(vivas))
