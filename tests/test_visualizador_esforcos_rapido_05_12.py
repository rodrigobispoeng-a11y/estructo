"""IU.F7 (05/12/2026): o visualizador de esforços reusa os esforços dos casos nas estações entre cenas.

A troca de combinação ou de grandeza refazia, na linha da tela, os esforços de todos os casos em todas as estações
(4 s por troca no edifício do Eng. Rodrigo). Agora um avaliador por modelo guarda esses esforços e as cargas locais
da barra ficam no índice do snapshot. Os números têm de ser os mesmos, bit a bit, de uma cena feita do zero.

Oráculo independente: balanço de comprimento L com carga uniforme Q, M(base) = Q·L²/2 e V(base) = Q·L (estática);
combinação 1,4·Q e envoltória das duas combinações.
"""
from __future__ import annotations

from dataclasses import replace

import pytest

from estructo.analitico import combinacoes as cm
from estructo.analitico import contrato as ct
from estructo.analitico import visualizador_esforcos as ve
from estructo.analitico import visualizador_grelha as vg
from estructo.fundacoes.blocos import cargas as cb
from test_solver_snapshot import _pilar_isolado
from test_visualizador_esforcos import _janela

Q, L = 2.0, 3.0


def _balanco_dois_casos():
    s = _pilar_isolado()
    b = s.barras[0]
    s = ct.com_hash(replace(s, casos=(ct.CasoAnalise("G", "ELS", "teste"), ct.CasoAnalise("Lateral", "ELS", "teste")),
                            cargas=(ct.CargaBarra("Q1", "Lateral", b.id, (0.0, Q, 0.0), ()),
                                    ct.CargaBarra("Q2", "G", b.id, (0.0, Q / 2, 0.0), ()))))
    combs = [cm.CombinacaoAnalise("ELU1", cb.ELU, (("Lateral", 1.4), ("G", 1.0)), "teste"),
             cm.CombinacaoAnalise("ELU2", cb.ELU, (("Lateral", 1.0), ("G", 1.4)), "teste")]
    return s, b, cm.resolver_casos(s), combs


def _pontos(sc):
    return {k: tuple((p.t, p.valor, p.base, p.direcao) for p in d.pontos) for k, d in sc.diagramas.items()}


def test_avaliador_reusado_da_os_mesmos_numeros_de_uma_cena_do_zero():
    s, b, r, combs = _balanco_dois_casos()
    av = ve.avaliador(s, r)
    alvos = [*vg.envoltorias(combs), *combs, vg.combinacao_do_caso("Lateral")]
    for c in alvos:
        for g in ve.GRANDEZAS:
            reusada = ve.cena(s, r, c, g, divisoes=4, avaliador=av)
            do_zero = ve.cena(s, r, c, g, divisoes=4)
            assert _pontos(reusada) == _pontos(do_zero), (c.nome, g)          # igualdade exata, não aproximada
    # oráculo: a combinação ELU1 na base, 1,4·Q + 1,0·Q/2 = 3,8 kN/m
    q1 = 1.4 * Q + 1.0 * Q / 2
    m = max((ve.cena(s, r, combs[0], g, avaliador=av) for g in ("My", "Mz")),
            key=lambda sc: max(abs(sc.maximo), abs(sc.minimo)))
    assert max(abs(m.maximo), abs(m.minimo)) == pytest.approx(q1 * L * L / 2, rel=1e-9)


def test_cargas_locais_da_barra_calculadas_uma_vez_por_caso():
    s, b, r, _c = _balanco_dois_casos()
    res = r["Lateral"]
    eixos = res.eixos[b.id]
    u1, p1 = cm._cargas_locais(s, b.id, "Lateral", eixos, L)
    u2, p2 = cm._cargas_locais(s, b.id, "Lateral", eixos, L)
    assert u1 is u2 and p1 is p2
    # a carga global (0, Q, 0) nos eixos locais é a projeção em cada eixo
    (a, fim, q), = u1
    assert (a, fim) == (0.0, L)
    assert q == pytest.approx(tuple(Q * e[1] for e in eixos), abs=1e-12)
    # outro caso, outra entrada
    ug, _pg = cm._cargas_locais(s, b.id, "G", r["G"].eixos[b.id], L)
    assert ug is not u1


def test_janela_guarda_o_avaliador_entre_trocas(qtbot):
    j, _p, _b = _janela(qtbot)
    av = j._avaliador
    assert av is not None
    j.redesenhar()
    j.resultado.setCurrentIndex(j.resultado.findData("Vz"))
    j.redesenhar()
    assert j._avaliador is av                       # a troca de grandeza não cria outro avaliador
    assert ("F", j.discretizacao.value()) in j._aquecidas
