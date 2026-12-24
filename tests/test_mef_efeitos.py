"""MF.9b a MF.9d: pressão hidrostática, P-Δ e modos de vibração na calculadora de elementos finitos. Oráculos à mão e de livro,
citados em cada teste."""
from __future__ import annotations

import math

import numpy as np
import pytest

from estructo.mef import analise as an
from estructo.mef import modelo as mo

SO_Z = (False, False, True, False, False, False)


def _modelo(tipo, e=30000.0, nu_=0.2, t=0.2, b=0.2, h=0.5, **k) -> mo.Modelo:
    return mo.Modelo(tipo=tipo, materiais=[mo.Material("M", e, nu_, 25.0)],
                     secoes=[mo.SecaoBarra("S", "M", "retangular", {"b": b, "h": h})],
                     espessuras=[mo.Espessura("T", "M", t)], casos=[mo.Caso("Q")], **k)


def _equilibrado(r: an.Resultado) -> None:
    assert np.abs(r.equilibrio).max() <= 1e-6 * max(1.0, np.abs(r.carga_total).max())


# ---------------------------------------------------------------------------------------------- pressão hidrostática
@pytest.mark.parametrize("inverter", (False, True))
def test_agua_em_muro_de_barras(inverter):
    """Muro em balanço de 5 m com 4 m de água e 1,5 m de largura: V = γ·h²/2·b = 120 kN e M = γ·h³/6·b = 160 kN·m na base. A linha
    sobe do pé ao topo: a água empurra para a direita (+X)."""
    m = _modelo(mo.PLANO)
    m.nova_barra((0, 0, 0), (0, 0, 5))
    m.ponto(1).vinculo = mo.ENGASTE
    m.hidrostaticas = [mo.Hidrostatica("Q", 4.0, 10.0, a=1, b=2, inverter=inverter, largura=1.5)]
    r = an.calcular(m)
    s = -1.0 if inverter else 1.0
    assert r.reacoes[r.malha.no_do_ponto[1], [0, 4], 0] == pytest.approx([-120.0 * s, -160.0 * s], rel=1e-9)
    x, v = r.diagrama(1, "Q")
    for z in (0.0, 2.0, 3.0, 4.5):                    # momento na altura z: γ·b·(h − z)³/6
        k = int(np.abs(x - z).argmin())
        assert abs(v["My"][k]) == pytest.approx(10 * 1.5 * max(4 - x[k], 0) ** 3 / 6, abs=1e-6)
    _equilibrado(r)


@pytest.mark.parametrize("inclinacao", (0.0, 1.0, -2.0))
def test_agua_em_parede_3d(inclinacao):
    """Parede plana de 4 × 3 m, a prumo ou inclinada, com água até 2,1 m: componente horizontal γ·h²/2·b = 88,2 kN e vertical igual ao peso da
    água sobre (ou deslocada pela) parede, γ·h²/2·b·tg; resultante a h/3 da base."""
    m = _modelo(mo.ESPACIAL)
    a = m.nova_area([(0, 0, 0), (0, 4, 0), (inclinacao, 4, 3), (inclinacao, 0, 3)])
    m.vinculos_linha = [mo.VinculoLinha(1, 2, mo.ENGASTE)]
    m.hidrostaticas = [mo.Hidrostatica("Q", 2.1, area=a.id)]
    r = an.calcular(m)
    F = 10 * 2.1 ** 2 / 2 * 4
    tg = inclinacao / 3
    s = np.sign(r.carga_total[0, 0])
    assert r.carga_total[:3, 0] == pytest.approx([s * F, 0, -s * F * tg], abs=1e-8)
    assert r.carga_total[4, 0] == pytest.approx(s * F * (0.7 + 0.7 * tg * tg), rel=1e-9)            # em torno da base
    _equilibrado(r)


def test_placa_quadrada_com_agua():
    """Placa quadrada apoiada nos quatro lados sob carga hidrostática (Timoshenko e Woinowsky-Krieger, art. 31, tabela 9): no
    centro, w = 0,00203·q0·a⁴/D e Mx = My = 0,0239·q0·a², a metade da carga uniforme."""
    m = _modelo(mo.ESPACIAL, nu_=0.3, t=0.05)
    a = m.nova_area([(0, 0, 0), (4, 0, 0), (4, 0, 4), (0, 0, 4)])
    for i, j in ((1, 2), (2, 3), (3, 4), (4, 1)):
        m.vinculos_linha.append(mo.VinculoLinha(i, j, (True, True, True, False, False, False)))
    m.hidrostaticas = [mo.Hidrostatica("Q", 4.0, 10.0, area=a.id)]
    m.malha.tamanho = 4 / 24
    r = an.calcular(m)
    k = int(np.linalg.norm(r.malha.nos - (2, 0, 2), axis=1).argmin())
    D = 3e7 * 0.05 ** 3 / 12 / 0.91
    assert abs(r.u[k, 1, 0]) == pytest.approx(0.00203 * 40 * 4 ** 4 / D, rel=0.01)
    g = int(np.flatnonzero(r.no == k)[0])
    assert np.abs(r.esf[g, 3:5, 0]) == pytest.approx([0.0239 * 40 * 16] * 2, rel=0.01)


def test_agua_em_barragem_plana():
    """Barragem de perfil triangular em estado plano de deformação, por metro, com água até 7,5 dos 10 m: γ·h²/2 = 281,25 kN."""
    m = _modelo(mo.PLANO, t=1.0, deformacao_plana=True)
    m.nova_area([(0, 0, 0), (7, 0, 0), (0, 0, 10)])
    m.vinculos_linha = [mo.VinculoLinha(1, 2, mo.ENGASTE)]
    m.hidrostaticas = [mo.Hidrostatica("Q", 7.5, a=1, b=3)]
    m.malha.tamanho = 1.0
    r = an.calcular(m)
    assert r.carga_total[[0, 2, 4], 0] == pytest.approx([281.25, 0, 10 * 7.5 ** 3 / 6], rel=1e-9, abs=1e-9)
    assert np.abs(r.malha.nos - (0, 0, 7.5)).max(axis=1).min() < 1e-9
    _equilibrado(r)


def test_agua_segue_o_modelo_e_o_arquivo():
    m = _modelo(mo.ESPACIAL)
    a = m.nova_area([(0, 0, 0), (0, 4, 0), (0, 4, 3), (0, 0, 3)])
    m.hidrostaticas = [mo.Hidrostatica("Q", 2.1, area=a.id)]
    m.replicar([], [a.id], (2, 0, 0))
    assert [h.area for h in m.hidrostaticas] == [1, 2]
    assert mo.Modelo.de_texto(m.para_texto()) == m
    m.renomear_caso("Q", "Água")
    assert {h.caso for h in m.hidrostaticas} == {"Água"}
    m.apagar(areas=[2])
    assert [h.area for h in m.hidrostaticas] == [1]
    m.apagar_caso("Água")
    assert not m.hidrostaticas


def test_agua_no_lugar_errado_e_recusada():
    m = _modelo(mo.PLANO)
    a = m.nova_area([(0, 0, 0), (1, 0, 0), (1, 0, 3), (0, 0, 3)])
    m.vinculos_linha = [mo.VinculoLinha(1, 2, mo.ENGASTE)]
    m.hidrostaticas = [mo.Hidrostatica("Q", 2.0, area=a.id)]
    with pytest.raises(mo.ModeloInvalido, match="linha molhada"):
        an.calcular(m)
    m.tipo, m.hidrostaticas = mo.ESPACIAL, [mo.Hidrostatica("Q", 2.0, a=1, b=4)]
    with pytest.raises(mo.ModeloInvalido, match="aplique na área"):
        an.calcular(m)
