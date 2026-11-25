"""Menu do botão direito com dois ferros só para ferros da mesma camada (pedido do Eng. Rodrigo, 24/11/2026 23h11).

«Isso só deve ser válido se forem ferros de uma mesma camada (negativos e positivos); não deve ser possível juntar,
agrupar etc. ferro positivo com negativo ou ferro longitudinal com estribo.»

Caso real: viga V1 calculada de `test_juntar_ferros` (N1 ø16 e N2 ø10 em cima, N3 e N4 ø16 embaixo, N5 estribo, cujo
croqui na viga vem com uso «longitudinal»). N2 + N1 (dois negativos): menu de dois ferros. N2 + N4 (negativo com
positivo) e N4 + N5 (positivo com estribo): só o menu do ferro clicado, sozinho; Juntar com a seleção misturada não
conclui.
"""
from __future__ import annotations

import pytest

from estructo.desenho import ferramentas_documento as fd

DOIS = ["Duplicar", "Juntar", "Agrupar", "Apagar"]
UM = ["Duplicar", "Apagar", "Adicionar à faixa"]


@pytest.fixture
def vista(qtbot):
    from estructo_ui.desenho2d.documento_vista import VistaDocumento
    from estructo_ui.janela_principal import JanelaPrincipal

    from test_juntar_ferros import caso
    proj, ed, _ter, _v = caso(q=20.0)
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.definir_projeto(proj)
    j.detalhar_elementos(("vigas",))
    doc = next(d for d in ed.documentos if d.tipo == "armadura_viga")
    v = VistaDocumento(doc)
    qtbot.addWidget(v)
    return v


def _ids(v):
    por_marca = {}
    for o in v.doc.objetos:
        if o.ferro is not None:
            por_marca.setdefault(o.ferro.marca, o.id)
    return por_marca


def _menu(v, sel, clicado):
    v.selecionar(sel)
    return [t for t, _a in v.acoes_de_contexto(clicado)]


def test_so_a_mesma_camada_no_menu_de_dois(vista):
    n = _ids(vista)
    assert _menu(vista, [n[2], n[1]], n[2]) == DOIS                       # negativo com negativo
    assert _menu(vista, [n[2], n[4]], n[2]) == UM                         # negativo com positivo
    assert _menu(vista, [n[4], n[5]], n[4]) == UM                         # positivo com estribo
    from estructo.desenho import comandos_documento as cd
    t = fd.nova("Juntar ferros")
    with pytest.raises(cd.ComandoRecusado, match="mesma categoria"):            # estribo não junta com positivo
        t.com_selecao(vista.doc, [n[4], n[5]])
    assert not t.terminou
