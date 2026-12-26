"""D-2594 (VI.11b2c6, 23/12/2026; FOR0001.POR/.RSX do EST-OP-PROTENDIDAS-19V, TQS V26): rigidez da ligação P1 perpendicular no
plano do piso.

Oráculo (lido nos giros dos nós do .RSX, caso «Peso Próprio - VTN», vigas C35): na barra 18 (0,10 m), M = 1,432 tf·m com
Δθz = 0,0532 µrad; na 25, 2,565 tf·m com 0,0952 µrad. No .POR, E do RIGID = 3,234·10⁷ tf/m² (10 × 1,1·Ecs) e seção de 1 × 1 m:
I = 1/12 m⁴, Δθ = M·L/(E·I)."""
import pytest

from estructo.analitico import contrato as ct
from estructo.analitico.solver import snapshot as ss

TF_POR = 10.0                      # kN por tf no E do .POR (3,234·10⁶ tf/m² = 1,1 × 29 403 MPa)


@pytest.mark.parametrize("m_tf, giro", [(1.432, 0.0532e-6), (2.565, 0.0952e-6)])
@pytest.mark.parametrize("iy_viga", [2.5e-3, 1.0e-4])
def test_giro_no_plano_da_ligacao_e_o_do_tqs(m_tf, giro, iy_viga):
    mola = ct.MolaLigacao("P1", 3.0, 1.0, comprimento=0.10, inercia=1.445e-3, fator_torcao=1.4)
    e, g = (1.1 * v for v in ss.modulos(35.0))
    base = {"e": e, "g": g, "a": 0.12, "iy": iy_viga, "iz": 10.0, "jt": 1e-3}
    p = ss._propriedades_ligacao_p1_perpendicular(mola, base, iy_viga, (1.0, 0.0, 0.0))
    assert m_tf * TF_POR * 0.10 / (p["e"] * p["iz"]) == pytest.approx(giro, rel=3e-3)
    assert p["g"] * p["jt"] == pytest.approx(1.4 * 1.445e-3 * g, rel=1e-9)       # a rotação vertical da viga não muda


def test_viga_so_com_a_alma_fica_com_a_ligacao_de_antes():
    """Sem a inércia de diafragma (10 m⁴), os 100 × Iy da viga já são rígidos perto dela: 100 × 2,5e-3 = 0,25 m⁴."""
    mola = ct.MolaLigacao("P1", 3.0, 1.0, comprimento=0.10, inercia=1.445e-3, fator_torcao=1.4)
    e, g = (1.1 * v for v in ss.modulos(35.0))
    base = {"e": e, "g": g, "a": 0.12, "iy": 2.5e-3, "iz": 4.0e-4, "jt": 1e-3}
    assert ss._propriedades_ligacao_p1_perpendicular(mola, base, 2.5e-3, (1.0, 0.0, 0.0))["iz"] == pytest.approx(0.25)
