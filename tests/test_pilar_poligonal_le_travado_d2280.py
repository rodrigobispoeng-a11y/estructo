"""D-2280 (14/12/2026, obra-padrão VI.11): pilar em L ou U com ℓe > ℓ só pelo ℓ por direção entre travamentos.

Achado: na obra-padrão os pilares P1 (L) e P5 (U) ficavam sem arranjo nos lances 2 a 8. O ℓ por direção da D-1841 vai
do eixo da viga de baixo ao eixo da viga de cima (15.6: ℓ é a distância entre os eixos dos elementos que vinculam o
pilar), e com vigas de alturas diferentes passa do lance de piso a piso: 3,00 + 0,60/2 − 0,30/2 = 3,15 m. O método
geral do lance da L e da U (`lance_metodo_geral`) recusava todo ℓe > ℓ como balanço; o retângulo já aceitava pela
D-1842 (`le_entre_travamentos`). Os dois extremos da barra são travados, então vale a barra biapoiada de comprimento ℓe.

Oráculos, à mão:
- a barra do método geral é, por definição (15.8.3.2 com a D-302), a barra biapoiada de comprimento ℓe com os M1 dos
  extremos: o lance de 3,00 m com ℓe = 3,15 m e `le_entre_travamentos` dá as mesmas seções do lance de 3,15 m com
  ℓe = 3,15 m (conferido com a lei elástica de Timoshenko e Gere, como em `test_pilar_lance_metodo_geral`):
  Ncr,x = π²·20 000/3,15² = 19 893 kN, u = (π/2)·√(500/19 893) = 0,2490, sec u = 1,0319 → Mx,máx = 41,28 kN·m;
- a calculadora da L 60 × 60 com pernas de 20 de `test_pilar_lance_metodo_geral` (N = 1500 kN, momentos pequenos)
  continua governada pelo As,mín com ℓe = 3,15 m: 12 φ 10 (a contagem à mão está naquele teste);
- β > 1 (balanço declarado no pilar) continua recusado: a barra biapoiada perderia a 2ª ordem do balanço.
"""
import math

import pytest

from estructo.concreto.secao import Concreto, SecaoConcreto
from estructo.pilares.contrato import EsforcoPilar, LancePilar
from estructo.pilares.lance_metodo_geral import analisar_lance_metodo_geral
from estructo.pilares.metodo_geral_obliquo import LeiElastica2D
from estructo.pilares.pilar_padrao import ForaDoDominio
from estructo.pilares.secoes_lance import INTERMEDIARIA


def _esf(n, mx, cota_topo):
    return [EsforcoPilar("P1", "L1", "topo", cota_topo, "C1", N=n, Mx=-mx, My=0.0),
            EsforcoPilar("P1", "L1", "base", 0.0, "C1", N=n, Mx=-mx, My=0.0)]


def test_barra_do_le_entre_travamentos_e_a_biapoiada_de_comprimento_le():
    s = SecaoConcreto.retangular(Concreto(30), 0.20, 0.50)
    lei = lambda n: LeiElastica2D(20_000.0, 8_000.0)        # noqa: E731
    curto = LancePilar("L1", 3.00, 0.0, 3.15, 3.15, s)
    with pytest.raises(ForaDoDominio, match="balanço"):
        analisar_lance_metodo_geral(curto, _esf(500.0, 40.0, 3.00), 0.0, verificar=False, lei=lei)
    ss, _ = analisar_lance_metodo_geral(curto, _esf(500.0, 40.0, 3.00), 0.0, verificar=False, lei=lei,
                                        n_elementos=32, le_entre_travamentos=True)
    ref, _ = analisar_lance_metodo_geral(LancePilar("L1", 3.15, 0.0, 3.15, 3.15, s), _esf(500.0, 40.0, 3.15), 0.0,
                                         verificar=False, lei=lei, n_elementos=32)
    meio = max((x for x in ss if x.estacao == INTERMEDIARIA), key=lambda x: abs(x.mx))
    meio_ref = max((x for x in ref if x.estacao == INTERMEDIARIA), key=lambda x: abs(x.mx))
    sec_u = 1.0 / math.cos(math.pi / 2 * math.sqrt(500.0 / (math.pi ** 2 * 20_000.0 / 3.15 ** 2)))
    assert sec_u == pytest.approx(1.0319, abs=1e-4)
    assert meio.mx == pytest.approx(40.0 * sec_u, rel=2e-3) and meio.mx == pytest.approx(meio_ref.mx, rel=1e-9)


def test_calculadora_da_l_com_le_maior_que_o_lance():
    from dataclasses import replace

    from estructo.pilares.arranjos import SemArranjo
    from estructo.pilares.calculadora import DadosPilar, calcular
    d = DadosPilar(forma="L", b=0.60, h=0.60, esp_x=0.20, esp_y=0.20, comprimento=3.0, le_x=3.15, le_y=3.15,
                   n=1500.0, mx_topo=10.0, my_topo=5.0, mx_base=-10.0, my_base=5.0)
    with pytest.raises(SemArranjo):
        calcular(d)                                  # sem a D-2280: todo arranjo cai no «balanço»
    r = calcular(replace(d, le_entre_travamentos=True))
    assert (r.escolha.arranjo.bitola_mm, r.escolha.arranjo.n_barras) == (10.0, 12) and r.ok

