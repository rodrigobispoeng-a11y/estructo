"""Ferramentas de ajuste da janela de detalhamento protendido (passo 4): eixos extras com a cota
média, seção transversal em qualquer x, criar e apagar ancoragens, cotagem manual, título,
quantidade e escala. Oráculos: V503 da prancha 006 e contas à mão escritas em cada teste."""

import io
import math

import ezdxf
import pytest

from estructo.protensao.vigacalc import protensao_detalhe as pd


def _abre(dados: bytes):
    doc = ezdxf.read(io.StringIO(dados.decode("utf-8")))
    return doc.modelspace()


def _textos(msp):
    return [e.dxf.text for e in msp.query("TEXT")]


@pytest.mark.parametrize("n, esperado", [(1, [1]), (4, [4]), (5, [3, 2]), (6, [3, 3]),
                                         (8, [4, 4]), (9, [3, 3, 3])])
def test_feixes_de_no_maximo_4(n, esperado):
    # Rodrigo, 02/11/2026: no máximo 4 cabos agrupados por feixe; menor número de feixes, por igual
    assert pd.feixes(n) == esperado
    assert max(pd.feixes(n)) <= 4


def test_feixes_seguem_as_colunas_de_ancoragem():
    # 8 cordoalhas em bw = 40, em pé: 4 colunas (z = 8, 16, 24, 32, a 8 cm entre eixos) de 2
    # camadas -> 4 feixes de 2, cada um no eixo da sua coluna
    det = pd.detalhar([(0, 30), (400, 10), (800, 30)], 40, 60, 8)
    assert pd.feixes_alinhados(det.arranjo_inicio, 40) == [(8, 2), (16, 2), (24, 2), (32, 2)]
    s = pd.secao_em(det, 400)
    assert len(s) == 8
    assert sorted({round(z, 2) for z, _ in s}) == [7.25, 8.75, 15.25, 16.75, 23.25, 24.75,
                                                    31.25, 32.75]


def test_coluna_com_mais_de_4_volta_aos_feixes_por_igual():
    # 5 placas deitadas em bw = 19: uma coluna só (z = 9,5) com 5 > 4 cordoalhas -> não dá para
    # seguir a coluna; menor número de feixes por igual (3 + 2) repartidos na largura (19/4, 3·19/4)
    arr = pd.arranjo_placas(19, 90, 5, 45, deitada=True)
    assert {z for z, _ in arr.placas} == {9.5}
    assert pd.feixes_alinhados(arr, 19) == [(4.75, 3), (14.25, 2)]


def _menor_distancia(pts):
    return min(math.dist(a, b) for i, a in enumerate(pts) for b in pts[i + 1:])


@pytest.mark.parametrize("m", [2, 3, 4])
def test_arranjo_do_feixe_sem_sobrepor(m):
    """Rodrigo, 03/11/2026: 2 lado a lado, 3 em triângulo, 4 em 2 x 2, capas encostadas. Conta à
    mão: os centros ficam a exatamente um diâmetro (1,5 cm) dos vizinhos e o centro do feixe é a
    média das posições."""
    a = pd.arranjo_feixe(m)
    assert len(a) == m
    assert _menor_distancia(a) == pytest.approx(pd.D_CORDOALHA)
    assert sum(z for z, _ in a) == pytest.approx(0, abs=1e-9)
    assert sum(o for _, o in a) == pytest.approx(0, abs=1e-9)
    if m == 2:
        assert {o for _, o in a} == {0.0}                    # lado a lado
    if m == 3:                                               # triângulo equilátero de lado d
        assert sorted(round(math.dist(p, q), 6) for i, p in enumerate(a) for q in a[i + 1:]) \
            == [pd.D_CORDOALHA] * 3
    if m == 4:
        assert sorted({round(z, 3) for z, _ in a}) == [-0.75, 0.75]
        assert sorted({round(o, 3) for _, o in a}) == [-0.75, 0.75]


@pytest.mark.parametrize("bw,h,n,deitada", [(19, 50, 4, False), (19, 50, 6, True),
                                             (40, 60, 8, False), (30, 70, 7, None)])
def test_secoes_ao_longo_da_viga_nunca_sobrepoem(bw, h, n, deitada):
    """Em qualquer x (de 5 em 5 cm, inclusive na transição em que as camadas se aproximam) as
    capas das cordoalhas não se sobrepõem: centros a pelo menos um diâmetro."""
    det = pd.detalhar([(0, h / 2), (400, 8), (800, h / 2)], bw, h, n,
                      deitada_inicio=deitada, deitada_fim=deitada)
    for x in range(0, 801, 5):
        s = pd.secao_em(det, x)
        assert len(s) == n
        assert _menor_distancia(s) >= pd.D_CORDOALHA - 1e-6, x
