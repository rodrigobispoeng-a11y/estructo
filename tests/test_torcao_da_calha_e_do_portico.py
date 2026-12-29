"""AS.9p com a D-4240: a terça da calha com as duas contas de torção, a da calha e a do pórtico.

O pórtico já recebe o momento da calha. A verificação leva a pior das duas; só com outra carga lançada na terça elas se somam, em módulo."""
from types import SimpleNamespace

import numpy as np
import pytest

from estructo.aco.verificacao_edificio import Verificador


def _soma(perfil: str, cargas, do_portico, torsor=None):
    calha = np.array([[[0.10, 0.20]], [[0.01, 0.02]], [[0.03, 0.04]]])                     # bimomento, T livre e T do empenamento × 1 combinação × 2 estações
    falso = SimpleNamespace(torcao=lambda k, nome: None, _torcao=lambda k, p: do_portico, _do_portico=lambda k: torsor, _em_todas=lambda k, q: q)
    falso._torcao_do_portico = lambda k, p: Verificador._torcao_do_portico(falso, k, p)  # noqa: SLF001
    peca = SimpleNamespace(perfil=perfil, elemento=SimpleNamespace(cargas_3d=cargas))
    return calha, Verificador._com_a_do_portico(falso, 0, peca, calha)  # noqa: SLF001


def test_sem_outra_carga_a_calha_nao_conta_em_dobro():
    calha, soma = _soma("Ue 200 × 75 × 25 × 2,65", [], tuple(np.ones((1, 2)) for _ in range(3)))
    assert soma == pytest.approx(calha)


def test_com_outra_carga_soma_em_modulo():
    calha, soma = _soma("Ue 200 × 75 × 25 × 2,65", ["carga"], (np.array([[0.5, 0.5]]), np.array([[0.2, 0.1]]), np.array([[0.0, 0.3]])))
    assert soma == pytest.approx(np.array([[[0.60, 0.70]], [[0.21, 0.12]], [[0.03, 0.34]]])) and calha[0, 0, 0] == 0.10


def test_no_tubo_so_o_torsor():
    esf = np.zeros((1, 2, 6))
    esf[..., 3] = -0.4, 0.2
    _calha, soma = _soma("TQ 80 × 3,00", ["carga"], None, esf)
    assert soma == pytest.approx(np.array([[[0.10, 0.20]], [[0.41, 0.22]], [[0.03, 0.04]]]))


def test_sem_calha_nada_muda():
    assert Verificador._com_a_do_portico(None, 0, None, None) is None  # noqa: SLF001
