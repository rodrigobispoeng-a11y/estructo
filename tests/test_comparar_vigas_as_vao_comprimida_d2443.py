"""D-2443 (VI.11d2h, 22/12/2026): o «As» do meio do vão no RELGER é a armadura de baixo do vão, a maior entre a do M+
e a comprimida (AsL) dos negativos com armadura dupla nas pontas. Oráculo: RELDTFPS.LST do TQS V25 na EST-OP-TRANS-16
(Tipo 1, V6 15 × 50, só leitura, fora do repositório): «Dimensionamento - As= 6.30» do M+ e, logo abaixo, «As,max no
vão após comparação com Asl nos extremos= 15.24», o Asl do negativo do P7 (As 23,16, Asl 15,24); o RELGER lista 15,24.

Viga SINTÉTICA do teste T.12a (RELGER com As do vão 2,10 cm²); nada do TQS entra no repositório.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from estructo.tqs import comparar_vigas as cv
from estructo.tqs import resultados_vigas as rv
from tests.test_tqs_resultados_vigas import RELGER, _vgesfs, _viga_estructo


def _com_apoios(as_vao: float, as_comp_p2: float, dupla: bool = True):
    vp = _viga_estructo()
    vp.dimensionamento.flexao[0].resultado.as_adotada = as_vao
    vp.dimensionamento.flexao += [
        SimpleNamespace(rotulo="Apoio P1", resultado=SimpleNamespace(as_adotada=0.84, x_d=0.02, as_comp=0.0,
                                                                     armadura_dupla=False)),
        SimpleNamespace(rotulo="Apoio P2", resultado=SimpleNamespace(as_adotada=0.84, x_d=0.45, as_comp=as_comp_p2,
                                                                     armadura_dupla=dupla))]
    return vp


def _linha(vp):
    esf, _av = rv.ler_vgesfs(_vgesfs())
    return {x.grandeza: x for x in cv.comparar_viga(esf["V1"], vp, rv.ler_relger(RELGER)).linhas}["As vão (+)"]


def test_as_comprimida_do_apoio_maior_vira_o_as_do_vao():
    # como no TQS: máx(As do M+ 0,90; Asl da ponta 2,10) = 2,10, igual ao RELGER
    lin = _linha(_com_apoios(0.90, 2.10))
    assert lin.estructo == pytest.approx(2.10) and lin.situacao == cv.OK
    assert "D-2443" in lin.criterio and "Apoio P2" in lin.criterio


def test_sem_armadura_dupla_ou_menor_fica_o_as_do_m_positivo():
    assert _linha(_com_apoios(0.90, 2.10, dupla=False)).estructo == pytest.approx(0.90)
    lin = _linha(_com_apoios(2.10, 1.00))
    assert lin.estructo == pytest.approx(2.10) and "D-2443" not in lin.criterio
