"""D-2496 (VI.11c3i): leituras do cortante do CAD/Vigas do TQS (RELDTVeT) até o eixo do pilar interno.

Conta à mão, q linear de 10 a −2 kN em 13 pontos de um vão efetivo de 5,90 m (passo 0,49167 m, 1 kN por passo), apoio
esquerdo interno com o eixo efetivo a 0,10 m do eixo do pilar: vão de leitura 6,00 m, pontos a cada 0,50 m do eixo.
    ponto 0 (eixo do pilar): 1,015·10 = 10,15;  ponto 1: o V do eixo efetivo, 10;
    ponto 2, x = 1,00 m: 0,90 m do eixo efetivo = 1,83051 passos → 10 − 1,83051 = 8,16949;  ponto 12: −2.
Caso real (obra especial, Tipo V7 vão 2 no P7, e = 6,2 cm, tf): VGESFS 6,035 6,669 5,213 … → RELDTVeT 6,12 6,04 5,37 …;
VSd do RELGER 8,57 = 1,4 × 6,12, não 1,4 × 6,669 = 9,34.
"""
from __future__ import annotations

from dataclasses import replace

import pytest

from estructo.vigas import dimensionamento as dm
from estructo.vigas.entrada import PILAR, ApoioViga, VaoViga, VigaEntrada
from estructo.vigas.esforcos import DIGITADO, ELU, DiagramaViga, EsforcoViga

V7_MX = (6.035, 6.669, 5.213, 4.523, 3.773, 2.222, 1.351, -0.338, -1.220, -2.077, -3.314, -3.907, -3.668)


def test_conta_a_mao():
    q = [10.0 - i for i in range(13)]
    r = dm.leituras_cortante_eixo_tqs(q, 5.90, 0.10, 0.0)
    assert len(r) == 13
    assert r[0] == pytest.approx(10.15)
    assert r[1] == pytest.approx(10.0)
    assert r[2] == pytest.approx(10.0 - 0.90 / (5.90 / 12.0), abs=1e-9)
    assert r[2] == pytest.approx(8.16949, abs=1e-5)
    assert r[12] == pytest.approx(-2.0)


def test_simetrico_a_direita():
    q = [2.0 - i for i in range(13)]
    r = dm.leituras_cortante_eixo_tqs(q, 5.90, 0.0, 0.10)
    assert r[12] == pytest.approx(-10.15)
    assert r[11] == pytest.approx(-10.0)
    assert r[10] == pytest.approx(-8.16949, abs=1e-5)


def test_v7_do_reldtvet():
    r = dm.leituras_cortante_eixo_tqs(V7_MX, 5.838, 0.062, 0.0)
    assert r[:6] == pytest.approx([6.12, 6.04, 5.37, 4.59, 3.84, 2.34], abs=0.0125)
    assert r[6:] == pytest.approx([1.41, -0.25, -1.18, -2.05, -3.29, -3.90, -3.67], abs=0.0125)
    assert 1.4 * max(map(abs, r)) == pytest.approx(8.57, abs=0.0125)


def test_eixo_efetivo_alem_do_segundo_ponto():
    """Pilar largo (e = 0,82 m > passo): o 2.º ponto sai da reta entre 1,015·V no eixo e V no eixo efetivo (Transição
    V3 no P6: 3,40 3,37 3,35 tf)."""
    r = dm.leituras_cortante_eixo_tqs([3.351] * 2 + [3.0] * 11, 4.18, 0.82, 0.0)
    passo = 5.0 / 12.0
    assert r[0] == pytest.approx(3.401, abs=1e-3)
    assert r[1] == pytest.approx(3.351 * (1.015 - 0.015 * passo / 0.82), abs=1e-6)


def test_sem_distancia_nada_muda():
    q = [5.0, 7.0] + [0.0] * 11
    assert dm.leituras_cortante_eixo_tqs(q, 5.0, 0.0, 0.005) == q


def _vsd(ligado: bool, vaos: int = 2) -> float:
    """Viga 15 × 50 de dois vãos iguais: pilares de 20, 50 e 20 cm, eixos em 0, 6 e 12 m; eixo efetivo no pilar central
    a mín(25; 0,3·50 = 15) cm da face = 10 cm do eixo. V do vão 1 constante −100 kN: no eixo do P2, 101,5 kN."""
    ap = (ApoioViga("P1", PILAR, -0.1, 0.1), ApoioViga("P2", PILAR, 5.75, 6.25), ApoioViga("P3", PILAR, 11.9, 12.1))
    vs = (VaoViga(1, 0.1, 5.75, ap[0], ap[1]), VaoViga(2, 6.25, 11.9, ap[1], ap[2]))[:vaos]
    ent = VigaEntrada("V1", "V1", 0.15, 0.50, 12.0, ap[:vaos + 1], vs)
    xs = (0.0, 5.9, 6.1, 12.0)[:2 * vaos]
    esf = EsforcoViga("V1", DIGITADO, (DiagramaViga("ELU1", ELU, xs, (0.0, -10.0, -10.0, 0.0)[:2 * vaos],
                                                    (-100.0, -100.0, 50.0, 50.0)[:2 * vaos]),))
    par = replace(dm.ParametrosViga(fck=30.0, fyk=500.0), cortante_pontos_leitura=13, cortante_vao_efetivo=True,
                  cortante_eixo_apoio_tqs=ligado)
    return dm.dimensionar_viga(ent, esf, par).cortante[0].vsd


def test_vsd_da_viga():
    assert _vsd(True) == pytest.approx(101.5, abs=1e-6)
    assert _vsd(False) == pytest.approx(100.0, abs=1e-6)


def test_apoio_extremo_sem_acrescimo():
    assert _vsd(True, vaos=1) == pytest.approx(100.0, abs=1e-6)


def test_criterio_padrao():
    from estructo.criterios.catalogo.vigas import CRITERIOS
    assert next(c for c in CRITERIOS if c.chave == "vigas_cortante_eixo_apoio_tqs").padrao is True
