"""D-575: dimensionamento da viga inclinada da espinha de peixe e do balanço (pedido do Eng. Rodrigo de 27/11/2026, «a
viga deve ter a armadura completa, inclusive armadura para resistir à torção e armadura de pele").

Oráculo à mão, caso padrão da plissada (b = 115, p = 30, e = 17,5, 9 espelhos, L = 240, placa 8 cm, viga 20 × 40,
c = 2,5, estribo ø6,3, principal Ø8, fck 25, CA-50, γ = 25 kN/m³), patamares com viga nas duas pontas:
- vão: eixo da V1 (−1,20 a −1,00) a −1,10, eixo da V2 (3,40 a 3,59) a 3,495 → ℓ = 4,595 m;
- u = 1/cos α = √(1 + (17,5/30)²) = 1,157705; viga 0,2·0,4·2,4·u = 0,222280 m³; placas 0,08·2,4·1,15 = 0,2208 m³;
  triângulos da espinha 0,2·0,175·2,4/2 = 0,042 m³;
- sem carga lançada: revestimento 1,0 e acidental 3,0 kN/m² (CONSERVADORA): q = 3·1,15 = 3,45 kN/m;
- d′ = 2,5 + 0,63 + 0,4 = 3,53 cm, d = 36,47 cm; fcd = 2,5/1,4 = 1,7857 kN/cm²; fyd = fywd = 50/1,15 = 43,478 kN/cm²;
  fctm = 0,3·25^(2/3) = 2,5649 MPa; fctd = 0,7·fctm/1,4 = 1,2825 MPa.

Balanço (viga à esquerda, braço b/2 + b_v/2 = 0,675 m):
- g = 25·(0,2208 + 0,222280)/2,4 + 1,15 = 4,6154 + 1,15 = 5,7654 kN/m; pd = 1,4·(5,7654 + 3,45) = 12,9016 kN/m;
- Md = 12,9016·4,595²/8 = 34,051 kN·m; Vd = 12,9016·4,595/2 = 29,641 kN;
- m_td = 1,4·(25·0,2208/2,4 + 1,15 + 3,45)·0,675 = 1,4·6,9·0,675 = 6,5205 kN·m/m; Td = 6,5205·4,595/2 = 14,981 kN·m;
- flexão (17.3, bloco 0,8x, 0,85fcd): 0,68·20·1,7857·x·(36,47 − 0,4x) = 3405,1 → x = 4,022 cm, z = 34,861 cm,
  As = 3405,1/(34,861·43,478) = 2,2466 cm²;
- torção (17.5.1.4.1): A/u = 800/120 = 6,667 < 2c1 = 7,06 → he = 6,667, Ae = (20 − 7,06)(40 − 7,06) = 426,24 cm²;
  A90/s = Asl/ue = 1498,1/(2·426,24·43,478) = 0,040420 cm²/cm (θ = 45°); ΔAsl em cima e embaixo 0,04042·12,94 =
  0,5230 cm², nas laterais 0,04042·32,94 = 1,3315 cm²; TRd2 = 0,5·0,9·1,7857·426,24·6,667 = 2283,4 kN·cm;
- cortante modelo I: Vc0 = 0,6·0,12825·20·36,47 = 56,13 kN > Vd → Asw,mín = 0,2·0,25649/50·20 = 0,020520 cm²/cm;
  VRd2 = 0,27·0,9·1,7857·20·36,47 = 316,5 kN; interação 29,641/316,5 + 1498,1/2283,4 = 0,0937 + 0,6561 = 0,750 ≤ 1;
- estribo de 2 ramos ø6,3 (0,31172 cm²): por ramo 0,020520/2 + 0,040420 = 0,050680 → s = 6,151 → 6,0 cm, abaixo de
  7 cm: o detalhe usa ø8 C/9,5 (conta em test_balanco_detalhe);
- principal: 2,2466 + 0,5230 = 2,7696 cm²; 2 Ø10 (1,571) não bastam e ø10 é a maior da troca automática (D-575) →
  a maior que cabe numa camada (18.3.2.2, dmáx 19 mm; largura útil 20 − 5 − 1,26 = 13,74): ⌈2,7696/0,7854⌉ = 4 Ø10
  (4·1 + 3·2,28 = 10,84); com o estribo ø8 do detalhe a conta muda pouco e dá o mesmo;
- porta-estribos Ø6,3: ⌈0,5230/0,31172⌉ = 2; laterais (pele h ≤ 60 dispensada; ΔAsl 1,3315 por face), Ø8
  (vigas.detalhamento.armar_pele): máx(⌈1,3315/0,50265⌉ = 3; ...) = 3 por face, abaixo da negativa do degrau.

Espinha (viga centrada, torção só da acidental em metade da largura):
- g = 25·(0,2208 + 0,222280 + 0,042)/2,4 + 1,15 = 6,2029 kN/m; pd = 13,5141 kN/m; Md = 35,667 kN·m;
- m_td = 1,4·3·(1,15/2)·(1,15/4) = 0,69431 kN·m/m; Td = 1,5952 kN·m; A90/s = 159,52/37064 = 0,004304 < Asl,mín =
  ρ·he = 0,0010260·6,667 = 0,006840 cm²/cm → ΔAsl embaixo 0,006840·12,94 = 0,0885 cm²;
- flexão: x = 4,2226 cm, z = 34,781 cm, As = 3566,7/(34,781·43,478) = 2,3586 cm²; total 2,4471; «bitola maior»
  (Eng. Rodrigo, 27/11/2026) até ø10 (D-575): 2 barras não bastam em nenhuma, então a maior que cabe numa camada,
  ⌈2,4471/0,7854⌉ = 4 Ø10 (4·1 + 3·2,28 = 10,84 ≤ 13,74);
- estribo: 0,010260 + 0,004304 = 0,014564 por ramo → s = 21,4; s_máx = 0,6d = 21,9 → 21,0 cm; fica o da rotina, 15.
"""
from __future__ import annotations

import dataclasses

import pytest

import test_escada_plissada_d542 as tp
from estructo.aplicacoes import escada_lisa as el
from estructo.aplicacoes import escada_viga_calculo as cv
from estructo.colisao import colocacao as cl
from estructo.colisao import ocorrencias as oc


def _caso(tipo, **extra):
    esc, ap, par, c = tp._caso({"ai": 0, "as": 0})
    return dataclasses.replace(esc, tipo=tipo, espessura=0.08, **extra), ap, par, c


def test_balanco_a_mao():
    esc, ap, par, c = _caso("Balanço")
    r = cv.dimensionar(esc, ap, c, 25.0, 6.3, 8.0)
    assert r.vao == pytest.approx(4.595)
    assert (r.g, r.q) == (pytest.approx(5.7654, abs=1e-4), pytest.approx(3.45))
    assert (r.md, r.vd) == (pytest.approx(34.051, abs=1e-3), pytest.approx(29.641, abs=1e-3))
    assert (r.mtd, r.td) == (pytest.approx(6.5205, abs=1e-4), pytest.approx(14.981, abs=1e-3))
    assert r.flexao.as_adotada == pytest.approx(2.2466, abs=1e-3)
    assert r.torcao.a90 == pytest.approx(0.040420, abs=2e-6)
    assert (r.as_inferior, r.as_superior, r.as_lateral) == (pytest.approx(2.7696, abs=1e-3),
                                                            pytest.approx(0.5230, abs=1e-3),
                                                            pytest.approx(1.3315, abs=1e-3))
    assert r.torcao.interacao == pytest.approx(0.750, abs=1e-3)
    assert r.estribos.s == 6.0
    assert r.pele is None and r.avisos and "sem carga lançada" in r.avisos[0]


def test_balanco_detalhe():
    esc, ap, par, c = _caso("Balanço")
    arm = el.armar(esc, c, par, ap, 25.0)
    inf, pe, pl = arm.peca("viga inferior"), arm.peca("viga porta-estribo"), arm.peca("viga pele")
    assert (inf.quantidade, inf.bitola) == (4, 10.0)
    assert (pe.quantidade, pe.bitola) == (2, 6.3)
    assert (pl.quantidade, pl.bitola) == (6, 8.0)
    # ø6,3 daria C/6 < 7 cm: o estribo sobe para ø8 (Eng. Rodrigo, 27/11/2026, «sim»). À mão com ø8 (0,50265 cm²):
    # c1 = 2,5 + 0,8 + 0,4 = 3,7 → 2c1 = 7,4 > A/u, Ae = (20 − 7,4)(40 − 7,4) = 410,76 cm²; A90/s = 1498,1/(2·410,76·
    # 43,478) = 0,041943; por ramo 0,010260 + 0,041943 = 0,052203 → s = 0,50265/0,052203 = 9,63 → 9,5 cm
    est = arm.peca("estribo viga")
    assert (est.bitola, est.espacamento) == (8.0, pytest.approx(0.095))
    assert arm.geo["calculo"].torcao.a90 == pytest.approx(0.041943, abs=2e-6)
    # as laterais ficam abaixo da negativa do degrau que atravessa a viga: topo da viga na última negativa de cada
    # degrau menos o eixo dela, 0,175 + 0,175(k + 1) − 0,016917 − (0,175(k + 1) − 0,038653) = 0,196736 na vertical,
    # 0,196736/1,157705 = 0,169936 na normal; de 16,9936 + 1 = 17,9936 a 35,5 cm, 3 barras a 17,5064/4 = 4,3766 cm
    assert arm.geo["pele"]["profs"] == pytest.approx([0.179936 + 0.043766 * k for k in (1, 2, 3)], abs=2e-6)
    assert [p.marca for p in arm.pecas] == list(range(1, len(arm.pecas) + 1))


def test_espinha_a_mao():
    esc, ap, par, c = _caso("Espinha de peixe")
    r = cv.dimensionar(esc, ap, c, 25.0, 6.3, 8.0)
    assert r.g == pytest.approx(6.2029, abs=1e-4) and r.md == pytest.approx(35.667, abs=1e-3)
    assert (r.mtd, r.td) == (pytest.approx(0.69431, abs=1e-5), pytest.approx(1.5952, abs=1e-4))
    assert r.flexao.as_adotada == pytest.approx(2.3586, abs=1e-3)
    assert r.as_inferior == pytest.approx(2.4471, abs=1e-3)
    assert r.estribos.s == 21.0
    arm = el.armar(esc, c, par, ap, 25.0)
    assert (arm.peca("viga inferior").quantidade, arm.peca("viga inferior").bitola) == (4, 10.0)
    assert arm.peca("estribo viga").espacamento == pytest.approx(0.15)


@pytest.mark.parametrize("tipo,extra,cs", [("Balanço", {}, {"ai": 0, "as": 0}), ("Balanço", {}, {"ai": 2, "as": 2}),
                                           ("Espinha de peixe", {}, {}),
                                           ("Espinha de peixe", {"degraus_com_espelho": True}, {"ai": 0, "as": 0})])
def test_3d_sem_conflito(tipo, extra, cs):
    """As barras a mais da principal entre os cantos das famílias e as laterais encostadas no estribo, com as famílias
    uma vaga para dentro: nenhum conflito grave (também o de 0,1 mm do balanço com vigas sob os degraus extremos)."""
    esc, ap, par, c = tp._caso(cs)
    esc = dataclasses.replace(esc, tipo=tipo, espessura=0.08, **extra)
    arm = el.armar(esc, c, par, ap, 25.0)
    barras, hosp, cont = cl.barras_escada_viga(arm, ap)
    assert [o for o in oc.verificar(barras, hosp, cont) if o.severidade != "leve"] == []
    pele = [b for b in barras if b.marca == arm.peca("viga pele").marca]
    assert len(pele) == arm.peca("viga pele").quantidade
