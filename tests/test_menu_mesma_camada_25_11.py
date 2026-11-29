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

# D-376: oráculos e armaduras com os esforços das vigas pela grelha (critério «Grelha do pavimento»)
pytestmark = pytest.mark.usefixtures("vigas_pela_grelha")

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
    # misturados: o menu do ferro clicado sozinho (longitudinal na viga: sem «Adicionar à faixa», pedido de 23h21)
    assert _menu(vista, [n[2], n[4]], n[2]) == ["Duplicar", "Apagar"]     # negativo com positivo
    assert _menu(vista, [n[4], n[5]], n[4]) == ["Duplicar", "Apagar"]     # positivo com estribo
    assert _menu(vista, [n[4], n[5]], n[5]) == UM                         # o estribo clicado
    from estructo.desenho import comandos_documento as cd
    t = fd.nova("Juntar ferros")
    with pytest.raises(cd.ComandoRecusado, match="mesma categoria"):            # estribo não junta com positivo
        t.com_selecao(vista.doc, [n[4], n[5]])
    assert not t.terminou


def test_barra_longitudinal_nao_vai_para_a_faixa_na_viga(vista):
    """Pedido de 24/11/2026 23h21: «ferros longitudinais não podem ser adicionados à faixa no editor de vigas nem de
    pilares; apenas estribos e grampos». N2 (longitudinal): sem «Adicionar à faixa» no menu, e o comando recusa; N5
    (estribo): continua com a opção."""
    from estructo.desenho import comandos_documento as cd
    n = _ids(vista)
    assert _menu(vista, [n[2]], n[2]) == ["Duplicar", "Apagar"]
    assert _menu(vista, [n[5]], n[5]) == UM
    assert not cd.aceita_faixa(vista.doc, next(o for o in vista.doc.objetos if o.id == n[2]))
    vazia = cd.objetos_da_faixa_vazia((0.8, -2.0), (4.2, -2.0), vista.doc.escala, 221, como_estribos=True)
    vista.doc.objetos += vazia
    with pytest.raises(cd.ComandoRecusado, match="do dimensionamento"):
        cd.atribuir_faixa(vista.doc, n[2], vazia[0].id)
    t = fd.nova("Faixa")
    t.clicar(vista.doc, [n[4]], (0.8, -2.2))
    with pytest.raises(cd.ComandoRecusado, match="do dimensionamento"):
        t.clicar(vista.doc, [n[4]], (4.2, -2.2))


def test_ferro_criado_no_editor_vai_para_a_faixa(vista):
    """Pedido de 24/11/2026 23h22: «isso não impede que um ferro criado nesse editor possa ser adicionado à faixa; os
    ferros longitudinais gerados no dimensionamento não podem». Um ferro reto desenhado no editor da V1 tem a opção."""
    from estructo.desenho import comandos_documento as cd
    nivel = cd.nivel_do_usuario(vista.doc) or next(o.nivel for o in vista.doc.objetos if o.ferro is not None)
    t = fd.nova("Ferro reto", nivel=nivel)
    t.clicar(vista.doc, [], (0.8, -3.0))
    dif = t.clicar(vista.doc, [], (4.2, -3.0)) or t.concluir(vista.doc)
    vista.executar(dif)
    novo = dif.criados[0].objeto
    assert novo.ferro is not None and cd.aceita_faixa(vista.doc, novo)
    assert "Adicionar à faixa" in _menu(vista, [novo.id], novo.id)
