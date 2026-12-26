"""Capturas da TK.6 sem o Tekla: a janela de envio e a da atualização com o pedido da IA.

    QT_QPA_PLATFORM=xcb xvfb-run -s "-screen 0 1920x1080x24" python tools/bench/capturas_tekla_ia.py PASTA
"""
import sys
from collections import Counter
from pathlib import Path

RAIZ = Path(__file__).parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]

from PySide6.QtWidgets import QApplication                              # noqa: E402


def main(pasta):
    pasta.mkdir(parents=True, exist_ok=True)
    app = QApplication([])
    from estructo.modelo import arquivo
    from estructo.tekla.enviar import edificio_para_tekla
    from estructo.tekla.pedido_ia import PedidoIA
    from estructo_ui.janelas.tekla import DialogoTekla
    from estructo_ui.mcp_sessao import CLIENTE_HTTP
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app, "claro")
    e = arquivo.abrir(RAIZ / "exemplos" / "Edificio-exemplo-completo.estr").edificios[0]
    pecas = edificio_para_tekla(e)["pecas"]

    class Ponte:
        @staticmethod
        def estado():
            return {"ligado": True, "versao": "2025", "modelo": "EST-TEKLA-01.db1", "pecas": len(pecas),
                    "elementos": Counter(p["id"].split(":")[0] for p in pecas)}
    for modo in ("enviar", "atualizar"):
        d = DialogoTekla(modo, Ponte, e)
        d.pedido_da_ia(PedidoIA(CLIENTE_HTTP, armaduras=True))
        d.verificar()
        d.show()
        for _ in range(60):
            app.processEvents()
        d.grab().save(str(pasta / f"tk-6-janela-{modo}.png"))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
