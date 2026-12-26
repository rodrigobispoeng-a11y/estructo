"""D-4140: a torção do pórtico na seção aberta sem conta de torção vira aviso. O oráculo é τ = T·t/J contra 0,60·fy/1,10."""
import numpy as np
import pytest

from estructo.aco import torcao_ignorada as ti
from estructo.aco.apoio_marinheiro import SOMAS
from estructo.aco.barra_carregada import Verificacao
from estructo.aco.materiais import aco
from estructo.aco.secoes import secao, secao_i
from tests.test_vistas_de_trabalho_met20c import W

GR50 = aco("ASTM A572 Gr. 50")
DESIGUAL = secao_i(0.4, 0.2, 0.0063, 0.0125, b_inf=0.12)


@pytest.fixture
def desigual(monkeypatch):
    monkeypatch.setattr(ti, "secao", lambda _nome: DESIGUAL)


def _aviso(t, nome="ELU 1", usa=0.6):
    esf = np.zeros((1, 3, 6))
    esf[0, :, 3] = t
    return ti.aviso(W, GR50, [nome], esf, [Verificacao("Flexão no plano da alma (Mx)", usa, 1.0, "", usa, nome)])


def _torcao_de(parte):
    return parte * 0.60 * 345.0 / 1.10 * 1e3 * DESIGUAL.j / DESIGUAL.tf


def test_i_de_mesas_diferentes_pela_parte_do_cisalhamento(desigual):
    assert not ti.tem_conta(DESIGUAL)
    texto = _aviso(_torcao_de(0.10))
    assert "gasta 10 % da resistência" in texto and "ELU 1" in texto and not _aviso(_torcao_de(0.04))


@pytest.mark.parametrize("nome, usa", [(f"ELU 1{SOMAS[0]}", 0.6), ("ELU 1", 1.2)])
def test_quando_nao_avisa(desigual, nome, usa):
    """Com a escada, ela já avisa; e a peça que não passa sem a torção não precisa."""
    assert not _aviso(_torcao_de(0.10), nome, usa)


@pytest.mark.parametrize("perfil", [W, 'L 2.1/2" × 1/4"', "TQ 80 × 2,00", "2U 150 × 50 × 3,00", "Ue 200 × 75 × 25 × 2,65"])
def test_as_outras_secoes_tem_conta(perfil):
    assert ti.tem_conta(secao(perfil))
