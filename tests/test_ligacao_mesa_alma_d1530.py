"""D-1530: ligação mesa-alma (NBR 6118:2023, 18.3.7) ligada à calculadora de viga (V.13).

Oráculo à mão (unidades kN, cm):
  VSd = 150 kN, MRd = 15 000 kN·cm, Fc = 300 kN, Fc,aba = 112,5 kN (b_aba = 30 cm, bf = 80 cm, bloco na mesa),
  hf = 10 cm, fck = 25 MPa, estribo CA-50.
  z = MRd/Fc = 50 cm; q = VSd·(Fc,aba/Fc)/z = 150·0,375/50 = 1,125 kN/cm; τsd = q/hf = 0,1125 kN/cm².
  αv2 = 1 − 25/250 = 0,9; fcd = 2,5/1,4 = 1,785714 kN/cm²; τRd2 = 0,27·0,9·1,785714 = 0,433929 kN/cm².
  fywd = 50/1,15 = 43,4783 kN/cm²; Asf = q/fywd = 0,025875 cm²/cm = 2,59 cm²/m > 1,5 cm²/m.
"""
import pytest

from estructo.vigas import calculadora as calc
from estructo.vigas import cortante as ct
from estructo.vigas import flexao as fx


def test_oraculo_a_mao():
    conc = fx.concreto(25.0)
    lig = ct.ligacao_mesa_alma(150.0, 15000.0, 300.0, 112.5, 30.0, 80.0, 10.0, True, conc, 500.0)
    assert lig.z == pytest.approx(50.0)
    assert lig.q == pytest.approx(1.125)
    assert lig.tau_sd == pytest.approx(0.1125)
    assert lig.av2 == pytest.approx(0.9)
    assert lig.tau_rd2 == pytest.approx(0.27 * 0.9 * 2.5 / 1.4)
    assert lig.asf_calc == pytest.approx(1.125 / (50 / 1.15))
    assert lig.asf == pytest.approx(0.025875, rel=1e-4)
    assert lig.ok and not lig.usa_minima


def test_esmagamento_do_plano():
    # q = 2000·0,375/50 = 15 kN/cm; τsd = 1,5 kN/cm² > τRd2 = 0,434
    lig = ct.ligacao_mesa_alma(2000.0, 15000.0, 300.0, 112.5, 30.0, 80.0, 10.0, True, fx.concreto(25.0))
    assert not lig.ok


def _dados(**kw):
    base = {"bw": 0.20, "h": 0.60, "fck": 25.0, "md": 250.0, "vd": 200.0, "bf": 0.80, "hf": 0.10}
    base.update(kw)
    return calc.DadosSecao(**base)


def test_calculadora_t_confere_com_o_bloco():
    r = calc.calcular(_dados())
    lig = r.ligacao
    assert lig is not None
    blk, ver = r.verificacao.bloco, r.verificacao
    f_aco = sum(c.area * s for c, s in zip(ver.camadas, ver.sigma) if s > 0)
    fc = blk.rc + f_aco
    fc_aba = blk.r_abas / 2 if blk.na_alma else blk.rc * 30.0 / 80.0
    assert lig.fc == pytest.approx(fc)
    assert lig.fc_aba == pytest.approx(fc_aba)
    assert lig.b_aba == pytest.approx(30.0)
    assert lig.q == pytest.approx(200.0 * (fc_aba / fc) / (ver.mrd / fc))
    assert lig.ok
    assert not any("ligação mesa-alma (18.3.7) ainda não" in a for a in r.avisos)


def test_sem_ligacao_fora_da_t_comprimida():
    assert calc.calcular(_dados(md=-250.0)).ligacao is None        # mesa tracionada
    assert calc.calcular(_dados(vd=0.0)).ligacao is None
    assert calc.calcular(_dados(bf=None, hf=None)).ligacao is None


def test_esmagamento_entra_no_ok_e_no_aviso():
    r = calc.calcular(_dados(hf=0.05, vd=900.0, h=0.90, md=600.0))   # bloco passa para a alma
    assert r.ligacao.na_mesa is False
    assert r.ligacao.tau_sd > r.ligacao.tau_rd2
    assert not r.ok
    assert any(a.startswith("Ligação mesa-alma: τsd") for a in r.avisos)


def test_aviso_da_armadura_acima_da_minima():
    r = calc.calcular(_dados())
    assert r.ligacao.asf > r.ligacao.asf_min
    assert any("armadura transversal na mesa" in a for a in r.avisos)
