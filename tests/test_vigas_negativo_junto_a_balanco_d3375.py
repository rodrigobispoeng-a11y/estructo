"""D-3375: junto de um balanço, cada lado do apoio tem o seu negativo, como o RELGER do TQS (EST-OP-NIVEIS, Piso 1, V6 e V7 no
primeiro pilar). Valores lidos do RELGER.LST: V6, balanço M[-] = 1,79 tf·m e As = 1,30 cm²; vão M[-] = 3,5 tf·m e As = 2,64 cm²."""
from __future__ import annotations

import math

import pytest

from estructo.vigas import dimensionamento as dm
from estructo.vigas.entrada import PILAR, ApoioViga, VaoViga, VigaEntrada
from estructo.vigas.esforcos import DIGITADO, ELU, DiagramaViga, EsforcoViga


def _lados(m_balanco, m_vao):
    """Balanço de 1,60 m e vão de 5 m, 15 × 50, com o salto do momento do pilar no eixo do apoio (kN·m de cálculo)."""
    p1, p2 = ApoioViga("P1", PILAR, 1.475, 1.725), ApoioViga("P2", PILAR, 6.475, 6.725)
    ent = VigaEntrada("V6", "V6", 0.15, 0.50, 6.6, (p1, p2), (VaoViga(1, 0.0, 1.475, None, p1), VaoViga(2, 1.725, 6.475, p1, p2)))
    xs, ms = (0.0, 1.6, 1.6, 3.0, 6.6), (0.0, m_balanco, m_vao, 20.0, 0.0)
    esf = EsforcoViga("V6", DIGITADO, (DiagramaViga("ELU1", ELU, xs, ms, (0.0,) * 5),))
    r = dm.dimensionar_viga(ent, esf, dm.ParametrosViga(fck=30.0, negativo_por_lado=True))
    return {x.rotulo: x for x in r.flexao_lados}, {x.rotulo: x for x in r.flexao}


def _as_a_mao(md, b, d, fck=3.0, fyk=50.0):
    """17.2.2, bloco retangular (kN·cm, cm → cm²): Md = 0,85·fcd·b·y·(d − y/2); As = 0,85·fcd·b·y/fyd (C30, CA-50)."""
    s = 0.85 * fck / 1.4
    y = d - math.sqrt(d * d - 2 * md / (s * b))
    return s * b * y / (fyk / 1.15)


def test_balanco_menor_que_o_vao_fica_com_a_as_dele():
    # Md = 1,4 × Mk da VGESFS: balanço 17,52 e vão 34,10 kN·m; As do RELGER, ±2 % (o CG de cada camada é do TQS)
    lados, apoio = _lados(-1.4 * 17.5245, -1.4 * 34.0977)
    balanco, vao = lados["Apoio P1 (esq.)"], lados["Apoio P1 (dir.)"]
    assert balanco.md == pytest.approx(-24.534, abs=0.01) and vao.md == pytest.approx(-47.737, abs=0.01)
    # balanço, uma camada (CG = 4,0 cm no RELGER e aqui): 1,30 cm². O vão tem duas camadas no TQS (CG = 5,5 cm), que esta viga
    # digitada não escolhe: à mão, com d = 44,5 cm e os materiais do TQS (300 e 5.000 kgf/cm² = 2,942 e 49,03 kN/cm²), dá os 2,64 do
    # RELGER; com o d e os materiais daqui, a As do programa
    assert balanco.resultado.as_calc == pytest.approx(1.30, rel=0.03)
    assert _as_a_mao(4773.7, 15.0, 44.5, 2.942, 49.03) == pytest.approx(2.64, rel=0.01)
    assert vao.resultado.as_calc == pytest.approx(_as_a_mao(4773.7, 15.0, vao.resultado.d), rel=0.005)
    # a barra sobre o apoio é uma só: a seção do apoio fica com o maior dos dois lados
    assert apoio["Apoio P1"].resultado.as_calc == pytest.approx(vao.resultado.as_calc)


def test_balanco_maior_que_o_vao_as_barras_entram_no_vao():
    lados, _ = _lados(-1.4 * 34.0977, -1.4 * 17.5245)
    assert lados["Apoio P1 (dir.)"].resultado.as_adotada == pytest.approx(lados["Apoio P1 (esq.)"].resultado.as_adotada)
