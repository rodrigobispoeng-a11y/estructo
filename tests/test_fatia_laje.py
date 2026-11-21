"""Fatia 1 de lajes (21/11/2026): laje maciça retangular apoiada em vigas, armada em uma direção, da grelha do
pavimento à solução de barras.

Oráculos (sem o código do Estructo):

1. Momento na grelha: laje 3,00 × 12,00 m (λ = 4) sobre vigas muito rígidas (20 × 300) e só o peso próprio
   (25 kN/m³ · 0,10 m = 2,5 kN/m²). Laje armada em uma direção calculada como viga biapoiada de vão lx
   (Bares, tabelas de placas, λ → ∞: μ = 12,5, m = p·lx²/8; Carvalho e Figueiredo Filho, 4ª ed., item 3.4):
   m = 1,0 · 2,5 · 3,0²/8 = 2,8125 kN·m/m na combinação só com o peso próprio. A grelha (malha de 35 cm, D-131) não é
   a placa: a carga da faixa da laje sobre a viga (meia largura) vai para a primeira linha da malha e a carga se
   concentra nos nós, o que dá alguns por cento a mais. Tolerância de 6 %, declarada antes da comparação final.
2. Flexão por metro (NBR 6118:2023 17.2.2, retângulo simplificado λ = 0,8, αc = 0,85, γc = 1,4, γs = 1,15):
   x = (d/0,8)·(1 − √(1 − 2·Md/(αc·fcd·b·d²))), z = d − 0,4·x, As = Md/(z·fyd).
3. Mínimas (Tabela 19.1, ρmín = 0,150 % da Tabela 17.3 para C30): principal ρmín·h·100; secundária
   máx(20 % da principal, 0,9 cm²/m, 0,5·ρmín·h·100); borda sem continuidade 0,67·ρmín·h·100.
4. Barras (20.1 e 19.3.3.2): ponta na face externa da viga menos o cobrimento dela (3,0 cm, CAA II, Tabela 7.2), dobra
   h − 2c = 10 − 2·2,5 = 5 cm; negativo de borda até 0,15·lx além da face da viga.
"""
from __future__ import annotations

import math

import pytest

from estructo.analitico import combinacoes as cm
from estructo.fundacoes.blocos import cargas as cb
from estructo.lajes import dimensionamento as dm
from estructo.lajes import esforcos as es
from estructo.lajes import painel as pn
from estructo.lajes import processamento as lp
from estructo.modelo import Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from estructo.vigas import processamento as vp

from test_grelha_pavimento import _pilar


def caso(lx=3.0, ly=7.0, hv=0.60, h=0.10, carga=None, peso_vigas=True):
    ed = Edificio("Fatia laje", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                          Pavimento("Térreo", 3.0, 3.0, "Tipo")])
    proj = Projeto(edificios=[ed])
    fund, ter = ed.pavimentos
    cantos = [(0.0, 0.0), (ly, 0.0), (ly, lx), (0.0, lx)]
    for i, (x, y) in enumerate(cantos, start=1):
        _pilar(ed, f"P{i}", x, y, fund, fund)
    for i, (a, b) in enumerate(zip(cantos, cantos[1:] + cantos[:1]), start=1):
        ter.vigas.append(el.Viga(f"V{i}", b=0.20, h=hv, pontos=[a, b], sem_peso_proprio=not peso_vigas))
    laje = el.Laje("L1", contorno=list(cantos), espessura=h)
    if carga:
        laje.cargas.append(el.CargaAplicada(valor=carga, descricao="revestimento"))
    ter.lajes.append(laje)
    return proj, ed, ter, laje


def test_painel_direcao_principal_e_lambda():
    proj, ed, ter, laje = caso()
    p = pn.painel(ed, ter, laje, lambda v: 0.03)
    assert (p.lx, p.ly) == (3.0, 7.0)
    assert p.lam == pytest.approx(7 / 3)
    assert p.uma_direcao and p.direcao_principal == "y"
    assert {lado: a.viga for lado, a in p.apoios.items()} == {"y0": "V1", "x1": "V2", "y1": "V3", "x0": "V4"}
    assert p.faces("x") == pytest.approx((0.1, 6.9))


def test_painel_recusa_borda_sem_viga():
    proj, ed, ter, laje = caso()
    ter.vigas.pop(1)
    with pytest.raises(pn.ErroPainel):
        pn.painel(ed, ter, laje, lambda v: 0.03)


def test_momento_da_grelha_contra_laje_em_uma_direcao():
    proj, ed, ter, laje = caso(lx=3.0, ly=12.0, hv=3.0, peso_vigas=False)
    proc = vp.resolver_grelha(proj, ed, ter.id)
    proc.combinacoes = [cm.CombinacaoAnalise("PP", cb.ELU, (("PP", 1.0),), "teste")]
    p = pn.painel(ed, ter, laje, lambda v: 0.03)
    mom = es.momentos(proc, p, 0.35)
    oraculo = 2.5 * 3.0 ** 2 / 8
    assert mom.positivo["y"] == pytest.approx(oraculo, rel=0.06)
    # a direção longa trabalha só perto das bordas curtas (região de placa); sem oráculo, só a ordem
    assert mom.positivo["x"] < mom.positivo["y"]
    # bordas: a grelha dá negativo pequeno (torção das vigas e cantos), sem oráculo; menor que o positivo
    assert all(0.0 <= v < mom.positivo["y"] for v in mom.negativo.values())


def _as_mao(md_knm, d_cm, fck=30.0, fyk=500.0):
    fcd = fck / 1.4 / 10            # kN/cm²
    fyd = fyk / 1.15 / 10
    md = md_knm * 100               # kN·cm por metro
    x = d_cm / 0.8 * (1 - math.sqrt(1 - 2 * md / (0.85 * fcd * 100 * d_cm ** 2)))
    return md / ((d_cm - 0.4 * x) * fyd)


def test_flexao_por_metro_e_minimas():
    proj, ed, ter, laje = caso()
    p = pn.painel(ed, ter, laje, lambda v: 0.03)
    mom = es.MomentosLaje(positivo={"y": 10.0, "x": 0.5}, negativo={k: 0.0 for k in p.apoios})
    par = dm.ParametrosLaje(fck=30.0, cobrimento=0.025)
    dim = dm.dimensionar(p, mom, par)
    pr, sec = dim.camada(dm.PRINCIPAL), dim.camada(dm.SECUNDARIA)
    # principal: φ8 (6,3 daria s < 10 cm); d = 10 − 2,5 − 0,4 = 7,1 cm
    assert pr.bitola == 8.0 and pr.d == pytest.approx(0.071)
    as_ = _as_mao(10.0, 7.1)
    assert pr.as_calc == pytest.approx(as_, rel=1e-3)
    assert pr.espacamento == pytest.approx(math.floor(math.pi * 0.8 ** 2 / 4 / as_ * 100) / 100)
    assert pr.as_min == pytest.approx(0.0015 * 10 * 100)
    # secundária: 20 % da principal efetiva manda (> 0,9 e > 0,75)
    as_ef = math.pi * 0.8 ** 2 / 4 / pr.espacamento
    assert sec.as_min == pytest.approx(max(0.2 * as_ef, 0.9, 0.75))
    assert sec.d == pytest.approx(0.10 - 0.025 - 0.008 - sec.bitola / 2000)
    assert sec.espacamento <= 0.33
    # negativo de borda: 0,67·ρmín·h → 1,005 cm²/m; φ5: s = piso(0,19635/1,005·100) = 19 cm
    neg = dim.camada(dm.NEGATIVA_BORDA, "y0")
    assert neg.as_min == pytest.approx(0.67 * 1.5)
    assert (neg.bitola, neg.espacamento) == (5.0, 0.19)
    assert dim.ok


def test_espacamento_maximo_20_cm_e_2h():
    proj, ed, ter, laje = caso(h=0.08)
    p = pn.painel(ed, ter, laje, lambda v: 0.03)
    mom = es.MomentosLaje(positivo={"y": 0.1, "x": 0.0}, negativo={k: 0.0 for k in p.apoios})
    dim = dm.dimensionar(p, mom, dm.ParametrosLaje(fck=30.0, cobrimento=0.025))
    assert dim.camada(dm.PRINCIPAL).espacamento <= 0.16 + 1e-9         # 2h = 16 cm
    assert dim.camada(dm.PRINCIPAL).bitola <= 80 / 8                     # φ ≤ h/8 = 10 mm


def test_fatia_do_pavimento_ate_as_barras():
    proj, ed, ter, laje = caso(carga=2.0)
    res = lp.processar_pavimento(proj, ed, ter.id)
    lpj = res.lajes[laje.id]
    assert lpj.ok, lpj.erro
    arm = lpj.armacao
    n1 = arm.posicoes[0]
    assert (n1.nome, n1.papel, n1.direcao, n1.face) == ("N1", dm.PRINCIPAL, "y", dm.INFERIOR)
    # ponta: eixo ∓ (10 − 3,0) cm → reta 300 + 2·7 = 314; dobras 5
    assert n1.trechos == [5, 314, 5] and n1.comprimento_cm == 324
    s = n1.espacamento
    assert n1.quantidade == math.ceil((6.8 - s) / s - 1e-9) + 1
    n2 = arm.posicoes[1]
    assert (n2.papel, n2.direcao) == (dm.SECUNDARIA, "x") and n2.trechos == [5, 714, 5]
    # negativos de borda: y0/y1 (barras em y) e x0/x1 (barras em x) com 0,15·3,00 = 45 cm além da face
    negs = [p for p in arm.posicoes if p.papel == dm.NEGATIVA_BORDA]
    # as quatro bordas dão a mesma barra (7 + 10 + 45 = 62): uma posição, quatro faixas
    assert len(negs) == 1 and negs[0].trechos[1] == 62
    assert sorted(f.lado for f in negs[0].faixas) == ["x0", "x1", "y0", "y1"]
    assert all(p.trechos[0] == p.trechos[2] == 5 for p in negs)
    # a envoltória de ELU dá o positivo maior que o da borda
    assert lpj.momentos.positivo["y"] > lpj.momentos.positivo["x"]
