"""Q.3a2: oráculo de livro para as reações nas estacas (R1 Nokkentved e R2 bloco rígido de 6 GL).

Fonte (bibliografia técnica robusta, regra de 12/11/2026): ALONSO, U. R. *Exercícios de fundações*. São Paulo:
Edgard Blücher, 1983 (prefácio de 1981), cap. 3 «Fundações em estacas»:
- item 3.1.13 (p. 76–77): carga nas estacas pela superposição, P_i = N/n ± M_y·x_i/Σx² ± M_x·y_i/Σy², estacas
  verticais iguais, bloco rígido, eixos principais do estaqueamento;
- 9.º exercício (p. 87): 6 estacas, N = 2000 kN, momentos de 500 e 400 kN·m, peso próprio desprezado;
- 10.º exercício (p. 88): 8 estacas metálicas, N = 8730 kN, momentos de 4970 e 900 kN·m, carga máxima e mínima.

O livro dá as respostas em kN inteiros (o 9.º trunca, o 10.º arredonda a mínima): tolerância de 1 kN, sem mexer no
valor impresso. A tradução do sinal dos momentos para a convenção do contrato (My > 0 comprime +x, Mx > 0 comprime
−y, cabeçalho de `contrato.py`) segue o efeito que o próprio livro imprime na solução (qual lado ganha carga),
escrito em cada teste.
"""
import pytest

from estructo.fundacoes.blocos.contrato import Bloco, Carregamento, Esforcos, Estaca, PilarNoBloco, retangulo
from estructo.fundacoes.blocos.reacoes import nokkentved, rigido_6gl

TOL_LIVRO = 1.0   # kN: o livro imprime inteiros


def _bloco(pos, contorno):
    # rigidez axial igual em todas (o R2 com estacas verticais iguais tem de dar o mesmo que o R1)
    est = tuple(Estaca(f"E{i}", x, y, 0.4, rigidez_axial=2.0e5) for i, (x, y) in enumerate(pos, 1))
    return Bloco("B", contorno, 1.0, est, (PilarNoBloco("P1", 0.0, 0.0, retangulo(0.4, 0.4)),))


def _reacoes(bloco, esf):
    carga = Carregamento("livro", {"P1": esf}, com_peso_proprio=False)   # o livro despreza o peso próprio
    r1 = {r.id: r.normal for r in nokkentved(bloco, carga).estacas}
    r2 = {r.id: r.normal for r in rigido_6gl(bloco, carga).estacas}
    return r1, r2


def test_alonso_9o_exercicio_seis_estacas():
    # Alonso, p. 87. Estacas: 1 (−1,5; +1), 2 (+1,5; +1), 3 (−0,5; 0), 4 (+0,5; 0), 5 (−1,5; −1), 6 (+1,5; −1) m.
    # Σx² = 4·1,5² + 2·0,5² = 9,5 m²; Σy² = 4·1² = 4 m² (impressos no livro).
    # Sinais pela solução impressa: P2 = 2000/6 + 400·1,5/9,5 + 500·1/4 → o momento de 400 comprime +x
    # (contrato: My = +400) e o de 500 comprime +y (contrato: Mx = −500, pois Mx > 0 comprime −y).
    pos = ((-1.5, 1.0), (1.5, 1.0), (-0.5, 0.0), (0.5, 0.0), (-1.5, -1.0), (1.5, -1.0))
    b = _bloco(pos, ((-2.0, -1.5), (2.0, -1.5), (2.0, 1.5), (-2.0, 1.5)))
    r1, r2 = _reacoes(b, Esforcos(N=2000.0, Mx=-500.0, My=400.0))
    livro = {"E1": 395.0, "E2": 521.0, "E3": 312.0, "E4": 354.0, "E5": 145.0, "E6": 271.0}
    for k, p in livro.items():
        assert abs(r1[k] - p) < TOL_LIVRO, (k, r1[k], p)
        assert r2[k] == pytest.approx(r1[k], abs=1e-6)
    assert sum(r1.values()) == pytest.approx(2000.0)


def test_alonso_10o_exercicio_oito_estacas_maxima_e_minima():
    # Alonso, p. 88. Duas linhas (y = ±1 m) de 4 estacas em x = ±1,15 e ±3,45 m.
    # Σx² = 4·(3,45² + 1,15²) = 52,9 m²; Σy² = 8·1² = 8 m² (impressos).
    # O livro soma os dois momentos na estaca mais afastada (canto): máxima = 8730/8 + 4970·3,45/52,9 + 900·1/8 =
    # 1527 kN; mínima no canto oposto = 655 kN (compressão). Os dois momentos comprimem o canto (+x, +y):
    # contrato My = +4970 e Mx = −900.
    xs, ys = (-3.45, -1.15, 1.15, 3.45), (1.0, -1.0)
    pos = tuple((x, y) for y in ys for x in xs)
    b = _bloco(pos, ((-4.0, -1.5), (4.0, -1.5), (4.0, 1.5), (-4.0, 1.5)))
    r1, r2 = _reacoes(b, Esforcos(N=8730.0, Mx=-900.0, My=4970.0))
    assert abs(max(r1.values()) - 1527.0) < TOL_LIVRO
    assert abs(min(r1.values()) - 655.0) < TOL_LIVRO
    canto_max = next(e.id for e in b.estacas if (e.x, e.y) == (3.45, 1.0))
    canto_min = next(e.id for e in b.estacas if (e.x, e.y) == (-3.45, -1.0))
    assert r1[canto_max] == max(r1.values()) and r1[canto_min] == min(r1.values())
    assert max(r1.values()) < 1600.0                        # conclusão do livro: abaixo da carga máxima da estaca
    for k in r1:
        assert r2[k] == pytest.approx(r1[k], abs=1e-6)
