"""Pedido do Eng. Rodrigo (27/11/2026 12h26): «Adicionar um ferro deve criar a descrição na hora» e «O mesmo vale para
estribos». No formato do TQS (viga, pilar) o ferro não escreve a própria chamada (ela vem como texto solto do
detalhe), e as ferramentas criavam a barra muda. Oráculo à mão, ø 10 CA-50, escala 1:25:
- ferro reto de (0; 0) a (2; 0): «1 N1 ø 10 C=200» (2,00 m);
- estribo 20 × 50 cm: chamada «1 N1 ø 10 C=…» ABAIXO do croqui (fora dele, não cruza as pernas) e só as duas medidas
  externas, 20 e 50, como o croqui do detalhe do pilar (lado comprido e lado curto), sem as dos ganchos;
- grampo: a chamada;
- estribo circular: a chamada, sem as medidas dos pedacinhos do círculo."""
from __future__ import annotations

import pytest

from estructo.desenho import comandos_documento as cd
from estructo.desenho import documento as dd
from estructo.desenho import ferramentas_ferro as ff
from estructo.desenho import ferro_desenho as fdz


def _doc(tipo: str = "") -> dd.DocumentoDesenho:
    doc = dd.DocumentoDesenho(objetos=[], niveis=[dd.NivelDesenho(220, "Armaduras")])
    doc.escala = 25
    doc.aplicacao = {"formato": "tqs"}
    if tipo:
        doc.tipo = tipo
    assert fdz.formato_dos_ferros(doc) == fdz.FORMATO_TQS
    return doc


def _criar(doc, nome, pontos):
    t = ff.FERRAMENTAS_FERRO[nome](nivel=220)
    dif = None
    for p in pontos:
        dif = t.clicar(doc, [], p)
    assert dif is not None
    cd.aplicar(doc, dif)
    return doc.objetos[-1].ferro


def _textos(doc, f):
    return [t.texto for t in fdz.representacao(f, doc.escala, fdz.FORMATO_TQS).textos]


@pytest.mark.parametrize("tipo", ["", "armadura_pilar"])
def test_ferro_reto_nasce_com_a_chamada(tipo):
    doc = _doc(tipo)
    f = _criar(doc, "Ferro reto", [(0.0, 0.0), (2.0, 0.0)])
    assert _textos(doc, f) == ["1 N1 ø 10 C=200"]


@pytest.mark.parametrize("tipo", ["", "armadura_pilar"])
def test_estribo_nasce_com_a_chamada_abaixo_e_as_duas_medidas(tipo):
    doc = _doc(tipo)
    f = _criar(doc, "Estribo", [(0.0, 1.0), (0.2, 1.5)])
    rep = fdz.representacao(f, doc.escala, fdz.FORMATO_TQS)
    textos = [t.texto for t in rep.textos]
    chamada = [t for t in rep.textos if t.texto.startswith("1 N1 ø 10 C=")]
    assert len(chamada) == 1
    assert sorted(t for t in textos if t.isdigit()) == ["20", "50"]
    assert len(textos) == 3
    y_min = min(y for _x, y in f.pontos)
    assert chamada[0].pontos[0][1] < y_min          # embaixo do croqui, fora dele


def test_grampo_nasce_com_a_chamada():
    doc = _doc()
    f = _criar(doc, "Grampo", [(0.0, 2.0), (0.3, 2.0)])
    assert any(t.startswith("1 N1 ø 10 C=") for t in _textos(doc, f))


def test_estribo_circular_nasce_so_com_a_chamada():
    doc = _doc("armadura_pilar")
    f = _criar(doc, "Estribo circular", [(1.0, 1.0), (1.15, 1.0)])
    textos = _textos(doc, f)
    assert len(textos) == 1 and textos[0].startswith("1 N1 ø 10 C=")
