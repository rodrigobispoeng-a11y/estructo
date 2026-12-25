"""Capturas da MET.25b (resistência e símbolo das soldas dos conjuntos): python tools/bench/capturar_met25b.py <pasta>."""
from __future__ import annotations

import math
import os
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests"), str(RAIZ / "tools" / "bench")]


def montar():
    """O galpão dos testes, com os pilares girados e as ligações feitas pelas macros."""
    from test_macros_de_ligacao_met28 import fazer, galpao

    from estructo.modelo import ligacoes_modelo as lgm
    from estructo.modelo.elementos import CargaAplicada
    g = galpao()
    for v in (v for pav in g.e.pavimentos for v in pav.vigas):
        v.cargas.append(CargaAplicada(valor=20.0))           # kN/m
    for q in g.e.pilares:
        q.angulo = math.pi / 2
    for tipo, pecas in ((lgm.BASE, (g.p1,)), (lgm.BASE, (g.p2,)), (lgm.TOPO, (g.v1, g.p1)), (lgm.VIGA_SOLDADA, (g.v1, g.p3)),
                        (lgm.NO, (g.d1, g.p1)), (lgm.ENRIJECEDORES, (g.p2,))):
        fazer(g, tipo, *pecas)
    return g


def capturar(pasta: Path) -> None:
    from capturar_pre11d import png
    from PySide6.QtWidgets import QApplication

    from estructo.desenho import etapas_detalhamento as ed
    from estructo.desenho import gerar_folhas as gf
    from estructo.desenho import saida_folha
    from estructo.modelo import comandos as cm
    from estructo_ui.janelas.pecas_soldadas import JanelaPecasEConjuntos
    from estructo_ui.tema.qt import aplicar_tema
    app = QApplication.instance() or QApplication([])
    aplicar_tema(app)
    pasta.mkdir(parents=True, exist_ok=True)
    g = montar()
    p, e = g.projeto, g.e
    j = JanelaPecasEConjuntos(p, e, lambda d: False)
    j.abas.setCurrentIndex(1)
    assert j.verificar(), j.nota.text()
    linha = next(r for r in range(j.tabela.rowCount()) if j.tabela.item(r, 0).text().startswith("SV") and "%" in j.tabela.item(r, 5).text())
    j.tabela.selectRow(linha)
    j.show()
    for _ in range(8):
        app.processEvents()
    j.grab().save(str(pasta / "met25b-1-resistencia.png"))
    cm.aplicar(e, ed.estrutura_metalica(p, e).diferenca)
    r = gf.gerar(e, (gf.METALICAS,), None, p.criterios_pranchas)
    e.folhas += r.novas
    cm.aplicar(e, r.diferenca)
    tmp = Path(tempfile.mkdtemp()) / "f.pdf"
    for k, f in enumerate(e.folhas, 1):
        saida_folha.exportar_pdf(p, e, f, tmp, p.criterios_pranchas)
        print(k, f.titulo, f.formato)
        if "conjuntos" not in f.titulo:
            continue
        png(tmp, pasta / f"met25b-folha-{k:02d}.png", 200)


if __name__ == "__main__":
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    capturar(Path(sys.argv[1]))
