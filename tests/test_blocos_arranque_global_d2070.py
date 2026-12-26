"""D-2070 (OBRA-7, 11/12/2026): o resultado dos pilares do processamento global chega aos blocos (Q.5d3).

Na rodada da OBRA-7, 9 blocos diziam «arranque tracionado sem a armadura do pilar dimensionada (Q.5d3)» com os
pilares calculados no mesmo processamento: o global não passava os pilares aos blocos. Agora o arranque leva a seção
armada do pilar e as forças das barras saem, por combinação, dos esforços que a treliça do bloco usa.

Oráculos:
- caminho já validado do contrato do pilar (`pilares.contrato.arranque`, eixos globais, testes do U.9/Q.5d3): a força
  numa barra é um escalar e não depende do sistema de eixos, então o arranque montado no sistema GIRADO do bloco com os
  esforços passados para ele tem de dar, barra a barra, as mesmas forças e as mesmas posições (passadas para o bloco);
- γn (D-704) à mão: com os esforços do bloco já × γn = 1,2, a força em cada barra é 1,2 × a da seção com os esforços
  sem γn;
- estática da treliça (como no `test_blocos_arranque`): os nós do pilar somam −N e os momentos do carregamento.
"""
from __future__ import annotations

import math
from types import SimpleNamespace

import pytest

from estructo.concreto.secao import Barra, Concreto, SecaoConcreto
from estructo.fundacoes.blocos import arranque as ar
from estructo.fundacoes.blocos import bielas as bt
from estructo.fundacoes.blocos.contrato import Bloco, Carregamento, Esforcos, Estaca, PilarNoBloco, retangulo
from estructo.pilares import contrato as pc

XG, YG = 10.0, 20.0           # centroide do pilar na planta
ROT_PILAR = 30.0              # graus, seção do pilar em relação aos eixos globais
ANG_BLOCO = 50.0              # graus, eixos do bloco em relação aos globais
XL, YL = 0.10, -0.05          # o mesmo centroide nos eixos do bloco


def _secao_60x30():
    pos = [(x, y) for x in (-0.25, -0.083333, 0.083333, 0.25) for y in (-0.1, 0.1)]
    return SecaoConcreto.retangular(Concreto(30), 0.6, 0.3, [Barra(x, y, 16.0) for x, y in pos])


def _girar(vx, vy, graus):
    c, s = math.cos(math.radians(graus)), math.sin(math.radians(graus))
    return c * vx - s * vy, s * vx + c * vy


def _no_bloco(xg, yg):
    """Planta → bloco: origem do bloco tal que o centroide (XG, YG) caia em (XL, YL), eixos girados de ANG_BLOCO."""
    return _girar(xg - XG, yg - YG, -ANG_BLOCO)[0] + XL, _girar(xg - XG, yg - YG, -ANG_BLOCO)[1] + YL


@pytest.mark.parametrize("N, Mx, My", [(800.0, 0.0, 200.0), (300.0, -40.0, 120.0), (500.0, 90.0, -60.0)])
def test_arranque_no_bloco_girado_igual_ao_do_contrato_do_pilar(N, Mx, My):
    sec = _secao_60x30()
    ep = pc.EsforcoPilar("P1", "L1", "base", 0.0, "C", N=N, Mx=Mx, My=My)
    oraculo = pc.arranque(pc.PilarEntrada("P1", XG, YG, ROT_PILAR, (pc.LancePilar("L1", 3, 0, 3, 3, sec),), (ep,)))
    assert oraculo.tracionadas("C")
    # os mesmos esforços nos eixos do bloco (vetor momento girado de −ANG_BLOCO; N não muda)
    mxl, myl = _girar(Mx, My, -ANG_BLOCO)
    arr = pc.arranque_da_secao("P1", 0.0, sec, XL, YL, ROT_PILAR - ANG_BLOCO).com_esforcos("C", N, mxl, myl)
    assert arr.forcas["C"] == pytest.approx(oraculo.forcas["C"], abs=1e-6)
    for b, o in zip(arr.barras, oraculo.barras, strict=True):
        assert (b.x, b.y) == pytest.approx(_no_bloco(o.x, o.y), abs=1e-9)
        assert b.bitola_mm == o.bitola_mm and b.fyk == o.fyk
    # a zona comprimida também: a resultante do concreto no mesmo ponto físico
    zo, z = oraculo.zonas["C"], arr.zonas["C"]
    assert z.rc == pytest.approx(zo.rc, rel=1e-9)
    assert z.ponto_rc == pytest.approx(_no_bloco(*zo.ponto_rc), abs=1e-9)


def test_gama_n_multiplica_as_forcas_da_secao_sem_gama_n():
    sec = _secao_60x30()
    sem = pc.arranque_da_secao("P1", 0.0, sec, 0.0, 0.0, 0.0).com_esforcos("C", 300.0, -40.0, 120.0)
    com = pc.arranque_da_secao("P1", 0.0, sec, 0.0, 0.0, 0.0, gama_n=1.2).com_esforcos("C", 360.0, -48.0, 144.0)
    assert com.forcas["C"] == pytest.approx(tuple(1.2 * f for f in sem.forcas["C"]), abs=1e-9)


def test_secao_que_nao_equilibra_recusa():
    sec = _secao_60x30()
    with pytest.raises(pc.SemEquilibrioNaBase):
        pc.arranque_da_secao("P1", 0.0, sec, 0.0, 0.0, 0.0).com_esforcos("C", 300.0, 0.0, 5000.0)


def _bloco_quatro():
    e, c = 1.6, 1.2
    est = tuple(Estaca(f"E{i + 1}", sx * e / 2, sy * e / 2, 0.4)
                for i, (sx, sy) in enumerate([(-1, -1), (1, -1), (1, 1), (-1, 1)]))
    return Bloco("B", ((-c, -c), (c, -c), (c, c), (-c, c)), 1.2, est, (PilarNoBloco("P1", 0, 0, retangulo(0.6, 0.3)),),
                 embutimento=0.05, fck=30)


def test_trelica_usa_as_barras_do_pilar_em_qualquer_combinacao():
    """Antes: sem a combinação do bloco no arranque, tensão linear provisória (nó de arranque sem barra, Q.5d3). Agora
    a força sai na hora para o nome da combinação do bloco, os nós do arranque têm a bitola do pilar e a estática fecha."""
    b = _bloco_quatro()
    arr = {"P1": pc.arranque_da_secao("P1", 0.0, _secao_60x30(), 0.0, 0.0, 0.0)}
    N, My = 300.0, 200.0
    car = Carregamento("ELU7", {"P1": Esforcos(N=N, My=My)}, com_peso_proprio=False)
    res = bt.calcular(b, car, arranques=arr)
    assert res.residuo < 1e-6
    pil = [n for n in res.modelo.nos if n.tipo == "pilar"]
    trac = [n for n in pil if n.forca[2] > 0]
    assert trac and all(n.bitola == 16.0 for n in trac)
    assert not any("PROVISÓRIA" in a for a in res.modelo.avisos)
    assert sum(n.forca[2] for n in pil) == pytest.approx(-N)
    z = pil[0].xyz[2]
    braco = b.altura - z                                  # sem cortante: o momento chega igual à cota dos nós
    assert sum(-n.xyz[0] * n.forca[2] for n in pil) == pytest.approx(My, abs=1e-6)
    assert braco >= 0


def test_secao_que_nao_equilibra_no_primeiro_de_dois_pilares():
    """VI.11b2c9a: a recusa da seção do 1º pilar apagava o vetor do erro de cota usado no 2º, e nenhum bloco do edifício
    era calculado. Estática: os nós de cada pilar somam o N dele, e a seção recusada sai com aviso."""
    from dataclasses import replace
    b = replace(_bloco_quatro(), pilares=(PilarNoBloco("P1", -0.5, 0, retangulo(0.6, 0.3)),
                                          PilarNoBloco("P2", 0.5, 0, retangulo(0.6, 0.3))))
    arr = {"P1": pc.arranque_da_secao("P1", 0.0, _secao_60x30(), -0.5, 0.0, 0.0),
           "P2": pc.arranque_da_secao("P2", 0.0, _secao_60x30(), 0.5, 0.0, 0.0)}
    car = Carregamento("ELU7", {"P1": Esforcos(N=300.0, My=5000.0), "P2": Esforcos(N=800.0, My=50.0)},
                       com_peso_proprio=False)
    m = bt.montar(b, car, bt.rigido_6gl(b, car), arranques=arr)
    assert any("P1: a seção dimensionada não equilibra" in a for a in m.avisos)
    assert not any("P2: a seção dimensionada" in a for a in m.avisos)
    for pid, n in (("P1", 300.0), ("P2", 800.0)):
        assert sum(no.forca[2] for no in m.nos if no.tipo == "pilar" and no.dono == pid) == pytest.approx(-n)


def test_do_processamento_leva_a_secao_do_lance_ao_bloco():
    """O arranque do global: a seção armada do lance (Escolha.secao) com o centroide no ponto de referência do
    `PilarNoBloco` e girada do ângulo do pilar (+ giro da calculadora, 0 no retângulo) menos o do bloco."""
    sec = _secao_60x30()
    pilar = SimpleNamespace(id="p1", angulo=math.radians(ROT_PILAR), forma="Retangular", apoio_na_planta=False,
                            lances=[SimpleNamespace(b=0.6, h=0.3, poligono=None)])
    pilar.lance = lambda planta: pilar.lances[0] if planta == "N0" else None
    edificio = SimpleNamespace(pilares=[pilar])
    lance = SimpleNamespace(lance_id="N0", cota_base=0.0, resultado=SimpleNamespace(escolha=SimpleNamespace(secao=sec)))
    proc = SimpleNamespace(pilares={"p1": SimpleNamespace(lances=[lance])})
    bloco = SimpleNamespace(pilares=["p1"], angulo=math.radians(ANG_BLOCO))
    contrato = SimpleNamespace(pilares=(PilarNoBloco("P1", XL, YL, retangulo(0.6, 0.3)),))
    arrs, avisos = ar.do_processamento(edificio, proc, "N0", bloco, contrato, 1.2)
    assert not avisos and list(arrs) == ["P1"]
    a = arrs["P1"]
    assert a.rotacao == pytest.approx(ROT_PILAR - ANG_BLOCO) and a.origem == (XL, YL) and a.gama_n == 1.2
    for bb, s in zip(a.barras, sec.barras, strict=True):
        assert (bb.x, bb.y) == pytest.approx((XL + _girar(s.x, s.y, ROT_PILAR - ANG_BLOCO)[0],
                                              YL + _girar(s.x, s.y, ROT_PILAR - ANG_BLOCO)[1]))
    # sem o processamento dos pilares (Dimensionar só as fundações) ou com o lance recusado: nada, como antes
    assert ar.do_processamento(edificio, None, "N0", bloco, contrato) == ({}, [])
    lance.resultado = ValueError("recusado")
    assert ar.do_processamento(edificio, proc, "N0", bloco, contrato) == ({}, [])
