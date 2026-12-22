"""Cota contínua seguindo a última cota feita (pedido do Eng. Rodrigo, 13/12/2026: «a cota contínua deve dar sequência
à última cota feita e não ser uma ferramenta extra; ao fazer uma cota linear e então clicar em cota contínua, ela segue
a sequência da cota linear pedindo novos pontos»).

Oráculo à mão: cota linear de (0;0) a (2;0) com a linha em y = −1 (200 cm); a contínua com os cliques (4,5;0) e (7;0)
dá 250 e 250 cm, na mesma linha (y = −1), a 1ª a partir de (2;0), e as três na mesma cadeia."""
from __future__ import annotations

import pytest

from estructo.desenho import cotas as ct
from estructo.modelo import DesenhoPlanta


def _janela(qtbot):
    from tests.test_cortes_edicao import _janela as j
    janela, planta, ed, tipo = j(qtbot)
    janela.alternar_cota_parametrica(False)
    return janela, planta, ed, tipo


def _cota_linear(janela, planta, pontos):
    janela.registro.executar("desenho.cota_linear")
    for q in pontos:
        planta.ponto_escolhido(q)


def test_continua_segue_a_cota_linear_e_encadeia(qtbot):
    janela, planta, ed, tipo = _janela(qtbot)
    n = len(tipo.desenhos)
    _cota_linear(janela, planta, ((0.0, 0.0), (2.0, 0.0), (1.0, -1.0)))
    janela.registro.executar("desenho.cota_continua")
    assert planta.cadeia_cota is not None and planta.base == pytest.approx((2.0, 0.0))
    for q in ((4.5, 0.0), (7.0, 0.0)):
        planta.ponto_escolhido(q)
    novas = tipo.desenhos[n:]
    assert len(novas) == 3 and planta.comando == "cota_continua"
    assert [round(ct.geometria("Cota linear", d.pontos, ct.ParametrosCota(), lambda v: v / 20, d.orientacao).valor
                  * 100) for d in novas] == [200, 250, 250]
    assert [tuple(d.pontos[0]) for d in novas[1:]] == [(2.0, 0.0), (4.5, 0.0)]
    assert all(tuple(d.pontos[2]) == (1.0, -1.0) for d in novas)
    assert novas[0].cadeia and len({d.cadeia for d in novas}) == 1
    janela.pilha_desfazer.undo()                       # o 2º elo
    janela.pilha_desfazer.undo()                       # o 1º elo e a cadeia da cota linear juntos
    assert len(tipo.desenhos) == n + 1 and not tipo.desenhos[-1].cadeia


def test_continua_segue_a_ultima_cota_feita(qtbot):
    janela, planta, ed, tipo = _janela(qtbot)
    _cota_linear(janela, planta, ((0.0, 0.0), (2.0, 0.0), (1.0, -1.0)))
    _cota_linear(janela, planta, ((10.0, 0.0), (10.0, 3.0), (9.0, 1.5)))      # vertical, a mais nova
    janela.registro.executar("desenho.cota_continua")
    planta.ponto_escolhido((10.0, 5.0))
    d = tipo.desenhos[-1]
    assert [tuple(q) for q in d.pontos] == [(10.0, 3.0), (10.0, 5.0), (9.0, 1.5)] and d.orientacao == "vertical"


def test_ultima_cota_continuavel_pula_automatica_e_acumulada():
    base = dict(pontos=[(0.0, 0.0), (1.0, 0.0), (0.5, -1.0)])
    comum = DesenhoPlanta("Cota linear", "C1", **base)
    auto = DesenhoPlanta("Cota linear", "C2", cadeia="auto|viga|V1", **base)
    acumulada = DesenhoPlanta("Cota linear", "C3", modo_cota="acumulada", **base)
    texto = DesenhoPlanta("Texto", "T1", pontos=[(0.0, 0.0)], texto="A")
    assert ct.ultima_cota_continuavel([comum, auto, acumulada, texto]) is comum
    assert ct.ultima_cota_continuavel([auto, texto]) is None
    outra = DesenhoPlanta("Cota linear", "C4", **base)
    assert ct.ultima_cota_continuavel([comum, outra], preferida=comum.id) is comum
    assert ct.sequencia_da_cota(comum) == ((1.0, 0.0), (0.5, -1.0), "horizontal")


def test_editor_continua_segue_a_ultima_cota_do_desenho(qtbot):
    from estructo.desenho import documento as dd
    from estructo_ui.desenho2d.documento_vista import VistaDocumento
    doc = dd.DocumentoDesenho(niveis=[dd.NivelDesenho(9, "Geral")])
    v = VistaDocumento(doc)
    qtbot.addWidget(v)
    v.resize(800, 600)
    v.show()
    assert v.iniciar_ferramenta("Cota linear")
    for q in ((0.0, 0.0), (2.0, 0.0), (1.0, -1.0)):
        v.clicar_ponto(q)
    assert v.iniciar_ferramenta("Cota contínua")
    v.clicar_ponto((4.5, 0.0))
    a, b = (o.anotacao for o in doc.objetos[-2:])
    assert [tuple(q) for q in b.pontos] == [(2.0, 0.0), (4.5, 0.0), (1.0, -1.0)] and a.cadeia and a.cadeia == b.cadeia
    v._mostrar_previa((7.0, 0.0))                       # o próximo elo já preso ao mouse
    assert v._itens_previa
    assert len(doc.objetos) == 2
