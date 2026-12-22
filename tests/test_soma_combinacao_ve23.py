"""VE.23 (22/12/2026): a soma das parcelas de uma combinação pelo núcleo compilado (`estructo_nucleo.soma_combinacao`)
é igual, bit a bit, à referência em numpy (`_Avaliador.componentes` sem o núcleo) e ao oráculo independente: o
`sum()` do próprio CPython (soma compensada de Neumaier desde o 3.12) das parcelas f·v de cada estação, na ordem."""
import math
from types import SimpleNamespace

import numpy as np
import pytest

from estructo.analitico import visualizador_esforcos as ve

rs = ve._nucleo_soma()
pytestmark = pytest.mark.skipif(rs is None, reason="núcleo compilado sem soma_combinacao")

ESPECIAIS = [0.0, -0.0, math.inf, -math.inf, math.nan, 1e308, -1e308, 5e-324, -5e-324, 1.0, -1.0, 1e16, -1e16,
             0.1, 0.2, 0.3]


def _colunas(n_parcelas: int, n: int, semente: int) -> list[np.ndarray]:
    g = np.random.default_rng(semente)
    cols = []
    for _ in range(n_parcelas):
        c = g.standard_normal(n) * 10.0 ** g.integers(-300, 300, n)
        c[g.random(n) < 0.2] = g.choice(ESPECIAIS, int((g.random(n) < 0.2).sum()) or 1)[0]
        k = g.integers(0, n, n // 10)
        c[k] = np.asarray(ESPECIAIS)[g.integers(0, len(ESPECIAIS), k.size)]
        cols.append(np.ascontiguousarray(c))
    # cancelamentos: a 2ª parcela desfaz a 1ª em parte das estações (o caso em que a compensação importa)
    if n_parcelas > 1:
        cols[1][: n // 4] = -cols[0][: n // 4]
    return cols


def _avaliador(cols, fatores):
    av = object.__new__(ve._Avaliador)
    av._validas = {"C"}
    av._vetores = {("ch", f"caso{i}", 0): c for i, c in enumerate(cols)}
    comb = SimpleNamespace(nome="C", parcelas=tuple((f"caso{i}", f) for i, f in enumerate(fatores)))
    return av, comb


def _bits(a):
    return np.asarray(a, dtype=np.float64).view(np.int64)


def _iguais(a, b):
    """Iguais bit a bit fora dos NaN e NaN nas mesmas estações. O sinal e a carga de um NaN dependem da ordem dos
    operandos que o compilador escolhe (a soma comuta, e o x86 propaga a carga do 1º operando): o numpy do Windows e o
    Rust podem dar NaNs de sinais diferentes, que o desenho não distingue (cor, posição e texto iguais)."""
    na, nb = np.isnan(a), np.isnan(b)
    dif = (na != nb) | (~na & (_bits(a) != _bits(b)))
    return not dif.any(), [(int(i), float(a[i]), float(b[i])) for i in np.flatnonzero(dif)[:5]]


@pytest.mark.parametrize("fatores", [(1.4,), (1.4, 0.98), (1, -1), (1.4, 1.4 * 0.7, 0.84, 1.0, -0.9, 0.0),
                                     (0.1, 0.2, 0.3, 1e-300, 1e300, 1.0, 1.0, 1.0)])
def test_soma_igual_a_referencia_e_ao_sum_do_python(fatores):
    cols = _colunas(len(fatores), 4000, len(fatores))
    av, comb = _avaliador(cols, fatores)
    com_nucleo = av.componentes(comb, "ch", [], 0)
    guardado = list(ve._NUCLEO_SOMA)
    ve._NUCLEO_SOMA[:] = [None]
    try:
        referencia = av.componentes(comb, "ch", [], 0)
    finally:
        ve._NUCLEO_SOMA[:] = guardado
    ok, dif = _iguais(com_nucleo, referencia)
    assert ok, dif
    # oráculo: o sum() do CPython, estação a estação
    oraculo = np.array([sum(f * float(c[i]) for f, c in zip(fatores, cols)) for i in range(cols[0].size)])
    ok, dif = _iguais(com_nucleo, oraculo)
    assert ok, dif


def test_finitos_iguais_bit_a_bit():
    """Sem NaN (o caso do edifício): igual bit a bit à reserva em numpy, sinal do zero incluído."""
    g = np.random.default_rng(11)
    cols = [np.ascontiguousarray(g.standard_normal(5000) * 10.0 ** g.integers(-30, 30, 5000)) for _ in range(6)]
    cols[1][:1000] = -cols[0][:1000]
    cols[2][1000:1100] = -0.0
    fatores = (1.4, 0.98, 1.4 * 0.7, 0.84, -0.9, 1)
    av, comb = _avaliador(cols, fatores)
    com_nucleo = av.componentes(comb, "ch", [], 0)
    guardado = list(ve._NUCLEO_SOMA)
    ve._NUCLEO_SOMA[:] = [None]
    try:
        referencia = av.componentes(comb, "ch", [], 0)
    finally:
        ve._NUCLEO_SOMA[:] = guardado
    assert np.array_equal(_bits(com_nucleo), _bits(referencia))


def test_recusa_saida_que_e_entrada_e_tamanhos_errados():
    a = np.ones(5)
    with pytest.raises(ValueError):
        rs([a], [1.0], a)
    with pytest.raises(ValueError):
        rs([np.ones(4)], [1.0], np.empty(5))
    with pytest.raises(ValueError):
        rs([a, a], [1.0], np.empty(5))
    with pytest.raises(ValueError):
        rs([], [], np.empty(5))


def test_fator_numpy_vai_pela_referencia():
    cols = _colunas(2, 300, 7)
    fatores = (np.float64(1.4), 0.98)
    av, comb = _avaliador(cols, fatores)
    saida = av.componentes(comb, "ch", [], 0)
    oraculo = np.array([sum(f * float(c[i]) for f, c in zip(fatores, cols)) for i in range(300)])
    ok, dif = _iguais(saida, oraculo)
    assert ok, dif
