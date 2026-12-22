"""D-2438 (VI.11c3b): TSd do vão como o CAD/Vigas do TQS: |T| nos 13 pontos entre os eixos efetivos dos apoios
(14.6.2.4: a = mín(t/2; 0,3·h) da face), em linha reta entre eles, e o maior desse traçado entre as faces.

Caso do TQS V26 (obra-padrão, Piso 2, V5 vão 1; só leitura): b × h = 15 × 50 cm, P6 com 20 cm e P7 com 30 cm na
direção da viga, faces a 0,10 e 4,85 m do eixo do P6. Eixos efetivos: P6, a = mín(0,10; 0,15) = 0,10 da face →
0,00; P7, a = mín(0,15; 0,15) = 0,15 → 5,00 m (= «COMPRIM. 5.000» da VGESFS). «MT MX» da VGESFS (tf·m, característico):
    0,078  0,032  0,008  −0,001 … −0,001  −0,009  −0,033  −0,066 (pontos 0 a 12, Δ = 5,00/12 = 0,41667 m)
RELGER: «Tsd 0.09» (tf·m, de cálculo). Conta à mão (×1,4):
    face do P6 (x = 0,10): |T| = 0,078 − (0,078 − 0,032)·0,10/0,41667 = 0,066960 → Td = 0,093744 → 0,09
    face do P7 (x = 4,85): |T| = 0,066 − (0,066 − 0,033)·0,15/0,41667 = 0,054120 → Td = 0,075768
    pontos entre as faces: o maior é o ponto 1 (0,032 → 0,0448)
    TSd = 0,093744 tf·m. Lendo só nos 13 pontos entre os eixos (sem a reta): 0,066·1,4 = 0,0924 → também 0,09, mas
    na V2 vão 1 do mesmo Piso 2 (0,106 e 0,042 nos pontos 0 e 1, «Tsd 0.08») só a reta dá o valor do RELGER.
"""
from __future__ import annotations

from dataclasses import dataclass

import pytest

from estructo.vigas import dimensionamento as dm
from estructo.vigas.entrada import ApoioViga, VaoViga

TF = 9.80665                                     # kN por tf
MT = (0.078, 0.032, 0.008, -0.001, -0.001, -0.001, -0.001, -0.001, -0.001, -0.001, -0.009, -0.033, -0.066)


@dataclass
class Env:
    x: tuple
    t_abs: tuple


def _vao():
    return VaoViga(1, 0.10, 4.85, ApoioViga("P6", "PILAR", -0.10, 0.10), ApoioViga("P7", "PILAR", 4.85, 5.15))


def _env(saltos: bool = False):
    xs = [5.0 * i / 12.0 for i in range(13)]
    ts = [abs(t) * 1.4 * TF for t in MT]                 # kN·m de cálculo
    if not saltos:
        return Env(tuple(xs), tuple(ts))
    # dentro do P6 (antes do eixo) e do P7 (depois do eixo efetivo) outro valor: vale o lado de dentro do vão
    return Env(tuple([-0.10, 0.0] + xs + [5.0, 5.15]), tuple([9.0, 9.0] + ts + [7.0, 7.0]))


def test_conta_a_mao():
    face_a = 0.078 - (0.078 - 0.032) * 0.10 / (5.0 / 12.0)
    face_b = 0.066 - (0.066 - 0.033) * 0.15 / (5.0 / 12.0)
    assert face_a * 1.4 == pytest.approx(0.093744, abs=1e-6)
    assert face_b * 1.4 == pytest.approx(0.075768, abs=1e-6)


def test_tsd_na_face_como_o_relger():
    lidas = dm.leituras_torcao_tqs(_env(), _vao(), 0.50)
    tsd = max(t for _x, t in lidas) / TF                 # tf·m
    assert tsd == pytest.approx(0.093744, abs=1e-5)
    assert round(tsd, 2) == 0.09
    assert lidas[0][0] == pytest.approx(0.10) and lidas[-1][0] == pytest.approx(4.85)


def test_no_eixo_vale_o_lado_de_dentro_do_vao():
    tsd = max(t for _x, t in dm.leituras_torcao_tqs(_env(saltos=True), _vao(), 0.50)) / TF
    assert tsd == pytest.approx(0.093744, abs=1e-5)


def test_divisas_dos_trechos():
    lidas = dict(dm.leituras_torcao_tqs(_env(), _vao(), 0.50, (1.53,)))
    # 1,53 m: entre os pontos 3 (1,25) e 4 (1,6667), |T| = 0,001 nos dois
    assert lidas[1.53] / TF == pytest.approx(0.001 * 1.4, abs=1e-6)
    assert dm.tsd_do_trecho(sorted(lidas.items()), 0.10, 1.53) / TF == pytest.approx(0.093744, abs=1e-5)
