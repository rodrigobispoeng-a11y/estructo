"""I1b (fluidez, 11/12/2026): a malha de TELA da vista 3D sai pela triangulação de Delaunay com restrições do GEOS
(`triangulacao.triangular_tela`). Oráculo: a região (área do contorno menos a dos furos, pela fórmula do laço de Gauss
em `poligonos.area_assinada`) e o contrato de `triangular_aneis` (pontos = anéis abertos na ordem recebida, triângulos
anti-horários com índices neles); polígono pequeno sem furo fica no corte de orelhas, bit a bit."""
from __future__ import annotations

import pytest

from estructo.geometria import malha3d
from estructo.geometria import poligonos as pg
from estructo.geometria import triangulacao as tg


def _laje_com_cubetas(nx, ny, encostada=False):
    lx, ly = 0.8 * nx, 0.8 * ny
    contorno = [(0.0, 0.0), (lx, 0.0), (lx, ly * 0.6), (lx * 0.6, ly * 0.6), (lx * 0.6, ly), (0.0, ly)]
    furos = []
    for i in range(nx):
        for j in range(ny):
            x0, y0 = 0.1 + 0.8 * i, 0.1 + 0.8 * j
            if x0 + 0.6 > lx * 0.6 and y0 + 0.6 > ly * 0.6 - 0.05:
                continue
            if encostada and j == 0:
                y0 = 0.0                                      # cubeta com o lado sobre o contorno da laje
            furos.append([(x0, y0), (x0 + 0.6, y0), (x0 + 0.6, y0 + 0.6), (x0, y0 + 0.6)])
    return contorno, furos


def _area_regiao(contorno, furos):
    return abs(pg.area_assinada(contorno)) - sum(abs(pg.area_assinada(f)) for f in furos)


def _confere(contorno, furos, pts, tris):
    base = [tuple(p) for p in contorno] + [tuple(q) for f in furos for q in f]
    assert pts[:len(base)] == base
    area = 0.0
    for a, b, c in tris:
        assert max(a, b, c) < len(pts)
        cruz = tg._cruz(pts[a], pts[b], pts[c])
        assert cruz > 0                                   # anti-horário
        area += cruz / 2
    assert area == pytest.approx(_area_regiao(contorno, furos), rel=1e-12)


@pytest.mark.parametrize("encostada", [False, True])
def test_laje_com_cubetas_pelo_geos(monkeypatch, encostada):
    contorno, furos = _laje_com_cubetas(12, 9, encostada)
    monkeypatch.setattr(tg, "triangular_aneis", lambda *a: pytest.fail("caiu no corte de orelhas"))
    pts, tris = tg.triangular_tela(contorno, furos)
    _confere(contorno, furos, pts, tris)
    if not encostada:
        assert len(tris) == len(pts) + 2 * len(furos) - 2  # sem pontos novos: V + 2H − 2 triângulos


def test_poligono_pequeno_sem_furo_fica_no_corte_de_orelhas():
    contorno = [(0.0, 0.0), (2.0, 0.0), (2.0, 1.0), (1.0, 1.5), (0.0, 1.0)]
    assert tg.triangular_tela(contorno) == tg.triangular_aneis(contorno)


def test_contorno_cruzado_volta_ao_caminho_de_sempre():
    """Gravata (contorno que se cruza, com furo): o GEOS não dá a região conferida e sai `triangular_aneis`."""
    contorno = [(0.0, 0.0), (4.0, 3.0), (4.0, 0.0), (0.0, 3.0)] + [(0.0, 3.0 - 0.1 * k) for k in range(1, 30)]
    furo = [(3.5, 1.0), (3.5, 2.0), (3.8, 2.0), (3.8, 1.0)]
    try:
        esperado = tg.triangular_aneis(contorno, [furo])
    except ValueError:
        esperado = None
    if esperado is None:
        with pytest.raises(ValueError):
            tg.triangular_tela(contorno, [furo])
    else:
        assert tg.triangular_tela(contorno, [furo]) == esperado


def test_memoria_das_pecas_cabe_obra_grande():
    """A OBRA-7 tem 25,7 mil prismas na vista: com a memória menor, percorrida em ordem, nenhuma malha ficava."""
    assert malha3d._peca.cache_info().maxsize >= 100_000
