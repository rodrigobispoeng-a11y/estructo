"""Abrir Ferramentas › Blocos de detalhes várias vezes (frente JA, JA.25, 20/12/2026): o tempo do construtor da
`JanelaDetalhesTipicos`, do show até a 1ª pintura e o total, da 1ª abertura e das seguintes, como no app (coleta de
lixo do `coleta_lixo` instalada e projetos congelados). Com PERFIL=1, o perfil da última abertura só na linha da tela
(cProfile do 3.13 pega todas as linhas: aqui não há outras).

Uso: QT_QPA_PLATFORM=xcb xvfb-run -a python medir_blocos_detalhes.py <raiz> <biblioteca.json> [n=6]"""
import os, sys, tempfile, time  # noqa: E401
RAIZ = sys.argv[1]
ARQ = sys.argv[2]
N = int(sys.argv[3]) if len(sys.argv) > 3 else 6
sys.path.insert(0, RAIZ)
TEMP = tempfile.mkdtemp(prefix="ja25-")
os.environ["ESTRUCTO_MEMORIA_LANCES"] = os.path.join(TEMP, "memoria-lances")

from PySide6.QtCore import QEvent, QObject, QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402


class _Pintura(QObject):
    """Anota a hora da 1ª pintura da janela."""
    def __init__(self, pintou: list) -> None:
        super().__init__()
        self.pintou = pintou

    def eventFilter(self, alvo, evento) -> bool:
        if evento.type() == QEvent.Type.Paint and not self.pintou:
            self.pintou.append(time.perf_counter())
        return False


def main() -> None:
    app = QApplication([])
    from estructo_ui import coleta_lixo
    coleta_lixo.instalar(app)
    coleta_lixo.congelar_projetos()
    from estructo.desenho import detalhes_tipicos as dt
    from estructo_ui.janelas.detalhes_tipicos import JanelaDetalhesTipicos
    dt.abrir(ARQ)                                    # a leitura do JA.22 na partida (e a cópia seguinte do JA.23)
    for _ in range(200):
        app.processEvents()
        time.sleep(0.02)
    perfil = None
    for i in range(N):
        if os.environ.get("PERFIL") == "1" and i == N - 1:
            import cProfile
            perfil = cProfile.Profile()
            perfil.enable()
        t0 = time.perf_counter()
        j = JanelaDetalhesTipicos(ARQ, None, pode_inserir=False)
        t1 = time.perf_counter()
        pintou = []
        vigia = _Pintura(pintou)
        j.installEventFilter(vigia)
        j.show()
        while not pintou and time.perf_counter() - t1 < 10:
            app.processEvents()
        t2 = time.perf_counter()
        if perfil is not None:
            perfil.disable()
        print(f"{i + 1}ª abertura: construtor {(t1 - t0) * 1000:.0f} ms, até a pintura {(t2 - t1) * 1000:.0f} ms, "
              f"total {(t2 - t0) * 1000:.0f} ms", flush=True)
        j.close()
        j.deleteLater()
        app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        fim = time.perf_counter() + 2.0                # a linha de fundo do JA.23 prepara a cópia seguinte
        while time.perf_counter() < fim:
            app.processEvents()
            time.sleep(0.01)
    if perfil is not None:
        import pstats
        pstats.Stats(perfil).sort_stats(os.environ.get("ORDEM", "tottime")).print_stats(35)
    QTimer.singleShot(0, app.quit)


if __name__ == "__main__":
    main()
