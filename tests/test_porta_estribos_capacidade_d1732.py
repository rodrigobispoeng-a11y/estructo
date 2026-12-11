"""D-1732 (calibração do detalhamento, 10/12/2026): porta-estribos ancorados entram no MRd da face.

Achado na OBRA-2: a V101 (14/35) levava 2 ø10 de porta-estribo embaixo e, ao lado, 2 ø10 de reforço para o positivo
(o porta-estribo não contava na capacidade); o TQS detalha só 2 ø10. Com o critério, o porta-estribo conta pela fração
ancorada: σs/fyd = dist/ℓb a partir da ponta (9.4.2.4; ℓb,nec = ℓb·As,calc/As,ef, 9.4.2.5), nada antes de ℓb,mín.

Oráculo à mão (fck 25, CA-50, ø10 embaixo, boa aderência, 9.3.2.1 e 9.4.2.4):
- fctd = 0,7·0,3·25^(2/3)/1,4 = 1,2825 MPa; fbd = 2,25·1·1·1,2825 = 2,8856 MPa;
- ℓb = (10/4)·(500/1,15)/2,8856 = 376,7 mm = 0,3767 m (≥ 25φ = 0,25 m); ℓb,mín = máx(0,3·ℓb = 0,113; 10φ = 0,10;
  0,10) = 0,113 m.
Porta-estribo 2 ø10 de s = 0 a 6 m:
- x = 3,0 (a 3 m das pontas): fração 1 → 2 barras;
- x = 0,2: fração 0,2/0,3767 = 0,531 → 1,062 barra;
- x = 0,1 (< ℓb,mín): 0.
"""
from __future__ import annotations

import pytest

from estructo.vigas import armacao as am
from estructo.vigas import dimensionamento as dm
from estructo.vigas.entrada import PILAR, ApoioViga, VaoViga, VigaEntrada

LB = (10 / 4) * (500 / 1.15) / (2.25 * 0.7 * 0.3 * 25 ** (2 / 3) / 1.4) / 1000      # m


class _Res:
    """O mínimo de `ResultadoViga` que o `_lb_porta` lê."""
    def __init__(self):
        apoios = (ApoioViga("P1", PILAR, -0.1, 0.1), ApoioViga("P2", PILAR, 5.9, 6.1))
        self.entrada = VigaEntrada("V1", "V1", 0.20, 0.50, 6.0, apoios, (VaoViga(1, 0.1, 5.9, *apoios),))
        self.parametros = dm.ParametrosViga(fck=25.0, cobrimento=0.025)


PORTA = am.BarraViga(am.INFERIOR, 2, 10.0, 0.0, 6.0, 0.0, 0.0, "porta-estribos", papel=am.PORTA)


def test_lb_a_mao():
    assert LB == pytest.approx(0.3767, abs=1e-4)
    assert am._lb_porta(_Res())(10.0, am.INFERIOR) == pytest.approx(LB, rel=1e-3)


@pytest.mark.parametrize("x, n", [(3.0, 2.0), (0.2, 2 * 0.2 / LB), (0.1, 0.0), (5.8, 2 * 0.2 / LB)])
def test_fracao_ancorada(x, n):
    lbp = am._lb_porta(_Res())
    assert am._n_equivalente([PORTA], am.INFERIOR, x, 10.0, lbp) == pytest.approx(n, rel=2e-3)


def test_sem_o_criterio_nao_conta_e_ocupa_lugar():
    assert am._n_equivalente([PORTA], am.INFERIOR, 3.0, 10.0) == 0
    assert am.outros_na_face([PORTA], am.INFERIOR, 3.0) == (2, 10.0)


def test_com_o_criterio_sai_dos_outros_onde_conta():
    lbp = am._lb_porta(_Res())
    assert am.outros_na_face([PORTA], am.INFERIOR, 3.0, lbp) == (0, 0.0)
    assert am.outros_na_face([PORTA], am.INFERIOR, 0.05, lbp) == (2, 10.0)


def test_criterio_ligado_no_catalogo():
    from estructo import criterios as cr
    assert cr.valor_efetivo("vigas_porta_estribos_na_capacidade", (), "NBR 6118:2023").valor is True
