"""MET.20t: o chumbador contra as barras da estaca que sobem no bloco (D-3755). Oráculos à mão: chumbador de 1" (raio 12,7 mm) e barra de 12,5 com as
nervuras (1,15 × 12,5 / 2 = 7,19 mm): os eixos precisam de 19,89 mm. Os chumbadores ficam em x = ±150 e entram 460 mm no bloco de 80 cm: de z = 340 a 800."""
import math

import pytest

from estructo.aplicacoes import detalhar
from estructo.colisao import chumbadores as ch
from estructo.fundacoes.blocos.contrato import Estaca
from estructo.modelo import pecas_soldadas as ps
from tests.test_chumbador_e_armadura_met20m import LIMITE, _placa
from tests.test_placa_na_prancha_met20l import com_placas


def _falta(r_bar, sobe=50.0, placa=None, **estaca):
    """`r_bar` e `sobe` em cm, como no detalhe da estaca."""
    return ch.na_estaca([placa or _placa()], 0.8, Estaca("E1", **{"x": 0.0, "y": 0.0, "diametro": 0.4, **estaca}), {"arranque": sobe, "r_bar": r_bar, "phi_l": 12.5})


def test_haste_contra_o_circulo_das_barras():
    """Barras a 140 mm do eixo da estaca: 10 mm do chumbador, faltam 9,89, por dentro ou por fora do círculo. A 130 ou 170, passa."""
    assert _falta(14.0) == pytest.approx(LIMITE - 10.0) and _falta(16.0) == pytest.approx(LIMITE - 10.0)
    assert _falta(13.0) == 0 and _falta(17.0) == 0
    # a estaca 50 mm para o lado: os chumbadores ficam a 100 e a 200 do eixo dela
    assert _falta(15.0, x=0.05) == 0 and _falta(19.5, x=0.05) == pytest.approx(LIMITE - 5.0)


def test_so_a_altura_em_que_as_barras_chegam():
    """A ponta do chumbador está a 340 mm do fundo: a barra que sobe 32 cm não chega nela, e a que sobe 34 chega."""
    assert _falta(15.0, sobe=32.0) == 0 and _falta(15.0, sobe=34.0) == pytest.approx(LIMITE)


def test_a_chapa_da_ponta_atravessa_o_circulo():
    """Chapa de 101,6 mm: vai de x = 99,2 a 200,8 e pega o círculo de 110, a 40 mm da haste."""
    assert _falta(11.0) == 0
    assert _falta(11.0, placa=_placa(ps.COM_PLACA)) >= 1000 * 1.15 * 0.0125 / 2
    assert _falta(8.0, placa=_placa(ps.COM_PLACA)) == 0


def test_gancho_em_j():
    """Raio de 76,2: a volta traz a outra perna para 150 − 152,4 = −2,4, e o gancho atravessa qualquer círculo de até 150 + 19,89."""
    p = _placa(ps.GANCHO, 0.0762)
    assert _falta(8.0) == 0 and _falta(8.0, placa=p) == pytest.approx(LIMITE, abs=1.0)
    assert _falta(17.1, placa=p) == 0                             # as cordas do arco contam 0,5 mm a mais


def test_estaca_inclinada():
    """10° para +x, com a cabeça no fundo: para cima o eixo anda para −x. Na perpendicular ao eixo, o chumbador de +150 está a 150·cos 10° + z·sen 10°: 206,8 mm na ponta
    (z = 340) e 234,5 onde as barras acabam (500). O de −150, a 88,7 e 60,9. Com a cabeça 100 mm acima do fundo, 17,4 a menos. Para −x, trocam."""
    d = lambda z, x=150.0: abs(x * math.cos(math.radians(10.0)) + z * math.sin(math.radians(10.0)))  # noqa: E731
    assert (d(340.0), d(500.0), d(340.0, -150.0), d(500.0, -150.0)) == pytest.approx((206.8, 234.5, 88.7, 60.9), abs=0.1)
    assert _falta(22.0) == 0 and _falta(22.0, inclinacao=10.0) == pytest.approx(LIMITE) == pytest.approx(_falta(22.0, inclinacao=10.0, azimute=180.0))
    assert _falta(15.0) == pytest.approx(LIMITE) and _falta(15.0, inclinacao=10.0) == 0
    assert _falta(19.7, inclinacao=10.0) == pytest.approx(LIMITE - (d(340.0) - 197.0), abs=1e-6)
    com_cabeca = ch.na_estaca([_placa()], 0.8, Estaca("E1", 0.0, 0.0, 0.4, inclinacao=10.0), {"arranque": 50.0, "r_bar": 18.0, "phi_l": 12.5}, 0.1)
    assert com_cabeca == pytest.approx(LIMITE - (d(240.0) - 180.0), abs=1e-6)
    # inclinada para +y, os dois se afastam do eixo na mesma medida: √(150² + (340·sen 10°)²) = 161,2
    assert _falta(15.0, inclinacao=10.0, azimute=90.0) == pytest.approx(LIMITE - (math.hypot(150.0, 340 * math.sin(math.radians(10.0))) - 150.0), abs=1e-6)


def _avisos(g, com_estacas=True):
    docs, _avisos_do_detalhe = detalhar._blocos(g.projeto, g.e)
    g.e.documentos = [d for d in docs if com_estacas or d.aplicacao.get("tipo") != "estaca"]
    return [a for a in ch.avisos_da_central(g.projeto, g.e) if "que sobem no bloco" in a.mensagem]


def test_a_central_diz_qual_estaca():
    """Bloco de uma estaca com chumbadores em J a 160 × 140 mm do centro, 213 mm na diagonal: o gancho volta para o meio e cruza o círculo das barras, de 142 mm. Os
    retos passam por fora. Nos outros blocos as estacas estão longe da placa."""
    g = com_placas()
    b1 = next(b for b in g.e.pavimentos[0].blocos if len(b.estacas) == 1)
    a, = _avisos(g)
    assert (a.codigo, a.elemento_id) == ("CHB-01", b1.id) and "da estaca E1 " in a.mensagem and a.mensagem.startswith("B1: ")
    # as seis barras de 12,5 a 142,45 do eixo, 40ø = 500 no bloco
    assert "círculo de 285 mm de diâmetro e até 500 mm do fundo dele" in a.mensagem and "afastar até" not in a.mensagem
    assert not _avisos(g, com_estacas=False)
    assert not _avisos(com_placas(chumbador=ps.QUIMICO))
