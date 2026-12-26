"""IU.F120 (15/12/2026): os traços Romans de um texto ficam guardados fora do item, pelo texto, pela fonte e pelo
centrar; um item novo com o mesmo texto usa os mesmos polígonos. Oráculo: os traços calculados direto pela fonte
(`fonte_romans.tracos_do_texto`, sem guarda), ponto a ponto, e a guarda limpa refaz o mesmo."""
from __future__ import annotations

from PySide6.QtGui import QFont

from estructo.desenho.fonte_romans import NOME_NA_TELA, tracos_do_texto
from estructo_ui.desenho2d import texto_romans as tr


def _item(texto: str, tamanho: float = 2.5, centrar: bool = False):
    item = tr.TextoCad(texto)
    fonte = QFont(NOME_NA_TELA)
    fonte.setPointSizeF(tamanho)
    item.setFont(fonte)
    item.centrar_linhas = centrar
    return item


def _pontos(polis) -> list:
    return [[(round(p.x(), 9), round(p.y(), 9)) for p in pl] for pl in polis]


def test_item_novo_com_o_mesmo_texto_usa_os_tracos_guardados(qtbot):
    tr._TRACOS.clear()
    a, b = _item("V403 20x60"), _item("V403 20x60")
    pa, pb = a._da_pintura(), b._da_pintura()
    assert pa[3] is pb[3]                               # os mesmos polígonos, sem refazer
    cap, base, _alt = a._medidas()
    polis, _larg = tracos_do_texto("V403 20x60", cap)   # oráculo: direto da fonte, sem guarda
    esperado = [[(round(x, 9), round(base - y, 9)) for x, y in pl] for pl in polis if len(pl) >= 2]
    assert _pontos(pa[3]) == esperado


def test_fonte_texto_ou_centrar_diferentes_nao_se_misturam(qtbot):
    tr._TRACOS.clear()
    base = _item("L12\nh=12")._da_pintura()[3]
    assert _item("L12\nh=12", centrar=True)._da_pintura()[3] is not base
    assert _item("L12\nh=12", tamanho=3.5)._da_pintura()[3] is not base
    assert _item("L13\nh=12")._da_pintura()[3] is not base
    tr._TRACOS.clear()
    assert _pontos(_item("L12\nh=12")._da_pintura()[3]) == _pontos(base)


def test_setText_refaz_pelo_texto_novo(qtbot):
    a = _item("P1")
    antes = _pontos(a._da_pintura()[3])
    a.setText("P2")
    assert _pontos(a._da_pintura()[3]) != antes
    a.setText("P1")
    assert _pontos(a._da_pintura()[3]) == antes
