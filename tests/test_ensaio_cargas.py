"""I.2: cargas do ensaio do renderer (sem GPU). Oráculos por contagem manual.

- Caixa = prisma de base quadrada: 8 vértices e 2·(4 − 2) + 2·4 = 12 triângulos.
- Conjunto de N caixas: 8N vértices e 12N triângulos; 80 % barras finas (1 + ⌊0,8·(N − 1)⌋).
- Edifício: 30 pilares × 10 lances + 9 pavimentos × (5 + 6) vigas + 9 × 20 lajes = 300 + 99 + 180 = 579 elementos.
"""
import pytest

np = pytest.importorskip("numpy", reason="numpy só entra com requirements-ensaio.txt (I.2)")
from tools.ensaio_renderer import cargas, medicao  # noqa: E402


def test_caixa_tem_8_vertices_e_12_triangulos_com_normais_para_fora():
    v, t = cargas.caixa(0, 0, 0, 1, 2, 3)
    assert v.shape == (8, 3) and t.shape == (12, 3)
    centro = v.mean(axis=0)
    for a, b, c in t:                    # normal do triângulo aponta para longe do centro da caixa
        n = np.cross(v[b] - v[a], v[c] - v[a])
        assert np.dot(n, v[a] - centro) > 0


@pytest.mark.parametrize("nome, n", [("1k", 1000), ("10k", 10000)])
def test_conjuntos_sinteticos(nome, n):
    m = cargas.carregar(nome)
    assert (m.n_elementos, len(m.posicoes), len(m.triangulos)) == (n, 8 * n, 12 * n)
    assert m.finos == 1 + int(0.8 * (n - 1)) and m.alvo == 0
    assert m.triangulos.max() < len(m.posicoes)
    assert np.array_equal(m.elemento[m.inicio[:-1]], np.arange(n))
    # repetível: mesma semente, mesma malha
    assert np.array_equal(cargas.carregar(nome).posicoes, m.posicoes)


def test_vizinhas_finas_da_barra_alvo():
    m = cargas.carregar("1k")
    z = [float(m.posicoes[m.inicio[k]:m.inicio[k + 1], 2].min()) for k in range(5)]
    # alvo em z = 15 m; vizinhas a −40, −20, +20 e +40 mm, mesma posição em x e y
    assert z == pytest.approx([15.0, 14.96, 14.98, 15.02, 15.04])


def test_edificio_do_modelador_e_alvo_na_fachada():
    m = cargas.carregar("edificio")
    assert m.n_elementos == 579
    a, b = m.inicio[m.alvo], m.inicio[m.alvo + 1]
    v = m.posicoes[a:b]
    assert v[:, 0].min() == pytest.approx(15 - 0.125) and v[:, 1].min() == pytest.approx(-0.25)
    assert (v[:, 2].min(), v[:, 2].max()) == pytest.approx((12.0, 15.0))


def test_deslocar_mexe_so_nos_vertices_do_elemento():
    m = cargas.carregar("1k")
    antes = m.posicoes.copy()
    idx = cargas.deslocar(m, np.array([5]), 0.5)
    assert list(idx) == list(range(40, 48))
    assert np.allclose(m.posicoes[idx, 2] - antes[idx, 2], 0.5)
    outros = np.setdiff1d(np.arange(len(antes)), idx)
    assert np.array_equal(m.posicoes[outros], antes[outros])


def test_estatisticas_e_camera_de_selecao():
    e = medicao.estatisticas([0.010] * 98 + [0.020, 0.030])
    assert (e["mediana_ms"], e["p95_ms"], e["p99_ms"], e["max_ms"]) == (10.0, 10.0, 20.0, 30.0)
    m = cargas.carregar("1k")
    olho, alvo, _ = medicao.camera_selecao(m)
    # barra alvo de x 10 a 13 m: ponto a 3/4 = 12,25 m, do lado mantido pelo corte em x = 11 m
    assert alvo[0] == pytest.approx(12.25) and olho[1] == pytest.approx(-2 - cargas.LADO_BARRA - 8)
    origem, normal = medicao.plano_corte(m)
    assert (alvo[0] - origem[0]) * normal[0] > 0
