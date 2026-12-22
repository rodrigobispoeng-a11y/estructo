"""VI.11d3c4 (D-2454, 22/12/2026): o cortante da viga com d = h − yg, yg = CG da armadura de flexão do arranjo, como o
CAD/Vigas do TQS.

Achado (modelo-padrão de cargas especiais, RELDTVeT do TQS V25, Tipo 1 V6 vão 1, 15 × 50, C30): em cada faixa do vão
o TQS lista «yg» e calcula Vc, VRd2 e Asw com d = h − yg (a linha da decalagem segue com d = 46): faixa 2, yg 5,16,
VRd2 34,24 tf; faixa 3, yg 9,75, VRd2 30,74 tf; 34,24/30,74 = 1,114 = (50 − 5,16)/(50 − 9,75) = 44,84/40,25. O Estructo
usava d = h − d′ fixo (46 cm) e dava Asw 9,5 × 11,6 cm²/m.

Caso de cálculo (oráculo à mão, NBR 6118:2023, 17.4.2.2, modelo I; kN e cm): viga 15 × 50 biapoiada, eixos em 0 e
6,00 m, ELU digitado q = 55 kN/m: M(x) = 27,5·x·(6 − x) (Md no meio 247,5 kN·m, arranjo de mais de uma camada) e
V(x) = 55·(3 − x). Com o yg do programa (CG do arranjo do positivo, testado nas D-2311/D-2424/D-2435) e o VSd lido
(D-2306), as contas são as da norma:
    fcd = 3,0/1,4; fctd = 0,7·0,3·30^(2/3)/1,4/10 kN/cm²; αv2 = 1 − 30/250
    VRd2 = 0,27·αv2·fcd·bw·d;  Vc = 0,6·fctd·bw·d;  Asw/s = (VSd − Vc)/(0,9·d·fywd), fywd = 50/1,15
"""
from __future__ import annotations

from dataclasses import replace

import pytest

from estructo.vigas import dimensionamento as dm
from estructo.vigas.entrada import PILAR, ApoioViga, VaoViga, VigaEntrada
from estructo.vigas.esforcos import DIGITADO, ELU, DiagramaViga, EsforcoViga

PASSO = 1.0 / 64.0


def test_razao_do_vrd2_do_tqs():
    assert 34.24 / 30.74 == pytest.approx((50 - 5.16) / (50 - 9.75), rel=1e-3)


def _entrada():
    apoios = (ApoioViga("P1", PILAR, -0.1, 0.1), ApoioViga("P2", PILAR, 5.9, 6.1))
    return VigaEntrada("V1", "V1", 0.15, 0.50, 6.0, apoios, (VaoViga(1, 0.1, 5.9, apoios[0], apoios[1]),))


def _esforco():
    xs = [i * PASSO for i in range(int(round(6.0 / PASSO)) + 1)]
    diag = DiagramaViga("ELU1", ELU, tuple(xs), tuple(27.5 * x * (6.0 - x) for x in xs),
                        tuple(55.0 * (3.0 - x) for x in xs))
    return EsforcoViga("V1", DIGITADO, (diag,))


def _par(ligado: bool):
    par = dm.ParametrosViga(fck=30.0, cobrimento=0.03, phi_estribo=5.0, phi_long=16.0)
    return replace(par, bitolas_d=(8.0, 10.0, 12.5, 16.0, 20.0, 25.0), max_barras_d=4, espacamentos_tqs_d=True,
                   tabela_barras_d=dm.TABELA_BARRAS_TQS, cortante_d_pelo_cg=ligado)


def _a_mao(vsd: float, d: float) -> tuple[float, float, float]:
    fcd, fctd, fywd = 3.0 / 1.4, 0.7 * 0.3 * 30.0 ** (2.0 / 3.0) / 1.4 / 10.0, 50.0 / 1.15
    vrd2 = 0.27 * (1.0 - 30.0 / 250.0) * fcd * 15.0 * d
    vc = 0.6 * fctd * 15.0 * d
    return vrd2, vc, (vsd - vc) / (0.9 * d * fywd)


def test_desligado_usa_o_d_fixo():
    par = _par(False)
    c = dm.dimensionar_viga(_entrada(), _esforco(), par).cortante[0].cortante
    assert c.d == pytest.approx((0.50 - par.d_linha) * 100.0)


def test_ligado_usa_o_cg_do_arranjo():
    res = dm.dimensionar_viga(_entrada(), _esforco(), _par(True))
    yg = max(sf.resultado.d_linha for sf in res.flexao)                   # cm
    assert yg > _par(True).d_linha * 100.0 + 0.5                         # mais de uma camada: o CG sobe
    c = res.cortante[0].cortante
    d = 50.0 - yg
    assert c.d == pytest.approx(d)
    vrd2, vc, asw = _a_mao(c.vsd, d)
    assert c.vrd2 == pytest.approx(vrd2, rel=1e-3)
    assert c.vc == pytest.approx(vc, rel=1e-3)
    assert c.asw_calc == pytest.approx(asw, rel=1e-3)
    desl = dm.dimensionar_viga(_entrada(), _esforco(), _par(False)).cortante[0].cortante
    assert c.asw_calc > desl.asw_calc
