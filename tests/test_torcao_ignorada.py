"""D-4140: a torção do pórtico que não está nas verificações das barras vira aviso.

Oráculos à mão: o equilíbrio da viga engastada com um balanço de lado no meio e as tensões da torção de Vlasov no perfil I."""
import math

import numpy as np
import pytest

from estructo.aco import torcao_ignorada as ti
from estructo.aco.apoio_marinheiro import SOMAS
from estructo.aco.barra_carregada import Verificacao
from estructo.aco.materiais import aco
from estructo.aco.secoes import secao
from tests.test_barras_no_portico_met20c2 import _barra
from tests.test_verificacao_metalica_met21 import _de, _verificar
from tests.test_vistas_de_trabalho_met20c import W, _galpao

GR50, CANTONEIRA, FY = aco("ASTM A572 Gr. 50"), 'L 2.1/2" × 1/4"', 345.0


def _esforcos(t, mx=0.0):
    esf = np.zeros((1, 3, 6))
    esf[0, :, 3], esf[0, 1, 4] = t, mx
    return esf


def _aviso(perfil, t, *verificacoes, nome="ELU 1", mx=0.0, **k):
    vs = [Verificacao(n, v, 1.0, "", v, nome) for n, v in verificacoes]
    return ti.aviso(perfil, GR50, 6.0, [nome], _esforcos(t, mx), vs, **k)


def _por_kn_m():
    """O que 1 kN·m gasta da tensão normal no W: σ = a·T·ω/Cw, com ω = (h − tf)·b/4, contra fy/1,10."""
    s = secao(W)
    a = math.sqrt(200e3 * s.cw / (77e3 * s.j))
    return a * (s.h - s.tf) * s.b / 4 / s.cw / 1e3 / (FY / 1.10)


def test_viga_com_balanco_de_lado_no_meio():
    """O balanço de 2 m com 10 kN/m preso no meio da viga engastada: 1,5 · 10 · 2²/2 mais o peso dele, metade para cada lado."""
    p, e = _galpao()
    viga = _barra(e, (0.0, 0.0, 2.0), (6.0, 0.0, 2.0))
    _barra(e, (3.0, 0.0, 2.0), (3.0, 2.0, 2.0), carga_variavel=10.0)
    r = _verificar(p, e)
    q, = _de(r, viga)
    texto, = (a for a in q.avisos if a.startswith(ti.COMECO))
    t = (1.5 * 10.0 + 1.25 * 77.0 * secao(W).area) * 2.0 ** 2 / 2 / 2
    assert float(texto.split("até ")[1].split()[0].replace(",", ".")) == pytest.approx(t / 9.80665, abs=0.01 * t / 9.80665)
    geral, = (a for a in r.avisos if a.startswith(ti.COMECO))
    assert q.nome in geral and geral.startswith(f"{ti.COMECO} em 1 peça(s)")


def test_viga_carregada_no_eixo_nao_avisa():
    p, e = _galpao()
    viga = _barra(e, (0.0, 0.0, 2.0), (6.0, 0.0, 2.0), carga_variavel=10.0)
    r = _verificar(p, e)
    assert not any(a.startswith(ti.COMECO) for a in (*r.avisos, *(a for q in _de(r, viga) for a in q.avisos)))


def test_perfil_i_a_mao():
    """Com 60 % de flexão, o empenamento amplificado por 1/(1 − 0,6) leva a soma a 1: T = 0,4 · 0,4 / (σ de 1 kN·m)."""
    limite = 0.16 / _por_kn_m()
    assert not _aviso(W, 0.98 * limite, ("Flexão no plano da alma (Mx)", 0.6))
    texto = _aviso(W, 2 * limite, ("Flexão no plano da alma (Mx)", 0.6))
    assert "pode chegar a 140 %" in texto and "ELU 1" in texto            # 0,6 + 2 · 0,4


def test_torcao_pequena_nao_avisa():
    """4 % da tensão normal, numa peça que sem ela gasta 97 %."""
    assert not _aviso(W, 0.04 / _por_kn_m(), ("Flexão no plano da alma (Mx)", 0.97))


def test_na_aberta_conta_a_tensao_elastica():
    """O momento que gasta 60 % de W·fy/γa1 vale 0,6, embora a verificação, com o módulo plástico, diga menos."""
    limite, mx = 0.16 / _por_kn_m(), 0.6 * secao(W).wx * FY / 1.10 * 1e3
    assert "140 %" in _aviso(W, 2 * limite, ("Flexão no plano da alma (Mx)", 0.5), mx=mx)


@pytest.mark.parametrize("nome, verificacao", [
    (f"ELU 1{SOMAS[0]}", 0.6),        # a escada já tem a torção na conta
    ("ELU 1", 1.2),                                                        # já não passa sem ela
])
def test_quando_nao_avisa(nome, verificacao):
    assert not _aviso(W, 2 * 0.16 / _por_kn_m(), ("Flexão no plano da alma (Mx)", verificacao), nome=nome)


def test_cantoneira_pela_parte_do_cisalhamento():
    """τ = T·t/J contra 0,60·fy/1,10: avisa acima de 5 %."""
    s = secao(CANTONEIRA)
    t10 = 0.10 * 0.60 * FY / 1.10 * 1e3 * s.j / s.tw
    assert "gasta 10 % da resistência" in _aviso(CANTONEIRA, t10) and not _aviso(CANTONEIRA, 0.4 * t10)


def test_tubo_ate_20_por_cento_e_dispensado():
    from estructo.aco import monossimetricas as ms
    tubo = "TQ 80 × 2,00"
    trd = ms.torcao(secao(tubo), GR50, 6.0).rd
    assert not _aviso(tubo, 0.19 * trd, ("Axial com flexão", 0.99))
    assert "pode chegar a 109 %" in _aviso(tubo, 0.30 * trd, ("Axial com flexão", 0.99), ("Cortante na alma", 0.02))        # 0,99 + 0,32² = 1,09
