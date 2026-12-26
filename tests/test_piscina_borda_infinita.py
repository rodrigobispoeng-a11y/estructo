"""Borda infinita (vertedouro) da piscina: nível d'água por bacia (pedido do coordenador, 28/11/2026; hipótese D-832).

Geometria (a piscina padrão de `test_piscina_ps3_modelo._edificio`, vão 4,0 × 2,0 m, laje h = 25 cm, topo das paredes
na cota 1,20 m, folga 0), reorganizada à mão:
- PA1: três lados em U (esquerda, baixo e cima), topo 1,20 m;
- PA3: o lado direito (x = 2,10), mais baixo, dfs = 0,60 → topo 0,60 m (a parede externa da calha);
- PA2: a borda infinita em x = 1,00 (de y = −1,10 a 1,10), dfs = 0,05 → topo 1,15 m.

Contas à mão:
- sem marcar a borda, a água passa dos dois lados da PA2 e a PA2 não é extravasor (revisão B1): uma bacia só, nível no
  topo mais baixo do contorno, 0,60 m (a PA3). É o que o cálculo fazia; para o tanque principal, contra a segurança;
- com a PA2 marcada «borda infinita», duas bacias: o tanque (x < 0,90) com o nível no menor topo entre o contorno dele
  e a borda, mín(1,20; 1,15) − 0 = 1,15 m; a calha (1,10 < x < 2,00) com mín(1,20; 0,60; 1,15) = 0,60 m;
- pressão da água na face interna, no pé da parede esquerda (cota da superfície média do fundo, −0,125):
  γw·(1,15 + 0,125) = 10·1,275 = 12,75 kPa; na calha, no pé da PA3: 10·(0,60 + 0,125) = 7,25 kPa;
- fundo: no tanque γw·(1,15 − 0) = 11,5 kPa; na calha γw·(0,60 − 0) = 6,0 kPa.
As contas acima são com a lâmina sobre a borda nula (critério `piscinas_lamina_borda` = 0). Com o padrão de 3 cm, o
tanque, cujo nível é o da borda, sobe para 1,15 + 0,03 = 1,18 m; a calha, limitada pela PA3 (0,60 < 1,15), não muda.
"""
import sys

import pytest

sys.path.insert(0, "tests")
from test_piscina_ps3_modelo import _edificio, _projeto_com

from estructo.modelo.piscinas import Parede
from estructo.piscinas import analise as an
from estructo.piscinas import modelo as pm


def _com_calha(marcar: bool):
    e, pav, pis = _edificio()
    pa1 = next(p for p in pav.paredes if p.id == pis.paredes[0])
    X, Y = 2.1, 1.1
    pa1.pontos = [(X, -Y), (-X, -Y), (-X, Y), (X, Y)]
    pa3 = Parede(nome="PA3", pontos=[(X, -Y), (X, Y)], espessura=0.20, altura=1.45 - 0.60, dfs=0.60)
    pa2 = Parede(nome="PA2", pontos=[(1.0, -Y), (1.0, Y)], espessura=0.20, altura=1.45 - 0.05, dfs=0.05,
                 borda_infinita=marcar)
    pav.paredes += [pa3, pa2]
    pis.paredes += [pa3.id, pa2.id]
    return e, pav, pis


def test_sem_borda_marcada_uma_bacia_no_topo_mais_baixo():
    e, pav, pis = _com_calha(False)
    ent = pm.entrada_da_piscina(e, pav, pis, malha=0.3)
    assert len(ent.regioes_agua) == 2
    assert ent.nivel_agua == pytest.approx(0.60)
    assert [ent.nivel_da_regiao(i) for i in range(2)] == [pytest.approx(0.60)] * 2


def _sem_lamina(e, pav, pis):
    return pm.entrada_da_piscina(e, pav, pis, projeto=_projeto_com(e, piscinas_lamina_borda=0.0), malha=0.3)


def test_borda_infinita_separa_as_bacias():
    e, pav, pis = _com_calha(True)
    ent = _sem_lamina(e, pav, pis)
    assert ent.nivel_em((-1.0, 0.0)) == pytest.approx(1.15)       # tanque
    assert ent.nivel_em((1.5, 0.0)) == pytest.approx(0.60)        # calha
    assert ent.nivel_em((5.0, 0.0)) is None                       # fora da água
    assert ent.nivel_agua == pytest.approx(1.15)                  # o maior (wk pela altura, a favor da segurança)


def test_lamina_padrao_so_no_tanque():
    e, pav, pis = _com_calha(True)
    ent = pm.entrada_da_piscina(e, pav, pis, malha=0.3)              # padrão do catálogo: 3 cm
    assert ent.nivel_em((-1.0, 0.0)) == pytest.approx(1.18)
    assert ent.nivel_em((1.5, 0.0)) == pytest.approx(0.60)


def test_pressoes_por_bacia_a_mao():
    e, pav, pis = _com_calha(True)
    ent = _sem_lamina(e, pav, pis)
    m = an.montar_malha(ent)
    z = -0.125
    assert an.pressao_lado(ent, "AGUA", "piscina", 0, z, True, zw=ent.nivel_em((-1.0, 0.0))) == pytest.approx(12.75)
    assert an.pressao_lado(ent, "AGUA", "piscina", 0, z, True, zw=ent.nivel_em((1.5, 0.0))) == pytest.approx(7.25)
    cascas = an._cascas_do_caso(ent, m, "AGUA")
    fundo = {}
    for k, q in enumerate(m.cascas):
        if m.superficies[m.superficie[k]].tipo != "laje" or m.lado[k][1] != "piscina":
            continue
        x = sum(m.nos[i][0] for i in q) / 4
        fundo.setdefault("tanque" if x < 0.9 else "calha", set()).add(round(-cascas[k].pressao[0], 6))
    assert fundo == {"tanque": {11.5}, "calha": {6.0}}
    # a parede esquerda (PA1.2, x = −2,10) só vê o tanque; a PA3 só a calha
    for nome, zw in (("PA1.2", 1.15), ("PA3", 0.60)):
        sup = next(s for s in m.superficies if s.nome == nome)
        for k in sup.elementos:
            assert zw in [v for v in m.nivel_lado[k] if v is not None]
