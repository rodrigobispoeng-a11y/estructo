"""Auditoria de 26/12: na interação de momento com cortante dos dobrados (NBR 14762:2010, 9.8.4), M0,Rd é o do início de escoamento da seção
efetiva (9.8.2.1), e não o da seção inteira. E o teto de 3 do Cb vale também na calculadora (D-4141)."""
import math

import numpy as np
import pytest

from estructo.aco import barra_carregada as bc
from estructo.aco import barras as ba
from estructo.aco import dobrados as do
from estructo.aco import secoes as sc
from estructo.aco import verificacao_edificio as ve
from estructo.aco.materiais import aco
from estructo.modelo import perfis_metalicos as pf
from tests.test_verificacao_metalica_met21 import _peca

CF30 = aco("NBR 6650 CF-30")
ESBELTO = "Ue 300 × 85 × 25 × 2,00"


def _wef_a_mao(s, fy: float) -> float:
    """m³, 9.8.2.1-b: λp = √(W·fy/Ml) e Wef = W·(1 − 0,22/λp)/λp acima de 0,673, para U, Ue e caixões (Wc = W).
    Ml vem das faixas finitas do programa, que têm o oráculo delas em `tests/test_faixas_finitas*`; aqui só a conta do Wef é independente."""
    tensao_critica = min(do.criticos(do._dobrada(s), lado).local.fator for lado in ("x+", "x-"))      # noqa: SLF001
    lam = math.sqrt(fy / tensao_critica)
    return s.wx if lam <= 0.673 else s.wx * (1 - 0.22 / lam) / lam


def _no_apoio(m: float, v: float):
    """Momento e cortante máximos na mesma seção, a do meio da peça, travada de lado a cada 25 cm."""
    esf = np.zeros((1, 5, 6))
    esf[0, 2, 2], esf[0, 2, 4] = v, m
    q = _peca(ESBELTO, 1.0, tipo="Viga")
    q.trechos = [(a, a + 0.25) for a in (0.0, 0.25, 0.5, 0.75)]
    return ve._verificar_peca(q, CF30, ["C1"], np.linspace(0, 1, 5), esf)[0]       # noqa: SLF001


def test_m0_da_interacao_e_o_da_secao_efetiva():
    s = sc.secao(ESBELTO)
    m0, vrd = _wef_a_mao(s, CF30.fy) * CF30.fy / 1.10 * 1e3, do.cortante_y(s, CF30).rd
    inteira = s.wx * CF30.fy / 1.10 * 1e3
    assert m0 < 0.8 * inteira                                                     # perfil esbelto: a diferença conta
    m, v = 0.80 * m0, 0.70 * vrd
    soma = _no_apoio(m, v)["Momento com cortante"]
    assert soma.aproveitamento == pytest.approx(0.80 ** 2 + 0.70 ** 2, rel=1e-3) and not soma.ok
    assert (m / inteira) ** 2 + 0.70 ** 2 < 1.0                                   # com a seção inteira passava
    assert [p.simbolo for p in soma.passos] == ["M0,rd", "Msd/M0,rd", "Vsd/Vrd"]


def test_m0_bate_com_a_conta_a_mao_no_catalogo():
    for p in [p for p in pf.catalogo().values() if p.familia in pf.DOBRADOS][::25]:
        s = sc.secao(p.nome)
        assert ve._m0_dobrado(s, CF30) == pytest.approx(_wef_a_mao(s, CF30.fy) * CF30.fy / 1.10 * 1e3, rel=1e-6)      # noqa: SLF001


def test_cb_nao_passa_de_tres():
    """Momento só na ponta do trecho: 12,5/2,5 = 5 pela expressão; vale 3."""
    assert ba.fator_cb(1, 0, 0, 0) == 3.0
    assert ba.fator_cb(1, .5, 0, .5) == pytest.approx(12.5 / 5.5)                 # abaixo do teto nada muda


def test_a_calculadora_limita_o_cb_da_carga_junto_do_engaste():
    """Biengastada de 6 m com P a 10 cm do engaste: a expressão dá 4,8."""
    r = bc.calcular(bc.DadosBarra(esquema=bc.BIENGASTADA, vao=6.0, travamentos=0, posicao_p=0.1, permanente=bc.Carga(p=30.0), variavel=bc.Carga(),
                                  peso_proprio=False))
    mx = next(v for v in r.verificacoes if v.nome == bc.MX)
    assert next(p.valor for p in mx.passos if p.simbolo == "Cb") == 3.0
