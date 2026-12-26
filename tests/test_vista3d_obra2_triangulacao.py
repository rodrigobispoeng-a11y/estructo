"""Vista 3D da OBRA-2 (07/12/2026): a laje treliçada deu um contorno de nervuras que o corte de orelhas recusa, e a
exceção subia de `triangulacao._cortar_orelhas` até a vista 3D, que não abria com a obra.

O contorno (nervuras da laje, transladado para a origem e arredondado ao µm; continua falhando igual) tem as nervuras
ligadas por uma «espinha» de largura < 1 µm que as pontas das nervuras atravessam por ~0,5 µm: auto-interseção.

Oráculos calculados à mão:
- Pente sintético com 3 nervuras de 3,00 × 0,09 m ligadas por uma espinha de largura nula (as pontas passam 0,5 µm):
  área = 3 × 3,00 × 0,09 = 0,81 m² (a lasca da espinha é da ordem de 1e-6 × 1 m = 1e-6 m², fora da tolerância).
- Contorno real: a área da tampa = área do contorno − áreas dos furos pela fórmula do laço (Gauss), com 1e-6 m² de
  folga para a lasca da espinha (a região de número de voltas > 0 difere da soma assinada só nela).
- Prisma de n vértices nos anéis: 2·n triângulos de parede (um retângulo por lado).
- Peça que levanta erro: sai vazia, as outras peças mantêm seus triângulos e o índice `elemento` da lista recebida.
"""
import numpy as np
import pytest

from estructo.geometria import malha3d
from estructo.geometria.solidos import Prisma
from estructo.geometria.triangulacao import triangular, triangular_aneis

CONTORNO_OBRA2 = [(3.592, 0.008061), (3.592, 0.0), (3.592432, 0.0), (3.592473, 2.655001), (3.592507, 4.909963), (3.592493, 4.909963), (3.592493, 4.768062), (0.0, 4.768062), (0.0, 4.678061), (3.592493, 4.678061), (3.592493, 4.278061), (0.0, 4.278061), (0.0, 3.208061), (3.592471, 3.208061), (3.592471, 2.808061), (0.0, 2.808061), (0.0, 2.458061), (3.592464, 2.458061), (3.592464, 2.058061), (0.0, 2.058061), (0.0, 1.968061), (3.592456, 1.968061), (3.592456, 1.568061), (0.0, 1.568061), (0.0, 1.478061), (3.592449, 1.478061), (3.592449, 1.078061), (0.0, 1.078061), (0.0, 0.988061), (3.592441, 0.988061), (3.592441, 0.588061), (0.0, 0.588061), (0.0, 0.498061), (3.592434, 0.498061), (3.592434, 0.098061), (0.0, 0.098061), (0.0, 0.008061)]
FUROS_OBRA2 = [[(2.500026, 3.788061), (2.500026, 4.188061), (3.592486, 4.188061), (3.592486, 3.788061)],
         [(2.9e-05, 3.788061), (2.9e-05, 4.188061), (0.500029, 4.188061), (0.500029, 3.788061)],
         [(1.067356, 3.315989), (1.067356, 4.115989), (1.867356, 4.115989), (1.867356, 3.315989)],
         [(2.6e-05, 3.298061), (2.6e-05, 3.698061), (0.500026, 3.698061), (0.500026, 3.298061)],
         [(2.500022, 3.298061), (2.500022, 3.698061), (3.592479, 3.698061), (3.592479, 3.298061)]]


def _xs(y):                                  # ponta da nervura: 0,5 µm além da espinha inclinada 2 µm em 1,07 m
    return 3 + 2e-6 * y / 1.07 + 5e-7


PENTE = [(0, 0), (3, 0), (3.000002, 1.07), (0, 1.07), (0, 0.98), (_xs(0.98), 0.98), (_xs(0.58), 0.58), (0, 0.58),
         (0, 0.49), (_xs(0.49), 0.49), (_xs(0.09), 0.09), (0, 0.09)]


def _area_laco(anel):
    return sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(anel, anel[1:] + anel[:1])) / 2


def _area(pts, tris):
    soma = 0.0
    for a, b, c in tris:
        (x1, y1), (x2, y2), (x3, y3) = pts[a], pts[b], pts[c]
        s = ((x2 - x1) * (y3 - y1) - (y2 - y1) * (x3 - x1)) / 2
        assert s > 0                         # anti-horários, nenhum degenerado
        soma += s
    return soma


def test_corte_de_orelhas_recusa_os_dois_contornos():
    """Documenta a causa: sem a saída robusta, os dois levantariam erro."""
    with pytest.raises(ValueError):
        triangular(PENTE)
    with pytest.raises(ValueError):
        triangular(CONTORNO_OBRA2, FUROS_OBRA2)


def test_pente_sai_pelos_trapezios_com_os_aneis_primeiro():
    pts, tris = triangular_aneis(PENTE)
    assert pts[:len(PENTE)] == [tuple(map(float, p)) for p in PENTE]
    assert _area(pts, tris) == pytest.approx(0.81, abs=1e-5)


def test_poligono_comum_igual_ao_corte_de_orelhas():
    q = [(0, 0), (4, 0), (4, 4), (0, 4)]
    furo = [[(1, 1), (2, 1), (2, 2), (1, 2)]]
    assert triangular_aneis(q, furo) == triangular(q, furo)


def test_contorno_da_obra2_vira_malha():
    p = Prisma("L:nervuras", "L", "Laje", "pav", 1, tuple(CONTORNO_OBRA2), tuple(map(tuple, FUROS_OBRA2)), 0.0, 0.12)
    v, t, _a = malha3d._peca(p)
    n_aneis = len(CONTORNO_OBRA2) + sum(len(f) for f in FUROS_OBRA2)
    alvo = abs(_area_laco(CONTORNO_OBRA2)) - sum(abs(_area_laco(f)) for f in FUROS_OBRA2)
    n = len(v) // 2
    tampa = [tuple(tri) for tri in t if all(i >= n for i in tri)]            # topo
    assert _area([tuple(q[:2]) for q in v], tampa) == pytest.approx(alvo, abs=1e-6)
    paredes = [tri for tri in t if min(tri) < n <= max(tri)]
    assert len(paredes) == 2 * n_aneis


def test_peca_com_erro_nao_derruba_a_malha(monkeypatch):
    boa = Prisma("A", "A", "Pilar", "pav", 1, ((0, 0), (1, 0), (1, 1), (0, 1)), (), 0.0, 3.0)
    ruim = Prisma("B", "B", "Laje", "pav", 1, ((5, 5), (6, 5), (6, 6), (5, 6)), (), 0.0, 0.1)
    original = malha3d._peca

    def falha(p):
        if p.id == "B":
            raise ValueError("polígono não triangulável (auto-interseção?)")
        return original(p)
    monkeypatch.setattr(malha3d, "_peca", falha)
    m = malha3d._malha_de_prismas((ruim, boa))
    assert len(m.triangulos) == 12 and set(np.unique(m.elemento)) == {1}     # cubo da boa; elemento = índice dela
