"""Barra flutuante da vista 3D (pedido do Eng. Rodrigo, 10/11/2026 04h54): botões com ícone embaixo da área de
desenho, com as edições que valem no modelo 3D. Item só de tela (CLAUDE.md): sem oráculo de cálculo; os testes
conferem que cada botão existe com ícone, age no que diz e que a barra fica embaixo e no meio."""
from __future__ import annotations

import pytest

from estructo_ui.vista3d.widget import Vista3D
from tools.exemplo_3d import edificio_exemplo

ESPERADOS = ("editar.desfazer", "editar.refazer", "editar.apagar", "editar.mover", "editar.copiar", "editar.espelhar",
             "vista", "visibilidade", "corte", "medir", "enquadrar")
GRUPOS = ("vista", "visibilidade", "corte", "medir")     # pedido de 11/11/2026: um botão por grupo, com a lista


def _acao(vista, grupo, texto):
    return next(a for a in vista.botoes_flutuantes[grupo].menu().actions() if a.text() == texto)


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


def test_grupos_abrem_a_lista_com_as_acoes_dos_menus(vista):
    """11/11/2026: a barra de cima sai; cada grupo da vista é um botão que abre a lista (as mesmas ações)."""
    from PySide6.QtWidgets import QToolButton
    assert not vista.barra.isVisible()
    for g in GRUPOS:
        b = vista.botoes_flutuantes[g]
        assert b.menu() is not None and b.popupMode() == QToolButton.ToolButtonPopupMode.InstantPopup
    assert [a.text() for a in vista.botoes_flutuantes["medir"].menu().actions() if a.text()][:4] == [
        "Distância", "Ponto único", "Ângulo", "Inclinação"]
    vis = [a.text() for a in vista.botoes_flutuantes["visibilidade"].menu().actions() if a.text()]
    assert vis[:4] == ["Ocultar", "Isolar", "Mostrar tudo", "Transparência"] and "Estilos de visualização…" in vis
    pilar = vista.cena.edificio.pilares[0].id
    vista.selecionar([pilar])
    _acao(vista, "visibilidade", "Ocultar").trigger()
    assert pilar in vista.cena.escondidos()
    _acao(vista, "visibilidade", "Mostrar tudo").trigger()
    assert pilar not in vista.cena.escondidos()
    _acao(vista, "corte", "Plano de corte em Z").trigger()
    assert vista.planos["Z"].isChecked()
    _acao(vista, "corte", "Plano de corte em Z").trigger()
    assert not vista.planos["Z"].isChecked()
    _acao(vista, "corte", "Caixa de corte").trigger()
    assert vista.caixa_corte.isChecked()
    _acao(vista, "corte", "Caixa de corte").trigger()
    _acao(vista, "medir", "Distância").trigger()
    assert vista.modo_medicao == "Distância"
    _acao(vista, "medir", "Distância").trigger()
    assert vista.modo_medicao is None
    # Vista: modo de exibição (sincronizado com o combo de antes) e projeção
    _acao(vista, "vista", "Pavimento isolado").trigger()
    assert vista.modo.currentData() == "isolado"
    vista.modo.setCurrentIndex(vista.modo.findData("edificio"))
    assert _acao(vista, "vista", "Edifício inteiro").isChecked()
    _acao(vista, "vista", "Projeção ortogonal").trigger()
    assert vista.renderer.camera().ortogonal and vista.ortogonal.isChecked()
    vista.ortogonal.setChecked(False)
    assert not _acao(vista, "vista", "Projeção ortogonal").isChecked()
    escolhas = []
    sub = vista.adicionar_opcoes_da_janela("Lado", [("Frente", "frente"), ("Fundos", "fundos")], "frente",
                                           escolhas.append)
    next(a for a in sub.actions() if a.text() == "Fundos").trigger()
    assert escolhas == ["fundos"]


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
