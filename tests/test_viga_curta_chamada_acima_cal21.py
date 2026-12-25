"""CAL.21 (24/12/2026): viga de menos de 1 m (V117, V129 e V137 da OBRA-2). A chamada da barra de cima, mais larga que a
barra, caía sobre as pernas e a medida dos ganchos; agora vai para cima do valor do trecho reto, em duas linhas.

Oráculo à mão (cm de papel, texto de 0,2 e 1 mm entre os textos), a partir da barra: valor de 0,1 a 0,3; «C=…» de 0,4 a 0,6;
«2 N1 ø 8» de 0,7 a 0,9. Entre a barra curta de dentro e a de fora com gancho de 20 cm (0,4 no papel a 1:50):
0,9 + 0,1 + 0,4 = 1,4."""
from __future__ import annotations

import pytest

from estructo.aplicacoes import viga_desenho as vd
from estructo.desenho import colisao_textos as ct
from estructo.desenho import fonte_romans as fr
from estructo.vigas import armacao as am
from tests.test_viga_curta_valor_de_cima_cal19 import _filas


def _textos(doc, trecho):
    return [o.anotacao for o in doc.objetos if o.anotacao is not None and trecho in (o.anotacao.texto or "")]


def test_chamada_acima_do_valor_sem_tocar_o_gancho():
    doc, passo, curta = _filas(0.6)
    assert passo == pytest.approx(1.4, abs=1e-9)
    m = vd.E / 100.0                                     # cm de papel → m do documento
    reto = _textos(doc, str(round(curta.reto)))[0].pontos[0][1]
    comprimentos = sorted(t.pontos[0][1] for t in _textos(doc, f"C={curta.comprimento}"))
    assert any(y - reto == pytest.approx(0.3 * m, abs=1e-6) for y in comprimentos)
    de_cima = [c for c in ct.colisoes(doc, largura=fr.largura_do_texto) if "«20»" in c or "«25»" in c or "C=" in c]
    assert de_cima == []


def test_barra_mais_longa_que_a_chamada_continua_com_ela_embaixo():
    doc, _passo, curta = _filas(5.0)
    m = vd.E / 100.0
    reto = _textos(doc, str(round(curta.reto)))[0].pontos[0][1]
    # valor a 0,1 acima da barra e «C=…» a 0,65 abaixo dela
    assert any(t.pontos[0][1] - reto == pytest.approx(-0.75 * m, abs=1e-6) for t in _textos(doc, f"C={curta.comprimento}"))
    assert curta.face == am.SUPERIOR
