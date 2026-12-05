"""Q.5h6d: blocos de 4 estacas de Blévot e Frémy (1967), série 4N, no CSFM 3D: malha central e barras nas diagonais.

Oráculos (cálculo à mão, sem o código):
- tabela (anexo 4 do relatório, bloco 4N1): A' = 32,17 cm² por lado → As da direção 64,34 cm²; malha 2 × 7φ16,
  14,07 cm² por direção; fc (cilindro) 372,5 kg/cm² × 0,0980665 = 36,53 MPa; tração na flexão 32,8 kg/cm² →
  fct = 0,7 × 32,8 × 0,0980665 = 2,2516 MPa (NBR 6118:2023, 8.2.5); fy 27,62 kg/mm² × 9,80665 = 270,9 MPa;
  Qu = 700 t × 9,80665 = 6 864,7 kN; d = 68 e 65 cm em h = 75 → d' = 7 e 10 cm.
- malha central (4N1, planta 1,75 × 1,75, D-714): estacas 35 × 35 a ±0,60 → faixa livre de −0,425 a 0,425,
  w = 0,85 m; 7 barras a w/7 = 0,121429 m, a primeira em −0,425 + 0,060714 = −0,364286; de face a face menos o
  cobrimento de 2 cm: ±0,855; As = 2,01 cm² por barra.
  ρef (Fig. 3.3, eq. 3.4): Øc,eff = 0,016·√(394/2,2516) = 0,016·13,228 = 0,21165 m; meia faixa 0,10583 > d2 = 0,10 →
  faixa 2·0,10 = 0,20 m (cobrimento simétrico, D-713); largura 0,121429; ρef = 2,01e-4/(0,20·0,121429) = 0,8277 %.
- diagonais (4N2, 4 linhas por diagonal na malha 0,094: w = 0,35 − 0,04 = 0,31, round(0,31/0,094) + 1 = 4):
  diagonal de (−0,6, −0,6) a (0,6, 0,6), u = (1, 1)/√2; linha deslocada o = 0,155 na normal (−1, 1)/√2:
  y − x = √2·0,155 = 0,219203; sai pela face y = 0,875 − 0,02/√2 = 0,860858 (a ponta recua o cobrimento ao longo
  da barra) em x = 0,641655; As por linha 19,63/4 = 4,9075 cm².
- Blévot com lados e diagonais (4N2): Rs = 24,13 cm² × 273,1 MPa (27,85 kg/mm²) = 659,0 kN por lado, Rd = 19,63 ×
  273,1 = 536,1 kN por diagonal; componente radial de cada biela H = N·√2·(2e − ap)/(16d) = Rd + √2·Rs, com d = 0,68
  nos lados e d2 = 0,625 na diagonal: N = 16·(659,0·0,68 + 536,1·0,625/√2)/(2,40 − 0,50) = 16·(448,1 + 236,9)/1,90 =
  5 768 kN.
"""
from __future__ import annotations

import math
from pathlib import Path

import pytest

from estructo.fundacoes.blocos import csfm_bloco as cb
from estructo.fundacoes.blocos import csfm_ensaios as ce

TABELA = Path(__file__).resolve().parents[1] / "docs" / "blocos" / "ensaios" / "blevot-1967.csv"


def _tabela():
    return {en.id: en for en in ce.ler_tabela(TABELA)}


def test_tabela_dos_8_blocos_4n():
    t = _tabela()
    assert sorted(t) == sorted(["4N1", "4N1bis", "4N2", "4N2bis", "4N3", "4N3bis", "4N4", "4N4bis"])
    en = t["4N1"]
    assert en.n_estacas == 4 and en.estaca_quadrada
    assert en.As == pytest.approx(64.34e-4) and en.as_malha == pytest.approx(14.07e-4) and en.n_malha == 7
    assert en.fc == pytest.approx(36.53, abs=0.05) and en.fct == pytest.approx(2.2516, abs=0.005)
    assert en.fy == pytest.approx(270.9, abs=0.5) and en.Pu == pytest.approx(6864.7, abs=1.0)
    assert en.d_linha == pytest.approx(0.07) and en.d_linha2 == pytest.approx(0.10) and en.phi2 == pytest.approx(0.016)
    assert t["4N2"].as_diag == pytest.approx(19.63e-4) and t["4N2"].as_malha == 0.0


def test_malha_central_posicoes_e_rho_ef():
    en = _tabela()["4N1"]
    m, _ = cb.modelo_3d(ce.bloco(en), en.As, en.As, en.d_linha, 0.094, phi=en.phi, concreto=ce.concreto_medio(en),
                        aco=ce.aco_medio(en), as_malha=en.as_malha, n_malha=7, phi2=en.phi2, d_linha2=en.d_linha2)
    malha = [b for b in m.barras if b.p0[2] == pytest.approx(0.10)]
    assert len(malha) == 14
    em_x = sorted((b for b in malha if b.p0[1] == pytest.approx(b.p1[1])), key=lambda b: b.p0[1])
    assert len(em_x) == 7
    assert em_x[0].p0[1] == pytest.approx(-0.364286, abs=1e-5)
    assert em_x[1].p0[1] - em_x[0].p0[1] == pytest.approx(0.121429, abs=1e-5)
    assert em_x[0].p0[0] == pytest.approx(-0.855) and em_x[0].p1[0] == pytest.approx(0.855)
    assert all(b.As == pytest.approx(2.01e-4) for b in malha)
    assert em_x[0].rho_ef == pytest.approx(0.008277, rel=2e-3)


def test_diagonais_pontas_e_area():
    en = _tabela()["4N2"]
    m, _ = cb.modelo_3d(ce.bloco(en), en.As, en.As, en.d_linha, 0.094, phi=en.phi, concreto=ce.concreto_medio(en),
                        aco=ce.aco_medio(en), as_diag=en.as_diag, phi2=en.phi2, d_linha2=en.d_linha2)
    diag = [b for b in m.barras if b.p0[2] == pytest.approx(0.125)]
    assert len(diag) == 8
    assert sum(b.As for b in diag) == pytest.approx(2 * 19.63e-4)
    pts = {(round(b.p1[0], 5), round(b.p1[1], 5)) for b in diag} | {(round(b.p0[0], 5), round(b.p0[1], 5)) for b in diag}
    assert (0.64166, 0.86086) in pts or (0.64165, 0.86086) in pts
    for b in diag:                                      # ao longo das diagonais (45°)
        assert abs(abs(b.p1[0] - b.p0[0]) - abs(b.p1[1] - b.p0[1])) < 1e-9


def test_blevot_com_diagonais():
    en = _tabela()["4N2"]
    assert ce.pu_blevot_tirante(en) == pytest.approx(5768, rel=2e-3)


def test_malha_e_diagonais_fora_do_dominio():
    en = _tabela()["4N2"]
    b = ce.bloco(en)
    with pytest.raises(cb.ForaDoDominioCSFM):
        cb.modelo_3d(b, en.As, en.As, en.d_linha, 0.094, as_malha=1e-4, n_malha=0)
    b2 = ce.bloco(ce.Ensaio("T", "s", 2, 2.0, 0.7, 0.8, 1.2, 0.4, 0.3, 0.3, 4e-4, 0.06, 25.0, 500.0, 900.0))
    with pytest.raises(cb.ForaDoDominioCSFM):
        cb.modelo_3d(b2, 4e-4, 0.0, 0.06, 0.1, as_diag=1e-4)


@pytest.mark.lento
def test_csfm_3d_contra_o_bloco_4n4bis():
    """4N4bis (lados + diagonais, barra nervurada, h = 100): Pu,ensaio = 875 t = 8 581 kN; o CSFM 3D na malha H/10
    precisa ficar do lado seguro pelo critério da D-712 (Pu,ensaio/Pu,CSFM ≥ 0,95) e acabar num pico (queda ≥ 5 %).
    Rodada do Q.5h6d: 8 303 kN (razão 1,03)."""
    en = _tabela()["4N4bis"]
    p = ce.prever(en, 0.10, "3D")
    assert p.passou_do_pico
    assert p.razao_csfm >= 0.95
