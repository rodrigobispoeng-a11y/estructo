"""D-1730 (calibração do detalhamento, 10/12/2026): o reforço da V.6b escolhe a bitola como as seções (D-1030).

Achado na OBRA-2 (calibração contra o TQS): 23 das 121 vigas importadas ficam com um vão só em balanço, e o positivo
delas sai todo pelo reforço; sem bitola escolhida na seção, o reforço usava a `phi_long` (16 mm). A V130 (14/35) levava
2 ø16 embaixo onde 2 ø10 bastam (o TQS detalha 2 ø10 corridos); no edifício, 515 kg de reforço inferior ø16 nos
balanços, 241 kg a menos com a regra (−5,3 % do aço das vigas).

Caso: o balanço de 1,5 m de `test_positivo_no_balanco_ganha_reforco` (20/50, fck 25, c = 2,5 cm, φt = 5 mm, q = 24
kN/m para cima no balanço): M = +q·ℓ²/2 = 24·1,5²/2 = 27 kN·m na raiz. Com as bitolas da D-1030 (10/12,5/16) e
`phi_long` = 16, à mão (17.2.2, bloco retangular, fcd = 2,5/1,4 kN/cm², fyd = 50/1,15 kN/cm²):
- 2 ø10: As = 1,571 cm², d = 50 − 2,5 − 0,5 − 0,5 = 46,5 cm, Rs = 1,571·43,48 = 68,3 kN,
  x = 68,3/(0,85·1,786·20·0,8) = 2,81 cm, MRd = 68,3·(46,5 − 0,4·2,81)/100 = 31,0 kN·m ≥ 27: resiste;
- é a menor área entre as que resistem (2 ø12,5 = 2,454 cm²; 2 ø16 = 4,021 cm²).
Antes: 2 ø16 (a `phi_long`). Agora: 2 ø10.
"""
from __future__ import annotations

import math

import pytest

from estructo.vigas import armacao as am
from estructo.vigas import dimensionamento as dm
from estructo.vigas.esforcos import DIGITADO, ELU, DiagramaViga, EsforcoViga

from test_vigas_v6_armacao import C, PASSO, _viga  # noqa: F401  (o mesmo caso dos oráculos da V.6)

FCK = 25.0
FCD, FYD = 2.5 / 1.4, 50 / 1.15


@pytest.fixture(autouse=True)
def _sem_abertura_do_vibrador(monkeypatch):
    monkeypatch.setattr(am.ParametrosArmacao, "vibrador_na", lambda self, face: 0.0)


def _balanco():
    q, L, lbal = 24.0, 5.0, 1.5
    xs = [i * PASSO for i in range(int(round((L + lbal) / PASSO)) + 1)]
    mb = -q * lbal ** 2 / 2
    r_a = q * L / 2 + mb / L
    ms = [(r_a * x - q * x * x / 2) if x <= L else (-q * (L + lbal - x) ** 2 / 2) for x in xs]
    vs = [(r_a - q * x) if x <= L else (q * (L + lbal - x)) for x in xs]
    i = xs.index(L)
    xs.insert(i + 1, L)
    ms.insert(i + 1, ms[i])
    vs.insert(i + 1, q * lbal)
    grav = DiagramaViga("ELU1", ELU, tuple(xs), tuple(ms), tuple(vs))
    para_cima = DiagramaViga("ELU2", ELU, tuple(xs), tuple(-m if x > L else 0.0 for x, m in zip(xs, ms)),
                             tuple(-v if x > L else 0.0 for x, v in zip(xs, vs)))
    par = dm.ParametrosViga(fck=FCK, cobrimento=C, phi_estribo=5.0, phi_long=16.0)
    return dm.dimensionar_viga(_viga([0.0, L], balanco_dir=lbal), EsforcoViga("V1", DIGITADO, (grav, para_cima)), par)


def _mrd(n: int, phi: float) -> float:
    a = n * math.pi * (phi / 10) ** 2 / 4
    d = 50 - 2.5 - 0.5 - phi / 20
    rs = a * FYD
    x = rs / (0.85 * FCD * 20 * 0.8)
    return rs * (d - 0.4 * x) / 100


def _reforcos(arm):
    return [b for b in arm.barras if b.descricao.startswith("reforço inferior")]


def test_oraculo_a_mao():
    assert _mrd(2, 10.0) == pytest.approx(31.0, abs=0.1)
    assert _mrd(2, 10.0) >= 27.0


def test_reforco_do_balanco_com_a_menor_area():
    arm = am.armar_viga(_balanco(), am.ParametrosArmacao(bitolas_flexao=(10.0, 12.5, 16.0), max_barras_flexao=4))
    ref = _reforcos(arm)
    assert ref and {b.phi for b in ref} == {10.0}
    assert sum(b.qtd for b in ref) == 2
    assert not am.cobertura(arm.barras, _balanco(), am.ParametrosArmacao(bitolas_flexao=(10.0, 12.5, 16.0)))


def test_sem_bitolas_da_d1030_fica_a_phi_long():
    """Sem `bitolas_flexao` (o comportamento antigo, critério vazio), o reforço continua com a `phi_long`."""
    ref = _reforcos(am.armar_viga(_balanco()))
    assert ref and {b.phi for b in ref} == {16.0}
