"""G.18b e G.16 na planta (pedido do Eng. Rodrigo, 05/12/2026): o botão direito do título replicado («Apagar em todos os
pavimentos», «Desvincular deste pavimento»), o título solto que passa a todos os pavimentos, o Título automático no
canto superior esquerdo e os campos resolvidos com o nome de cada planta."""
from __future__ import annotations

from PySide6.QtWidgets import QGraphicsSimpleTextItem

from estructo.modelo import DesenhoPlanta
from estructo.modelo import titulos_planta as tp
from tests.test_cortes_edicao import _janela, _pav


def _acao(menu, nome):
    return next((a for a in menu.actions() if a.objectName() == nome), None)


def _textos(planta, d):
    return [i.text() for i in planta.itens_desenho[d.id] if isinstance(i, QGraphicsSimpleTextItem)]


def _fechar(janela):
    if janela.vista_principal.vista3d is not None:
        janela.vista_principal.vista3d.fechar()


def test_titulo_automatico_em_todas_as_plantas_com_o_nome_de_cada_uma(qtbot):
    janela, planta, ed, tipo = _janela(qtbot)
    planta.definir_escala(50)
    janela.registro.executar("desenho.titulo_automatico")
    g = ed.grupos_titulos[0]
    assert g.automatico and len(tp.instancias(ed, g.id)) == len(ed.pavimentos)
    d = next(x for x in tipo.desenhos if x.grupo_titulo == g.id)
    assert _textos(planta, d) == ["PLANTA DE FÔRMAS DO PAVIMENTO TIPO", "ESCALA 1/50"]
    cob = _pav(ed, "Cobertura")
    janela.barra_topo.pavimento.setCurrentIndex(janela.barra_topo.pavimento.findData(cob.id))
    d2 = next(x for x in cob.desenhos if x.grupo_titulo == g.id)
    assert d2.pontos == d.pontos
    assert _textos(planta, d2)[0] == "PLANTA DE FÔRMAS DO PAVIMENTO COBERTURA"
    _fechar(janela)


def test_botao_direito_apaga_em_todos_e_desvincula(qtbot):
    janela, planta, ed, tipo = _janela(qtbot)
    janela.registro.executar("desenho.titulo_automatico")
    g = ed.grupos_titulos[0]
    d = next(x for x in tipo.desenhos if x.grupo_titulo == g.id)
    janela._selecionar_do_3d(frozenset({d.id}))
    menu = janela.menu_da_planta(planta, d.id)
    _acao(menu, "desvincularTitulo").trigger()
    assert d.desvinculado
    janela._selecionar_do_3d(frozenset({d.id}))
    menu = janela.menu_da_planta(planta, d.id)
    assert _acao(menu, "desvincularTitulo").text() == "Vincular ao grupo"
    _acao(menu, "apagarTituloEmTodos").trigger()
    assert ed.grupos_titulos == [] and not any(x.grupo_titulo for p in ed.pavimentos for x in p.desenhos)
    janela.pilha_desfazer.undo()
    assert ed.grupos_titulos == [g]
    _fechar(janela)


def test_texto_solto_passa_a_todos_os_pavimentos(qtbot):
    janela, planta, ed, tipo = _janela(qtbot)
    t = DesenhoPlanta("Texto", "TX9", pontos=[(2.0, 3.0)], texto="NÍVEL {nivel}")
    tipo.desenhos.append(t)
    planta.redesenhar()
    janela._selecionar_do_3d(frozenset({t.id}))
    menu = janela.menu_da_planta(planta, t.id)
    _acao(menu, "replicarTitulo").trigger()
    g = ed.grupos_titulos[0]
    assert len(tp.instancias(ed, g.id)) == len(ed.pavimentos) and t not in tipo.desenhos
    inst = next(x for x in tipo.desenhos if x.grupo_titulo == g.id)
    assert (inst.nome, inst.pontos) == ("TX9", [(2.0, 3.0)])
    assert _textos(planta, inst) == ["NÍVEL +3,00"]
    _fechar(janela)


def test_planta_de_formas_em_dxf_leva_o_titulo_de_cada_planta_e_nao_o_apagado(qtbot):
    """G.18c: o DXF da planta de fôrmas (o mesmo traçado da folha e do PDF) tem o título resolvido da planta, na camada
    de títulos; apagado no Tipo, o DXF do Tipo fica sem ele e o da Cobertura continua com o dela."""
    from estructo.modelo import comandos as cm
    from estructo_ui.planta.exportar_dxf import exportar_planta_formas
    janela, planta, ed, tipo = _janela(qtbot)
    janela.registro.executar("desenho.titulo_automatico")

    def textos():
        doc, _rel = exportar_planta_formas(planta)
        return {(t.dxf.text, t.dxf.layer) for t in doc.modelspace().query("TEXT")}
    t_tipo = textos()
    assert any(t == "PLANTA DE FÔRMAS DO PAVIMENTO TIPO" for t, _c in t_tipo)
    camada = next(c for t, c in t_tipo if t == "PLANTA DE FÔRMAS DO PAVIMENTO TIPO")
    assert "TITUL" in camada.upper()
    d = next(x for x in tipo.desenhos if x.grupo_titulo)
    janela._executar_dominio(cm.apagar(ed, [d.id]))
    assert not any(t.startswith("PLANTA DE FÔRMAS") for t, _c in textos())
    cob = _pav(ed, "Cobertura")
    janela.barra_topo.pavimento.setCurrentIndex(janela.barra_topo.pavimento.findData(cob.id))
    assert any(t == "PLANTA DE FÔRMAS DO PAVIMENTO COBERTURA" for t, _c in textos())
    _fechar(janela)
