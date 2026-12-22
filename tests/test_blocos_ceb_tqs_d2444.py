"""D-2444: armadura principal dos blocos de 7 a 24 estacas pelo CEB-FIP do TQS (EST-OP-TRANS-16).

Oráculo: BLOCO.LST do TQS V26.8.42 (rodada de 20/12/2026), «Método CEB-FIP», 9 estacas ø40 a 120 cm, 310 × 310 × 140,
estaca 5 cm no bloco, cobrimento 3 cm, γn 1,2, fck 300 kgf/cm², aço 50A, peso próprio 33,6 tf. Caso «Dim» e saídas:

| bloco | pilar X × Y | N tf   | Mx* tf·m | My* tf·m | Md X / Md Y tf·m | Prin.X = Prin.Y cm² |
| B2    | 115 × 40    | 785,92 | 31,29    | 0,57     | 366,3 / 509,7    | 116,8               |
| B5    | 50 × 90     | 535,31 | 82,88    | −0,33    | 326,8 / 333,3    | 87,3                |
| B6    | 50 × 90     | 468,36 | 84,49    | 3,35     | 290,5 / 301,1    | 81,4 (mínima)       |
| B7    | 50 × 90     | 581,74 | 82,61    | −14,00   | 363,3 / 356,2    | 93,4                |

Conta à mão do B2 (tf, m): (785,92 + 33,6)/9 = 91,06 por estaca; o momento reparte M·y/Σy², Σy² = 6·1,2² = 8,64:
31,29·1,2/8,64 = 4,35. Md Y = 1,2·1,4·3·(91,06 + 4,35)·(1,20 − 0,35·0,40) = 509,7 (TQS 509,7). As X: d = 1,5·(1,20 −
0,575) = 0,9375; μ = 366,3/(3,10·0,9375²·0,85·2142,9) = 0,0738; As = (1 − √(1 − 2·0,0738))·310·93,75·0,85·0,21429/
4,3478 = 93,4 cm²; ·1,25 = 116,8 (TQS 116,8). Mínima do B6: 1,25·0,15 %·310·140 = 81,4 cm² (TQS 81,4).
"""
import math

import pytest

from estructo.fundacoes.blocos import armacao as ar
from estructo.fundacoes.blocos import ceb_tqs
from estructo.fundacoes.blocos.cargas import ELU, Combinacao
from estructo.fundacoes.blocos.contrato import Bloco, Carregamento, Esforcos, Estaca, PilarNoBloco, retangulo
from estructo.fundacoes.blocos.criterios import parametros
from estructo.normas import materiais_6118 as pm
from estructo.tqs import comparar_fundacoes as cf
from estructo.tqs import resultados_fundacoes as rf

TF = 9.80665
CASOS = [((1.15, 0.40), 785.92, 31.29, 0.57, 366.3, 509.7, 116.8), ((0.50, 0.90), 535.31, 82.88, -0.33, 326.8, 333.3, 87.3),
         ((0.50, 0.90), 468.36, 84.49, 3.35, 290.5, 301.1, 81.4), ((0.50, 0.90), 581.74, 82.61, -14.00, 363.3, 356.2, 93.4)]


def _bloco(pilar, passo=1.20, n=3, lado=1.55, x0=0.0):
    ks = [(k - (n - 1) / 2) * passo for k in range(n)]
    est = tuple(Estaca(f"E{i}{j}", x, y, 0.40) for i, x in enumerate(ks) for j, y in enumerate(ks))
    pp = 33.6 * TF / (4 * lado * lado * 1.40)
    return Bloco("B", ((-lado, -lado), (lado, -lado), (lado, lado), (-lado, lado)), 1.40, est,
                 (PilarNoBloco("P", x0, 0.0, retangulo(*pilar)),), embutimento=0.05, cobrimento=0.03,
                 fck=pm.fck_kgf_tqs(30.0), fyk=pm.fyk_kgf_tqs(500.0), gama=pp)


def _elu(n, mx, my):
    car = Carregamento("ELU", {"P": Esforcos(N=1.4 * n * TF, Mx=1.4 * mx * TF, My=1.4 * my * TF)},
                       com_peso_proprio=True, fator_peso_proprio=1.4)
    return Combinacao("ELU", ELU, (), car, False)


def _as_a_mao(md_tfm, b, d):
    """NBR 6118:2023, 17.2.2, bloco retangular 0,8x: As (cm²) em tf e cm, fcd = 300/1,4 e fyd = 5000/1,15 kgf/cm²."""
    fcd, fyd = 300 / 1.4 / 1000, 5000 / 1.15 / 1000
    mu = md_tfm * 100 / (b * d * d * 0.85 * fcd)
    return (1 - math.sqrt(1 - 2 * mu)) * b * d * 0.85 * fcd / fyd


@pytest.mark.parametrize("pilar, n, mx, my, mdx, mdy, as_tqs", CASOS)
def test_9_estacas_como_o_bloco_lst(pilar, n, mx, my, mdx, mdy, as_tqs):
    b = _bloco(pilar)
    nec = ceb_tqs.aplicar(b, ar.Necessidades(), [_elu(n, mx, my)], 1.2, 0.025, 1.25, 0.09)
    assert len(nec.faixas) == 6
    for d in ("x", "y"):
        assert sum(f.as_cm2 for f in nec.faixas if f.direcao == d) == pytest.approx(as_tqs, rel=0.003)
    # sem a mínima, o multiplicador e a igualação: a flexão com o Md e o d listados pelo TQS
    t = ceb_tqs.as_total(b, _elu(n, mx, my).carregamento, 1.2, 0.025)
    dx, dy = (min(1.3075, 1.5 * (1.20 - lado / 2)) * 100 for lado in pilar)
    assert t["x"] == pytest.approx(_as_a_mao(mdx, 310, dx), rel=0.003)
    assert t["y"] == pytest.approx(_as_a_mao(mdy, 310, dy), rel=0.003)


def test_minima_na_largura_toda():
    nec = ceb_tqs.aplicar(_bloco((0.5, 0.9)), ar.Necessidades(), [_elu(50.0, 0.0, 0.0)], 1.2, 0.025, 1.25, 0.09)
    assert sum(f.as_cm2 for f in nec.faixas if f.direcao == "x") == pytest.approx(1.25 * 0.0015 * 310 * 140)


def test_dominio():
    assert ceb_tqs.aplica(_bloco((0.5, 0.9)))
    assert not ceb_tqs.aplica(_bloco((0.5, 0.9), n=2))                    # 4 estacas: MBT
    assert not ceb_tqs.aplica(_bloco((0.5, 0.9), n=5, lado=2.75))         # 25 estacas
    assert not ceb_tqs.aplica(_bloco((0.5, 0.9), x0=0.10))                # pilar excêntrico: treliça


def test_criterio_desligado_fica_a_trelica():
    import dataclasses
    c = parametros()
    assert c.tirante_7_24 == "CEB-FIP do TQS" and c.ceb_mult == pytest.approx(1.25)
    nec, comb = ar.Necessidades(), [_elu(535.31, 82.88, -0.33)]
    assert dataclasses.replace(c, tirante_7_24="treliça do Estructo").mbt_tqs(_bloco((0.5, 0.9)), nec, comb) is nec
    assert c.mbt_tqs(_bloco((0.5, 0.9)), nec, comb).faixas


LST = """BLOCO:    3 - B2                                                Retang. (   1x)
| Estacas=  9  fi  =  40.0 | FN=   785.9 |    X             |    Y             |
| Prin.X:  116.8 =  24 {25.0 C/   5.7(c) Prin.Y:  116.8 =  24 {25.0 C/   5.7(c)|
|              MOMENTO FLETOR [cm,tf,m]   [MÉTODO CEB-FIP]                     |
BLOCO:    5 - B3                                                Retang. (   1x)
| Estacas=  6  fi  =  40.0 | FN=   317.2 | TensLimP=  160.3 | zmin   =  115.8  |
| Prin.X:   34.6 =   8 {25.0 C/   6.9(c) Prin.Y:   14.6 =   3 {25.0 C/  24.0(c)|
"""


def test_comparador_total_no_ceb_e_uma_linha_no_mbt():
    ts = rf.ler_bloco_lst(LST)
    assert ts["B2"].ceb_fip and not ts["B3"].ceb_fip
    e = dict(as_linha={"x": 38.9, "y": 38.9}, as_total={"x": 116.7, "y": 116.7})
    aco = {n: [x for x in cf.comparar_bloco(ts[n], None, cf.BlocoEstructo(n, **e), 1.0).linhas
               if x.grupo == "Aço necessário"] for n in ts}
    assert [x.estructo for x in aco["B2"]] == [116.7, 116.7] and all(x.situacao == "dentro" for x in aco["B2"])
    assert aco["B3"][0].estructo == 38.9
