"""G.17c na planta (pedido do Eng. Rodrigo, 05/12/2026): botão «Cotar automaticamente» no grupo Cotas, escolha entre
esta planta e todas, cotas na escala da vista com os critérios de Formas, repetir sem perder a edição e o DXF."""
from __future__ import annotations

from unittest import mock

from PySide6.QtWidgets import QGraphicsSimpleTextItem

from estructo.desenho import cotagem_automatica as ca
from tests.test_cortes_edicao import _janela


def _fechar(janela):
    if janela.vista_principal.vista3d is not None:
        janela.vista_principal.vista3d.fechar()


def test_botao_cota_a_planta_e_repetir_nao_muda_nada(qtbot):
    janela, planta, ed, tipo = _janela(qtbot)
    assert "desenho.cotar_automaticamente" in janela.ribbon.botoes
    assert janela.registro.implementado("desenho.cotar_automaticamente")
    planta.definir_escala(50)
    with mock.patch.object(type(janela), "perguntar_escopo_cotagem", return_value="Esta planta"):
        janela.registro.executar("desenho.cotar_automaticamente")
        autos = [d for d in tipo.desenhos if d.cota_auto]
        assert autos and all(d.tipo == "Cota linear" for d in autos)
        assert not any(d.cota_auto for p in ed.pavimentos if p is not tipo for d in p.desenhos)
        # as cotas aparecem na planta, com o texto da medida. CA.1 (10/12/2026, D-1481): sem eixos de locação, o
        # padrão não cota os centros dos pilares; a cadeia de baixo é a das faces (cantos 20, fachadas 50, em cm:
        # −0,10 | 0,10 | 4,25 | 4,75 | 9,25 | 9,75 | 13,90 | 14,10, test_cotagem_automatica_g17)
        assert not any(d.cota_auto.startswith("eixos|") for d in autos)
        faces = [d for d in autos if d.cota_auto.startswith("faces|horizontal|")]
        textos = sorted(i.text() for d in faces for i in planta.itens_desenho[d.id]
                        if isinstance(i, QGraphicsSimpleTextItem))
        assert textos == sorted(["20", "415", "50", "450", "50", "415", "20"])
        # na escala 1:50 a 1ª linha fica pelo menos 12 mm (0,60 m) abaixo da planta (mais, se um título passa dela)
        assert faces[0].pontos[2][1] <= min(q[1] for d in autos for q in d.pontos[:2]) - 0.60 + 1e-6
        n = len(tipo.desenhos)
        janela.registro.executar("desenho.cotar_automaticamente")       # repetir: nada a refazer
        assert len(tipo.desenhos) == n
    janela.pilha_desfazer.undo()
    assert not any(d.cota_auto for d in tipo.desenhos)
    _fechar(janela)


def test_todas_as_plantas_e_cancelar(qtbot):
    janela, planta, ed, tipo = _janela(qtbot)
    with mock.patch.object(type(janela), "perguntar_escopo_cotagem", return_value=None):
        janela.registro.executar("desenho.cotar_automaticamente")
    assert not any(d.cota_auto for p in ed.pavimentos for d in p.desenhos)
    with mock.patch.object(type(janela), "perguntar_escopo_cotagem", return_value="Todas as plantas"):
        janela.registro.executar("desenho.cotar_automaticamente")
    assert all(any(d.cota_auto for d in p.desenhos) for p in ed.pavimentos)
    assert len(ed.cotagens) == len(ed.pavimentos)
    _fechar(janela)


def test_cotas_automaticas_vao_para_o_dxf(qtbot):
    """O DXF da planta de fôrmas (o mesmo traçado da folha e do PDF) leva as cotas automáticas: a total horizontal do
    Tipo é 1420 cm (faces de −0,10 a 14,10), como entidade DIMENSION do DXF."""
    from estructo_ui.planta.exportar_dxf import exportar_planta_formas
    janela, planta, ed, tipo = _janela(qtbot)
    planta.definir_escala(50)
    with mock.patch.object(type(janela), "perguntar_escopo_cotagem", return_value="Esta planta"):
        janela.registro.executar("desenho.cotar_automaticamente")
    doc, _rel = exportar_planta_formas(planta)
    dims = doc.modelspace().query("DIMENSION")
    assert len(dims) == sum(1 for d in tipo.desenhos if d.cota_auto)
    medidas = sorted(round(d.get_measurement(), 1) for d in dims)
    assert 1420.0 in medidas and 450.0 in medidas and medidas.count(415.0) >= 2    # cm (faces, CA.1)
    _fechar(janela)


def test_comando_do_mcp(qtbot):
    from estructo.aplicacao import catalogo as cat
    from estructo.modelo import Projeto
    from estructo.modelo import comandos as cm
    from tools.exemplo_3d import edificio_exemplo
    ed = edificio_exemplo()
    hist = cm.Historico(Projeto(edificios=[ed]))
    hist.executar(cat.CATALOGO["cotar_automaticamente"].funcao(ed, [ed.pavimentos[1].id], 50.0))
    assert [p.nome for p in ed.pavimentos if any(d.cota_auto for d in p.desenhos)] == ["Térreo"]
    assert cat.CATALOGO["cotar_automaticamente"].funcao(ed, [ed.pavimentos[1].id], 50.0).vazia
    hist.executar(cat.CATALOGO["cotar_automaticamente"].funcao(ed))
    assert all(any(d.cota_auto for d in p.desenhos) for p in ed.pavimentos)
    assert ca.DESCRICAO == "Cotar automaticamente"
