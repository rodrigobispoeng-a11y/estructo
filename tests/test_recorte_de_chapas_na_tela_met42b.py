"""MET.42b na tela: «Recortar chapa» e «Encontro de chapa», pelos cliques no 3D."""
from __future__ import annotations

import math

import pytest
from test_ajuste_na_tela_met34 import achar, clicar, j  # noqa: F401
from test_chapas_na_tela_as7 import k  # noqa: F401
from test_macros_de_ligacao_met28 import g  # noqa: F401

from estructo.modelo import pecas_soldadas as ps
from estructo.modelo import recorte_de_chapas as rc
from estructo_ui.vista_trabalho import ajuste as aju
from estructo_ui.vista_trabalho import chapas as ch


def _em_pe(j, x: float = 22.8):  # noqa: F811
    c = ps.ChapaMetalica("C2", origem=(x, 5.1, 9.8), u=(0.0, 1.0, 0.0), v=(0.0, 0.0, 1.0), espessura=10.0, contorno=[(0.0, 0.0), (0.2, 0.0), (0.2, 0.4), (0.0, 0.4)])
    j.edificio.chapas_metalicas.append(c)
    j.recarregar()
    j.quadro_3d.enquadrar()
    return c.id


def test_retangulo_pelo_clique_com_a_previa(k):  # noqa: F811
    k.usar(ch.RECORTAR)
    p = k.painel_chapas
    forma = p.formas[ch.RECORTAR].layout()
    assert not p.botao.isEnabled() and forma.isRowVisible(p.largura) and not forma.isRowVisible(p.diametro_do_recorte) and not forma.isRowVisible(p.em_volta)
    clicar(k, (22.4, 5.2, 10.0))
    x, y = p.recorte_x.valor(), p.recorte_y.valor()
    assert (x, y) == pytest.approx((0.4, 0.2), abs=0.08) and p.botao.isEnabled() and k.quadro_3d.previa          # de longe, um ponto da tela são 30 mm
    p.recorte_x.definir_valor(0.4)
    p.recorte_y.definir_valor(0.2)
    p.raio_do_recorte.definir_valor(0.01)
    p._ao_mudar()  # noqa: SLF001
    assert k.aplicar_ajuste()
    c = achar(k, k.c)
    assert len(c.aberturas) == 1 and c.area == pytest.approx(0.24 - 0.01 + (4 - math.pi) * 0.01 ** 2, abs=2e-6)
    p.recorte.definir_valor(ch.CIRCULO)
    p._ao_mudar()  # noqa: SLF001
    assert forma.isRowVisible(p.diametro_do_recorte) and not forma.isRowVisible(p.raio_do_recorte)
    p.recorte_x.definir_valor(0.0)                       # na borda: o meio círculo
    p._ao_mudar()  # noqa: SLF001
    clicar(k, (22.2, 5.2, 10.0))
    p.recorte_x.definir_valor(0.0)
    p.recorte_y.definir_valor(0.2)
    p._ao_mudar()  # noqa: SLF001
    assert k.aplicar_ajuste() and len(achar(k, k.c).aberturas) == 1 and len(achar(k, k.c).contorno) > 10
    # «Fechar furos» também fecha a abertura clicada
    k.usar(ch.FURAR)
    p.que_furo.definir_valor(ch.FECHAR)
    p._ao_mudar()  # noqa: SLF001
    clicar(k, (22.4, 5.2, 10.0))
    assert k.aplicar_ajuste() and not achar(k, k.c).aberturas and len(achar(k, k.c).furos) == 2


def test_em_volta_da_outra_peca(k):  # noqa: F811
    outra = _em_pe(k, 22.45)
    k.usar(ch.RECORTAR)
    p = k.painel_chapas
    p.recorte.definir_valor(ch.EM_VOLTA)
    p._ao_mudar()  # noqa: SLF001
    k._pecas_do_ajuste([k.c])  # noqa: SLF001
    assert not p.botao.isEnabled() and "falta clicar na outra peça" in p.escolha.text()
    k._pecas_do_ajuste([outra])  # noqa: SLF001
    assert k.escolhido[aju.LIMITE] == [outra] and p.botao.isEnabled() and "passa: C2" in p.escolha.text()
    k._pecas_do_ajuste([outra])  # noqa: SLF001
    assert k.escolhido[aju.LIMITE] == [] and not p.botao.isEnabled()
    k._pecas_do_ajuste([outra])  # noqa: SLF001
    assert k.aplicar_ajuste()
    [a] = achar(k, k.c).aberturas
    lados = [max(q[i] for q in a) - min(q[i] for q in a) for i in (0, 1)]
    assert lados == pytest.approx([0.014, 0.204], abs=1e-5) and k.escolhido[aju.PECAS] == []


def test_encontro_pelos_cliques(k):  # noqa: F811
    outra = _em_pe(k)
    k.usar(ch.ENCONTRO)
    p = k.painel_chapas
    clicar(k, (22.57, 5.2, 10.0))                       # perto do lado de x = 600
    assert list(k.lugares[k.c]) == [1] and not p.botao.isEnabled()
    k._pecas_do_ajuste([outra])  # noqa: SLF001
    assert p.botao.isEnabled() and "C2" in p.escolha.text()
    assert k.aplicar_ajuste() and max(x for x, _y in achar(k, k.c).contorno) == pytest.approx(0.795)
    p.encontro.definir_valor(rc.MEIA_ESQUADRIA)
    p._ao_mudar()  # noqa: SLF001
    k.quadro.onde_clicou = k.quadro._ponto_na_tela((22.78, 5.2, 10.0))  # noqa: SLF001
    k._pecas_do_ajuste([k.c])  # noqa: SLF001
    assert list(k.lugares[k.c]) == [1]
    k._pecas_do_ajuste([outra])  # noqa: SLF001
    assert "bisel de" in p.resumo.text() and k.quadro_3d.previa
    assert k.aplicar_ajuste() and len(achar(k, k.c).biseis) == len(achar(k, outra).biseis) == 1


def test_trocar_a_chapa_solta_a_outra(k):  # noqa: F811
    outra = _em_pe(k, 22.45)
    k.usar(ch.RECORTAR)
    k.painel_chapas.recorte.definir_valor(ch.EM_VOLTA)
    k.painel_chapas._ao_mudar()  # noqa: SLF001
    for i in (k.c, outra, k.c):
        k._pecas_do_ajuste([i])  # noqa: SLF001
    assert k.escolhido[aju.PECAS] == [] == k.escolhido[aju.LIMITE]
