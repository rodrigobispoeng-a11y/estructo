"""Capturas da MET.25g (chapa de reforço e enrijecedor diagonal na alma do pilar) depois do processamento global: python tools/bench/capturar_met25g.py <pasta>."""
from __future__ import annotations

import os
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests"), str(RAIZ / "tools" / "bench")]


def montar():
    """Quatro pilares com a mesma viga em balanço: a alma sozinha, com chapas de reforço dos dois lados, com chapa de um lado só e com o par diagonal."""
    from test_alma_do_pilar_met25f import _limpo, _pilar, _viga
    from test_reforco_da_alma_met25g import _chapas, _diagonais
    from test_soldas_do_modelo_met25b import _ret, _soldar

    from estructo.modelo import pecas_soldadas as ps
    g = _limpo()
    for k in range(4):
        x = 6.0 * k
        a = _pilar(g, f"P{k + 1}", x, 0.0, 6.0)
        v = _viga(g, f"V{k + 1}", (x, 0.0, 3.5), (x + 2.0, 0.0, 3.5), 62.0)
        _soldar(g, a.id, v.id, tipo=ps.TOTAL)
        antes = len(g.e.chapas_metalicas)
        if k == 1:
            _chapas(g, a, t=12.5)
        elif k == 2:
            _chapas(g, a, (1,))
        elif k == 3:
            _diagonais(g, a, t=16.0, perna=10.0)
            for lado in (1, -1):                      # os enrijecedores nas mesas da viga
                for z in (3.5 - 0.15015, 3.5 + 0.15015):
                    c = _ret(f"E{len(g.e.chapas_metalicas)}", (0.0, lado * 0.06025, z), (0.0, 1.0, 0.0), (1.0, 0.0, 0.0), 0.110, 0.2246, 9.5)
                    g.e.chapas_metalicas.append(c)
                    _soldar(g, a.id, c.id, perna=6.0, lados=ps.CONTORNO)
        for c in g.e.chapas_metalicas[antes:]:
            c.nome = f"{c.nome}-P{k + 1}"
            c.origem = (c.origem[0] + x, *c.origem[1:])
    return g


def das_soldas(pasta: Path) -> None:
    """A conta do enrijecedor na aba «Soldas» de «Peças e conjuntos»."""
    from PySide6.QtWidgets import QApplication

    from estructo_ui.janelas.pecas_soldadas import JanelaPecasEConjuntos
    app = QApplication.instance()
    g = montar()
    j = JanelaPecasEConjuntos(g.projeto, g.e, lambda d: False)
    j.resize(1300, 900)
    j.abas.setCurrentIndex(1)
    assert j.verificar(), j.nota.text()
    j.tabela.selectRow(j.tabela.rowCount() - 1)
    j.show()
    for _ in range(8):
        app.processEvents()
    j.grab().save(str(pasta / "met25g-soldas.png"))


if __name__ == "__main__":
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    import capturar_met25f
    capturar_met25f.montar = montar
    capturar_met25f.capturar(Path(sys.argv[1]), "met25g")
    das_soldas(Path(sys.argv[1]))
