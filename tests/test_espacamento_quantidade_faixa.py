"""Pedidos do Eng. Rodrigo (23/11/2026 19h38, editor da laje): «mudar o espaçamento deve fazer a quantidade ser
automaticamente recalculada» e «mudar a quantidade de ferros define automaticamente o espaçamento».

Oráculo à mão (n·s constante, a largura coberta pelas barras):
- faixa com 18 barras C/12 (a contagem do gerador, fixa): C/10 → 18·12/10 = 21,6 → 22 barras (para cima);
- 11 barras C/12 → 15 barras: 11·12/15 = 8,8 cm → 8,5 cm (para baixo, de 0,5 em 0,5 cm);
- faixa sem contagem fixa de 0 a 1,20 m C/20: teto(1,20/0,20) + 1 = 7 barras; C/15 → 7·20/15 = 9,33 → 10."""
from __future__ import annotations

import pytest

from estructo.desenho import comandos_documento as cd
from estructo.desenho import documento as dd
from estructo.desenho.ferro_desenho import Ferro, faixa_de


def _doc(faixa):
    f = Ferro(pontos=[(0.0, 0.0), (5.0, 0.0)], bitola=5.0, aco="60A", marca=2, faixa=faixa)
    return dd.DocumentoDesenho(objetos=[dd.ObjetoDesenho(1, ferro=f, id="F")])


def _nq(doc):
    fx = faixa_de(doc.objetos[0].ferro)
    return fx.quantidade, fx.espacamento


def test_espacamento_recalcula_a_quantidade():
    doc = _doc([(1.0, -1.0), (1.0, 1.0), 0.12, 18])
    cd.aplicar(doc, cd.espacamento_da_faixa(doc, "F", 0.10))
    assert _nq(doc) == (22, pytest.approx(0.10))
    doc = _doc([(1.0, 0.0), (1.0, 1.2), 0.20])
    cd.aplicar(doc, cd.espacamento_da_faixa(doc, "F", 0.15))
    assert _nq(doc) == (10, pytest.approx(0.15))


def test_quantidade_recalcula_o_espacamento_e_desfaz():
    doc = _doc([(1.0, -1.0), (1.0, 1.0), 0.12, 11])
    h = cd.HistoricoDocumento(doc)
    h.executar(cd.quantidade_da_faixa(doc, "F", 15))
    assert _nq(doc) == (15, pytest.approx(0.085))
    h.desfazer()
    assert _nq(doc) == (11, pytest.approx(0.12))
    with pytest.raises(cd.ComandoRecusado):
        cd.quantidade_da_faixa(doc, "F", 0)
    with pytest.raises(cd.ComandoRecusado):
        cd.espacamento_da_faixa(doc, "F", 0.0)
