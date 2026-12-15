"""D-2313 (15/12/2026): o RELGER do TQS dá um negativo por lado do apoio (o momento do eixo efetivo de cada lado); o
Estructo dimensiona um só por apoio, com o maior. O comparador põe o negativo do Estructo contra o maior dos dois lados
do RELGER (obra-padrão, Piso 2, V4 no P10: TQS 5,21 à esquerda e 7,00 à direita; Estructo 6,87 nos dois)."""
from __future__ import annotations

from types import SimpleNamespace as NS

from estructo.tqs import comparar_vigas as cv


def test_maior_dos_dois_lados():
    esq, dir_ = NS(as_=5.21), NS(as_=7.00)
    assert cv._maior_as(esq, dir_) is dir_
    assert cv._maior_as(dir_, esq) is dir_


def test_um_lado_so():
    so = NS(as_=2.84)
    assert cv._maior_as(so, None) is so
    assert cv._maior_as(None, so) is so
    assert cv._maior_as(None, None) is None


def test_ligado_por_padrao():
    assert cv.NEGATIVO_MAIOR_LADO is True
