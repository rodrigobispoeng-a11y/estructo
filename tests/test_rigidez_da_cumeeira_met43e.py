"""MET.43e: a rigidez calculada da cumeeira contra a do modelo, e a mola que ela põe entre as duas águas (D-4494).

Oráculo à mão, pelo método das forças em meio pórtico (Hibbeler, *Structural Analysis*, 8.ª ed., cap. 10). O pórtico e a carga são simétricos: na cumeeira só há a força
horizontal F e o momento M, e o meio pórtico é um balanço engastado no pé do pilar. As duas condições na cumeeira são o deslocamento horizontal nulo e o giro igual a
metade da quebra da mola, M/(2K). Os coeficientes são ∫ m·m/(E·I) + ∫ n·n/(E·A) na viga (V de vão, S de subida) e no pilar (H).
"""
from __future__ import annotations

import math

import numpy as np
import pytest
from test_joelho_e_cumeeira_as4h import VIGA, H, S, V, W, Y, portico
from test_rigidez_da_base_met43c import leitura, levar, placa_fixa
from test_rigidez_da_emenda_met43d import linha, molas
from test_rigidez_no_portico_met43 import E_ACO, EI, com

from estructo.aco import rigidez_ligacao as rl
from estructo.aco.secoes import secao
from estructo.aplicacoes import ligacoes_do_portico as lp
from estructo.aplicacoes import ligacoes_do_projeto as lj
from estructo.aplicacoes import rigidez_ate_estabilizar as rep
from estructo.aplicacoes import rigidez_no_portico as rp
from estructo.aplicacoes.pilares_do_modelo import portico_resolvido
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import ligacoes_projeto as lgp

AGUA = math.hypot(V, S)


@pytest.fixture
def g():
    g = portico()
    for b in (g.C1, g.C2, g.V1, g.V2):
        b.sem_peso_proprio = True
    g.V1.carga_permanente = g.V2.carga_permanente = 10.0
    return g


def com_cumeeira(g, vezes: float, vao: float = 2 * AGUA, ei: float = EI):
    lida = leitura(g)
    x = lj.nova(lida, [next(x for x in lida.lugares if x.no == lgp.CUMEEIRA)])
    x.origem = lgp.DIGITADOS
    sj = float(f"{vezes * ei / vao:.6g}")
    x.resultado = {"ok": True, "aproveitamento": 0.8, "assinatura": lgp.assinatura(x.entrada),
                   "rigidez": {"viga": {"sj": sj, "sj_ini": sj, "ei": ei, "momento": 40.0, "caso": "ELU 1", "medida": True}}}
    g.h.executar(lgp.guardar(g.e, x))
    return sj


def braco_a_mao(k: float) -> float:
    """M/F na cumeeira. Do lado esquerdo, com a origem na cumeeira: `x` para o pilar, `y` para baixo; momento positivo traciona embaixo."""
    ea, w = E_ACO * secao(W).area, 1.0                                                       # a carga é por metro de barra
    u, p = np.polynomial.legendre.leggauss(12)
    trechos = []
    for L, em in ((AGUA, lambda t: (t * V, t * S, w * AGUA * t, w * AGUA * V * t * t / 2, V / AGUA, S / AGUA)),                 # a água: peso até ali e o momento dele
                  (H, lambda t: (V, S + t * H, w * AGUA, w * AGUA * V / 2, 0.0, 1.0))):
        for a, b in zip(u, p):
            _x, y, peso, m_peso, cos, sen = em((a + 1) / 2)
            trechos.append((L * b / 2, np.array([-y, 1.0]), -m_peso, np.array([cos, 0.0]), peso * sen))        # F comprime a água e traciona fora ao descer
    d = sum(q * (np.outer(m, m) / EI + np.outer(n, n) / ea) for q, m, _m0, n, _n0 in trechos)
    r = sum(q * (m * m0 / EI + n * n0 / ea) for q, m, m0, n, n0 in trechos)
    d[1, 1] += 1 / (2 * k)                                                                   # a metade da quebra
    f, m = np.linalg.solve(d, -r)
    return m / abs(f)


def na_cumeeira(g) -> float:
    e = lp.Esforcos(g.projeto, g.e, portico_resolvido(g.projeto, g.e, "teste", extras=False))
    x = next(x for x in leitura(g).lugares if x.no == lgp.CUMEEIRA)
    _n, s, _r = e._na_ponta(x.pontas[0])
    k = int(abs(s[:, 4]).argmax())
    return abs(s[k, 4]) / math.hypot(s[k, 0], s[k, 2])


@pytest.mark.parametrize("k", [None, 1000.0, 4000.0, 20000.0])
@pytest.mark.parametrize("qual", ["V1", "V2"])
def test_portico_de_duas_aguas_a_mao(g, k, qual):
    if k:
        getattr(g, qual).semirrigidas = {"fim": {"sj": k}}
    assert na_cumeeira(g) == pytest.approx(abs(braco_a_mao(k or 1e12)), rel=0.01)


@pytest.mark.parametrize("vezes, classe, diverge", [(25.2, rl.RIGIDA, False), (24.8, rl.SEMIRRIGIDA, True), (0.51, rl.SEMIRRIGIDA, True), (0.49, rl.ROTULADA, True)])
@pytest.mark.parametrize("trocada", [False, True])
def test_classe_com_o_vao_das_duas_aguas(g, vezes, classe, diverge, trocada):
    """L de joelho a joelho, pelas duas águas, com qualquer das vigas lançada antes."""
    if trocada:
        g.e.barras_metalicas.reverse()
    x = next(x for x in leitura(g).lugares if x.no == lgp.CUMEEIRA)
    vao = lj.vao_da_ponta(leitura(g), x, x.pontas[0])
    assert vao == pytest.approx(2 * (V - 0.155) * AGUA / V, rel=0.001)
    com_cumeeira(g, vezes, vao)
    c = linha(g)
    assert (c.classe, c.diverge, c.modelo.nome) == (classe, diverge, rp.ENGASTADA)


@pytest.mark.parametrize("vezes", [8.0, 0.3])
def test_levar_poe_uma_mola_so_e_desfaz(g, vezes):
    """As duas águas iguais são duas ocorrências do mesmo detalhe, e a mola é uma."""
    sj = com_cumeeira(g, vezes)
    r = levar(g)
    assert [m["sj"] for b in g.e.barras_metalicas for m in b.semirrigidas.values()] == [sj] and molas(g) == 1
    assert rp.pontas(r) == "1 cumeeira" and not linha(g).diverge and rp.avisos_da_central(g.projeto, g.e) == []
    g.h.desfazer()
    assert molas(g) == 0 and linha(g).diverge


@pytest.mark.parametrize("qual", ["V1", "V2"])
def test_articulada_em_qualquer_das_aguas_conta(g, qual):
    com_cumeeira(g, 8.0)
    com(g, getattr(g, qual).id, articulada_fim=True)
    assert linha(g).modelo.nome == rp.ROTULADA and linha(g).diverge


def test_altura_variavel_e_a_emenda_no_meio_da_agua():
    """Com uma emenda numa das águas, o vão dela e o da cumeeira são o mesmo."""
    g = portico(viga=VIGA)
    com_cumeeira(g, 8.0)
    levar(g)
    assert molas(g) == 1 and not linha(g).diverge
    g = portico()
    fim, meio = g.V1.fim, (V / 2, Y, H + S / 2)
    g.V1.fim = meio
    g.e.barras_metalicas.append(bm.BarraMetalica("V3", inicio=meio, fim=fim, perfil=W, funcao=g.V1.funcao))
    lida = leitura(g)
    vaos = [lj.vao_da_ponta(lida, x, p) for x in lida.lugares if x.no in lgp.DE_DUAS for p in x.pontas]
    assert len(vaos) >= 2 and vaos == pytest.approx([2 * (V - 0.155) * AGUA / V] * len(vaos), rel=0.002)


def test_a_repeticao_leva_a_cumeeira(g):
    sj = com_cumeeira(g, 8.0)
    r = rep.repetir(g.projeto, g.e, calcular=placa_fixa(g.e.ligacoes_projeto[0].resultado))
    assert r.estavel and r.vezes == 2
    g.h.executar(r.diferenca)
    assert [m["sj"] for b in g.e.barras_metalicas for m in b.semirrigidas.values()] == [sj]


def test_secante_abaixo_do_limite_de_rotulada_com_a_inicial_acima(g):
    """O cálculo diz semirrígida pela inicial (0,8·E·I/L); levada a secante (0,4·E·I/L), não diverge mais, e a repetição para."""
    sj = com_cumeeira(g, 0.4)
    x = g.e.ligacoes_projeto[0]
    x.resultado["rigidez"]["viga"]["sj_ini"] = 2 * sj
    assert linha(g).classe == rl.SEMIRRIGIDA and linha(g).diverge
    r = rep.repetir(g.projeto, g.e, calcular=placa_fixa(x.resultado))
    assert r.estavel and r.vezes == 2
    levar(g)
    assert molas(g) == 1 and not linha(g).diverge and rp.avisos_da_central(g.projeto, g.e) == []
