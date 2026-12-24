"""D-2706 (CAL.19, 24/12/2026): duas linhas da laje a menos da precisão dos nós da grelha (2 mm) dão duas barras entre os mesmos
dois nós. Com o mesmo id, os esforços de uma cobriam os da outra, o equilíbrio do nó falhava (S3-RESIDUO) e a grelha da planta
inteira ficava fora do pórtico (V130 da OBRA-2; a origem das linhas, os blocos desalinhados, é a D-2334).

Oráculo (estática): em todo nó só de laje, sem carga aplicada no nó, a soma das forças verticais das barras é zero, sejam quantas
forem as barras entre os mesmos dois nós.
"""
import dataclasses

from estructo.analitico import cargas, grelha
from estructo.lajes import trelicada as tl
from tests.test_grelha_bordas_s5d5 import _trelicada
from tests.test_grelha_pavimento import _gerar


def _modelo():
    """Blocos de 1,10: faixa sem bloco de 0,10 em x = 1,30."""
    proj, ed, cob, laje = _trelicada()
    n = laje.nervura
    laje.nervura = dataclasses.replace(n, forma=dataclasses.replace(n.forma, comprimento=1.10))
    return proj, ed, cob


def _carregada(modelo):
    proj, ed, cob = modelo
    s = cargas.carregar_grelha(proj, ed, _gerar(proj, ed, cob), cob.id)
    assert s.erros == []
    return s


def _equilibrio(s):
    ids = [b.id for b in s.barras]
    assert len(ids) == len(set(ids))
    r = grelha.resolvido(s, "PP")
    soma = {}
    for b in s.barras:
        for no, fz in ((b.no_i, r.esforcos[b.id][2]), (b.no_j, r.esforcos[b.id][8])):
            soma[no] = soma.get(no, 0.0) + fz                                    # laje horizontal: z local = z global
    de_viga = {n for b in s.barras if b.tipo != "grelha_laje" for n in (b.no_i, b.no_j)}
    apoiados = {v.no for v in s.vinculos}
    livres = set(soma) - de_viga - apoiados
    assert livres and max(abs(soma[n]) for n in livres) < 1e-6


def test_duas_barras_entre_os_mesmos_nos_guardam_os_esforcos_das_duas(monkeypatch):
    """Defesa: linhas a menos da precisão dos nós, de qualquer origem, dão duas barras com ids próprios."""
    monkeypatch.setattr(tl, "travamentos_dos_enchimentos",
                        lambda *a, **k: [(1.30, 0.06, None), (1.3005, 0.04, None)])
    s = _carregada(_modelo())
    pares = [tuple(sorted((b.no_i, b.no_j))) for b in s.barras]
    assert len(pares) > len(set(pares))
    _equilibrio(s)
