"""Recalque da estaca pelo FundaCalc (Aoki & Lopes, 1975), portado com os testes de oráculo do FundaCalc
(`tests/test_analise.py`, sem mudança nos valores). Caso de referência: hélice Ø80, topo 2,50 m, ponta 14,50 m, argila
até 5,45 m e argila arenosa abaixo, fck 30 MPa com agregado de arenito, 1 tf = 10 kN."""
import math

import pytest

from estructo.fundacoes.estacas.fundacalc import calculo as calc
from estructo.fundacoes.estacas.fundacalc import parametros as pm
from estructo.fundacoes.estacas.fundacalc import recalque as an

SPT = [calc.LeituraSPT(z, n) for z, n in
       {1: 2, 2: 4, 3: 6, 4: 9, 5: 16, 6: 22, 7: 17, **{z: 50 for z in range(8, 21)}}.items()]
CAMADAS = [calc.Camada(0, 5.45, "Argila"), calc.Camada(5.45, 20, "Argila arenosa")]


def caso_referencia():
    par = pm.Parametros(kn_por_tf=10.0, alfa_e=0.7, comprimento_sem_atrito=1.0)
    r = calc.calcular(calc.Estaca(pm.HELICE, 80, 14.5, 2.5, fck=30.0), CAMADAS, SPT, par)
    return r, par


def test_recalque():
    r, par = caso_referencia()
    par.indeslocavel_fim_sondagem = False            # referência calculada com 1 m
    rc = an.recalque(r, CAMADAS, par, 2140.0)
    assert 0 < rc.ws < 25e-3
    ecs = 18786.88e3
    assert 0 < rc.wp < 2140.0 * 12 / (0.5026548 * ecs)  # menor que com N constante
    # Es = α·K·N (Cintra & Aoki, 2010): hélice α = 4, argila arenosa K = 0,35 MPa, N = 50
    # → 70 MPa = 713,80 kgf/cm²
    assert [round(c["es"], 2) for c in rc.camadas] == [713.80, 713.80]
    assert an.recalque(r, CAMADAS, par, -100.0).w == 0.0
    # Mindlin: carga na superfície (c→0) recai em Boussinesq, w = q(1+ν)·2(1−ν)/(2πEr)
    q, e, nu, rr = 100.0, 1e4, 0.3, 2.0
    assert an.mindlin(q, 1e-9, rr, 0.0, e, nu) == pytest.approx(
        q * (1 - nu ** 2) / (math.pi * e * rr), rel=1e-6)


def _grupo(arranjo: str, s: float, par: pm.Parametros):
    camadas = [calc.Camada(0, 60, "Areia argilosa")]
    spt = [calc.LeituraSPT(z, min(3 + z, 50)) for z in range(1, 56)]
    r = calc.calcular(calc.Estaca(pm.HELICE, 50, 20, arranjo=arranjo, espacamento=s), camadas,
                      spt, par)
    return r, camadas


def test_recalque_do_grupo():
    """Aoki & Lopes com as cargas de todas as estacas (mesma carga em cada uma)."""
    par = pm.Parametros(indeslocavel_fim_sondagem=False)
    r, camadas = _grupo("9", 1.5, par)
    rc = an.recalque(r, camadas, par, 700.0)
    ws = rc.ws_estacas
    assert len(ws) == 9 and rc.estaca_critica == 4                 # a central é a mais recalcada
    assert ws[0] == ws[2] == ws[6] == ws[8] < ws[1] == ws[3] == ws[5] == ws[7] < ws[4]
    assert rc.ws == ws[4] and rc.fator_grupo > 1.2
    # indeslocável do grupo: máx(1 m; 2·B), B = 2·1,5 + 0,5 = 3,5 m → 7 m abaixo da ponta
    assert an.largura_bloco(r) == pytest.approx(3.5)
    assert an.profundidade_indeslocavel(r, par) == pytest.approx(7.0)
    # a parcela da própria estaca é a da estaca isolada com o mesmo indeslocável
    sete = pm.Parametros(indeslocavel_m=7.0, indeslocavel_fim_sondagem=False)
    iso, _ = _grupo(pm.ISOLADA, 1.5, sete)
    assert rc.ws_isolada == pytest.approx(an.recalque(iso, camadas, sete, 700.0).ws)
    # estacas mais afastadas interagem menos (mesmo indeslocável, 7 m, nos dois casos)
    fixo = pm.Parametros(indeslocavel_m=7.0, indeslocavel_grupo=0.0,
                         indeslocavel_fim_sondagem=False)
    perto, longe = (an.recalque(_grupo("9", s, fixo)[0], camadas, fixo, 700.0)
                    for s in (1.5, 3.0))
    assert perto.fator_grupo > longe.fator_grupo > 1.0


def test_recalque_franki_com_base():
    camadas = [calc.Camada(0, 20, "Areia argilosa")]
    spt = [calc.LeituraSPT(z, 5 + z) for z in range(1, 16)]
    par = pm.Parametros()                            # a base aumenta a ponta
    sem = calc.calcular(calc.Estaca(pm.FRANKI, 40, 8), camadas, spt, par)
    com = calc.calcular(calc.Estaca(pm.FRANKI, 40, 8, volume_base=270.0), camadas, spt, par)
    w_sem, w_com = (an.recalque(x, camadas, par, 500.0) for x in (sem, com))
    assert w_com.qp > w_sem.qp                 # a base leva mais carga à ponta
    assert w_com.ws != w_sem.ws


def test_indeslocavel_no_fim_da_sondagem():
    """Padrão: o indeslocável fica, no mínimo, no último NSPT (camada impenetrável), como no
    método original; integrar só 1 m abaixo da ponta reduz o recalque, sobretudo o do grupo."""
    r, par = caso_referencia()
    assert par.indeslocavel_fim_sondagem
    assert an.profundidade_indeslocavel(r, par) == pytest.approx(20 - 14.5)
    curto = pm.Parametros(**{**par.para_dict(), "indeslocavel_fim_sondagem": False})
    assert an.profundidade_indeslocavel(r, curto) == pytest.approx(1.0)
    assert an.recalque(r, CAMADAS, par, 2140.0).ws > an.recalque(r, CAMADAS, curto, 2140.0).ws
    # grupo de 9 estacas: o fator de grupo cresce com a profundidade integrada
    longo, raso = pm.Parametros(), pm.Parametros(indeslocavel_fim_sondagem=False,
                                                 indeslocavel_grupo=0.0)
    g, camadas = _grupo("9", 1.5, longo)
    assert an.profundidade_indeslocavel(g, longo) == pytest.approx(55 - 20)
    assert (an.recalque(g, camadas, longo, 700.0).fator_grupo
            > an.recalque(g, camadas, raso, 700.0).fator_grupo)
    # projetos antigos (sem a opção gravada) passam a usar o fim da sondagem
    assert pm.Parametros.de_dict({"indeslocavel_m": 1.0}).indeslocavel_fim_sondagem


def test_recalque_discretizacao_convergida():
    """Com 40 anéis na ponta e cargas a cada 2 cm no fuste, o recalque fica a menos de 1 % do
    valor com discretização muito fina (com 4 anéis e 10 cm ficava ~8 % abaixo)."""
    cam = [calc.Camada(0, 3, "Argila arenosa"), calc.Camada(3, 8, "Silte arenoso"),
           calc.Camada(8, 16, "Areia argilosa")]
    spt = [calc.LeituraSPT(z, n) for z, n in zip(range(1, 17), [3, 4, 5, 7, 8, 10, 12, 14, 16,
                                                                 18, 21, 24, 28, 33, 40, 45])]
    par = pm.Parametros()
    r = calc.calcular(calc.Estaca(pm.HELICE, 40, 12), cam, spt, par, nivel_agua=2.0)
    padrao = an.recalque(r, cam, par, 380.0).ws
    fino = an.recalque(r, cam, par, 380.0, n2=100, passo=0.01).ws
    assert padrao == pytest.approx(fino, rel=0.01)


def test_recalques_do_bloco_reproduzem_o_fundacalc():
    """Oráculo: o próprio FundaCalc. Uma estaca sozinha dá o `recalque` da isolada (ws e wp); o grupo de 9 a 1,5 m com
    a mesma carga dá o `ws_estacas` do FundaCalc em cada estaca (mesmas posições e o mesmo indeslocável)."""
    r, par = caso_referencia()
    rc = an.recalque(r, CAMADAS, par, 2140.0)
    (ws, wp), = an.recalques_do_bloco(r, CAMADAS, par, [(0.0, 0.0, 2140.0)])
    assert ws == pytest.approx(rc.ws, rel=1e-9) and wp == pytest.approx(rc.wp, rel=1e-9)
    par = pm.Parametros(indeslocavel_fim_sondagem=False)
    g, camadas = _grupo("9", 1.5, par)
    rg = an.recalque(g, camadas, par, 700.0)
    out = an.recalques_do_bloco(g, camadas, par, [(x, y, 700.0) for x, y in g.grupo.posicoes])
    assert [w for w, _p in out] == pytest.approx(rg.ws_estacas, rel=1e-9)
    assert out[4][1] == pytest.approx(rg.wp, rel=1e-9)
    # carga maior numa estaca: ela e as vizinhas recalcam mais (linear na carga)
    mais = an.recalques_do_bloco(g, camadas, par, [(x, y, 700.0 + (300.0 if k == 0 else 0.0))
                                                   for k, (x, y) in enumerate(g.grupo.posicoes)])
    assert all(m[0] > o[0] for m, o in zip(mais, out))
