"""Treliçadas das obras reais (08/12/2026, thread «Descobrir por que as treliçadas não são dimensionadas»).

D-1391: o esforço da vigota é o da faixa dela (o intereixo; nas justapostas, metade da distância a cada vizinha), não
m·intereixo em toda vigota: nas justapostas (≈ 9 cm) o intereixo multiplicava V e Md por 5,6 (V > VRd1 falso).
D-1390: o negativo da treliçada sai na FACE do apoio e cada nervura confere com o momento da barra dela (m·b), como o
TQS (OBRA-3 L103, conferido na entrega real: φ6,3 c/15).
Oráculos: cálculo à mão no próprio teste (retângulo bw × h comprimido embaixo, NBR 6118:2023 17.2, diagrama
retangular 0,8x e 0,85·fcd).
"""
from __future__ import annotations

import math

import pytest

from estructo.analitico import combinacoes as cm
from estructo.fundacoes.blocos import cargas as cb
from estructo.lajes import dimensionamento as dm
from estructo.lajes import esforcos as es
from estructo.lajes import painel as pn
from estructo.lajes import trelicada as tl
from estructo.modelo import pavimento_tipo as pt

from test_fatia_laje_trelicada import _duas, _grelha


def _sec():
    # nervura 9 × 16 (bw em cima e embaixo), capa 4, intereixo 49: a vigota das obras reais (EPS H12/40/100)
    return tl.SecaoVigota(bw=0.09, bw_inferior=0.09, h=0.16, hf=0.04, bf=0.49, intereixo=0.49,
                          area_por_metro=0.0620)


def _as_retangulo(md_knm, b_cm, d_cm, fck=30.0):
    """cm²: As de flexão simples no retângulo b × d, à mão (17.2.2: 0,8x, 0,85·fcd; fyd = 50/1,15 kN/cm²)."""
    fcd, fyd, md = fck / 1.4 / 10, 50 / 1.15, md_knm * 100
    x = d_cm / 0.8 * (1 - math.sqrt(1 - 2 * md / (0.85 * fcd * b_cm * d_cm ** 2)))
    assert x / d_cm <= 0.45                      # 14.6.4.3: domínio sem armadura dupla
    return md / ((d_cm - 0.4 * x) * fyd)


def test_largura_das_vigotas_correntes_e_justapostas():
    # vigotas correntes a 49 cm e três justapostas sob a alvenaria (2,82 / 2,91 / 3,00 / 3,08: OBRA-3 L103)
    cs = [2.33, 2.82, 2.91, 3.00, 3.08, 3.57]
    w = tl.larguras_das_vigotas(cs, 0.49)
    assert w[2.33] == pytest.approx(0.49)                      # ponta: metade do intereixo de cada lado
    assert w[2.82] == pytest.approx((0.49 + 0.09) / 2)         # 0,29 (a barra da grelha tem 0,288)
    assert w[2.91] == pytest.approx((0.09 + 0.09) / 2)         # 0,09 (a barra da grelha tem 0,0875)
    assert w[3.00] == pytest.approx((0.09 + 0.08) / 2)
    assert w[3.57] == pytest.approx(0.49)


def test_negativo_nervura_a_nervura_pela_barra_da_grelha():
    par = dm.ParametrosLaje(fck=30.0, cobrimento=0.025)
    pan = type("P", (), {"nome": "L1"})()
    # OBRA-3 L103 y0: 29,1 kN·m/m na linha de justaposta (b = 0,0875 m). Com o intereixo: 14,26 kN·m por nervura,
    # não cabe no 9 × 16 comprimido embaixo; pela barra: 29,1 · 0,0875 = 2,55 kN·m, cabe
    with pytest.raises(tl.ErroTrelicada):
        tl.negativo(pan, "y0", "y", 29.1, _sec(), par)
    c = tl.negativo(pan, "y0", "y", 29.1, _sec(), par, faixas=[(29.1, 0.0875), (9.3, 0.49)])
    d = 16 - 2.5 - c.bitola / 20
    esperado = max(_as_retangulo(29.1 * 0.0875, 9, d) / 0.0875, _as_retangulo(9.3 * 0.49, 9, d) / 0.49)
    assert c.as_calc == pytest.approx(esperado, rel=1e-3)
    # linha mais larga que o intereixo: a nervura leva no máximo o intereixo
    c2 = tl.negativo(pan, "y0", "y", 5.0, _sec(), par, faixas=[(5.0, 0.66)])
    d2 = 16 - 2.5 - c2.bitola / 20
    assert c2.as_calc == pytest.approx(_as_retangulo(5.0 * 0.49, 9, d2) / 0.49, rel=1e-3)


def test_negativo_na_face_da_viga():
    # o negativo da face é o maior −m entre b/2 e b/2 + malha do eixo da viga, lido das barras da grelha aqui mesmo
    proj, ed, cob, laje, proc = _grelha()
    proc.combinacoes = [cm.CombinacaoAnalise("PERM", cb.ELU, (("Permanente", 1.0),), "teste")]
    pan = pn.painel(ed, cob, pt.ler(laje, cob.id, 1), lambda v: 0.03)
    malha = 0.35
    mom = es.momentos(proc, pan, malha)
    snap = proc.snapshot
    esperado = {lado: 0.0 for lado in pan.apoios}
    for b in snap.barras:
        if b.tipo != "grelha_laje" or b.origem[0].elemento_id != pan.laje_id or es._direcao(b) != "x":
            continue
        for e in cm.estacoes(snap, b.id):
            x = cm.ponto_da_estacao(snap, e)[0]
            m = -float(cm.esforcos_na_estacao(snap, proc.resultados["Permanente"], e)[4]) / b.largura_tributaria
            for lado, eixo in (("x0", pan.x0), ("x1", pan.x1)):
                if pan.apoios[lado].b / 2 - 1e-6 <= abs(x - eixo) <= pan.apoios[lado].b / 2 + malha + 1e-6 and m < 0:
                    esperado[lado] = max(esperado[lado], -m)
    for lado in ("x0", "x1"):
        assert mom.negativo_face.get(lado, 0.0) == pytest.approx(esperado[lado], abs=1e-9)
        assert mom.negativo_face.get(lado, 0.0) <= mom.negativo[lado] + 1e-9      # a face nunca passa do eixo
        assert {round(f.coord, 4) for f in mom.faixas_face.get(lado, [])} <= \
            {round(f.coord, 4) for f in mom.faixas[lado]}


def test_vigota_corrente_continua_com_o_intereixo():
    # sem justapostas, o esforço por vigota é o de antes (m · intereixo)
    proj, ed, cob, laje, proc = _grelha()
    proc.combinacoes = [cm.CombinacaoAnalise("PERM", cb.ELU, (("Permanente", 1.0),), "teste")]
    pan = pn.painel(ed, cob, pt.ler(laje, cob.id, 1), lambda v: 0.03)
    mom = es.momentos(proc, pan, 0.35)
    res = tl.dimensionar(pan, mom, laje.nervura, dm.ParametrosLaje(fck=30.0, cobrimento=0.025), proc)
    meio = min(res.vigotas, key=lambda v: abs(v.coord - 1.47))
    assert meio.md == pytest.approx(5.0 * 0.42 * 4.0 ** 2 / 8, rel=0.06)       # q·i·l²/8, viga biapoiada


def test_recusa_do_negativo_de_continuidade_fica_na_laje(monkeypatch):
    # WELINGTON 03-COBERTURA: o negativo de continuidade que não cabia levava o pavimento inteiro
    from estructo.lajes import processamento as lpr
    proj, ed, tipo = _duas()
    original = tl.negativo

    def recusa(*a, **k):
        if k.get("papel") == dm.NEGATIVA_CONTINUIDADE:
            raise tl.ErroTrelicada("negativo x1: Md = 99 kN·m por nervura não cabe na nervura")
        return original(*a, **k)
    monkeypatch.setattr(tl, "negativo", recusa)
    res = lpr.processar_pavimento(proj, ed, tipo.id)
    l1, l2 = sorted(res.lajes.values(), key=lambda x: x.nome)
    assert not l1.ok and "continuidade com L2" in l1.erro
    assert l2.ok and any("L1 recusada" in a for a in l2.avisos)


def test_justapostas_fora_do_agrupamento_d1394():
    # D-1394: a faixa estreita das justapostas (9 cm) não faz o Mmáx do %M1/%M2 das vigotas correntes
    from estructo.lajes import faixas as fxs
    proj, ed, cob, laje, proc = _grelha()
    proc.combinacoes = [cm.CombinacaoAnalise("PERM", cb.ELU, (("Permanente", 1.0),), "teste")]
    pan = pn.painel(ed, cob, pt.ler(laje, cob.id, 1), lambda v: 0.03)
    mom = es.momentos(proc, pan, 0.35)
    par = dm.ParametrosLaje(fck=30.0, cobrimento=0.025)
    d = tl.dimensionar(pan, mom, laje.nervura, par, proc).direcao
    i = 0.42
    # correntes a 0,42 m (largura 0,42) e três justapostas a 0,09 m no meio (largura 0,09)
    linhas = [(0.21, i, 10.0), (0.63, i, 20.0), (1.05, i, 30.0), (1.14, 0.09, 60.0), (1.23, 0.09, 60.0),
              (1.32, i, 28.0), (1.74, i, 20.0)]
    mom.faixas[d] = [fxs.Faixa(d, c, b, m) for c, b, m in linhas]
    mom.agrupamentos[d] = fxs.agrupar(mom.faixas[d], 0.90, 0.05)
    res = tl.dimensionar(pan, mom, laje.nervura, par, proc, posicoes=[c for c, _, _ in linhas])
    md = {round(v.coord, 2): v.md for v in res.vigotas}
    # à mão, só as correntes: Mmáx = 30; média ponderada = (10 + 20 + 30 + 28 + 20) / 5 = 21,6; M̄ = máx(0,9·30; 21,6)
    # = 27; Mlim = 27·1,05 = 28,35; zona do máximo = só a linha de 30 (a de 28 fica abaixo)
    larg = tl.larguras_das_vigotas([c for c, _, _ in linhas], i)
    assert md[1.05] == pytest.approx(30.0 * larg[1.05])
    assert md[1.32] == pytest.approx(27.0 * larg[1.32])
    assert md[0.21] == pytest.approx(27.0 * larg[0.21])
    # as justapostas levam o próprio pico, pela largura delas
    assert md[1.14] == pytest.approx(60.0 * larg[1.14])
    # antes, com as justapostas no agrupamento: M̄ = 0,9 · 60 = 54 em todas as correntes
    assert md[0.21] < 0.9 * 60.0 * larg[0.21]
