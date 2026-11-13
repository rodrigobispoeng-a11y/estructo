"""V.1b: leitura dos esforços do solver para o `EsforcoViga` (D-289).

Oráculo à mão: viga biapoiada V1 da grelha (`_grelha_v1`, de (0; 0) a (4; 0), apoios nos centros dos pilares,
q = 5 kN/m permanente): M(s) = q·s·(L − s)/2, V(s) = q·(L/2 − s), T = 0, com M > 0 tracionando embaixo e V = dM/ds
(convenção da viga). A combinação de ELU com γ = 1,4 multiplica tudo por 1,4; a quase permanente, por 1,0."""
from __future__ import annotations

import math

import pytest

from estructo.analitico import combinacoes as cm
from estructo.fundacoes.blocos import cargas as cb
from estructo.vigas import leitura as lt
from estructo.vigas.esforcos import ELS_QP, ELU, SOLVER
from test_solver_snapshot import _grelha_v1

Q, L = 5.0, 4.0
ELU1 = cm.CombinacaoAnalise("ELU1", cb.ELU, (("Permanente", 1.4),))
QP1 = cm.CombinacaoAnalise("QP1", cb.QUASE_PERMANENTE, (("Permanente", 1.0),))


def _viga():
    s = _grelha_v1(Q)
    r = cm.resolver_casos(s)
    vid = next(o.elemento_id for b in s.barras if b.tipo == "grelha_viga" for o in b.origem if o.papel == "barra")
    return s, r, vid


def test_biapoiada_da_grelha_na_convencao_da_viga():
    s, r, vid = _viga()
    assert len(lt.barras_da_viga(s, vid)) == 4
    e = lt.esforco_do_solver(s, r, [ELU1, QP1], vid, divisoes=4)
    assert e.origem == SOLVER and not e.dimensiona and e.problemas(L) == []
    elu, qp = e.do_tipo(ELU)[0], e.do_tipo(ELS_QP)[0]
    assert elu.x[0] == pytest.approx(0.0) and elu.x[-1] == pytest.approx(L)
    for x, m, v, t in zip(elu.x, elu.m, elu.v, elu.t):
        assert m == pytest.approx(1.4 * Q * x * (L - x) / 2, abs=1e-9)
        assert v == pytest.approx(1.4 * Q * (L / 2 - x), abs=1e-9)
        assert t == pytest.approx(0.0, abs=1e-9)
    assert qp.valor("m", 2.0) == pytest.approx(Q * L ** 2 / 8, abs=1e-9)
    assert qp.valor("m", 1.25) == pytest.approx(Q * 1.25 * (L - 1.25) / 2, abs=1e-9)   # estação da malha de 0,25
    env = e.envoltoria(ELU)
    assert max(env.m_max) == pytest.approx(1.4 * Q * L ** 2 / 8, abs=1e-9)


def test_recusas():
    s, r, vid = _viga()
    with pytest.raises(lt.ErroLeitura, match="Nenhuma barra"):
        lt.esforco_do_solver(s, r, [ELU1], vid, tipo=lt.PORTICO)
    with pytest.raises(lt.ErroLeitura, match="Sem combinações"):
        lt.esforco_do_solver(s, r, [], vid)


def _continua(l1: float, l2: float, angulo: float, q: float = 10.0):
    """Viga contínua de dois vãos da grelha, eixo na direção `angulo` (múltiplo de 90°), pilares nos apoios (apoio
    simples em Z no centroide, G7 desligado), carga uniforme q. Os apoios prendem só o giro em torno do eixo da viga
    (torção; RX com o eixo em X, RY com o eixo em Y), para a flexão ficar livre como na viga contínua clássica."""
    from dataclasses import replace

    from estructo.analitico import cargas
    from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
    from estructo.modelo import elementos as el
    from test_grelha_pavimento import _gerar, _pilar

    ed = Edificio("G", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                  Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    proj = Projeto(edificios=[ed])
    fund, cob = ed.pavimentos
    proj.criterios.append(Criterio("grelha_plastifica_lajes_vigas", 0.0, "edifício", ed.id))
    proj.criterios.append(Criterio("grelha_apoio_elastico_independente", 0.0, "edifício", ed.id))

    def p(s):
        return (1.0 + s * math.cos(angulo), -2.0 + s * math.sin(angulo))

    for i, s in enumerate((0.0, l1, l1 + l2), 1):
        _pilar(ed, f"P{i}", *p(s), fund, fund)
    v = el.Viga("V1", b=0.2, h=0.5, pontos=[p(0.0), p(l1 + l2)])
    v.cargas.append(el.CargaAplicada("Permanente", q))
    cob.vigas.append(v)
    s = cargas.carregar_grelha(proj, ed, _gerar(proj, ed, cob), cob.id)
    assert s.erros == []
    em_x = abs(math.cos(angulo)) > 0.5
    garfo = (False, False, True, em_x, not em_x, False)
    s = replace(s, vinculos=tuple(replace(x, restricoes=garfo) for x in s.vinculos))
    return s, cm.resolver_casos(s), v.id


@pytest.mark.parametrize("l1, l2, angulo", [(3.07, 3.038, math.pi), (4.0, 3.0, math.pi / 2), (3.07, 3.038, 0.0),
                                            (4.0, 3.0, -math.pi / 2)])
def test_continua_girada_com_salto_de_v_no_apoio(l1, l2, angulo):
    """Equação dos três momentos para dois vãos com carga uniforme e apoios simples nas pontas:
    MB = −q·(l1³ + l2³)/(8·(l1 + l2)); V à esquerda de B = −q·l1/2 + MB/l1 e à direita = q·l2/2 − MB/l2. O salto
    tem de sair na ordem (esquerda, direita) e no mesmo s, nas quatro direções do eixo (os vãos 3,07 + 3,038
    davam a emenda fora de ordem antes da correção da revisão)."""
    q = 10.0
    s, r, vid = _continua(l1, l2, angulo, q)
    d = lt.esforco_do_solver(s, r, [QP1], vid, divisoes=3).diagramas[0]
    assert all(b >= a for a, b in zip(d.x, d.x[1:]))
    mb = -q * (l1 ** 3 + l2 ** 3) / (8 * (l1 + l2))
    assert d.valor("m", l1) == pytest.approx(mb, rel=1e-6)
    assert d.valor("v", l1, "esq") == pytest.approx(-q * l1 / 2 + mb / l1, rel=1e-6)
    assert d.valor("v", l1, "dir") == pytest.approx(q * l2 / 2 - mb / l2, rel=1e-6)
    assert d.valor("v", 0.0, "dir") == pytest.approx(q * l1 / 2 + mb / l1, rel=1e-6)
    assert all(isinstance(x, float) for x in d.m)


def test_recusa_trecho_rigido_horizontal():
    """Ligação no pilar do pórtico (offset com componente horizontal): sem o eixo da viga, a posição não sai (V.1c)."""
    from dataclasses import replace

    from estructo.analitico import contrato as ct

    s, r, vid = _viga()
    b = lt.barras_da_viga(s, vid)[0]
    off = ct.Offset("OFF-T", b.no_i, (0.10, 0.0, 0.0), "face_pilar", (0.1, 0.0, 0.0), "teste")
    s2 = replace(s, offsets=s.offsets + (off,),
                 barras=tuple(replace(x, offset_i="OFF-T") if x.id == b.id else x for x in s.barras))
    with pytest.raises(lt.ErroLeitura, match="informe o eixo"):
        lt.esforco_do_solver(s2, r, [ELU1], vid)
