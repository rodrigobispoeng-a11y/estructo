"""Janela «Editar ferro» do duplo clique (Eng. Rodrigo, 22/11/2026): forma real, medidas dos trechos, bitola em lista.

Oráculos à mão (sem o código):
- U de sapata com eixo 0,50 / 1,90 / 0,50 m e ø12,5: medida externa de cada trecho = eixo + ø/2 por ponta dobrada a
  90° (ø/2·tg 45°): pernas 50 + 0,625 = 50,625 cm; reta 190 + 2·0,625 = 191,25 cm; soma = 292,5 cm = Σ eixo
  (290) + 2·ø (2,5), o comprimento pelas medidas externas (D-139) → C = 293 (meio cm para cima);
- trocar para ø16 mantendo as medidas externas (o cobrimento não muda): o eixo da reta encolhe 2·(1,6 − 1,25)/2 =
  0,35 cm e cada perna 0,175 cm; C = 50,625·2 + 191,25 = 292,5 → 293;
- perna editada para 40 cm: o eixo da perna vira 40 − 0,625 = 39,375 cm e a ponta solta desce; C = 40 + 191,25 +
  50,625 = 281,875 → 282;
- barra reta de 1,00 m com ganchos de 90° (ø10, CA-50, pino 5ø = 50 mm, raio no eixo 3,0 cm): ponta mínima 8ø = 8 cm
  (NBR 6118:2023, 9.4.2.3), trecho do gancho no eixo = r + 8ø = 11 cm, medida externa 11 + 0,5 = 11,5 cm. Com ø12,5
  (pino 62,5 mm, r = 3,75 cm, 8ø = 10 cm): 13,75 + 0,625 = 14,375 cm;
- estribo 30 × 50 externo de ø8 trocado para ø10: os lados continuam 30 e 50 cm por fora (o eixo entra 1 mm de cada
  lado) e o C é o do estribo 30 × 50 de ø10 desenhado do zero.
"""
from __future__ import annotations

import pytest

from estructo.desenho import comandos_documento as cd
from estructo.desenho import documento as dd
from estructo.desenho import ferro_desenho as fd
from estructo.desenho import forma_ferro as ff
from estructo.desenho import tipos_ferro as tf


def _u():
    return fd.Ferro(pontos=[(0.0, 0.5), (0.0, 0.0), (1.9, 0.0), (1.9, 0.5)], bitola=12.5, marca=1)


def test_medidas_externas_dos_trechos():
    ts = ff.trechos(_u())
    assert [round(t.medida_cm, 3) for t in ts] == [50.625, 191.25, 50.625]
    assert [t.angulo_fim for t in ts] == [pytest.approx(90.0), pytest.approx(90.0), None]
    assert sum(t.medida_cm for t in ts) == pytest.approx(292.5) and fd.comprimento_cm(_u()) == 293


def test_bitola_nova_mantem_as_medidas_externas():
    g = ff.com_barra(_u(), 16.0)
    assert [round(t.medida_cm, 3) for t in ff.trechos(g)] == [50.625, 191.25, 50.625]
    assert g.pontos[2][0] - g.pontos[1][0] == pytest.approx(1.9 - 0.0035)
    assert g.pino is None and fd.comprimento_cm(g) == 293 and not fd.validar_ferro(g)


def test_perna_editada_desce_a_ponta_solta():
    g = ff.com_medidas(_u(), {0: 40.0})
    assert [round(t.medida_cm, 3) for t in ff.trechos(g)] == [40.0, 191.25, 50.625]
    assert g.pontos[1:] == _u().pontos[1:] and g.pontos[0][1] == pytest.approx(0.39375)
    assert fd.comprimento_cm(g) == 282


def test_gancho_refeito_pela_norma():
    r = tf.reto(1.0, 10.0, "50A", 90, 90)
    f = fd.Ferro(pontos=list(r.pontos), bitola=10.0, ganchos_no_eixo=True, pontas_gancho=[1, 1])
    t = ff.trechos(f)
    assert t[0].gancho and t[2].gancho and not t[1].gancho
    assert t[0].medida_cm == pytest.approx(11.5)
    g = ff.com_barra(f, 12.5)
    assert ff.trechos(g)[0].medida_cm == pytest.approx(14.375) and ff.trechos(g)[1].medida_cm == pytest.approx(101.0)
    with pytest.raises(ValueError, match="gancho"):
        ff.com_medidas(f, {0: 20.0})


def test_estribo_mantem_os_lados_externos():
    b8 = tf.estribo_retangular(0.30, 0.50, 8.0, "50A", 135)
    f = fd.Ferro(pontos=list(b8.pontos), bitola=8.0, uso="estribo", ganchos_no_eixo=True, pontas_gancho=[1, 1],
                 tipo="estribo")
    g = ff.com_barra(f, 10.0)
    b10 = tf.estribo_retangular(0.30, 0.50, 10.0, "50A", 135)
    novo = fd.Ferro(pontos=list(b10.pontos), bitola=10.0, uso="estribo", ganchos_no_eixo=True, pontas_gancho=[1, 1])
    assert fd.comprimento_cm(g) == fd.comprimento_cm(novo)
    assert [round(t.medida_cm, 2) for t in ff.trechos(g)][2:4] == [50.0, 30.0]
    assert not fd.validar_ferro(g)


def test_comando_com_desfazer_e_c_declarado():
    f = _u()
    f.comprimento_cm = 300                                       # convenção própria da aplicação
    o = dd.ObjetoDesenho(ferro=f)
    doc = dd.DocumentoDesenho(objetos=[o])
    dif = cd.editar_forma_ferro(doc, o.id, bitola=16.0, medidas={0: 40.0}, marca=3)
    (alt,) = dif.alterados
    g = alt.depois.ferro
    assert (g.bitola, g.marca) == (16.0, 3)
    assert g.comprimento_cm == 300 - (293 - 282)                 # o declarado acompanha a mudança medida
    with pytest.raises(cd.ComandoRecusado):
        cd.editar_forma_ferro(doc, o.id, cor=2)


def test_janela_mostra_a_forma_e_devolve_os_campos(qtbot):
    from estructo_ui.janelas.forma_ferro import JanelaFormaFerro
    j = JanelaFormaFerro(_u())
    qtbot.addWidget(j)
    assert [j.trechos[i].value() for i in range(3)] == [pytest.approx(50.6), pytest.approx(191.2, abs=0.06),
                                                        pytest.approx(50.6)]
    j.bitola.setCurrentIndex(j.bitola.findData(16.0))
    j.trechos[0].setValue(40.0)
    assert "C = 282 cm" in j.resumo.text() and j.desenho.titulo == "N1 ø 16 C=282"
    assert j.valores() == {"bitola": 16.0, "aco": "50A", "medidas": {0: 40.0}, "marca": 1, }
    j.trechos[1].setValue(0.5)                                   # menor que as dobras: recusa e OK desliga
    assert j.erro.text() and not j.botoes.button(j.botoes.StandardButton.Ok).isEnabled()


def test_duplo_clique_no_ferro_do_editor_abre_a_janela(qtbot):
    from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto
    o = dd.ObjetoDesenho(ferro=_u())
    doc = dd.DocumentoDesenho(tipo="armadura_fundacao", nome="S1", objetos=[o])
    j = JanelaDocumentoProjeto(doc)
    qtbot.addWidget(j)
    vistos = []
    j.perguntar_forma_ferro = lambda f: vistos.append(f.marca) or {"bitola": 16.0, "aco": "50A", "medidas": {},
                                                                     "marca": 1}
    j.vista.ferroDuploClique.emit(o.id)
    assert vistos == [1] and j.documento().objetos[0].ferro.bitola == 16.0
    assert j.vista.desfazer() and j.documento().objetos[0].ferro.bitola == 12.5


# --- grips alinhados (Eng. Rodrigo, 22/11/2026 19h45 Cuiabá) ---------------------------------------------------------

def _mover(f, k, ponto):
    o = dd.ObjetoDesenho(ferro=f)
    doc = dd.DocumentoDesenho(objetos=[o])
    cd.aplicar(doc, cd.mover_vertice(doc, o.id, k, ponto, alinhado=True))
    return doc.objetos[0].ferro.pontos


def test_grip_de_barra_reta_estica_no_alinhamento():
    f = fd.Ferro(pontos=[(0.0, 0.0), (1.0, 0.0)], bitola=10.0)
    assert _mover(f, 1, (1.5, 0.3)) == [(0.0, 0.0), (1.5, 0.0)]          # a componente fora do eixo some
    assert _mover(f, 0, (0.2, -0.4)) == [(0.2, 0.0), (1.0, 0.0)]


def test_grip_na_ponta_da_perna_do_u_estica_as_duas():
    assert _mover(_u(), 0, (0.1, 0.6)) == [(0.0, 0.6), (0.0, 0.0), (1.9, 0.0), (1.9, 0.6)]


def test_grip_no_canto_do_u_alonga_o_u():
    pts = _mover(_u(), 1, (-0.2, 0.05))
    assert pts == [(-0.2, 0.5), (-0.2, 0.0), (1.9, 0.0), (1.9, 0.5)]
    pts = _mover(_u(), 2, (2.0, -0.1))
    assert pts == [(0.0, 0.5), (0.0, 0.0), (2.0, 0.0), (2.0, 0.5)]


def test_grip_da_perna_do_l_estica_so_ela():
    f = fd.Ferro(pontos=[(0.0, 0.5), (0.0, 0.0), (1.9, 0.0)], bitola=10.0)
    assert _mover(f, 0, (0.3, 0.7)) == [(0.0, 0.7), (0.0, 0.0), (1.9, 0.0)]
    assert _mover(f, 2, (2.2, 0.3)) == [(0.0, 0.5), (0.0, 0.0), (2.2, 0.0)]


def test_grip_alinhado_leva_o_gancho_junto():
    r = tf.reto(1.0, 10.0, "50A", 90, 90)
    f = fd.Ferro(pontos=list(r.pontos), bitola=10.0, ganchos_no_eixo=True, pontas_gancho=[1, 1])
    pts = _mover(f, 3, (r.pontos[3][0] + 0.2, r.pontos[3][1] + 0.5))     # a ponta do gancho do fim
    assert pts[2][0] == pytest.approx(1.2) and pts[2][1] == pytest.approx(0.0)
    assert pts[3][0] - pts[2][0] == pytest.approx(r.pontos[3][0] - r.pontos[2][0])
    assert pts[:2] == [tuple(p) for p in r.pontos[:2]]
