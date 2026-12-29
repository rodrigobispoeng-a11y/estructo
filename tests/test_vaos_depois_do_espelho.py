"""Junção dos vãos (AS.9d, AS.9s) com o espelho e o giro das macros (D-4242): refeitas depois de espelhar ou girar a planta, as peças em volta do vão e as terças cortadas
ficam onde o espelho as pôs, com a seção para o mesmo lado e com o id e as cargas de antes.

Oráculo: o contorno de cada barra é o de antes transformado à mão (reflexo ou giro da planta)."""
from __future__ import annotations

import copy

import pytest

from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm
from estructo.modelo import conjuntos_metalicos as cj
from tests.test_aberturas_cobertura_as9d import _com_vao
from tests.test_aberturas_piso_as9s import GRANDE, _piso
from tests.test_macro_refeita_depois_do_espelho import ESPELHO_X, ESPELHO_Y, MEIA_VOLTA, QUARTO, _contornos, _iguais, _tudo

TODOS = pytest.mark.parametrize("como, comando", [ESPELHO_X, ESPELHO_Y, MEIA_VOLTA, QUARTO], ids=["espelho em x", "espelho em y", "meia volta", "quarto de volta"])


def _dos_vaos(e, *tipos, como=lambda q: q) -> dict:
    return {c.tipo: _contornos(e, c, como) for c in e.conjuntos_metalicos if c.tipo in tipos}


def _conferir(e, alvo) -> None:
    feito = _dos_vaos(e, *alvo)
    assert feito.keys() == alvo.keys()
    for tipo in alvo:
        _iguais(alvo[tipo], feito[tipo])


def _refeitas(e, tipo) -> None:
    for c in [x for x in e.conjuntos_metalicos if x.tipo == tipo]:
        cm.aplicar(e, cj.lancar(e, copy.deepcopy(c), manter_perfis=True))


@TODOS
def test_vao_da_cobertura(como, comando):
    _p, e, _t, c = _com_vao(quantidade=1)
    carregada = next(b for b in e.barras_metalicas if b.id == c.barras["T1"])
    carregada.carga_permanente += 0.7
    leva = carregada.carga_permanente, carregada.carga_variavel
    alvo = _dos_vaos(e, cj.ABRIR, cj.TERCAS, como=como)
    cm.aplicar(e, comando(e, _tudo(e)))
    _conferir(e, alvo)
    for tipo in (cj.TERCAS, cj.ABRIR):
        ids = {b.id for b in e.barras_metalicas}
        _refeitas(e, tipo)
        _conferir(e, alvo)
        assert {b.id for b in e.barras_metalicas} == ids
    assert any((b.carga_permanente, b.carga_variavel) == pytest.approx(leva) for b in e.barras_metalicas if b.funcao == "Terça")


@TODOS
def test_vao_repetido_segue_o_sentido_das_tercas(como, comando):
    """Dois vãos a 5 m, contados do primeiro pórtico: depois do espelho, contam do mesmo pórtico."""
    _p, e, _t, _c = _com_vao(quantidade=2, afastamento=5.0)
    alvo = _dos_vaos(e, cj.ABRIR, cj.TERCAS, como=como)
    cm.aplicar(e, comando(e, _tudo(e)))
    _refeitas(e, cj.TERCAS)
    _refeitas(e, cj.ABRIR)
    _conferir(e, alvo)


@TODOS
def test_requadro_do_vao_do_piso(como, comando):
    _p, e, _c, (a,) = _piso(GRANDE)
    primeira = next(b for b in e.barras_metalicas if b.id in a.barras.values() and b.funcao == bm.REQUADRO)
    primeira.carga_permanente = 0.9
    alvo = _dos_vaos(e, cj.VAZAR, como=como)
    cm.aplicar(e, comando(e, [*_tudo(e), *(c.id for c in e.conjuntos_metalicos)]))
    ids = {b.id for b in e.barras_metalicas}
    _refeitas(e, cj.VAZAR)
    _conferir(e, alvo)
    assert {b.id for b in e.barras_metalicas} == ids
    assert next(b for b in e.barras_metalicas if b.id == primeira.id).carga_permanente == pytest.approx(0.9)


@pytest.mark.parametrize("quantos", [1, 2])
@pytest.mark.parametrize("como, comando", [(lambda q: (q[0], q[1] + 40.0, *q[2:]), lambda e, ids: cm.copiar(e, ids, 0.0, 40.0)),
                                           (lambda q: (q[0], q[1] + 20.0, *q[2:]), lambda e, ids: cm.copiar(e, ids, 0.0, 20.0)),
                                           (lambda q: (q[0], 40.0 - q[1], *q[2:]), lambda e, ids: cm.espelhar(e, ids, (0.0, 20.0), (1.0, 20.0)))],
                         ids=["cópia longe", "cópia perto", "espelho"])
def test_copia_na_mesma_linha_fica_com_os_vaos_dela(como, comando, quantos):
    """O original não vê o vão da cópia, nem ela o dele: cada um se refaz no lugar."""
    _p, e, _t, _c = _com_vao(quantidade=quantos, afastamento=5.0)
    originais = {c.id for c in e.conjuntos_metalicos}
    tipos = (cj.ABRIR, cj.TERCAS)
    antes, depois = (_dos_vaos(e, *tipos, como=x) for x in (lambda q: q, como))
    cm.aplicar(e, comando(e, _tudo(e)))
    for tipo in (cj.TERCAS, cj.ABRIR):
        _refeitas(e, tipo)
    for c in [x for x in e.conjuntos_metalicos if x.tipo in tipos]:
        _iguais((antes if c.id in originais else depois)[c.tipo], _contornos(e, c))
    assert sum(c.tipo == cj.ABRIR for c in e.conjuntos_metalicos) == 2


def test_repeticao_que_passa_da_ponta_e_recusada():
    with pytest.raises(cm.ComandoRecusado, match="fica fora da cobertura"):
        _com_vao(quantidade=3, afastamento=5.0)
