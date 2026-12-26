"""D-3876 (VI.11k): a viga do nível auxiliar (a do patamar da escada) é dimensionada com a mesa colaborante da laje do nível dela.

O caso da D-112 (`test_nivel_auxiliar_k9a2`), com a laje do piso e um patamar de 1,40 m e 12 cm no nível 1, ao lado da VE1 (vão de 3,00 m).
Oráculo à mão (NBR 6118:2023, 14.6.2.2): viga de um vão sem continuidade, a = ℓ = 3,00; laje só do lado +x (à direita de quem anda de P1 a P3);
b3 = 0,10·a = 0,30 m, com a espessura do patamar, 0,12 m. Antes a mesa saía só da grelha do piso, que não tem essa viga, e ela ficava retangular.
"""
import pytest

from estructo.modelo import elementos as el
from estructo.vigas import processamento as pv
from tests.test_nivel_auxiliar_k9a2 import _caso


def _processar(com_patamar: bool):
    proj, ed, tipo = _caso()
    tipo.lajes = [el.Laje("L1", id="L1", contorno=[(0.0, 0.0), (4.0, 0.0), (4.0, 3.0), (0.0, 3.0)], espessura=0.12)]
    if com_patamar:
        tipo.lajes.append(el.Laje("PT", id="PT", contorno=[(0.0, 0.0), (1.4, 0.0), (1.4, 3.0), (0.0, 3.0)], espessura=0.12, nivel_auxiliar=1))
    tipo.vigas += [el.Viga("V3", id="V3", b=0.20, h=0.50, pontos=[(0.0, 0.0), (0.0, 3.0)]),
                   el.Viga("V4", id="V4", b=0.20, h=0.50, pontos=[(4.0, 0.0), (4.0, 3.0)])]
    return pv.processar_pavimento(proj, ed, tipo.id).vigas["VE1"].entrada


def test_viga_do_nivel_tem_a_mesa_do_patamar():
    mesas = _processar(True).mesas
    assert mesas
    for _s0, _s1, b_esq, _hf_esq, b_dir, hf_dir in mesas:
        assert (b_esq, b_dir, hf_dir) == pytest.approx((0.0, 0.30, 0.12), abs=1e-6)


def test_laje_do_piso_nao_e_mesa_da_viga_do_nivel():
    assert not _processar(False).mesas
