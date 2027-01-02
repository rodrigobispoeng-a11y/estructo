"""Capturas da MET.37e: a biblioteca de ligações e a vista 3D antes e depois dos cliques no banzo, no montante e na diagonal do mesmo nó.

QT_QPA_PLATFORM=offscreen python tools/bench/capturar_met37e.py PASTA [no-banzo-u-abas]

Com o segundo, a variação da MET.37f, com as chapas no alinhamento das abas."""
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]


def main(pasta: Path, modelo: str = "no-banzo-u") -> None:
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from estructo.modelo import comandos as cm
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista_trabalho.janela import JanelaVistaTrabalho
    from tests.test_chapa_de_no_no_banzo_u_met37e import _so_uma
    from tests.test_ligar_por_cliques_met36 import enter
    aplicar_tema(app)
    pasta.mkdir(parents=True, exist_ok=True)
    p, e, b = _so_uma()
    h = cm.Historico(p)
    v = JanelaVistaTrabalho(p, e, lambda dif: h.executar(dif) or True)
    v.resize(1600, 900)
    v.show()
    v.abrir_3d()
    v.abrir_categorias()
    q = v.quadro_3d
    q.olhar(250, 28)
    q.grab()
    q._ajustar = False
    q.camera.alvo, q.camera.escala = (1.7, 0.0, b["BS1"].inicio[2] + 0.02), 420.0
    v.usar(modelo)
    for k in ("BS1", "M2", "D2"):
        v._peca_clicada(b[k].id, False)
    app.processEvents()
    v.grab().save(str(pasta / "1-cliques.png"))
    enter(v)
    v.definir_selecao(())
    app.processEvents()
    v.grab().save(str(pasta / "2-chapa-criada.png"))


if __name__ == "__main__":
    main(Path(sys.argv[1]), *sys.argv[2:3])
