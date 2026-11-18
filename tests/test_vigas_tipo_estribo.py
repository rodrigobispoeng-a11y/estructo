"""Tipo de estribo escolhido no editor de armaduras (pedido do Eng. Rodrigo, 18/11/2026; D-413): a escolha fica na viga
(`Viga.tipo_estribo`) e o detalhe é refeito pelo cálculo.

Caso: a viga biapoiada da fatia 1 (V1 20 × 50, 5 m), sem torção. À mão (c = 3 cm, φt 5 mm, padrões do V.5):
b = 20 − 6 = 14, h = 50 − 6 = 44; normal C = 2·(14 + 44) + 2 ganchos; fechado C = normal + 14; em C, C = 2·14 + 44 = 72
com 2 peças por posição.
"""
from __future__ import annotations

import pytest

from estructo.aplicacoes import detalhar as dtl
from estructo.modelo import comandos as cm
from estructo.modelo import elementos as el
from estructo.vigas import processamento as pr

from test_fatia_viga_grelha import caso


def _estribos(tipo):
    proj, ed, ter, v = caso(q=20.0)
    v.tipo_estribo = tipo
    vp = pr.processar_pavimento(proj, ed, ter.id, servico=False).vigas[v.id]
    assert vp.ok, vp.erro
    return [e for e in vp.armacao.estribos if not e.suspensao], vp.armacao


def test_escolhas():
    (n,), _ = _estribos("Normal")
    (f,), _ = _estribos("Fechado")
    (c,), _ = _estribos("Em C")
    assert not (n.fechado or n.aberto or n.em_c) and (n.b, n.h) == (14, 44)
    assert f.fechado and f.comprimento == n.comprimento + 14
    assert c.em_c and c.comprimento == 72 and c.qtd == 2 * n.qtd


def test_valida_a_opcao():
    v = el.Viga("V1", pontos=[(0.0, 0.0), (5.0, 0.0)], tipo_estribo="Triangular")
    assert any("opção desconhecida" in p.mensagem for p in el.validar_viga(v, "v"))


@pytest.fixture
def janela(qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.show()
    return j


def test_menu_do_detalhe_troca_o_tipo_e_refaz(janela):
    proj, ed, ter, v = caso(q=20.0)
    janela.definir_projeto(proj)
    janela.detalhar_elementos(("vigas",))
    doc = next(d for d in ed.documentos if d.tipo == "armadura_viga")
    janela.perguntar_tipo_estribo = lambda nome, atual: "Em C"
    janela.confirmar_detalhar = lambda texto: True
    assert janela.escolher_tipo_estribo(doc.id)
    assert v.tipo_estribo == "Em C"
    textos = [o.anotacao.texto for o in doc.objetos if o.anotacao is not None]
    assert "C=72" in textos
