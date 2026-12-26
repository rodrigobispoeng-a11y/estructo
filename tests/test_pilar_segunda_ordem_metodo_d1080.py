"""D-1080 (05/12/2026): método do pilar-padrão na 2ª ordem local dos pilares retangulares, critério
`pilares_segunda_ordem_metodo`, com a rigidez κ aproximada (15.8.3.3.3) por padrão, como o TQS Pilar V26.

Oráculo à mão, sem o código do Estructo: o Tipo #1 do P10 da CT-D4 com os pilares em C25 (o lance do TQS).
Seção 25 × 25, ℓe = 3,00 m, Nd = 780 kN, fck 25 → fcd = 25 000/1,4 = 17 857,1 kPa, Ac = 0,0625 m².
λ = 3·√12/0,25 = 41,569 (> 35: 2ª ordem); M1d,mín = 780·(0,015 + 0,03·0,25) = 17,55 kN·m; αb = 1 (só o mínimo).

- Curvatura aproximada (15.8.3.3.2): ν = 780/(0,0625·17 857,1) = 0,6989; 1/r = 0,005/(0,25·1,1989) = 0,016682;
  Md,tot = 17,55 + 780·3²/10·0,016682 = 17,55 + 11,711 = 29,26 kN·m.
- Rigidez κ aproximada (15.8.3.3.3): κ/ν = 32·(1 + 5·M/(h·Nd)) e M = M1/(1 − λ²/(120·κ/ν)). Com x = 1 + M/39
  (h·Nd/5 = 39) e λ²/3840 = 1728/3840 = 0,45: M·(x − 0,45) = 17,55·x → M²/39 + 0,10·M − 17,55 = 0 →
  M² + 3,9·M − 684,45 = 0 → M = (−3,9 + √(15,21 + 2 737,8))/2 = 24,28 kN·m.
"""
import math

import pytest

from estructo import criterios as cr
from estructo.concreto.secao import Barra, Concreto, SecaoConcreto
from estructo.modelo import Criterio
from estructo.pilares.contrato import EsforcoPilar, LancePilar
from estructo.pilares.obliqua import METODO_CURVATURA, METODO_KAPPA_ITERATIVO
from estructo.pilares.opcoes import OpcoesPilar, opcoes_dos_criterios
from estructo.pilares.secoes_lance import ENVOLTORIA_MINIMA, analisar_lance_pilar_padrao

ND = 780.0
M_CURVATURA = 17.55 + 11.711
M_KAPPA = (-3.9 + math.sqrt(3.9 ** 2 + 4 * 684.45)) / 2


def _lance():
    sec = SecaoConcreto.retangular(Concreto(25), 0.25, 0.25,
                                   [Barra(x, y, 12.5) for x in (-0.09, 0.09) for y in (-0.09, 0.09)])
    return LancePilar("L1", 3.0, 0.0, 3.0, 3.0, sec)


def _esforcos():
    return [EsforcoPilar("P1", "L1", "topo", 3.0, "C1", N=ND, Mx=0.0, My=0.0),
            EsforcoPilar("P1", "L1", "base", 0.0, "C1", N=ND, Mx=0.0, My=0.0)]


def _md_min(metodo):
    secoes, _ = analisar_lance_pilar_padrao(_lance(), _esforcos(), 0.0, metodo=metodo, verificar=False)
    return max(abs(s.mx) for s in secoes if s.estacao == ENVOLTORIA_MINIMA)


def test_oraculo_curvatura_e_kappa():
    assert M_KAPPA == pytest.approx(24.28, abs=0.005)
    assert _md_min(METODO_CURVATURA) == pytest.approx(M_CURVATURA, rel=1e-3)
    assert _md_min(METODO_KAPPA_ITERATIVO) == pytest.approx(M_KAPPA, rel=1e-3)


def test_criterio_padrao_e_rigidez_kappa():
    d = cr.POR_CHAVE["pilares_segunda_ordem_metodo"]
    assert d.padrao == "Rigidez κ aproximada (15.8.3.3.3)"
    assert opcoes_dos_criterios().metodo_segunda_ordem == METODO_KAPPA_ITERATIVO
    assert OpcoesPilar().metodo_segunda_ordem == METODO_KAPPA_ITERATIVO
    o = opcoes_dos_criterios([Criterio("pilares_segunda_ordem_metodo", "Curvatura aproximada (15.8.3.3.2)")])
    assert o.metodo_segunda_ordem == METODO_CURVATURA


def test_lance_do_modelo_usa_o_metodo_do_criterio(monkeypatch):
    from estructo.pilares import dimensionamento as dm
    from estructo.pilares import calculadora

    usados = []

    def falso(d, *a, **k):
        usados.append(d.metodo)
        raise ValueError("só o método")
    monkeypatch.setattr(calculadora, "dimensionar_lance", falso)
    from estructo.modelo import Edificio, Pavimento, Pilar
    from estructo.modelo.elementos import LancePilar as LanceModelo
    pav = Pavimento(nome="Tipo", cota=3.0, pe_direito=3.0)
    p = Pilar(nome="P1", x=0.0, y=0.0, lances=[LanceModelo(pavimento_id=pav.id, b=0.25, h=0.25)])
    ed = Edificio(nome="E", pavimentos=[pav], pilares=[p])
    es = [EsforcoPilar(p.id, pav.id, "topo", 3.0, "C1", N=ND), EsforcoPilar(p.id, pav.id, "base", 0.0, "C1", N=ND)]
    for opcoes, esperado in ((OpcoesPilar(), METODO_KAPPA_ITERATIVO),
                             (OpcoesPilar(metodo_segunda_ordem=METODO_CURVATURA), METODO_CURVATURA)):
        with pytest.raises(ValueError, match="só o método"):
            dm.dimensionar_lance_do_modelo(ed, p, pav.id, es, opcoes=opcoes)
        assert usados[-1] == esperado
