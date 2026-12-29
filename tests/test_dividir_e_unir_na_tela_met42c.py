"""MET.42c na tela: «Dividir perfil» e «Unir perfis», pelos cliques no 3D."""
from __future__ import annotations

import pytest
from test_ajuste_na_tela_met34 import achar, clicar, j  # noqa: F401
from test_macros_de_ligacao_met28 import fazer, g  # noqa: F401
from test_recorte_no_encontro_met34 import W200, barra

from estructo.modelo import comandos as cm
from estructo.modelo import ligacoes_modelo as lgm
from estructo_ui.vista_trabalho import ajuste as aju


def _novas(j, havia):  # noqa: F811
    return [b for b in j.edificio.barras_metalicas if b.id not in havia]


def _ids(j):  # noqa: F811
    return {b.id for b in j.edificio.barras_metalicas}


def test_dividir_no_lugar_clicado_e_unir(j):  # noqa: F811
    v, havia = j.g.apoio, _ids(j)
    j.usar(aju.DIVIDIR)
    p = j.painel_ajuste
    assert not p.botao.isEnabled() and p.botao.text() == "Dividir" and p.forma_dividir.isRowVisible(p.do_inicio) and not p.forma_dividir.isRowVisible(p.partes)
    clicar(j, (22.0, 0.0, 10.0))
    assert p.do_inicio.valor() == pytest.approx(2.0, abs=0.12) and p.botao.isEnabled() and j.quadro_3d.previa
    p.do_inicio.definir_valor(2.0)
    p._ao_mudar()  # noqa: SLF001
    assert {round(q[0], 6) for linha in j.quadro_3d.previa for q in linha} == {22.0}          # a seção, no lugar do corte
    assert "2,00 m" in p.resumo.text() and "4,00 m" in p.resumo.text()
    assert j.aplicar_ajuste() and not j.escolhido[aju.PECAS] and p.do_inicio.valor() is None
    nova, = _novas(j, havia)
    assert achar(j, v.id).fim == nova.inicio == (22.0, 0.0, 10.0) and nova.fim == (26.0, 0.0, 10.0)
    j.usar(aju.UNIR)
    clicar(j, (21.0, 0.0, 10.0))
    assert not p.botao.isEnabled() and "continua este" in p.resumo.text()
    clicar(j, (25.0, 0.0, 10.0))
    assert p.botao.isEnabled() and "6,00 m" in p.resumo.text() and j.aplicar_ajuste()
    assert len(_ids(j)) == len(havia)


def test_dividir_na_outra_peca_em_partes_e_no_scu(j):  # noqa: F811
    v, havia = j.g.apoio, _ids(j)
    barra(j.g, "T2", (24.5, -2.0, 10.0), (24.5, 2.0, 10.0), W200)
    j.recarregar()
    j.usar(aju.DIVIDIR)
    p = j.painel_ajuste
    p.em.definir_valor(aju.NA_PECA)
    p._ao_mudar()  # noqa: SLF001
    assert j.papel == aju.LIMITE
    clicar(j, (24.5, 1.5, 10.0))
    assert j.papel == aju.PECAS
    clicar(j, (21.0, 0.0, 10.0))
    assert j.aplicar_ajuste() and achar(j, v.id).fim == (24.5, 0.0, 10.0)
    j.g.h.desfazer()
    j.recarregar()
    p.em.definir_valor(aju.PARTES)
    p.partes.setValue(3)
    p._ao_mudar()  # noqa: SLF001
    clicar(j, (21.0, 0.0, 10.0))
    assert j.aplicar_ajuste() and achar(j, v.id).fim == (22.0, 0.0, 10.0) and len(_novas(j, havia)) == 3          # a T2 e mais duas
    j.g.h.desfazer()
    j.recarregar()
    from estructo.modelo import ajuste_de_pecas as aj
    j.scu, j.scu_no_edificio = aj.scu_na_peca(j.edificio, v.id, (23.7, 0.0, 10.0)), False
    p.em.definir_valor(aju.NO_SCU)
    p._ao_mudar()  # noqa: SLF001
    clicar(j, (21.0, 0.0, 10.0))
    assert j.aplicar_ajuste() and achar(j, v.id).fim == pytest.approx((23.7, 0.0, 10.0))


def test_a_ligacao_que_sai_aparece_antes_de_unir(j):  # noqa: F811
    v, havia = j.g.apoio, _ids(j)
    x, = fazer(j.g, lgm.TALAS, v, posicao=2000.0)
    j.recarregar()
    j.usar(aju.DIVIDIR)
    clicar(j, (21.0, 0.0, 10.0))
    j.painel_ajuste.do_inicio.definir_valor(2.05)
    j.painel_ajuste._ao_mudar()  # noqa: SLF001
    assert not j.painel_ajuste.botao.isEnabled() and f"O corte passa por {x.nome}" in j.painel_ajuste.resumo.text()
    j.painel_ajuste.do_inicio.definir_valor(2.0)
    j.painel_ajuste._ao_mudar()  # noqa: SLF001
    assert j.aplicar_ajuste()
    nova, = _novas(j, havia)
    j.usar(aju.UNIR)
    j._pecas_do_ajuste([v.id, nova.id])  # noqa: SLF001
    assert f"saiu a ligação {x.nome}" in j.painel_ajuste.resumo.text() and j.aplicar_ajuste() and not j.edificio.ligacoes_metalicas


def test_o_pilar_nao_se_divide(j):  # noqa: F811
    j.usar(aju.DIVIDIR)
    j._pecas_do_ajuste([j.g.p1.id])  # noqa: SLF001
    assert not j.painel_ajuste.botao.isEnabled()
    with pytest.raises(cm.ComandoRecusado, match="vai de pavimento a pavimento"):
        from estructo.modelo import ajuste_de_pecas as aj
        aj.dividir_em(j.edificio, [j.g.p1.id], j.g.apoio.id)


def test_o_clique_vale_em_todos_os_tramos_e_pavimentos_iguais(j):  # noqa: F811
    from estructo.aplicacoes.vista_de_trabalho import pecas
    v1, v3 = j.g.v1, j.g.v3
    j.g.mez.repeticoes = 3
    j.resize(2400, 1700)                                     # um ponto da tela vale menos de 5 cm, e o clique erra meio ponto
    j.recarregar()
    j.quadro.enquadrar()
    j.quadro._camera()  # noqa: SLF001
    j.usar(aju.DIVIDIR)
    p = j.painel_ajuste
    dela = [x for x in pecas(j.edificio) if x.id == v1.id]
    assert len(dela) == 6 and dela[1].a[0] == 6.0                                        # dois tramos de 6 m, em três pisos
    for x in dela:
        clicar(j, (x.a[0] + 2.0, x.a[1], x.a[2]))
        assert p.do_inicio.valor() == pytest.approx(x.a[0] + 2.0, abs=0.03)                  # o clique é num ponto da tela
    for x in (x for x in pecas(j.edificio) if x.id == v3.id):
        clicar(j, (x.a[0], x.a[1] + 1.5, x.a[2]))
        assert p.do_inicio.valor() == pytest.approx(1.5, abs=0.03)                  # o clique é num ponto da tela
