"""S.3c-3: molas G7 na planta em que o pilar nasce (fundação), pela regra medida no .GRE da Fundação do Mod-Padrão
(D-183, hipótese medida, 12 pilares 35 × 14 e 40 × 19, pasta privada): o TQS usa um lance fictício de 1,0 m abaixo e
não soma o lance de cima (Σ = 1/1,0; Z = E·A/1,0).

Conta à mão (C30 granito, Ecs = (0,8 + 0,2·30/80)·5600·√30 MPa, NBR 6118:2023 8.2.8): P1 20 (X) × 40 (Y) nascendo na
Fundação (cota 0) e subindo até a Cobertura (3,0); V1 em X na Fundação, bw = 0,20, d = 0,20 (dimensão do pilar em X):
- giro em torno da viga (X): 4·E·(0,20·0,40³/12)·(1/1,0)/4; flexão (em torno de Y): 4·E·(1,0·0,20)·0,20³/12·(1/1,0)/4;
- Z: E·0,20·0,40/1,0.
"""
import math

import pytest

from estructo.analitico import grelha
from estructo.analitico.solver import snapshot as ss
from estructo.modelo import Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from test_grelha_pavimento import _pilar

ECS = (0.8 + 0.2 * 30 / 80) * 5600 * math.sqrt(30) * 1000      # kN/m²


def test_g7_na_fundacao_com_lance_ficticio_de_1_m():
    ed = Edificio("G", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                  Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    proj = Projeto(edificios=[ed])
    fund, _cob = ed.pavimentos
    p1 = _pilar(ed, "P1", 0.0, 0.0, fund, fund, b=0.20, h=0.40)
    _pilar(ed, "P2", 4.0, 0.0, fund, fund)
    fund.vigas.append(el.Viga("V1", b=0.20, h=0.50, pontos=[(0.0, 0.0), (4.0, 0.0)]))
    s = grelha.gerar(proj, ed, fund.id)
    assert s.erros == []
    assert any(d.codigo == "K3-G7-FUNDACAO" for d in s.diagnosticos)
    assert not any(d.codigo == "K3-G7-SEM-LANCE" for d in s.diagnosticos)
    (v,) = [v for v in s.vinculos if v.origem[0].elemento_id == p1.id]
    e = ss.modulos(next(m.fck for m in s.materiais if m.id == v.mola_regra.material_id))[0]
    k = {(a, b): e * c for a, b, c in v.mola_regra.coeficientes}
    assert k[("RX", "RX")] == pytest.approx(4 * ECS * (0.20 * 0.40 ** 3 / 12) / 1.0 / 4, rel=1e-9)
    assert k[("RY", "RY")] == pytest.approx(4 * ECS * (1.0 * 0.20) * 0.20 ** 3 / 12 / 1.0 / 4, rel=1e-9)
    assert k[("UZ", "UZ")] == pytest.approx(ECS * 0.20 * 0.40 / 1.0, rel=1e-9)


def _edificio_com_tipo():
    ed = Edificio("G", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                  Pavimento("Tipo", 3.0, 3.0, "Tipo"),
                                                  Pavimento("Cobertura", 6.0, 3.0, "Cobertura")])
    return Projeto(edificios=[ed]), ed


def test_g7_em_viga_y_e_pilar_que_atravessa_a_planta():
    """Pilar 20 × 40 que começa 0,45 m abaixo (bloco) e atravessa a Fundação (como no Mod-Padrão); V1 em Y, d = 0,40:
    giro em torno da viga (Y): 4·E·(0,40·0,20³/12)/1,0/4; flexão (em torno de X): 4·E·0,20·0,40³/12/1,0/4."""
    proj, ed = _edificio_com_tipo()
    fund, tipo, _cob = ed.pavimentos
    p1 = _pilar(ed, "P1", 0.0, 0.0, fund, tipo, b=0.20, h=0.40)
    _pilar(ed, "P2", 0.0, 4.0, fund, tipo)
    for p in ed.pilares:
        p.altura_fundacao = 0.45                      # o lance começa 0,45 m abaixo da Fundação (bloco)
    fund.vigas.append(el.Viga("V1", b=0.20, h=0.50, pontos=[(0.0, 0.0), (0.0, 4.0)]))
    s = grelha.gerar(proj, ed, fund.id)
    assert s.erros == []
    (v,) = [v for v in s.vinculos if v.origem[0].elemento_id == p1.id]
    e = ss.modulos(next(m.fck for m in s.materiais if m.id == v.mola_regra.material_id))[0]
    k = {(a, b): e * c for a, b, c in v.mola_regra.coeficientes}
    assert k[("RY", "RY")] == pytest.approx(4 * ECS * (0.40 * 0.20 ** 3 / 12) / 1.0 / 4, rel=1e-9)
    assert k[("RX", "RX")] == pytest.approx(4 * ECS * (1.0 * 0.20) * 0.40 ** 3 / 12 / 1.0 / 4, rel=1e-9)


def test_pilar_que_nasce_em_planta_elevada_continua_sem_formula():
    """P3 nascendo no Tipo (sobre outro pilar ou em desnível): o 1,0 m só foi medido na planta mais baixa; bloqueia.
    T.1b3 (D-794 item 4): o vinculado no solo em planta elevada ganhou a regra medida; o «Pilar, sapata, …» sem pilar
    embaixo continua sem fórmula."""
    proj, ed = _edificio_com_tipo()
    fund, tipo, _cob = ed.pavimentos
    p3 = _pilar(ed, "P3", 0.0, 0.0, tipo, tipo)
    p3.nasce_em = el.APOIOS_PILAR[3]
    _pilar(ed, "P4", 4.0, 0.0, fund, tipo)
    tipo.vigas.append(el.Viga("V1", b=0.20, h=0.50, pontos=[(0.0, 0.0), (4.0, 0.0)]))
    s = grelha.gerar(proj, ed, tipo.id)
    (v,) = [v for v in s.vinculos if v.origem[0].elemento_id == p3.id]
    assert not v.mola_regra.coeficientes
    assert any(d.codigo == "K3-G7-SEM-LANCE" for d in s.diagnosticos)


def test_g11_na_fundacao_com_lance_ficticio_de_1_m():
    """Laje lisa na Fundação apoiada em pilares que nascem nela. Antes (hipótese sem medida) o G11 ficava sem fórmula e
    bloqueava; D-2091 (FOR0001M.GRE da 01-TOPO-FUND1 da OBRA-7, P509/P511: Z, RX e RY conferem) mediu o G11 do pilar
    que nasce na planta mais baixa com o mesmo lance fictício de 1,0 m do G7. Conta à mão (D-186, Σ = 1/1,0): Z / E =
    b·d/1,0/4, d = mín(corda 0,20; 1,5 · 0,12 = 0,18) = 0,18, b a largura da barra de laje no nó."""
    proj, ed = _edificio_com_tipo()
    fund, tipo, _cob = ed.pavimentos
    for i, (x, y) in enumerate(((0.0, 0.0), (4.0, 0.0), (4.0, 2.5), (0.0, 2.5)), start=1):
        _pilar(ed, f"P{i}", x, y, fund, tipo)
    fund.lajes.append(el.Laje("L1", contorno=[(0.0, 0.0), (4.0, 0.0), (4.0, 2.5), (0.0, 2.5)], espessura=0.12))
    s = grelha.gerar(proj, ed, fund.id)
    g11 = [v for v in s.vinculos if v.mola_regra and "G11" in v.mola_regra.regra]
    assert g11 and all(v.mola_regra.coeficientes for v in g11)
    assert not any(d.codigo == "K3-G11-SEM-LANCE" for d in s.diagnosticos)
    secoes = {x.id: dict(x.dimensoes) for x in s.secoes}
    larguras = {}
    for b in s.barras:
        if b.tipo == "grelha_laje" and "b" in secoes.get(b.secao_id, {}):
            for x in (b.no_i, b.no_j):
                larguras.setdefault(x, set()).add(round(secoes[b.secao_id]["b"], 6))
    for v in g11:
        kz = dict(((a, c), k) for a, c, k in v.mola_regra.coeficientes)[("UZ", "UZ")]
        assert any(kz == pytest.approx(b * 0.18 / 1.0 / 4.0) for b in larguras[v.no]), (kz, larguras[v.no])


def test_lance_ficticio_pelo_criterio():
    """S.3g: o lance fictício vira critério (`grelha_lance_fundacao`); com 2,0 m, Σ = 1/2,0 e Z = E·A/2,0: as três
    molas do P1 caem à metade das de 1,0 m (conta acima)."""
    from estructo.modelo import Criterio
    ed = Edificio("G", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                  Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    proj = Projeto(edificios=[ed], criterios=[])
    fund, _cob = ed.pavimentos
    proj.criterios.append(Criterio("grelha_lance_fundacao", 2.0, "edifício", ed.id))
    p1 = _pilar(ed, "P1", 0.0, 0.0, fund, fund, b=0.20, h=0.40)
    _pilar(ed, "P2", 4.0, 0.0, fund, fund)
    fund.vigas.append(el.Viga("V1", b=0.20, h=0.50, pontos=[(0.0, 0.0), (4.0, 0.0)]))
    s = grelha.gerar(proj, ed, fund.id)
    (v,) = [v for v in s.vinculos if v.origem[0].elemento_id == p1.id]
    e = ss.modulos(next(m.fck for m in s.materiais if m.id == v.mola_regra.material_id))[0]
    k = {(a, b): e * c for a, b, c in v.mola_regra.coeficientes}
    assert k[("RX", "RX")] == pytest.approx(4 * ECS * (0.20 * 0.40 ** 3 / 12) / 2.0 / 4, rel=1e-9)
    assert k[("UZ", "UZ")] == pytest.approx(ECS * 0.20 * 0.40 / 2.0, rel=1e-9)
    assert any("2 m abaixo" in d.mensagem for d in s.diagnosticos if d.codigo == "K3-G7-FUNDACAO")
