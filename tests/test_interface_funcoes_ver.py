"""Thread «Interface e funções» (15/11/2026), lote 1: os comandos de Ver que estavam em construção (P.10).

Oráculos à mão no edifício de teste (`tools.exemplo_3d.edificio_exemplo`, pavimento Tipo): a laje L1 é o retângulo
(0; 0)–(4,5; 5,0), sem furos: A = 4,5 × 5,0 = 22,5 m², CG (2,25; 2,50). A L6 é (4,5; 0)–(9,5; 5,0) com o furo
(6,5; 2,0)–(7,5; 3,2): A = 25 − 1,0·1,2 = 23,8 m²; xg = (25·7,0 − 1,2·7,0)/23,8 = 7,0; yg = (25·2,5 − 1,2·2,6)/23,8 =
59,38/23,8 = 2,494958. As duas juntas: A = 46,3 m², xg = (22,5·2,25 + 23,8·7,0)/46,3 = 217,225/46,3 = 4,691685,
yg = (22,5·2,5 + 59,38)/46,3 = 115,63/46,3 = 2,497408.
"""
from __future__ import annotations

import pytest

from tests.test_lancamento import janela_planta  # noqa: F401  (fixture)

LOTE_1 = ("modelagem.capturas", "ver.area", "ver.inercia", "ver.chamada", "ver.isolar", "ver.visibilidade",
          "ver.cortes")


def _id(tipo_pav, nome, lista="lajes"):
    return next(x.id for x in getattr(tipo_pav, lista) if x.nome == nome)


def _capturar_consulta(janela):
    vistas = []
    janela.comandos_modelador.mostrar_consulta = lambda titulo, linhas, nota="": vistas.append((titulo, linhas))
    return vistas


def test_lote_1_deixa_de_estar_em_construcao(janela_planta):  # noqa: F811
    janela, *_ = janela_planta
    assert all(janela.registro.implementado(i) for i in LOTE_1)
    for g in janela.ribbon._grupos:
        for i in set(LOTE_1) & set(g.botoes):
            assert g.botoes[i].isEnabled() and "em construção" not in g.botoes[i].toolTip()


def test_area_e_cg_no_dominio():
    from estructo.modelo import consultas_planta as cq
    from tests.test_vista_planta import _pav
    from tools.exemplo_3d import edificio_exemplo
    ed = edificio_exemplo()
    tipo = _pav(ed, "Tipo")
    achados, sem = cq.area_e_cg(ed, tipo.id, [_id(tipo, "L1"), _id(tipo, "L6"), "inexistente"])
    assert sem == ["inexistente"]
    l1, l6 = (a.propriedades for a in achados)
    assert l1.area == pytest.approx(22.5) and (l1.xg, l1.yg) == pytest.approx((2.25, 2.5))
    assert l6.area == pytest.approx(23.8) and (l6.xg, l6.yg) == pytest.approx((7.0, 59.38 / 23.8))
    linhas = cq.linhas_area_e_cg(achados)
    assert linhas[-1] == ("Total", "A = 46,3000 m²; CG = (4,692; 2,497) m")


def test_area_e_cg_pela_selecao(janela_planta):  # noqa: F811
    janela, planta, _ed, tipo = janela_planta
    vistas = _capturar_consulta(janela)
    janela._selecionar_do_3d(frozenset())
    assert not janela.registro.executar("ver.area") or not vistas         # sem seleção: só o aviso
    janela._selecionar_do_3d(frozenset({_id(tipo, "L1")}))
    janela.registro.executar("ver.area")
    titulo, linhas = vistas[-1]
    assert titulo == "Área e CG"
    assert linhas == [("L1 (laje)", "A = 22,5000 m²; CG = (2,250; 2,500) m")]


def test_inercia_por_pontos_com_dois_cantos_e_enter(janela_planta):  # noqa: F811
    """Retângulo 2 × 3 de cantos (1; 1) e (3; 4): A = 6 m², CG (2; 2,5), Ix = 2·3³/12 = 4,5 m⁴, Iy = 3·2³/12 = 2 m⁴."""
    janela, planta, *_ = janela_planta
    vistas = _capturar_consulta(janela)
    janela.registro.executar("ver.inercia")
    assert planta.comando == "inercia"
    planta.ponto_escolhido((1.0, 1.0))
    planta.ponto_escolhido((3.0, 4.0))
    assert planta.comando == "inercia" and not vistas         # só o Enter fecha
    planta.concluir_e_selecionar()
    assert planta.comando is None                              # voltou ao Selecionar
    linhas = dict(vistas[-1][1])
    assert linhas["Área"] == "6,0000 m²"
    assert linhas["CG (x; y)"] == "(2,000; 2,500) m"
    assert linhas["Ix (eixo paralelo a x pelo CG)"] == "4,500000 m⁴"
    assert linhas["Iy (eixo paralelo a y pelo CG)"] == "2,000000 m⁴"


def test_chamada_de_detalhe_numera_e_desfaz(janela_planta):  # noqa: F811
    janela, planta, _ed, tipo = janela_planta
    antes = len(tipo.desenhos)
    for k in (1, 2):
        janela.registro.executar("ver.chamada")
        assert planta.comando == "chamada_detalhe"
        planta.ponto_escolhido((2.0, 2.0))
        planta.ponto_escolhido((3.0, 3.0))
        assert planta.comando is None
        tag = tipo.desenhos[-1]
        assert (tag.tipo, tag.texto, tag.forma_tag) == ("Tag", f"DET. {k}", "Círculo")
    janela.pilha_desfazer.undo()
    assert len(tipo.desenhos) == antes + 1


def test_isolar_ocultar_e_mostrar_tudo_na_planta(janela_planta):  # noqa: F811
    janela, planta, _ed, tipo = janela_planta
    l1, v1 = _id(tipo, "L1"), _id(tipo, "V1", "vigas")
    janela._selecionar_do_3d(frozenset({l1}))
    assert janela.comandos_modelador.isolar()
    assert all(i.isVisible() for i in planta.itens[l1])
    assert not any(i.isVisible() for i in planta.itens[v1])
    assert v1 not in planta.elementos_na_caixa(planta.cena.sceneRect(), False)
    janela.comandos_modelador.mostrar_tudo()
    assert all(i.isVisible() for i in planta.itens[v1])
    janela._selecionar_do_3d(frozenset({v1}))
    janela.comandos_modelador.ocultar()
    assert not any(i.isVisible() for i in planta.itens[v1]) and all(i.isVisible() for i in planta.itens[l1])
    janela.comandos_modelador.mostrar_tudo()
    assert all(i.isVisible() for i in planta.itens[v1])


def test_visibilidade_esconde_categorias_na_planta(janela_planta):  # noqa: F811
    janela, planta, _ed, tipo = janela_planta
    janela.comandos_modelador.pedir_visibilidade = lambda elementos, textos: (["Pilares", "Lajes"], textos)
    assert janela.registro.executar("ver.visibilidade") is not False
    assert _id(tipo, "V1", "vigas") not in planta.itens
    assert _id(tipo, "L1") in planta.itens
    assert "Vigas" not in planta.modelo_vista.elementos


def test_cortes_menu_comeca_o_corte(janela_planta):  # noqa: F811
    janela, planta, *_ = janela_planta
    menu = janela.comandos_modelador.menu_cortes()
    acoes = [a.text() for a in menu.actions() if a.text()]
    assert acoes[:3] == ["Novo corte junto das vigas", "Novo corte do pavimento inteiro", "Novo corte do edifício"]
    menu.actions()[1].trigger()
    assert planta.comando == "corte" and planta.tipo_corte == "completo"
    planta.cancelar()


def test_capturas_da_barra_de_estado_abre_o_menu(janela_planta):  # noqa: F811
    janela, *_ = janela_planta
    abertos = []
    janela._mostrar_menu = lambda menu, botao: abertos.append((menu, botao))
    janela.registro.executar("modelagem.capturas")
    assert abertos and abertos[0][0] is janela.menu_capturas
