"""MET.36: a ligação calculada e depois mudada no desenho não aparece mais como calculada no painel, na lista nem na prancha."""
from __future__ import annotations

import copy
from types import SimpleNamespace

import pytest
from test_ligacoes_do_projeto_met29 import dimensionada, do_projeto, entrada, g, importar, macro, na_mesa  # noqa: F401 — g é fixture
from test_ligacoes_verificadas_met22c import verificadas

from estructo.aco import ligacao_tipos as lt
from estructo.aplicacoes import importar_ligacoes as il
from estructo.aplicacoes import puxar_ligacao as px
from estructo.modelo import ligacoes_iguais as lgi
from estructo.modelo import ligacoes_modelo as lgm
from estructo_ui.janelas.ligacoes_do_projeto import texto_da_situacao
from estructo_ui.vista_trabalho.ligacoes import texto_do_calculo


@pytest.fixture
def calculada(g):  # noqa: F811
    x = dimensionada(g, entrada(lt.TOPO, fim_do_pilar=0.0), na_mesa(g))
    importar(g)
    return SimpleNamespace(g=g, id=x.id)


def puxada(c):
    """A chapa da mestre com 5 mm a mais de largura em cada lado, como a alça faz."""
    m = macro(c.g, do_projeto(c.g, c.id))
    ed = px.abrir(c.g.e, m, m.parametros, "CH")
    valor = next(q.valor for q in ed.medidas if q.chave == "largura")
    nova = copy.deepcopy(m)
    nova.parametros = px.mudar(c.g.e, m, ed, "largura", valor + 10.0).parametros
    c.g.h.executar(lgm.lancar(c.g.e, nova))


def do_painel(c) -> str:
    x = do_projeto(c.g, c.id)
    m = macro(c.g, x)
    return texto_do_calculo(c.g.e, m, lgi.donas(c.g.e)[m.id])


def test_puxar_a_chapa_derruba_o_calculado(calculada):
    c = calculada
    s = il.situacao(c.g.e, do_projeto(c.g, c.id))
    assert s.nome == il.NO_3D and s.diferentes == 0 and texto_da_situacao(s, 4) == "No 3D"
    assert "detalhe calculado de" in do_painel(c).lower()
    prontos = [k for k, v in verificadas(c.g).items() if v.feitos]
    assert prontos

    puxada(c)
    x = do_projeto(c.g, c.id)
    s, n = il.situacao(c.g.e, x), len(x.lugares)
    assert s.nome == il.PRONTA and s.no_3d == 0 and s.diferentes == n                    # as escravas acompanham a mestre
    assert texto_da_situacao(s, n) == f"No 3D, diferente do calculado em {n} de {n}"
    assert do_painel(c).startswith(f"Diferente do calculado em {x.nome}")
    assert not any(v.feitos or v.ok for v in verificadas(c.g).values())

    c.g.h.desfazer()
    assert il.situacao(c.g.e, do_projeto(c.g, c.id)).nome == il.NO_3D and "Diferente" not in do_painel(c)


def test_importar_de_novo_volta_ao_calculado(calculada):
    c = calculada
    puxada(c)
    importar(c.g)
    assert il.situacao(c.g.e, do_projeto(c.g, c.id)).nome == il.NO_3D and "Diferente" not in do_painel(c)


def test_a_que_nunca_foi_ao_3d_so_esta_pronta(g):  # noqa: F811
    x = dimensionada(g, entrada(lt.TOPO, fim_do_pilar=0.0), na_mesa(g))
    s = il.situacao(g.e, do_projeto(g, x.id))
    assert s.nome == il.PRONTA and s.diferentes == 0 and texto_da_situacao(s, 4) == il.PRONTA


def test_a_janela_e_a_lista_avisam_ao_puxar(calculada, qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    c = calculada
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.definir_projeto(c.g.projeto)
    try:
        e = j.projeto.edificios[0]
        x = next(y for y in e.ligacoes_projeto if y.id == c.id)
        m = next(q for q in e.ligacoes_metalicas if q.id == x.lugares[0].macro)
        lista = j.ligacoes.abrir_lista()
        v = j.abrir_vista_de_trabalho()
        v.abrir_3d()
        v.quadro_3d.grab()
        v._mostrar_ligacao(m, escolher=True)
        assert f"É o detalhe calculado de {x.nome}" in v.painel_ligacao.texto_do_grupo.text()
        valor = next(q.valor for q in v.quadro.editor.edicao.medidas if q.chave == "largura")
        assert v._mudar_no_desenho("largura", valor + 10.0)
        assert f"Diferente do calculado em {x.nome}" in v.painel_ligacao.texto_do_grupo.text()
        qtbot.waitUntil(lambda: any("diferente do calculado" in i.text(5) for i in lista._todos()))
    finally:
        j.ligacoes.fechar()
