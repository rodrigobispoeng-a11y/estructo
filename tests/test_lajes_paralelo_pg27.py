"""PG.27 (11/12/2026): no global com processos, as plantas de lajes de cada pavimento saem num processo de trabalho
(`laje_desenho.encomendar`) e `documentos` as pega no lugar delas. Oráculo: as plantas feitas aqui, em série, pelo
mesmo `documentos` (o texto dos documentos, com ids e endereços normalizados, igual)."""
from __future__ import annotations

import re
from concurrent.futures import ProcessPoolExecutor

import pytest

from estructo.aplicacoes import laje_desenho as ld
from estructo.vigas import processamento as vpr

from test_fatia_laje import caso

pytestmark = pytest.mark.usefixtures("faixas_d444", "plastifica_face_ao_eixo")


def _texto(x) -> str:
    t = repr(x)
    for a, b in ((r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", "UUID"),
                 (r"\b[0-9a-f]{12}\b", "ID"), (r"\b[0-9a-f]{40,64}\b", "HASH"), (r"\b1[34]\d{12,13}\b", "ADDR"),
                 (r" at 0x[0-9a-f]+", "")):
        t = re.sub(a, b, t)
    return t


def test_encomendadas_iguais_as_feitas_em_serie():
    proj, ed, ter, _laje = caso(carga=2.0)
    grelhas = {ter.id: vpr.resolver_grelha(proj, ed, ter.id)}
    calc_serie = {}
    serie = ld.documentos(proj, ed, dict(grelhas), calculadas=calc_serie)
    assert serie[0]
    calc_par = {}
    with ProcessPoolExecutor(2, initializer=vpr.iniciar_processo, initargs=(proj,)) as ex:
        encomendas = ld.encomendar(ed, grelhas, ex)
        assert list(encomendas) == [(ed.id, ter.id)]
        with ld.encomendadas(encomendas):
            par = ld.documentos(proj, ed, grelhas, calculadas=calc_par)
    assert ld._ENCOMENDAS is None
    assert _texto(par) == _texto(serie)
    assert _texto(calc_par) == _texto(calc_serie)


def test_encomenda_de_outra_grelha_nao_vale():
    """Se a grelha do pavimento mudou depois da encomenda (outra resolução), a planta é refeita aqui."""
    proj, ed, ter, _laje = caso(carga=2.0)
    grelhas = {ter.id: vpr.resolver_grelha(proj, ed, ter.id)}

    class _Falso:
        proc = object()

        def result(self):
            raise AssertionError("usou a encomenda de outra grelha")
    with ld.encomendadas({(ed.id, ter.id): _Falso()}):
        docs, _av = ld.documentos(proj, ed, grelhas)
    assert docs
