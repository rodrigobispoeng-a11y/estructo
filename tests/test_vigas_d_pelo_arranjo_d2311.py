"""D-2311 (14/12/2026, RELGER do TQS V26 da obra-padrão, Piso 2, V4 no P10): o CAD/Vigas calcula a As de cada seção com
d = h − CG do arranjo das barras («CG» do RELGER): à direita do P10, M = 8,3 tf·m, 4 ø16 em 15 cm (2 + 2), CG = 6,1 cm,
As 7,00 cm²; à esquerda, 3 ø16 (2 + 1), CG 5,5; 2 ø10, CG 4,0; 2 ø16, CG 4,3. O Estructo usava d′ fixo de 4,3 cm
(cobrimento + estribo + φ16/2) e dava 6,52. Critério `vigas_d_pelo_arranjo` (sim, como o TQS).

Oráculos à mão (c = 3,0 cm, φt 5 mm, brita 19 mm; 18.3.2.2: ah = máx(2; φ; 1,2·19 mm) = 2,28 cm, av = máx(2; φ;
0,5·19 mm) = 2,0 cm; largura interna 15 − 2·3,5 = 8 cm → 2 barras ø16 por camada):
- 4 ø16: 2 a 4,3 cm e 2 a 4,3 + 1,6 + 2,0 = 7,9 cm → CG = 6,1 cm;
- 3 ø16: (2·4,3 + 7,9)/3 = 5,5 cm; 2 ø10: 3,0 + 0,5 + 0,5 = 4,0 cm;
- Md = 8,3·1,4·9,80665 = 113,95 kN·m, d = 50 − 6,1 = 43,9 cm, bloco retangular (0,8x; 0,85·fcd, 17.2.2):
  0,85·fcd·b·0,8x·(d − 0,4x) = Md → x; As = 0,85·fcd·b·0,8x/fyd."""
import math

import pytest

from estructo.vigas import dimensionamento as dm

BITOLAS = (8.0, 10.0, 12.5, 16.0, 20.0, 25.0)


def _par(**kw):
    return dm.ParametrosViga(fck=30.0, bitolas_d=BITOLAS, max_barras_d=4, **kw)


@pytest.mark.parametrize("as_cm2, barras, cg", [(7.00, (4, 16.0), 6.1), (5.21, (3, 16.0), 5.5),
                                                (1.53, (2, 10.0), 4.0), (3.88, (2, 16.0), 4.3)])
def test_barras_e_cg_como_o_relger(as_cm2, barras, cg):
    par = _par()
    assert dm.barras_do_arranjo(as_cm2, 0.15, par) == barras
    assert dm.d_linha_do_arranjo(as_cm2, 0.15, par) * 100 == pytest.approx(cg, abs=1e-9)


def test_as_com_o_d_do_arranjo_a_mao():
    md = 8.3 * 1.4 * 9.80665
    r = dm._flexao_pelo_arranjo(0.15, 0.50, 0.043, -md, _par(), None, None, _par().crit, None)
    fcd, fyd, b, d = 30e3 / 1.4, 500e3 / 1.15, 0.15, 0.439
    k = 0.85 * fcd * b * 0.8
    # k·x·(d − 0,4x) = Md → 0,4k·x² − k·d·x + Md = 0
    x = (k * d - math.sqrt((k * d) ** 2 - 4 * 0.4 * k * md)) / (2 * 0.4 * k)
    assert r.as_adotada == pytest.approx(k * x / fyd * 1e4, rel=2e-3)
    assert r.as_adotada > dm._flexao_pelo_arranjo(0.15, 0.50, 0.043, -md, dm.ParametrosViga(fck=30.0), None, None,
                                                  _par().crit, None).as_adotada


def test_sem_bitolas_fica_o_d_fixo():
    par = dm.ParametrosViga(fck=30.0)
    r = dm._flexao_pelo_arranjo(0.15, 0.50, par.d_linha, -100.0, par, None, None, par.crit, None)
    assert r.d == pytest.approx(50 - 4.3)
