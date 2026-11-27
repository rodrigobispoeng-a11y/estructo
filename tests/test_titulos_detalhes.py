"""Título de todo detalhe de armadura com 4 mm (Eng. Rodrigo, 27/11/2026: «adote como padrão para todo detalhe de
armadura»). Oráculo: 4 mm no papel; viga e pilar em cm (0,4), punção em múltiplos de t = 2 mm (2·t)."""
import pytest

from estructo.desenho.titulos import TITULO_DETALHE_MM


def test_ponto_unico_com_4_mm():
    assert TITULO_DETALHE_MM == 4.0


def test_todos_os_detalhadores_usam_o_ponto_unico():
    from estructo.aplicacoes import (bloco_desenho, cortina_desenho, escada_desenho, laje_desenho, pilar_desenho,
                                     pilar_detalhe, sapata_desenho, viga_desenho)
    assert viga_desenho.T_TITULO * 10.0 == pytest.approx(4.0)
    assert pilar_detalhe.T_TITULO * 10.0 == pytest.approx(4.0)
    assert sapata_desenho.NOME_MM == bloco_desenho.NOME_MM == escada_desenho.NOME_MM == 4.0
    assert laje_desenho.TITULO_MM == pilar_desenho.TITULO_MM == cortina_desenho.TITULO_DETALHE_MM == 4.0


def _alturas(doc, comeco):
    return [o.anotacao.altura_texto for o in doc.objetos
            if o.anotacao is not None and (o.anotacao.texto or "").startswith(comeco)]


def test_muro_e_puncao_com_titulo_de_4_mm():
    from estructo.puncao.calcpunc import detalhamento as dpu
    import inspect
    fonte = inspect.getsource(dpu._titulo)
    assert "TITULO_DETALHE_MM / 2.0 * t" in fonte          # 4 mm com t = 2 mm
    from estructo.aplicacoes import alavanca_desenho, muro_desenho
    for m in (muro_desenho, alavanca_desenho):
        assert "altura_mm=TITULO_DETALHE_MM" in inspect.getsource(m)
