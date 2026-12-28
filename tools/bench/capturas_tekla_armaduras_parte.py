"""Capturas da TK.4e e da TK.4f sem o Tekla: a lista do «Atualizar pelo Tekla» e os detalhes antes e depois (só parte das barras, limites das faixas,
barras novas na laje; na TK.4f, as do cálculo mudadas na planta da laje e as inclinadas).

    QT_QPA_PLATFORM=xcb xvfb-run -s "-screen 0 1920x1080x24" python tools/bench/capturas_tekla_armaduras_parte.py PASTA [caso …]
"""
import copy
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_SCALE_FACTOR", "2")
RAIZ = Path(__file__).parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]

from PySide6.QtWidgets import QApplication                              # noqa: E402


def _exemplo(nome):
    from estructo.modelo import arquivo
    from test_tekla_armaduras_volta import _enviado
    e = arquivo.abrir(RAIZ / "exemplos" / "Edificio-exemplo-completo.estr").edificios[0]
    e.documentos = [d for d in e.documentos if d.nome.split(" Lance")[0] == nome]
    return e, _enviado(e)[1]


def _viga():
    from estructo.aplicacoes import detalhar as dt
    from estructo.modelo import comandos
    from test_fatia_viga_grelha import caso
    from test_tekla_armaduras_volta import _enviado
    projeto, v, _t, _v = caso(q=45.0)
    comandos.aplicar(v, dt.detalhar(projeto, v, ("vigas",)).diferenca)
    return v, _enviado(v)[1]


def sapata():
    from test_tekla_armaduras_parte import _partir
    from test_tekla_armaduras_volta import _id, _rebars
    e, lido = _exemplo("S3")
    _partir(lido, _rebars(lido, _id(e, "S3"), "N1"), range(4, 7), bitola="16")
    return e, lido, "S3"


def pilar():
    from test_tekla_armaduras_parte import _lance
    e, lido = _exemplo("P2")
    for r in _lance(e, lido, "P2", 1, "N2", "N3"):
        r.update(bitola="6.3", aco="CA-50")
    return e, lido, "P2"


def viga():
    from test_tekla_armaduras_forma import _barras
    from test_tekla_armaduras_parte import _partir
    v, lido = _viga()
    _partir(lido, _barras(lido, "N4"), range(9, 19), bitola="8")
    _partir(lido, _barras(lido, "N3"), range(2), bitola="20")
    _partir(lido, _barras(lido, "N1"), range(2), bitola="20")
    return v, lido, "V1"


def limite():
    from test_tekla_armaduras_forma import _barras
    from test_tekla_armaduras_parte import _limite
    v, lido = _viga()
    _limite(_barras(lido, "N4")[0])
    return v, lido, "V1"


def _laje(qual):
    from test_tekla_armaduras_parte import _na_laje, laje_enviada
    e, lido = laje_enviada()
    _na_laje(lido, [[[1500 + 150 * k, 600, 2935], [1500 + 150 * k, 2400, 2935]] for k in range(9)])
    _na_laje(lido, [[[4000, 1000 + 200 * k, 2900], [4000, 1000 + 200 * k, 2965], [6000, 1000 + 200 * k, 2965], [6000, 1000 + 200 * k, 2900]] for k in range(5)], "TOPO")
    return e, lido, f"Térreo - Armadura {qual}"


def _da_laje(qual):
    """TK.4f: na positiva, parte das barras com outra bitola, a outra direção com outro espaçamento e um reforço a 45°; na negativa, uma borda com outra
    bitola, outra com barras mais longas e um reforço de canto."""
    from test_tekla_armaduras_parte import _na_laje, laje_enviada
    from test_tekla_faixas_da_laje import _borda, _inclinadas, _positiva, _tirar
    e, lido = laje_enviada()
    if qual == "positiva":
        _tirar(lido, _positiva(lido), range(38, 53), bitola="10")
        r = _positiva(lido, "N2 positiva")
        a, b = r["barras"][0], r["barras"][-1]
        r["barras"] = [[[p[0], p[1] + (b[0][1] - a[0][1]) * k / 18, p[2]] for p in a] for k in range(19)]
        _na_laje(lido, _inclinadas(45, comprimento=1600.0, centro=(3300.0, 1100.0)))
    else:
        _borda(lido, "y1")["bitola"] = "8"
        for b in _borda(lido, "x0")["barras"]:
            dentro = max(p[0] for p in b)
            for p in b:
                p[0] += 300 * (abs(p[0] - dentro) < 1)
        _na_laje(lido, _inclinadas(-45, z=2965.0, dobra=-50.0, n=7, comprimento=1200.0, centro=(5400.0, 1500.0)), "CANTO")
    return e, lido, f"Térreo - Armadura {qual}"


CASOS = {"laje": lambda: _laje("positiva"), "laje-negativa": lambda: _laje("negativa"), "sapata": sapata, "pilar": pilar, "viga": viga, "limite": limite,
         "laje-calculo": lambda: _da_laje("positiva"), "laje-calculo-negativa": lambda: _da_laje("negativa")}
DA_TK_4F = ("laje-calculo", "laje-calculo-negativa")


def main(pasta, casos):
    pasta.mkdir(parents=True, exist_ok=True)
    app = QApplication([])
    from estructo.modelo import comandos
    from estructo.tekla.atualizar import planejar
    from estructo_ui import comandos_tekla
    from estructo_ui.desenho2d.documento_vista import VistaDocumento
    from estructo_ui.janelas.consultas import JanelaResultadoConsulta
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app, "claro")

    def foto(w, nome):
        w.show()
        for _ in range(60):
            app.processEvents()
        w.grab().save(str(pasta / f"tk-4{'f' if nome.startswith(DA_TK_4F) else 'e'}-{nome}.png"))

    def detalhe(documentos, nome, arq):
        v = VistaDocumento(next(x for x in documentos if x.nome.split(" Lance")[0] == nome))
        v.resize(1100, 760)
        v.show()
        app.processEvents()
        v.enquadrar()
        foto(v, arq)
    for caso in casos or CASOS:
        e, lido, nome = CASOS[caso]()
        plano = planejar(e, lido)
        foto(JanelaResultadoConsulta(f"Atualizar pelo Tekla: {e.nome}", plano.linhas, comandos_tekla.NOTA_ATUALIZAR, confirmar="Aplicar"), f"{caso}-lista")
        antes = copy.deepcopy(e.documentos)
        comandos.aplicar(e, plano.diferenca)
        detalhe(antes, nome, f"{caso}-antes")
        detalhe(e.documentos, nome, f"{caso}-depois")


if __name__ == "__main__":
    main(Path(sys.argv[1]), sys.argv[2:])
