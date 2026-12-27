"""D-3138 (VI.11f4i, 25/12/2026): a vigota da treliçada que entra solta na faixa de uma viga paralela segue até o próximo apoio.

Oráculo à mão, com as medidas do FOR0006M.GRE do TQS V25 da OBRA-10 remontada limpa (só no material privado), laje L202:
- a V216 (19 cm, eixo x = 18,470) vai da V205 (y = 28,191, 19 cm) a y = 28,773; a vigota x = 18,529 fica a 5,9 cm do eixo, dentro
  da meia largura de 9,5 cm;
- cortada pela faixa da V216, a vigota começava em 28,773, sem nada que a apoiasse; no TQS ela chega à V205. A face da V205 fica
  em 28,191 + 0,095 = 28,286.
"""
from types import MethodType, SimpleNamespace

import pytest

from estructo.analitico import grelha

FACE, FIM_V216, TOPO, X = 28.286, 28.773, 34.051, 18.529
V216 = [(18.375, 28.191), (18.565, 28.191), (18.565, FIM_V216), (18.375, FIM_V216)]


def _trechos(x=X, criterio=1.0, direcao="y", trechos=((FIM_V216, TOPO),), extra=(), faixas=(), furos=()):
    vigas = [(None, SimpleNamespace(b=0.19), [(18.470, 28.191), (18.470, FIM_V216)]),
             (None, SimpleNamespace(b=0.19), [(18.0, 28.191), (22.0, 28.191)]), *extra]
    g = SimpleNamespace(p=lambda k: criterio if k == "grelha_vigota_solta_na_faixa_da_viga" else 0.01, _nerv={"trelicada": "y"},
                        pilares=[], _muros_laje=[], vigas=vigas, faixas=[(None, None, None, [V216, *faixas])])
    for nome in ("_na_faixa_paralela", "_apoio_na_ponta"):
        setattr(g, nome, MethodType(getattr(grelha._Gerador, nome), g))
    laje = [(18.0, FACE), (22.0, FACE), (22.0, TOPO), (18.0, TOPO)]
    return grelha._Gerador.vigota_solta_na_faixa_da_viga(g, direcao, x, list(trechos), (laje, [V216, *faixas, *furos]))


def test_vigota_segue_ate_a_viga_que_a_apoia():
    (t0, t1), = _trechos()
    assert t0 == pytest.approx(FACE, abs=1e-6) and t1 == pytest.approx(TOPO, abs=1e-6)


@pytest.mark.parametrize("muda", [dict(criterio=0.0),
                                  dict(direcao="x"),                       # a transversal não muda
                                  dict(x=18.411),                          # do outro lado do eixo, como a D-1976
                                  dict(x=18.700)])                         # fora da faixa da V216
def test_vigota_fica_onde_estava(muda):
    assert _trechos(**muda) == [(FIM_V216, TOPO)]


def test_vigota_que_ja_chega_a_uma_viga_nao_entra_na_faixa():
    transversal = (None, SimpleNamespace(b=0.19), [(18.0, FIM_V216 - 0.095), (22.0, FIM_V216 - 0.095)])
    assert _trechos(extra=[transversal]) == [(FIM_V216, TOPO)]


def test_as_duas_pontas_soltas_em_vigas_diferentes_seguem():
    """Outra viga curta, igual à V216, de y = 33,0 ao topo, sob uma transversal cuja face de baixo é o topo da laje (34,051)."""
    curta = [(18.375, 33.0), (18.565, 33.0), (18.565, TOPO), (18.375, TOPO)]
    de_cima = (None, SimpleNamespace(b=0.19), [(18.0, TOPO + 0.095), (22.0, TOPO + 0.095)])
    eixo_curta = (None, SimpleNamespace(b=0.19), [(18.470, 33.0), (18.470, TOPO)])
    (t0, t1), = _trechos(trechos=((FIM_V216, 33.0),), extra=[de_cima, eixo_curta], faixas=[curta])
    assert t0 == pytest.approx(FACE, abs=1e-6) and t1 == pytest.approx(TOPO, abs=1e-6)


def test_sem_apoio_no_fim_da_faixa_fica_onde_estava():
    furo = [(18.4, 28.35), (18.7, 28.35), (18.7, 28.5), (18.4, 28.5)]
    assert _trechos(furos=[furo]) == [(FIM_V216, TOPO)]
