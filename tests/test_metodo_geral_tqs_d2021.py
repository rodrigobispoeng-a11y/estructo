"""D-2021 (C5, P16 da OBRA-3): duas opções do método geral do lance esbelto, como o TQS Pilar.

Oráculos (independentes do código):
- barra biapoiada elástica com momentos iguais nos extremos (Timoshenko e Gere, Theory of Elastic Stability, 2ª ed.,
  1961, §1.11, eq. 1-62): M,máx = M0·sec(u), u = (π/2)·√(N/Ncr), Ncr = π²·EI/ℓe²;
- λ = ℓe·√12/h do retângulo (15.8.2) e o menor λ1 = 35 (15.8.2: 35 ≤ λ1 ≤ 90);
- pico do diagrama da 2ª ordem = 1,10·fcd (NBR 6118, 15.3.1, Figura 15.1), contado à mão.
"""
import math

import pytest

from estructo.concreto.secao import Concreto, SecaoConcreto
from estructo.concreto.secao.materiais import DIAGRAMA_SEGUNDA_ORDEM
from estructo.pilares.contrato import EsforcoPilar, LancePilar
from estructo.pilares.lance_metodo_geral import analisar_lance_metodo_geral
from estructo.pilares.metodo_geral_obliquo import LeiElastica2D, LeiSecao2D
from estructo.pilares.secoes_lance import INTERMEDIARIA


def _esf(n, my, cota_topo):
    return [EsforcoPilar("P16", "L1", "topo", cota_topo, "C1", N=n, Mx=0.0, My=my),
            EsforcoPilar("P16", "L1", "base", 0.0, "C1", N=n, Mx=0.0, My=my)]


def _my_meio(la, n, my, **kw):
    ss, _ = analisar_lance_metodo_geral(la, _esf(n, my, la.comprimento), 0.0, verificar=False, n_elementos=32,
                                        lei=lambda _n: LeiElastica2D(40_000.0, 1_000.0), le_entre_travamentos=True,
                                        **kw)
    return max(abs(s.my) for s in ss if s.estacao == INTERMEDIARIA)


def test_le_da_direcao_esbelta_quando_a_outra_dispensa():
    """P16 Superior da OBRA-3: 14 × 60 (0,14 em x, 0,60 em y), lance de 3,45 m, ℓe,x = 3,90 m (flexão em y, h = 0,60)
    e ℓe,y = 3,725 m (flexão em x, h = 0,14). λ da direção forte = 3,90·√12/0,60 = 22,5 ≤ 35: 2ª ordem dispensada em
    qualquer combinação (15.8.2). λ da fraca = 3,725·√12/0,14 = 92,2 (o do LISPIL do TQS).
    Lei elástica EIy = 1 000 kN·m² (fraca), N = 100 kN, My = 10 kN·m nos dois extremos:
    - com a opção, ℓe = 3,725: Ncr = π²·1000/3,725² = 711,3 kN, u = (π/2)·√(100/711,3) = 0,5890, sec u = 1,2026 →
      My,máx = 12,03 kN·m;
    - sem ela (D-302), ℓe = 3,90: Ncr = 648,9 kN, u = 0,6167, sec u = 1,2258 → 12,26 kN·m."""
    assert 3.90 * math.sqrt(12) / 0.60 == pytest.approx(22.5, abs=0.05)
    assert 3.725 * math.sqrt(12) / 0.14 == pytest.approx(92.2, abs=0.05)
    la = LancePilar("L1", 3.45, 0.0, 3.90, 3.725, SecaoConcreto.retangular(Concreto(30), 0.14, 0.60))

    def sec_u(le):
        return 1.0 / math.cos(math.pi / 2 * math.sqrt(100.0 / (math.pi ** 2 * 1000.0 / le ** 2)))
    assert (sec_u(3.725), sec_u(3.90)) == pytest.approx((1.2026, 1.2258), abs=2e-4)
    assert _my_meio(la, 100.0, 10.0, le_da_direcao_esbelta=True) == pytest.approx(10.0 * sec_u(3.725), rel=2e-3)
    assert _my_meio(la, 100.0, 10.0) == pytest.approx(10.0 * sec_u(3.90), rel=2e-3)


def test_le_maximo_quando_as_duas_direcoes_pedem_segunda_ordem():
    """20 × 50 com ℓe,x = 6,0 e ℓe,y = 5,0: λ da direção de 0,50 = 6,0·√12/0,50 = 41,6 > 35, então nenhuma direção
    dispensa sempre a 2ª ordem e a barra fica com ℓe = máx = 6,0 (D-302). EIy = 1 000, N = 100, My = 10:
    Ncr = π²·1000/36 = 274,2 kN, u = (π/2)·√(100/274,2) = 0,9487, sec u = 1,7160 → My,máx = 17,16 kN·m."""
    la = LancePilar("L1", 6.0, 0.0, 6.0, 5.0, SecaoConcreto.retangular(Concreto(30), 0.20, 0.50))
    sec_u = 1.0 / math.cos(math.pi / 2 * math.sqrt(100.0 / (math.pi ** 2 * 1000.0 / 36.0)))
    assert sec_u == pytest.approx(1.7160, abs=2e-4)
    assert _my_meio(la, 100.0, 10.0, le_da_direcao_esbelta=True) == pytest.approx(10.0 * sec_u, rel=3e-3)


def test_pico_do_diagrama_da_segunda_ordem():
    """C30, γc = 1,4: fcd = 30/1,4 = 21,4286 MPa. Figura 15.1: pico 1,10·fcd = 23,571 MPa; hipótese antiga da D-223:
    1,10·0,85·fcd = 20,036 MPa; ELU 0,85·fcd = 18,214 MPa (a opção não muda o diagrama do ELU)."""
    assert Concreto(30, diagrama=DIAGRAMA_SEGUNDA_ORDEM, pico_1_10_fcd=True).sigma_pico == pytest.approx(23_571.4, abs=0.1)
    assert Concreto(30, diagrama=DIAGRAMA_SEGUNDA_ORDEM).sigma_pico == pytest.approx(20_035.7, abs=0.1)
    assert Concreto(30, pico_1_10_fcd=True).sigma_pico == pytest.approx(18_214.3, abs=0.1)
    s = SecaoConcreto.retangular(Concreto(30), 0.14, 0.60)
    assert LeiSecao2D(s, 500.0, pico_1_10_fcd=True).seg.concreto.sigma_pico == pytest.approx(23_571.4, abs=0.1)
    assert LeiSecao2D(s, 500.0).seg.concreto.sigma_pico == pytest.approx(20_035.7, abs=0.1)


def test_criterios_ligados_por_padrao():
    """Os dois critérios entram nas opções e no método geral do lance esbelto (kw do lance)."""
    from estructo.pilares.opcoes import OpcoesPilar, opcoes_dos_criterios
    o = opcoes_dos_criterios()
    assert o.le_direcao_esbelta and o.segunda_ordem_1_10_fcd
    assert o.kw_lance()["metodo_geral_tqs"] == (True, True)
    assert "metodo_geral_tqs" not in OpcoesPilar().kw_lance()          # padrão da classe: como antes
    from estructo.modelo import Criterio
    off = opcoes_dos_criterios([Criterio("pilares_le_direcao_esbelta", False),
                                Criterio("pilares_segunda_ordem_1_10_fcd", False)])
    assert "metodo_geral_tqs" not in off.kw_lance()
