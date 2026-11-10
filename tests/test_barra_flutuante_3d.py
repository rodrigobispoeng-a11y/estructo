"""Barra flutuante da vista 3D (pedido do Eng. Rodrigo, 10/11/2026 04h54): botões com ícone embaixo da área de
desenho, com as edições que valem no modelo 3D. Item só de tela (CLAUDE.md): sem oráculo de cálculo; os testes
conferem que cada botão existe com ícone, age no que diz e que a barra fica embaixo e no meio."""
from __future__ import annotations

import pytest

from estructo_ui.vista3d.widget import Vista3D
from tools.exemplo_3d import edificio_exemplo

ESPERADOS = ("editar.desfazer", "editar.refazer", "editar.apagar", "editar.mover", "editar.copiar", "editar.espelhar",
             "ocultar", "isolar", "mostrar_tudo", "transparencia", "cor", "plano_corte", "caixa_corte", "medir",
             "enquadrar")


@pytest.fixture
def vista(qtbot):
    v = Vista3D()
    qtbot.addWidget(v)
    v.resize(900, 600)
    v.show()
    qtbot.waitExposed(v)
    v.carregar(edificio_exemplo())
    yield v
    v.fechar()


def test_botoes_com_icone_e_sem_texto(vista):
    assert tuple(vista.botoes_flutuantes) == ESPERADOS
    for chave, b in vista.botoes_flutuantes.items():
        assert not b.icon().isNull(), chave
        assert b.toolTip(), chave


def test_barra_embaixo_e_no_meio(vista):
    barra = vista.barra_flutuante
    g = barra.geometry()
    assert abs(g.center().x() - vista.width() / 2) <= 1
    assert vista.height() - g.bottom() - 1 == Vista3D.MARGEM_BARRA_FLUTUANTE
    vista.resize(700, 500)
    g = barra.geometry()
    assert abs(g.center().x() - 350) <= 1 and 500 - g.bottom() - 1 == Vista3D.MARGEM_BARRA_FLUTUANTE


def test_comandos_do_modelo_saem_pelo_sinal(vista, qtbot):
    pedidos = []
    vista.comandoModelo.connect(pedidos.append)
    for ident in ESPERADOS[:6]:
        vista.botoes_flutuantes[ident].click()
    assert pedidos == list(ESPERADOS[:6])


def test_botoes_da_vista_usam_as_acoes_dos_menus(vista):
    pilar = vista.cena.edificio.pilares[0].id
    vista.selecionar([pilar])
    vista.botoes_flutuantes["ocultar"].click()
    assert pilar in vista.cena.escondidos()
    vista.botoes_flutuantes["mostrar_tudo"].click()
    assert pilar not in vista.cena.escondidos()
    b = vista.botoes_flutuantes["plano_corte"]
    b.click()
    assert vista.planos["Z"].isChecked() and b.isChecked()
    b.click()
    assert not vista.planos["Z"].isChecked()
    vista.botoes_flutuantes["caixa_corte"].click()
    assert vista.caixa_corte.isChecked()
    vista.botoes_flutuantes["caixa_corte"].click()
    vista.botoes_flutuantes["medir"].click()
    assert vista.modo_medicao == "Distância"
    vista.botoes_flutuantes["medir"].click()
    assert vista.modo_medicao is None


def test_apagar_pela_barra_apaga_a_selecao(qtbot):
    from tests.test_cortes_edicao import _janela
    janela, planta, ed, tipo = _janela(qtbot)
    viga = next(v for v in tipo.vigas if v.nome == "V8")
    janela._selecionar_do_3d(frozenset({viga.id}))
    assert janela.comando_da_barra_3d("editar.apagar")
    assert all(v.id != viga.id for v in tipo.vigas)
    janela.comando_da_barra_3d("editar.desfazer")
    assert any(v.id == viga.id for v in tipo.vigas)
    if janela.vista_principal.vista3d is not None:
        janela.vista_principal.vista3d.fechar()


def test_ferramentas_medir_liga_o_medir_da_planta(qtbot):
    """Pedido de 10/11/2026 05h01: botão Medir distância na etapa Ferramentas."""
    from tests.test_cortes_edicao import _janela
    janela, planta, ed, tipo = _janela(qtbot)
    assert "ferramentas.medir" in janela.ribbon.botoes
    janela.registro.executar("ferramentas.medir")
    assert planta.botao_medir.isChecked() and planta.comando == "medir"
    if janela.vista_principal.vista3d is not None:
        janela.vista_principal.vista3d.fechar()
