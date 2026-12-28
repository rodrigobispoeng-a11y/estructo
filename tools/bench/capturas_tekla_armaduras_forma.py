"""Capturas da TK.4d sem o Tekla: a lista do «Atualizar pelo Tekla» e os detalhes antes e depois (forma, faixas e armadura feita lá).

    QT_QPA_PLATFORM=xcb xvfb-run -s "-screen 0 1920x1080x24" python tools/bench/capturas_tekla_armaduras_forma.py PASTA
"""
import copy
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_SCALE_FACTOR", "2")
RAIZ = Path(__file__).parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]

from PySide6.QtWidgets import QApplication                              # noqa: E402


def main(pasta):
    pasta.mkdir(parents=True, exist_ok=True)
    app = QApplication([])
    from estructo.aplicacoes import detalhar as dt
    from estructo.modelo import arquivo, comandos
    from estructo.tekla.atualizar import planejar
    from estructo_ui import comandos_tekla
    from estructo_ui.desenho2d.documento_vista import VistaDocumento
    from estructo_ui.janelas.consultas import JanelaResultadoConsulta
    from estructo_ui.tema.qt import aplicar_tema
    from test_fatia_viga_grelha import caso
    from test_tekla_armaduras_forma import _abas, _barras, _cantos, _mudar, _nova, _refazer
    from test_tekla_armaduras_volta import _enviado, _id, _rebars
    aplicar_tema(app, "claro")

    def foto(w, nome):
        w.show()
        for _ in range(60):
            app.processEvents()
        w.grab().save(str(pasta / f"tk-4d-{nome}.png"))

    def detalhes(documentos, nomes, quando):
        for nome in nomes:
            v = VistaDocumento(next(x for x in documentos if x.nome.split(" Lance")[0] == nome))
            v.resize(1100, 760)
            v.show()
            app.processEvents()
            v.enquadrar()
            foto(v, f"{nome.lower()}-{quando}")

    def rodada(e, lido, nomes, lista=""):
        plano = planejar(e, lido)
        if lista:
            foto(JanelaResultadoConsulta(f"Atualizar pelo Tekla: {e.nome}", plano.linhas, comandos_tekla.NOTA_ATUALIZAR, confirmar="Aplicar"), lista)
        antes = copy.deepcopy(e.documentos)
        comandos.aplicar(e, plano.diferenca)
        detalhes(antes, nomes, "antes")
        detalhes(e.documentos, nomes, "depois")

    e = arquivo.abrir(RAIZ / "exemplos" / "Edificio-exemplo-completo.estr").edificios[0]
    e.documentos = [d for d in e.documentos if d.nome.split(" Lance")[0] in ("S3", "P2")]
    lido = _enviado(e)[1]
    _mudar(_rebars(lido, _id(e, "S3"), "N1"), _abas)
    (m,) = _rebars(lido, _id(e, "S3"), "N2")
    _nova(lido, m, _cantos(m))
    for r in _rebars(lido, _id(e, "P2"), "N2", "N3"):
        z = [b[0][2] for b in r["barras"]]
        if max(z) - min(z) > 2000.0:
            _refazer(r, 2, min(z), max(z), 100.0)
    rodada(e, lido, ("S3",), "lista")
    projeto, v, _t, _v = caso(q=45.0)
    comandos.aplicar(v, dt.detalhar(projeto, v, ("vigas",)).diferenca)
    lido = _enviado(v)[1]
    _refazer(_barras(lido, "N4")[0], 0, 1300.0, 3700.0, 200.0)

    def cresce(b):
        k = max((0, -1), key=lambda j: b[j][2])
        b[k][0] += 250.0 if b[k][0] < 2500.0 else -250.0
        return b
    _mudar(_barras(lido, "N1"), cresce)
    rodada(v, lido, ("V1",))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
