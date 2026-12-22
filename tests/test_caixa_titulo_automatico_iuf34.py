"""IU.F34 (fluidez, 11/12/2026): a caixa do título automático (`titulos_planta.caixa_das_plantas`) conta cada pavimento
vizinho uma vez só; oráculo: a conta de antes (todas as figuras de cada planta, com os vizinhos), escrita aqui."""
from __future__ import annotations

from estructo.modelo import arquivo
from estructo.modelo import titulos_planta as tp
from estructo.planta import figuras_da_planta


def _caixa_antes(edificio):
    xs, ys = [], []
    for pav in edificio.pavimentos:
        for f in figuras_da_planta(edificio, pav.id):
            for anel in f.contornos:
                xs += [q[0] for q in anel]
                ys += [q[1] for q in anel]
    return (min(xs), min(ys), max(xs), max(ys)) if xs else None


def test_caixa_igual_a_de_antes():
    from tests.test_cortes_edicao import edificio_exemplo
    for ed in (arquivo.abrir("exemplos/Edificio-exemplo-3D" + arquivo.EXTENSAO).edificios[0], edificio_exemplo()):
        assert repr(tp.caixa_das_plantas(ed)) == repr(_caixa_antes(ed))
