"""VI.11f6 (D-2936): os lances e o patamar da escada como lajes inclinadas dentro do pórtico em Modelo VI, como o superelemento do TQS.

O caso é o U do BOT4 (`test_patamar_solto_bot4`): E1 sobe de (0; 0,6; 0,20) a (4; 0,6; 1,60), o patamar L1 vai de x = 4,0 a 5,2 e de
y = 0 a 2,5 na cota 1,60, e o E2 sobe de (4; 1,9; 1,60) a (0; 1,9; 3,00). O pé está na VE2 (cota 0,20) e o topo na V4 (cota 3,00).
Oráculos à mão: a malha de 0,35 m com origem em zero, a seção de cada barra (A ÷ 10, I × 0,3 e torção ÷ 6 com a largura na inclinação) e a
estática do corpo livre da escada inteira cortada em x = 0.
"""
from __future__ import annotations

import math

import numpy as np
import pytest

from estructo.analitico import cargas as cg
from estructo.analitico import escadas_no_portico as ep
from estructo.analitico import portico
from estructo.analitico import transferencia as tr
from estructo.analitico.solver import snapshot as ss
from estructo.geometria.secoes import j_retangulo
from estructo.modelo import Criterio
from estructo.modelo import elementos as el

from test_patamar_solto_bot4 import PP_LANCE, PP_PATAMAR
from test_patamar_solto_bot4 import _caso as caso_bot4

CASOS = ("PP", "Permanente", "Variável")
ESCADA = ("E1", "E2", "L1")


def _transferir(ligado=1, mudar=lambda ed, tipo: None):
    proj, ed, tipo = caso_bot4()
    ed.modelo_estrutural = "VI"
    mudar(ed, tipo)
    proj.criterios.append(Criterio("portico_vi_escadas", ligado, "edifício", ed.id))
    return tr.transferir_edificio(proj, ed, cg.carregar_portico(proj, ed, portico.gerar(proj, ed)), isolar=False).portico


@pytest.fixture(scope="module")
def com():
    return _transferir()


@pytest.fixture(scope="module")
def sem():
    return _transferir(0)


def _xyz(s):
    return {n.id: np.array((n.x, n.y, n.z)) for n in s.nos}


def _barras(s, elemento, motivo=ep.MOTIVO):
    return [b for b in s.barras if b.origem and b.origem[0].elemento_id == elemento and b.origem[0].motivo == motivo]


def _total(s, caso):
    r = ss.resolver_snapshot(s, caso)
    return r, sum(v[2] for v in r.reacoes.values())


def test_malha_na_coordenada_da_laje_e_no_plano_do_lance(com):
    """E1, largura 1,20 em y = 0,6: bordas em 0 e 1,2; linhas de 0,35 em y = 0,35, 0,70 e 1,05; transversais de x = 0,35 a 3,85. No
    patamar, x = 4,20, 4,55 e 4,90 e y = 0,35 a 2,45 menos a que fica a menos de 2 cm da borda (nenhuma)."""
    assert com.erros == []
    p = _xyz(com)
    longas, transversais = [], []
    for b in _barras(com, "E1"):
        a, c = p[b.no_i], p[b.no_j]
        for q in (a, c):
            assert q[2] == pytest.approx(0.20 + 1.40 * q[0] / 4.0, abs=1e-5)
        (longas if abs(a[1] - c[1]) < 1e-6 else transversais).append((a, c))
    assert sorted({round(a[1], 3) for a, _c in longas}) == [0.35, 0.70, 1.05]
    assert sorted({round(a[0], 3) for a, _c in transversais}) == [round(0.35 * k, 3) for k in range(1, 12)]
    bordas = _barras(com, "E1", ep.MOTIVO_BORDA)
    assert sorted({round(p[b.no_i][1], 3) for b in bordas}) == [0.0, 1.2]
    do_patamar = _barras(com, "L1")
    assert sorted({round(p[b.no_i][0], 3) for b in do_patamar if abs(p[b.no_i][0] - p[b.no_j][0]) < 1e-6}) == [4.2, 4.55, 4.9]
    # os lances chegam aos nós do patamar
    nos_l1 = {n for b in do_patamar for n in (b.no_i, b.no_j)}
    chegam = {n for e in ("E1", "E2") for b in _barras(com, e) for n in (b.no_i, b.no_j) if abs(p[n][0] - 4.0) < 1e-6}
    assert chegam and chegam <= nos_l1


def test_rigidez_das_barras(com):
    """h 10: longitudinal e transversal de 0,35 × 0,10, borda de 0,0175 × 0,10; área ÷ 10; na ELU inércias × 0,3 e torção ÷ 6; na
    transversal a torção é a da largura medida na inclinação, 0,35 / cos(atan(1,4 / 4))."""
    secoes = {x.id: x for x in com.secoes}
    p = _xyz(com)
    cosseno = 4.0 / math.hypot(4.0, 1.4)
    na_inclinacao = j_retangulo(0.35 / cosseno, 0.10) / j_retangulo(0.35, 0.10)
    for motivo, largura in ((ep.MOTIVO, 0.35), (ep.MOTIVO_BORDA, 0.0175)):
        barras = _barras(com, "E1", motivo)
        assert barras
        for b in barras:
            m = dict(b.modificadores)["ELU_vertical"]
            transversal = abs(p[b.no_i][0] - p[b.no_j][0]) < 1e-6
            assert secoes[b.secao_id].area == pytest.approx(largura * 0.10)
            assert m == pytest.approx((0.1, 0.3, 0.3, (na_inclinacao if transversal else 1.0) / 6.0))
            assert dict(b.modificadores)["ELS"][:3] == pytest.approx((0.1, 1.0, 1.0))


def test_pesos_e_reacoes_iguais_aos_de_antes(com, sem):
    """Só muda por onde a carga desce: a soma das reações é a mesma com e sem a escada no pórtico, e o peso da escada é o do somatório."""
    for caso in CASOS:
        assert _total(com, caso)[1] == pytest.approx(_total(sem, caso)[1], rel=1e-6)
    p = _xyz(com)
    dono = {b.id: b for e in ESCADA for b in _barras(com, e)}
    peso = {e: np.zeros(4) for e in ESCADA}
    for c in com.cargas:
        if c.caso == "PP" and c.barra_id in dono:
            b = dono[c.barra_id]
            a, z = p[b.no_i], p[b.no_j]
            w = -c.q[2] * math.dist(a, z)
            peso[b.origem[0].elemento_id] += w * np.array((1.0, *(a + z) / 2))
    centros = {"E1": (2.0, 0.6), "E2": (2.0, 1.9), "L1": (4.6, 1.25)}
    for e, total in (("E1", PP_LANCE), ("E2", PP_LANCE), ("L1", PP_PATAMAR)):
        assert peso[e][0] == pytest.approx(total, rel=1e-3)
        assert peso[e][1:3] / peso[e][0] == pytest.approx(centros[e], abs=1e-3)      # a resultante no centro da peça


def test_empuxo_pela_estatica_do_corpo_livre(com):
    """A escada cortada em x = 0: V soma o peso, os empuxos do pé e do topo são iguais e contrários e, com o braço de 2,80 m entre as cotas
    0,20 e 3,00, H · 2,80 + My do pé e do topo = 2 · PP_LANCE · 2,0 + PP_PATAMAR · 4,6. A viga de cima é puxada para a escada."""
    r = ss.resolver_snapshot(com, "PP")
    p = _xyz(com)
    F, M = {"E1": np.zeros(3), "E2": np.zeros(3)}, np.zeros(3)
    for e in F:
        for motivo in (ep.MOTIVO, ep.MOTIVO_BORDA):
            for b in _barras(com, e, motivo):
                pontas = [k for k, n in enumerate((b.no_i, b.no_j)) if abs(p[n][0]) < 1e-6]
                if len(pontas) != 1:
                    continue                                                       # a transversal sobre o apoio, se houver
                k, n = pontas[0], (b.no_i, b.no_j)[pontas[0]]
                R, s = np.array(r.eixos[b.id]), np.array(r.esforcos[b.id][6 * pontas[0]:6 * pontas[0] + 6])
                F[e] += R.T @ s[:3]
                M += R.T @ s[3:] + np.cross(p[n], R.T @ s[:3])
    W = 2 * PP_LANCE + PP_PATAMAR
    assert F["E1"][2] + F["E2"][2] == pytest.approx(W, rel=2e-3)
    assert F["E1"][0] == pytest.approx(-F["E2"][0], abs=1e-3 * W)
    assert M[1] == pytest.approx(-(2 * PP_LANCE * 2.0 + PP_PATAMAR * 4.6), rel=2e-3)
    H = F["E1"][0]
    assert H > 0.0                                                                 # o apoio de baixo empurra a escada
    assert 0.6 < H * 2.80 / (2 * PP_LANCE * 2.0 + PP_PATAMAR * 4.6) <= 1.0


def test_criterio_zero_segue_como_antes(sem):
    assert not any(_barras(sem, e, m) for e in ESCADA for m in (ep.MOTIVO, ep.MOTIVO_BORDA))
    assert not any(d.codigo == "VI-ESCADA-FORA" for d in sem.diagnosticos)


@pytest.mark.parametrize("caso", ["patamar recortado", "sem viga no pé"])
def test_grupo_que_nao_entra_fica_como_antes_com_aviso(caso):
    def mudar(ed, tipo):
        if caso == "patamar recortado":
            tipo.lajes[0].contorno = [(4.0, 0.0), (5.2, 0.0), (5.2, 1.5), (4.8, 2.5), (4.0, 2.5)]
        else:
            tipo.vigas = [v for v in tipo.vigas if v.id != "VE2"]
    um, zero = _transferir(1, mudar), _transferir(0, mudar)
    avisos = [d for d in um.diagnosticos if d.codigo == "VI-ESCADA-FORA"]
    assert {d.elemento_id for d in avisos} == {"E1", "E2"}
    assert not any(_barras(um, e) for e in ESCADA)
    assert [(c.barra_id, c.caso, c.q) for c in um.cargas] == [(c.barra_id, c.caso, c.q) for c in zero.cargas]
