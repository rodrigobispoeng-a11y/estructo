"""D-2598 (Eng. Rodrigo, 23/12/2026): em «Mk máx/mín: maior diferença nos 13 pontos», a escala do placar (o «maior |T| da
grandeza na obra» da D-1881) é o maior |M| dos 13 pontos no TQS, que não muda com o Estructo.

Oráculo (cálculo manual):
- viga grande, 13 pontos no TQS: parábola de 1 600 kN·m no meio (ponto 6) e zero nos apoios; mínimos −100 no apoio
  esquerdo e zero no resto.
- Estructo A erra 16 kN·m no meio (ponto pior: 6, T = 1 600). Estructo B erra 2 kN·m no apoio (ponto pior: 0, T = −100).
- viga pequena: T = −3,86, E = −6,80 kN·m, |E − T| = 2,94, na mesma envoltória mínima.
- escala do mínimo: 100 kN·m nas duas rodadas; piso 5 % = 5,0 > 3,86 → 2,94 / 5,0 = 58,8 % nas duas.
- escala do máximo: 1 600 nas duas; viga pequena no máximo com T = 20, E = 28: 8 / (0,05 · 1 600 = 80) = 10,0 %.
"""
from __future__ import annotations

import dataclasses
from types import SimpleNamespace

import pytest

from estructo.tqs import comparar_vigas as cv
from estructo.tqs import placar as pl
from estructo.tqs import resultados_vigas as rv
from tests.test_tqs_resultados_vigas import KN_POR_TF, _serie, _vgesfs, _viga_estructo

MAX, MIN = (f"Mk {x}: maior diferença nos 13 pontos" for x in ("máx", "mín"))
ESCALAS = ((MAX, 1600.0), (MIN, 100.0))


def _comp(nome: str, grandeza: str, t: float, e: float, escalas=()) -> cv.ComparacaoViga:
    c = cv.ComparacaoViga(nome)
    c.linhas = [cv.Linha(nome, 1, "Esforços", grandeza, "kN·m", t, e, situacao=cv.OK, escalas=escalas)]
    return c


GRANDE_A = _comp("V6", MAX, 1600.0, 1616.0, ESCALAS)
GRANDE_B = _comp("V6", MIN, -100.0, -102.0, ESCALAS)


@pytest.mark.parametrize("grande", [GRANDE_A, GRANDE_B])
@pytest.mark.parametrize("grandeza, t, e, esperado", [(MIN, -3.86, -6.80, 2.94 / 5.0), (MAX, 20.0, 28.0, 8.0 / 80.0)])
def test_viga_pequena_nao_depende_do_ponto_pior_da_grande(grande, grandeza, t, e, esperado):
    pequena = _comp("V3", grandeza, t, e, ((grandeza, abs(t)),))
    _p, fora = pl.calcular({"Vigas": [grande, pequena]})
    assert [(f.elemento, round(f.diferenca, 6)) for f in fora] == [("V3", round(esperado, 6))]


def test_linha_sem_escalas_usa_o_valor_do_tqs():
    assert pl.escalas_da_linha(_comp("V1", "Mk+ máx", -7.0, 5.0).linhas[0]) == (("Mk+ máx", 7.0),)


def _linha_pior(desvio: dict[int, float]):
    """A linha do ponto pior da viga biapoiada do VGESFS de teste, com o Estructo desviado nos pontos dados."""
    viga = _viga_estructo()
    env = viga.dimensionamento.envoltoria
    n = len(env.x) - 1
    m_max = tuple(v + desvio.get(round(12 * i / n), 0.0) for i, v in enumerate(env.m_max))
    res = SimpleNamespace(**{**vars(viga.dimensionamento), "envoltoria": dataclasses.replace(env, m_max=m_max)})
    viga.dimensionamento = res
    texto = _vgesfs()
    zeros = f"M MN. VAO= 1  {_serie(lambda x: 0.0)}"
    assert zeros in texto
    # mínimo do TQS: −1,000 tf·m no apoio esquerdo (−9,807 kN·m) e zero no resto
    minimo = _serie(lambda x: -KN_POR_TF if x == 0 else 0.0)
    vigas, _ = rv.ler_vgesfs(texto.replace(zeros, f"M MN. VAO= 1  {minimo}"))
    c = cv.comparar_viga(vigas["V1"], viga)
    return next(x for x in c.linhas if "13 pontos" in x.grandeza)


def test_comparador_grava_o_maior_dos_13_pontos_do_tqs():
    meio = _linha_pior({6: 15.0})
    apoio = _linha_pior({0: 15.0})
    assert "(ponto 6/12)" in meio.criterio and "(ponto 0/12)" in apoio.criterio
    assert meio.escalas == apoio.escalas
    esc = dict(meio.escalas)
    assert esc[MAX] == pytest.approx(20.0, abs=0.01)            # qL²/8 da viga do VGESFS de teste
    assert esc[MIN] == pytest.approx(9.80665, abs=0.01)
    # o ponto pior no apoio tem T = 0: era isso que derrubava a escala
    assert abs(apoio.tqs) < 0.01 and pl.escalas_da_linha(apoio) == apoio.escalas
