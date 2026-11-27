"""V.6c3b: espaço do As′, dos porta-estribos e das dobradas de suspensão no arranjo da cobertura e no corte.

Oráculo à mão (viga 20 × 50, c = 2,5 cm, estribo φ5, C25, CA-50, brita 19 mm):
- numa alma de 20 cm cabem 4 φ12,5 por camada (livre 14 cm, ah = máx(2; 1,25; 1,2·1,9) = 2,28 cm); a 2ª camada fica
  a av = máx(2; 1,25; 0,5·1,9) = 2 cm da 1ª (18.3.2.2): profundidades 3,625 e 3,625 + 1,25 + 2 = 6,875 cm;
- 4 φ12,5 principais com 2 φ10 porta-estribos no mesmo ponto: 6 barras em [4, 2]; as principais ficam nas 4 posições
  de menor d (2 na 2ª camada e 2 na 1ª): d = 50 − (2·3,625 + 2·6,875)/4 = 44,75 cm, contra 46,375 sem os
  porta-estribos;
- MRd (17.2.2, retângulo λ = 0,8, αc = 0,85, as barras escoam): As = 4·π·1,25²/4 = 4,909 cm², fyd = 43,48 kN/cm²,
  fcd = 1,786 kN/cm², x = As·fyd/(0,85·fcd·0,8·bw) = 8,788 cm, MRd = As·fyd·(d − 0,4x) = 88,0 kN·m (contra 91,5).
"""
from __future__ import annotations

import math

import pytest

from estructo.vigas import armacao as am
from estructo.vigas import dimensionamento as dm
from estructo.vigas import fissuracao as fs
from estructo.vigas.esforcos import DIGITADO, EsforcoViga

from tests.test_vigas_v6_armacao import _biapoiada, _par, _viga


@pytest.fixture(autouse=True)
def _sem_abertura_do_vibrador(monkeypatch):
    """Os oráculos deste arquivo foram feitos à mão sem a abertura do vibrador (antes da D-540, 23/11/2026): o arranjo
    aqui segue sem ela; a abertura tem os testes próprios em test_arranjo_vibrador.py."""
    from estructo.vigas import armacao as _am
    monkeypatch.setattr(_am.ParametrosArmacao, "vibrador_na", lambda self, face: 0.0)


AS4 = 4 * math.pi * 1.25 ** 2 / 4
FYD, FCD = 50 / 1.15, 2.5 / 1.4
X = AS4 * FYD / (0.85 * FCD * 0.8 * 20)


def _mrd(d: float) -> float:
    return AS4 * FYD * (d - 0.4 * X) / 100


def _armada(q: float):
    res = dm.dimensionar_viga(_viga([0.0, 5.0]), EsforcoViga("V1", DIGITADO, (_biapoiada(q, 5.0),)), _par())
    return res, am.armar_viga(res)


def test_principais_no_arranjo_com_os_porta_estribos():
    res, _ = _armada(24.0)
    _, princ = am.arranjo_misto(4, 12.5, (2, 10.0), 20.0, 2.5, 5.0, 19.0)
    assert sorted(round(b.prof, 3) for b in princ) == [3.625, 3.625, 6.875, 6.875]
    cap = am.capacidade(res)
    assert cap(am.INFERIOR, 4) == pytest.approx(_mrd(46.375), rel=1e-3)
    assert cap(am.INFERIOR, 4, (2, 10.0)) == pytest.approx(_mrd(44.75), rel=1e-3)
    assert _mrd(44.75) == pytest.approx(88.0, abs=0.1)
    # numa camada só (2 principais + 2 porta-estribos) nada muda
    assert cap(am.INFERIOR, 2, (2, 10.0)) == pytest.approx(cap(am.INFERIOR, 2), rel=1e-12)


def test_papeis_e_as_linha_ate_o_cobrimento_no_apoio_extremo():
    """Com As′ (q = 80 kN/m), o As′ vai de ponta a ponta com o gancho mínimo, perna 8φ + D/2 + φ = (8 + 2,5 + 1)·1,25 =
    14,4 → 15 cm (9.4.2.3), e o porta-estribos de cima não entra."""
    res, arm = _armada(80.0)
    [linha] = [b for b in arm.barras if b.papel == am.COMPRIMIDA]
    ini, fim = -0.1 + 0.025, 5.1 - 0.025
    assert (linha.s0, linha.s1) == pytest.approx((ini, fim)) and linha.gancho_e == linha.gancho_d == 15
    assert all(b.papel == am.PRINCIPAL for b in arm.barras if b.mrd_barra > 0)
    assert not [b for b in arm.barras if b.papel == am.PORTA and b.face == am.SUPERIOR]
    res, arm = _armada(24.0)
    assert {b.papel for b in arm.barras if b.face == am.SUPERIOR} == {am.PORTA}


def test_as_linha_junto_com_principais_no_corte():
    """Uma barra principal de cima (1 φ12,5) passando no meio do vão com o As′ (3 φ12,5 pelo V.5): as 4 numa camada
    (x = 3,625 + j·4,25), a principal no 1º canto (a ordem põe as principais primeiro nos cantos) e o As′ no outro
    canto e no meio, sem aviso."""
    res, arm = _armada(80.0)
    [linha] = [b for b in arm.barras if b.papel == am.COMPRIMIDA]
    assert linha.qtd == 3 and linha.phi == 12.5
    extra = am.BarraViga(am.SUPERIOR, 1, 12.5, 1.0, 4.0, 0.0, 0.0, "negativo de teste", 50.0, am.PRINCIPAL)
    arm.barras.append(extra)
    arm.numerar()
    [corte] = am.cortes(arm, res)
    topo = sorted((b for b in corte.barras if b.y > 25), key=lambda b: b.x)
    passo = (14 - 1.25) / 3
    assert [b.x for b in topo] == pytest.approx([3.625 + j * passo for j in range(4)])
    assert [b.marca for b in topo] == [arm.marca(extra), arm.marca(linha), arm.marca(linha), arm.marca(linha)]
    assert corte.avisos == ()


def test_dobradas_de_suspensao_no_corte():
    """q = 10 kN/m e Rd = 100 kN em s = 2,5 m (a V.6c3a põe 2 dobradas): no corte do meio do vão, embaixo, as 2
    principais nos cantos e as 2 dobradas no meio; em cima, só os porta-estribos (os trechos de cima das dobradas
    estão a 0,5 m do meio)."""
    res, arm = _armada(10.0)
    [dob] = am.suspender(arm, res, [am.CargaIndireta("V7", 2.5, 100.0, 0.15, 0.40)],
                         am.ParametrosArmacao(suspensao_grampo=False))   # dobradas (o padrão é grampo, D-405)
    [corte] = am.cortes(arm, res)
    baixo = sorted((b for b in corte.barras if b.y < 25), key=lambda b: b.x)
    assert len(baixo) == 4 and [b.marca for b in baixo][1:3] == [arm.marca(dob)] * 2
    assert all(b.y == pytest.approx(3.625) for b in baixo)
    assert len([b for b in corte.barras if b.y > 25]) == 2


def test_fissuracao_com_as_linha_roda():
    """A fissuração usa o mesmo arranjo misto (V.6c3b) e não quebra com As′ e porta-estribos no ponto."""
    from estructo.vigas.esforcos import ELS_FREQ
    import dataclasses
    res, arm = _armada(80.0)
    esf = EsforcoViga("V1", DIGITADO, (_biapoiada(80.0, 5.0),
                                       dataclasses.replace(_biapoiada(40.0, 5.0), nome="F", tipo=ELS_FREQ)))
    r = fs.verificar_fissuracao(res, arm, esf)
    assert r.secoes and all(s.resultado is not None for s in r.secoes if s.n >= 2)
