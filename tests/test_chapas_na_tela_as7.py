"""AS.7 na tela: a barra «Chapas» da vista de trabalho, pelos cliques, no plano e no 3D."""
from __future__ import annotations

import math

import pytest
from test_ajuste_na_tela_met34 import achar, clicar, j  # noqa: F401
from test_macros_de_ligacao_met28 import g  # noqa: F401

from estructo.modelo import pecas_soldadas as ps
from estructo.modelo import trabalho_em_chapas as tc
from estructo.modelo import vistas_trabalho as vt
from estructo_ui.vista_trabalho import ajuste as aju
from estructo_ui.vista_trabalho import chapas as ch
from estructo_ui.vista_trabalho import quadro as qd


@pytest.fixture
def k(j):  # noqa: F811
    """Uma chapa deitada de 600 × 400, afastada das barras, com dois furos."""
    c = ps.ChapaMetalica("C1", origem=(22.0, 5.0, 10.0), u=(1.0, 0.0, 0.0), v=(0.0, 1.0, 0.0), espessura=8.0,
                         contorno=[(0.0, 0.0), (0.6, 0.0), (0.6, 0.4), (0.0, 0.4)], furos=[(0.1, 0.1, 21.0), (0.1, 0.3, 21.0)])
    j.edificio.chapas_metalicas.append(c)
    j.recarregar()
    j.quadro_3d.enquadrar()
    j.c = c.id
    return j


def test_aba_pelo_clique_perto_do_lado(k):
    k.usar(ch.DOBRAR)
    p = k.painel_chapas
    assert not p.isHidden() and k.painel_ajuste.isHidden() and k.painel_nos.isHidden() and not p.botao.isEnabled()
    clicar(k, (22.57, 5.2, 10.0))                       # perto do lado de x = 600
    assert list(k.lugares[k.c]) == [1] and p.botao.isEnabled() and "aberta" in p.resumo.text() and len(k.quadro_3d.previa) > 8
    clicar(k, (22.3, 5.38, 10.0))                       # outro clique troca o lado
    assert list(k.lugares[k.c]) == [2]
    clicar(k, (22.57, 5.2, 10.0))
    p.raio.definir_valor(0.012)
    p._ao_mudar()  # noqa: SLF001
    assert k.aplicar_ajuste()
    c = achar(k, k.c)
    assert len(c.dobras) == 1 and 1000 * c.medidas[0] == pytest.approx(600 + 16 * math.pi / 2 + 80) and c.dobras[0][5] == 12.0
    assert p.botao_tirar.isEnabled() and k.tirar_das_chapas() and not achar(k, k.c).dobras
    k.usar(qd.SELECIONAR)
    assert p.isHidden() and k.ajuste == "" and k.quadro_3d.previa == []


def test_dobrar_e_dividir_paralelo_ao_lado(k):
    k.usar(ch.DOBRAR)
    p = k.painel_chapas
    p.dobra.definir_valor(ch.NUM_LADO)
    k.painel_chapas._ao_mudar()  # noqa: SLF001
    assert p.formas[ch.DOBRAR].layout().isRowVisible(p.ate_a_dobra) and not p.formas[ch.DOBRAR].layout().isRowVisible(p.altura)
    p.ate_a_dobra.definir_valor(0.15)
    clicar(k, (22.57, 5.2, 10.0))
    assert k.aplicar_ajuste()
    assert {round(achar(k, k.c).dobras[0][i], 6) for i in (0, 2)} == {0.45}
    k.usar(ch.DIVIDIR)
    p.distancia.definir_valor(0.2)
    p.folga.definir_valor(0.01)
    clicar(k, (22.02, 5.2, 10.0))                       # do outro lado: corta em x = 200, com 5 de folga para cada parte
    assert k.aplicar_ajuste()
    a, b = k.edificio.chapas_metalicas[-2:]
    assert sorted(round(1000 * (max(x for x, _y in c.contorno) - min(x for x, _y in c.contorno)), 3) for c in (a, b)) == [195.0, 395.0]
    assert k.escolhido[aju.PECAS] == []


def test_dividir_por_dois_pontos_na_vista_plana_e_pelo_scu(k):
    vista = vt.VistaTrabalho("Frente", (0.0, 5.0, 0.0), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0))
    k.abrir_vista(vista)
    k.definir_selecao({k.c})
    k.usar(ch.DIVIDIR)
    k.escolhido[aju.PECAS] = [k.c]
    k.painel_chapas.onde.definir_valor(aju.DOIS_PONTOS)
    k.painel_chapas._ao_mudar()  # noqa: SLF001
    assert k.papel == aju.PONTOS and k.quadro.ferramenta == qd.AJUSTE_2
    for z in (9.0, 11.0):
        k.quadro.marcar((22.25, 5.0, z))
    assert k.aplicar_ajuste() and len(k.edificio.chapas_metalicas) >= 2
    assert sorted(round(1000 * c.medidas[1]) for c in k.edificio.chapas_metalicas[-2:]) == [250, 350]        # de 400 de altura
    k.abrir_3d()
    k.usar(ch.JUNTAR)
    for c in k.edificio.chapas_metalicas[-2:]:
        k._pecas_do_ajuste([c.id])  # noqa: SLF001
    assert k.aplicar_ajuste() and 1000 * k.edificio.chapas_metalicas[-1].medidas[0] == pytest.approx(600.0)
    k.usar(ch.DIVIDIR)
    k.painel_chapas.onde.definir_valor(aju.XY)
    k.scu, k.scu_no_edificio = vt.VistaTrabalho("SCU", (22.3, 5.0, 10.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)), False
    k.painel_chapas._ao_mudar()  # noqa: SLF001
    assert k.escolhido[aju.PECAS] == [k.edificio.chapas_metalicas[-1].id]              # a que se juntou continua escolhida
    assert k.quadro_3d.scu_em_uso and k.aplicar_ajuste()


def test_chanfrar_cantos_e_lados(k):
    k.usar(ch.CHANFRAR)
    p = k.painel_chapas
    clicar(k, (22.59, 5.01, 10.0))
    clicar(k, (22.59, 5.39, 10.0))
    clicar(k, (22.59, 5.01, 10.0))                      # o segundo clique tira
    assert list(k.lugares[k.c]) == [2] and k.aplicar_ajuste()
    assert len(achar(k, k.c).contorno) == 5
    p.corte.definir_valor(ch.SOLDA)
    k.painel_chapas._ao_mudar()  # noqa: SLF001
    assert k.lugares == {} and not p.botao.isEnabled()
    clicar(k, (22.02, 5.2, 10.0))
    assert k.aplicar_ajuste() and [b[1:] for b in achar(k, k.c).bordas] == [(45.0, 2.0, ps.CHANFRO_NA_FRENTE)]
    p.todos_os_cantos.setChecked(True)
    k._pecas_do_ajuste([k.c]) if k.c not in k.escolhido[aju.PECAS] else None  # noqa: SLF001
    assert k.aplicar_ajuste() and len(achar(k, k.c).bordas) == 5
    assert k.tirar_das_chapas() and achar(k, k.c).bordas == []


def test_furo_oblongo_de_um_e_de_todos(k):
    k.usar(ch.OBLONGO)
    p = k.painel_chapas
    p.todos_os_furos.setChecked(False)
    assert "Tabela 15" in p.resumo.text()
    clicar(k, (22.1, 5.1, 10.0))
    assert k.aplicar_ajuste()
    assert [o[:4] for o in achar(k, k.c).oblongos] == [(0.1, 0.1, 21.0, 25.0)] and len(achar(k, k.c).furos) == 1
    p.todos_os_furos.setChecked(True)
    p.furo.definir_valor(tc.POR_MEDIDA)
    p.comprimento.definir_valor(0.05)
    k.painel_chapas._ao_mudar()  # noqa: SLF001
    assert k.aplicar_ajuste() and [o[3] for o in achar(k, k.c).oblongos] == [50.0, 50.0]


def test_ampliar_e_recusa_com_o_motivo(k):
    k.definir_selecao({k.c})
    k.usar(ch.CONTORNO)
    assert k.escolhido[aju.PECAS] == [k.c] and "620 × 420" in k.painel_chapas.resumo.text()
    assert k.aplicar_ajuste() and achar(k, k.c).medidas == pytest.approx((0.62, 0.42))
    clicar(k, (21.5, 0.0, 10.0))                        # uma viga não serve
    assert k.escolhido[aju.PECAS] == []
    k.usar(ch.DOBRAR)
    k.painel_chapas.altura.definir_valor(0.012)
    clicar(k, (22.57, 5.2, 10.0))
    assert "mm com este raio" in k.painel_chapas.resumo.text() and not k.painel_chapas.botao.isEnabled()
