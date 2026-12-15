"""GD.10 (14/12/2026): as folhas de fôrmas feitas antes (`gerar(..., so_formas=True)`) e entregues ao `gerar` seguinte
(`formas=`) dão o mesmo resultado do `gerar` de uma vez, e o edifício volta como estava entre os dois."""
import copy

import pytest

from estructo.desenho import gerar_folhas as gf
from estructo.modelo.emissao import Folha
from estructo.modelo.pranchas import CriteriosPranchas
from tests.test_planta_corte_na_folha_27_11 import _edificio, _retangulo


def _planta(pid, escala=None):
    return _retangulo(10000, 6000), 50


def _corte(pid, escala=None):
    return _retangulo(30000, 40000, "CORTE")


def _resumo_do_resultado(r, pav):
    def p(pid):
        return "PAV" if pid == pav.id else pid

    def entradas(es):
        return [(e.tipo, p(e.pavimento_id), e.indice, getattr(e.objeto, "nome", ""), getattr(e.objeto, "posicao", None),
                 getattr(e.objeto, "escala", None)) for e in es]
    return ([(f.titulo, f.conteudo, f.formato, p(f.pavimento_id)) for f in r.novas],
            [(f.titulo, tuple(f.area_corte or ()), f.planta_no_pe, f.formato) for f in r.alteradas],
            entradas(r.diferenca.criados), entradas(r.diferenca.alterados), entradas(r.diferenca.apagados),
            list(r.resumo), list(r.nao_couberam), list(r.cortes))


def _estado(ed):
    return (list(ed.folhas), [copy.copy(f.__dict__) for f in ed.folhas], list(ed.documentos), list(ed.vistas_folha),
            list(ed.cortes), [list(p.desenhos) for p in ed.pavimentos])


@pytest.mark.parametrize("folha_existente", [False, True])
def test_formas_antes_igual_ao_gerar_de_uma_vez(folha_existente):
    c = CriteriosPranchas()
    resultados = []
    for em_duas in (False, True):
        _projeto, ed, pav, _hist = _edificio()
        if folha_existente:
            ed.folhas.append(Folha("Planta de fôrmas", "Formas", "A1", pav.id))
        if em_duas:
            antes = _estado(ed)
            formas = gf.gerar(ed, {"formas"}, [pav.id], c, planta=_planta, corte=_corte, so_formas=True)
            assert isinstance(formas, gf.FormasProntas)
            assert _estado(ed) == antes                  # o edifício volta como estava
            r = gf.gerar(ed, {"formas"}, [pav.id], c, planta=_planta, corte=_corte, formas=formas)
        else:
            r = gf.gerar(ed, {"formas"}, [pav.id], c, planta=_planta, corte=_corte)
        resultados.append(_resumo_do_resultado(r, pav))
    assert resultados[0] == resultados[1]
    assert resultados[0][2]                              # a planta e o corte entraram


def test_formas_de_outro_gerar_recusadas():
    c = CriteriosPranchas()
    _projeto, ed, pav, _hist = _edificio()
    formas = gf.gerar(ed, {"formas"}, [pav.id], c, planta=_planta, corte=_corte, so_formas=True)
    with pytest.raises(ValueError):
        gf.gerar(ed, {"formas", "pilares"}, [pav.id], c, planta=_planta, corte=_corte, formas=formas)
