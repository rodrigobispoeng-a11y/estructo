"""VI.11t (D-2314): com o negativo por lado (D-2313), cada lado do apoio é dimensionado com a seção T do PRÓPRIO vão,
como o RELGER do TQS V26 (obra-padrão, Cobertura, V1 no P2: ponta direita do vão 1 com BCs = 51 cm e As = 2,24 cm²,
ponta esquerda do vão 2 com BCs = 44 cm e As = 2,02 cm², as duas pela armadura mínima). Antes os dois lados usavam a
mesa do vizinho de maior mesa (D-1631) e davam 2,23 nos dois.

Oráculo à mão (17.3.5.2.1, Md,mín = 0,8·W0·fctk,sup; 8.2.5, fctm = 0,3·fck^(2/3); 17.2.2, bloco 0,8x com 0,85·fcd):
viga 15 × 50, C30, CA-50, laje de 10 cm; vão 1 com abas somando 36 cm (bf = 51), vão 2 com 29 cm (bf = 44); o
negativo de cálculo é pequeno (−10 kN·m), então manda a mínima. A mesa fica tracionada (fibra de cima):
  A = 15·50 + abas·10; y_sup = (750·25 + abas·10·5)/A; I = 15·50³/12 + 750·(25 − y)² + abas·10³/12 + abas·10·(y − 5)²
  W0 = I/y_sup; Md,mín = 0,8·W0·fctk,sup (fctk,sup = 1,3·fctm = 3,765 MPa)
  As: 0,85·fcd·15·0,8x·(d − 0,4x) = Md,mín, As = 0,85·fcd·15·0,8x/fyd; ρ ≥ 0,15 % da área (não manda aqui).
  vão 1 (abas 36): A = 1110, y = 18,514, I = 256 547, W0 = 13 857 cm³, Md,mín = 41,74 kN·m
  vão 2 (abas 29): A = 1040, y = 19,423, I = 242 321, W0 = 12 476 cm³, Md,mín = 37,58 kN·m
"""
from __future__ import annotations

import math
from dataclasses import replace

import pytest

from estructo.vigas import dimensionamento as dm
from estructo.vigas.entrada import PILAR, ApoioViga, VaoViga, VigaEntrada
from estructo.vigas.esforcos import DIGITADO, ELU, DiagramaViga, EsforcoViga

XS = (0.0, 2.5, 4.5, 5.0, 5.5, 7.5, 10.0)
MS = (0.0, 20.0, -8.0, -10.0, -9.0, 20.0, 0.0)


def _entrada():
    ap = (ApoioViga("P1", PILAR, -0.1, 0.1), ApoioViga("P2", PILAR, 4.8, 5.2), ApoioViga("P3", PILAR, 9.9, 10.1))
    vaos = (VaoViga(1, 0.1, 4.8, ap[0], ap[1]), VaoViga(2, 5.2, 9.9, ap[1], ap[2]))
    mesas = ((-0.1, 5.0, 0.18, 0.10, 0.18, 0.10), (5.0, 10.1, 0.145, 0.10, 0.145, 0.10))
    return VigaEntrada("V1", "V1", 0.15, 0.50, 10.0, ap, vaos, mesas=mesas)


def _par(por_lado=True):
    return replace(dm.ParametrosViga(fck=30.0), negativo_por_lado=por_lado)


def _res(por_lado=True):
    esf = EsforcoViga("V1", DIGITADO, (DiagramaViga("ELU1", ELU, XS, MS, tuple(0.0 for _ in XS)),))
    return dm.dimensionar_viga(_entrada(), esf, _par(por_lado))


def _as_minima_a_mao(abas_cm: float, d_cm: float) -> float:
    bw, h, hf, fck = 15.0, 50.0, 10.0, 30.0
    area = bw * h + abas_cm * hf
    y = (bw * h * h / 2 + abas_cm * hf * hf / 2) / area
    inercia = bw * h ** 3 / 12 + bw * h * (h / 2 - y) ** 2 + abas_cm * hf ** 3 / 12 + abas_cm * hf * (y - hf / 2) ** 2
    w0 = inercia / y
    fctk_sup = 1.3 * 0.3 * fck ** (2 / 3) / 10.0                      # kN/cm²
    md_min = 0.8 * w0 * fctk_sup                                      # kN·cm
    sig = 0.85 * fck / 1.4 / 10.0                                     # kN/cm²
    # 0,8·sig·bw·x·(d − 0,4x) = Md → 0,32·sig·bw·x² − 0,8·sig·bw·d·x + Md = 0
    a, b, c = 0.32 * sig * bw, -0.8 * sig * bw * d_cm, md_min
    x = (-b - math.sqrt(b * b - 4 * a * c)) / (2 * a)
    return max(0.8 * sig * bw * x / (50.0 / 1.15), 0.0015 * area)


def test_cada_lado_com_a_mesa_do_seu_vao():
    lados = {s.rotulo: s for s in _res().flexao_lados}
    d_cm = (0.50 - _par().d_linha) * 100.0
    assert lados["Apoio P2 (esq.)"].resultado.as_adotada == pytest.approx(_as_minima_a_mao(36.0, d_cm), rel=0.01)
    assert lados["Apoio P2 (dir.)"].resultado.as_adotada == pytest.approx(_as_minima_a_mao(29.0, d_cm), rel=0.01)
    # os números do oráculo (vão 1 ≈ 2,1 cm², vão 2 ≈ 1,9 cm² com d′ do padrão)
    assert _as_minima_a_mao(36.0, d_cm) > _as_minima_a_mao(29.0, d_cm) * 1.08


def test_apoio_continua_com_a_maior_mesa():
    sec = {s.rotulo: s for s in _res().flexao}
    lados = {s.rotulo: s for s in _res().flexao_lados}
    assert sec["Apoio P2"].resultado.as_adotada == pytest.approx(
        max(x.resultado.as_adotada for x in lados.values()), rel=1e-6)


def test_desligado_sem_lados():
    assert _res(False).flexao_lados == ()
