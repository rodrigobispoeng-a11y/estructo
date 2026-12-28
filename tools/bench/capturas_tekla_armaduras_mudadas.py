"""Capturas da TK.4c sem o Tekla: a lista do «Atualizar pelo Tekla» com armaduras mudadas, a janela de envio e o detalhe antes e depois.

    QT_QPA_PLATFORM=xcb xvfb-run -s "-screen 0 1920x1080x24" python tools/bench/capturas_tekla_armaduras_mudadas.py PASTA
"""
import copy
import sys
from collections import Counter
from pathlib import Path

RAIZ = Path(__file__).parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]

from PySide6.QtWidgets import QApplication                              # noqa: E402


def main(pasta):
    pasta.mkdir(parents=True, exist_ok=True)
    app = QApplication([])
    from estructo.modelo import arquivo, comandos
    from estructo.tekla.atualizar import planejar
    from estructo_ui import comandos_tekla
    from estructo_ui.janelas.consultas import JanelaResultadoConsulta
    from estructo_ui.janelas.tekla import DialogoTekla
    from estructo_ui.tema.qt import aplicar_tema
    from test_tekla_armaduras_volta import _bitola, _enviado, _espacar, _id, _rebars
    aplicar_tema(app, "claro")
    e = arquivo.abrir(RAIZ / "exemplos" / "Edificio-exemplo-completo.estr").edificios[0]
    e.documentos = [d for d in e.documentos if d.nome.split(" Lance")[0] in ("S3", "B3", "P2")]
    _armaduras, lido = _enviado(e)
    _bitola(_rebars(lido, _id(e, "S3"), "N1"), "16")
    _espacar(_rebars(lido, _id(e, "S3"), "N2")[0], 200.0)
    _bitola(_rebars(lido, _id(e, "P2"), "N5"), "12.5")
    _bitola(_rebars(lido, _id(e, "P2"), "N2"), "6.3")
    for r in _rebars(lido, _id(e, "B3"), "N2"):
        lido["armaduras"].remove(r)

    def foto(w, nome):
        w.show()
        for _ in range(60):
            app.processEvents()
        w.grab().save(str(pasta / f"tk-4c-{nome}.png"))
    plano = planejar(e, lido)
    foto(JanelaResultadoConsulta(f"Atualizar pelo Tekla: {e.nome}", plano.linhas, comandos_tekla.NOTA_ATUALIZAR, confirmar="Aplicar"), "lista")

    class Ponte:
        @staticmethod
        def estado():
            return {"ligado": True, "versao": "2025", "modelo": "EST-TEKLA-01.db1", "pecas": len(lido["pecas"]), "elementos": Counter(
                p["id"].split(":")[0] for p in lido["pecas"])}
    d = DialogoTekla("enviar", Ponte, e)
    d.verificar()
    foto(d, "janela-enviar")

    from estructo_ui.desenho2d.documento_vista import VistaDocumento
    antes = copy.deepcopy(e.documentos)
    comandos.aplicar(e, plano.diferenca)
    for quando, documentos in (("antes", antes), ("depois", e.documentos)):
        for nome in ("S3", "P2"):
            v = VistaDocumento(next(x for x in documentos if x.nome.split(" Lance")[0] == nome))
            v.resize(1500, 1000)
            v.show()
            app.processEvents()
            v.enquadrar()
            foto(v, f"{nome.lower()}-{quando}")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
