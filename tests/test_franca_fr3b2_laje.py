"""FR.3b2: negativo de borda da laje junto da viga com balancim, gancho de fachada ou impacto de veículo (procedimento
França 9074, D-1163).

Caso: o da fatia 1 de lajes (`test_fatia_laje.caso`), laje 3,00 × 7,00 m, h = 12 cm, C30, c = 2,5 cm, regra de borda
antiga (0,15·ℓx além da face), com a ação na V1 (lado y0). Oráculo à mão (17.2.2, λ = 0,8, αc = 0,85, γc = 1,4,
γs = 1,15; fcd = 2,1429 kN/cm², fyd = 43,478 kN/cm²; faixa de 100 cm):
- balancim: m_d = 1,2·14,70998·1,00/1,50 = 11,768 kN·m/m (o momento da borda pela grelha, < 1 kN·m/m, fica menor);
  com φ6,3: d = 12 − 2,5 − 0,315 = 9,185 cm → x = 0,9158 cm, As = 1176,8/(43,478·(9,185 − 0,366)) = 3,069 cm²/m
  → φ6,3 c/10 (3,117 cm²/m). Reta ≥ 140 cm: 140 + 15 (dobra na viga) + 7 (h − 2c) = 162 → submúltiplo 200 → reta 178.
- impacto: m_d = 1,2·24,51663/2 = 14,710 kN·m/m; com φ8: d = 9,1 cm → x = 1,1695 cm, As = 3,919 cm²/m → φ8 c/12
  (4,189 cm²/m). Reta além da face ≥ ℓx/4 = 75 cm: 7 + 10 + 75 = 92 → C = 15 + 92 + 7 = 114 → 120 → reta 98.
- as outras bordas ficam como sem a ação (uma posição para y1, x0, x1).
"""
import pytest

from estructo.lajes import dimensionamento as dm
from estructo.lajes import processamento as lp

from test_fatia_laje import caso

pytestmark = pytest.mark.usefixtures("lajes_materiais_classe_antes_d2430",
                                      "fundacoes_materiais_classe_antes_d2430")   # D-2430: C30/CA-50 da classe


def _laje(acao):
    proj, ed, ter, laje = caso(h=0.12, carga=2.0)
    ter.vigas[0].acao_local = acao                                    # V1: (0, 0) → (7, 0), lado y0
    r = lp.processar_pavimento(proj, ed, ter.id).lajes[laje.id]
    assert r.ok, r.erro
    neg = {c.lado: c for c in r.dimensionamento.camadas if c.papel == dm.NEGATIVA_BORDA}
    pos = [p for p in r.armacao.posicoes if p.papel == dm.NEGATIVA_BORDA]
    return neg, pos


def test_balancim_na_viga_da_borda():
    neg, pos = _laje("Balancim")
    y0 = neg["y0"]
    assert y0.md == pytest.approx(11.768, abs=1e-3) and y0.d == pytest.approx(0.09185)
    assert y0.as_calc == pytest.approx(3.069, abs=2e-3)
    assert (y0.bitola, y0.espacamento) == (6.3, 0.10) and "balancim" in y0.regra_min
    (p,) = [p for p in pos if [f.lado for f in p.faixas] == ["y0"]]
    assert p.trechos == [15, 178, 7]
    outras = [p for p in pos if "y0" not in [f.lado for f in p.faixas]]
    assert len(outras) == 1 and sorted(f.lado for f in outras[0].faixas) == ["x0", "x1", "y1"]
    assert neg["y1"].md < 1.0                                             # sem a ação: o da grelha


def test_impacto_na_viga_da_borda():
    neg, pos = _laje("Impacto de veículo")
    y0 = neg["y0"]
    assert y0.md == pytest.approx(14.710, abs=1e-3) and y0.d == pytest.approx(0.091)
    assert y0.as_calc == pytest.approx(3.919, abs=2e-3) and (y0.bitola, y0.espacamento) == (8.0, 0.12)
    (p,) = [p for p in pos if [f.lado for f in p.faixas] == ["y0"]]
    assert p.trechos == [15, 98, 7]


def test_sem_acao_nada_muda():
    neg, pos = _laje("Nenhuma")
    assert len(pos) == 1 and pos[0].trechos == [15, 78, 7]
    assert all("D-1163" not in c.regra_min for c in neg.values())
