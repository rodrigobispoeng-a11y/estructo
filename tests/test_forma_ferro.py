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


# --- dobra nova pela ponta, edição no desenho (Eng. Rodrigo, 22/11/2026 19h51 Cuiabá) ----------------------------------
# Oráculo à mão: o U acima (pernas 50,625, reta 191,25; C = 292,5 → 293). Dobra de 90° na ponta do fim, para dentro
# (180° = −x), com 20 cm por fora: a perna continua 50,625 por fora (o canto do eixo recua ø/2·tg 45° = 0,625 cm, eixo
# da perna 50 − 0,625 = 49,375 cm, y = 0,49375 m) e o trecho novo tem eixo 20 − 0,625 = 19,375 cm, saindo de
# x = 1,90 m para x = 1,70625 m. C = 292,5 + 20 = 312,5 → 313.
def test_dobra_nova_no_fim_mantem_a_perna_e_soma_o_trecho():
    g = ff.com_dobra(_u(), "fim", 180.0, 20.0)
    assert g.pontos[-2] == pytest.approx((1.9, 0.49375)) and g.pontos[-1] == pytest.approx((1.70625, 0.49375))
    assert [round(t.medida_cm, 3) for t in ff.trechos(g)] == [50.625, 191.25, 50.625, 20.0]
    assert fd.comprimento_cm(g) == 313


def test_dobra_nova_no_inicio_entra_como_primeiro_trecho():
    g = ff.com_dobra(_u(), "inicio", 0.0, 15.0)                  # para dentro do U, +x
    assert [round(t.medida_cm, 3) for t in ff.trechos(g)] == [15.0, 50.625, 191.25, 50.625]
    assert fd.comprimento_cm(g) == 308                           # 292,5 + 15 = 307,5 → 308


def test_dobra_recusada_na_direcao_da_barra_ou_no_gancho():
    with pytest.raises(ValueError):
        ff.com_dobra(_u(), "fim", 90.0, 20.0)                    # a perna já sobe: é o grip que estica
    with pytest.raises(ValueError):
        ff.com_dobra(_u(), "fim", 270.0, 20.0)                   # volta sobre a perna
    b = tf.reto(1.0, 10.0, "50A", 90, 90, 1)
    f = fd.Ferro(pontos=list(b.pontos), bitola=10.0, ganchos_no_eixo=True, pontas_gancho=[1, 1], marca=1)
    assert not ff.ponta_livre(f, "fim")
    with pytest.raises(ValueError):
        ff.com_dobra(f, "fim", 0.0, 20.0)


def test_comando_aplica_as_dobras_antes_das_medidas():
    o = dd.ObjetoDesenho(ferro=_u())
    doc = dd.DocumentoDesenho(objetos=[o])
    dif = cd.editar_forma_ferro(doc, o.id, dobras=[["fim", 180.0, 20.0]], medidas={3: 30.0}, marca=1)
    g = dif.alterados[0].depois.ferro
    assert [round(t.medida_cm, 3) for t in ff.trechos(g)][-1] == 30.0 and fd.comprimento_cm(g) == 323


def test_janela_cria_a_dobra_pelo_desenho_e_a_cota_edita_com_enter(qtbot):
    from PySide6.QtCore import QPointF, Qt
    from estructo_ui.janelas.forma_ferro import JanelaFormaFerro
    j = JanelaFormaFerro(_u())
    qtbot.addWidget(j)
    j.show()
    d = j.desenho
    ponta = d.tela((1.9, 0.5))
    perto = QPointF(ponta.x() - 60, ponta.y())                   # à esquerda da ponta do fim: dobra para −x
    assert d.dobra_no_cursor(perto) is None                      # 24/11/2026: só com «Criar dobra» ligado
    j.botao_dobra.setChecked(True)
    assert d.dobra_no_cursor(perto)[:2] == ("fim", 180.0)
    assert j.criar_dobra("fim", 180.0, 10.0)
    assert len(j.trechos) == 4 and j.campo_cota.isVisible()     # o campo abre sobre a cota nova
    assert not j.botao_dobra.isChecked() and d.dobra_no_cursor(perto) is None    # desliga depois da dobra
    assert j.campo_cota.text().strip() == "10,0"                 # o campo mostra a medida (24/11/2026)
    j.campo_cota.setValue(20.0)
    qtbot.keyClick(j.campo_cota, Qt.Key.Key_Return)             # Enter redesenha e não fecha a janela
    assert j.isVisible() and not j.campo_cota.isVisible()
    assert "C = 313 cm" in j.resumo.text()
    assert j.valores()["dobras"] == [["fim", 180.0, 10.0]] and j.valores()["medidas"] == {3: 20.0}
    j.desfazer_dobra()
    assert len(j.trechos) == 3 and "C = 293 cm" in j.resumo.text()


def test_janela_zoom_na_roda_e_enquadrar(qtbot):
    from estructo_ui.janelas.forma_ferro import JanelaFormaFerro
    j = JanelaFormaFerro(_u())
    qtbot.addWidget(j)
    j.show()
    d = j.desenho
    a = d.tela((0.0, 0.0))
    d.ampliar(2.0)
    b = d.tela((0.0, 0.0))
    assert d.zoom == 2.0 and (a.x(), a.y()) != (b.x(), b.y())
    d.botao_enquadrar.click()
    c = d.tela((0.0, 0.0))
    assert d.zoom == 1.0 and (c.x(), c.y()) == pytest.approx((a.x(), a.y()))
    assert d.botao_enquadrar.x() > d.width() / 2 and d.botao_enquadrar.y() < 20   # canto de cima à direita


# --- Hachura no editor como o retângulo (Eng. Rodrigo, 22/11/2026 19h55 Cuiabá) ----------------------------------------
def test_hachura_pelos_dois_cantos():
    from estructo.desenho import ferramentas_documento as fdoc
    doc = dd.DocumentoDesenho()
    h = fdoc.FERRAMENTAS["Hachura"]()
    assert h.clicar(doc, [], (0.3, 0.2)) is None
    dif = h.clicar(doc, [], (0.0, 0.0))                          # cantos em qualquer ordem: polígono anti-horário
    (o,) = [e.objeto for e in dif.criados]
    assert o.anotacao.tipo == "Hachura" and o.anotacao.padrao_hachura == "Diagonal"
    assert o.anotacao.pontos == [(0.0, 0.0), (0.3, 0.0), (0.3, 0.2), (0.0, 0.2)] and h.terminou
    h2 = fdoc.FERRAMENTAS["Hachura"]()
    h2.clicar(doc, [], (0.0, 0.0))
    with pytest.raises(cd.ComandoRecusado):
        h2.clicar(doc, [], (0.5, 0.0))                           # sem altura


def test_editor_tem_linha_retangulo_circulo_e_hachura(qtbot):
    from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto
    j = JanelaDocumentoProjeto(dd.DocumentoDesenho(tipo="armadura_fundacao", nome="S1"))
    qtbot.addWidget(j)
    assert {"Linha", "Retângulo", "Círculo", "Hachura"} <= set(j.botoes)
    j.botoes["Hachura"].click()
    j.vista.clicar_ponto((0.0, 0.0))
    j.vista.clicar_ponto((0.4, 0.3))
    assert [o.anotacao.tipo for o in j.documento().objetos] == ["Hachura"]


def test_estribo_da_viga_na_janela_com_os_ganchos_e_os_lados_do_croqui(qtbot):
    """Pedido do Eng. Rodrigo (22/11/2026 20h): a janela do estribo mostra o formato do croqui, com os ganchos, e as
    medidas dos lados (largura e altura). Caso à mão: viga 20 × 50, c = 3 cm → lados 14 × 44 (como no croqui)."""
    from estructo_ui.janelas.forma_ferro import JanelaFormaFerro, croqui_de_estribo, lados_do_croqui
    k = 2.0                                                    # ampliação do croqui (1:50 / 1:25)
    x0, y0, w, h, g, wg = 0.0, 0.0, 0.14 * k, 0.44 * k, 0.14 * 0.35 * k, 0.14 * k
    pts = [(x0 + g, y0 + h), (x0, y0 + h), (x0, y0), (x0 + w, y0), (x0 + w, y0 + h),
           (x0 + 0.065 * wg, y0 + h + 0.35 * wg), (x0 - 0.06 * wg, y0 + h + 0.02)]
    f = fd.Ferro(pontos=pts, bitola=5.0, aco="60A", marca=9, tipo="estribo", uso="estribo", comprimento_cm=129,
                 esquematico=True, ampliacao=k)
    assert croqui_de_estribo(f) and lados_do_croqui(f) == (14.0, 44.0)
    j = JanelaFormaFerro(f)
    qtbot.addWidget(j)
    assert [t[5] for t in j.desenho._cotas()] == ["44", "14"]
    assert j.trechos == {} and j.valores()["medidas"] == {}


# --- inserir ferro pela face (Eng. Rodrigo, 22/11/2026 19h30 Cuiabá) ----------------------------------------------------
# Oráculo à mão: viga 20 × 50 em elevação (m), faces y = 0 e y = 0,50, pilares em x = 0 e x = 3,00; c = 3 cm, estribo
# ø5 (0,5 cm), barra ø10: eixo a 3 + 0,5 + 0,5 = 4,0 cm da face. Clique perto da face de baixo em x = 1,0 → (1,0; 0,04);
# clique perto da face do pilar da direita, no alto → dobra em (2,96; 0,04) e o ponto (2,96; y do clique).
def _doc_viga():
    from estructo.desenho.detalhes_tipicos import Primitiva
    doc = dd.DocumentoDesenho(niveis=[dd.NivelDesenho(5, "Contorno, cotas e textos"), dd.NivelDesenho(6, "Ferros")])
    for a, b in (((0.0, 0.0), (3.0, 0.0)), ((0.0, 0.5), (3.0, 0.5)), ((0.0, -0.4), (0.0, 0.5)),
                 ((3.0, -0.4), (3.0, 0.5))):
        doc.objetos.append(dd.ObjetoDesenho(5, Primitiva("Linha", [a, b])))
    doc.aplicacao = {"insercao": {"cobrimento": 0.03, "estribo": 0.005}}
    return doc


def test_afastamento_da_face_e_a_linha_no_cobrimento():
    from estructo.desenho import insercao_face as ifc
    doc = _doc_viga()
    assert len(ifc.faces(doc)) == 4
    assert ifc.afastamento(doc, 10.0) == pytest.approx(0.04)
    seg = ifc.face_perto(ifc.faces(doc), (1.0, 0.02), 0.05)
    assert seg == ((0.0, 0.0), (3.0, 0.0))
    assert ifc.linha_da_face(seg, (1.0, 0.02), 0.04) == (pytest.approx((0.0, 0.04)), pytest.approx((3.0, 0.04)))


def test_ferro_pela_face_cria_a_dobra_no_encontro():
    from estructo.desenho import ferramentas_documento as fdoc
    doc = _doc_viga()
    t = fdoc.FERRAMENTAS["Ferro genérico"](nivel=6, bitola=10.0)
    t.preparar(doc)
    t.raio_face = 0.08
    prev = t.previa((1.0, 0.03))
    assert prev[0].pontos == [pytest.approx((0.0, 0.04)), pytest.approx((3.0, 0.04))]     # a linha pontilhada
    t.clicar(doc, [], (1.0, 0.03))
    t.clicar(doc, [], (2.95, 0.42))                             # perto da face do pilar, no alto
    assert t.pontos == [pytest.approx((1.0, 0.04)), pytest.approx((2.96, 0.04)), pytest.approx((2.96, 0.42))]
    t.desfazer_ponto()
    t.desfazer_ponto()                      # U tira o ponto e a dobra
    t.clicar(doc, [], (2.0, 0.035))         # ainda na face de baixo: alinhado, sai na conclusão
    t.clicar(doc, [], (2.95, 0.42))
    dif = t.concluir(doc)
    f = dif.criados[0].objeto.ferro
    assert f.pontos == [pytest.approx((1.0, 0.04)), pytest.approx((2.96, 0.04)), pytest.approx((2.96, 0.42))]


def test_raio_da_dobra_pelo_pino_minimo_da_norma(qtbot):
    """Pedido do Eng. Rodrigo (22/11/2026 20h02 e 20h05): o raio da dobra segue os limites da NBR 6118:2023 (9.4.2.3,
    Tabela 9.1, CA-50: pino 5φ para φ < 20 mm, 8φ para φ ≥ 20 mm), assumido no detalhamento, sem campo na janela. À
    mão: ø16 → pino 80 mm, raio no eixo 40 + 8 = 48 mm; ø20 → 160 mm, raio 80 + 10 = 90 mm."""
    from estructo.desenho import barra as br
    from estructo_ui.janelas.forma_ferro import JanelaFormaFerro
    f = _u()
    f.bitola = 16.0
    j = JanelaFormaFerro(f)
    qtbot.addWidget(j)
    j.show()
    assert not j.pino.isVisible() and "pino" not in j.valores()
    assert br.raio_eixo(fd.barra_de(j.atual)) == pytest.approx(0.048)
    j.bitola.setCurrentIndex(j.bitola.findData(20.0))
    assert br.raio_eixo(fd.barra_de(j.atual)) == pytest.approx(0.090) and "pino" not in j.valores()


def test_ferro_pela_face_ganha_a_copia_vinculada_cotada_embaixo():
    """A barra perto da face de baixo: a vista na elevação e a cópia cotada 2 cm de papel (1:50 → 1 m) abaixo da face de baixo,
    com as medidas dos trechos saídas do ferro. Só a cópia conta na tabela; mexer numa leva a outra.
    À mão: L de ø10 com eixo 1,96 m + 0,38 m (de 1,00 a 2,96 em y = 0,04 e de 0,04 a 0,42): medidas externas
    196 + 0,5 = 196,5 → «197» e 38 + 0,5 = 38,5 → «39» (meio cm para cima, D-139)."""
    from estructo.desenho import ferramentas_documento as fdoc
    from estructo.desenho import ferro_desenho as fdz
    from estructo.desenho import relacao_ferros as rf
    doc = _doc_viga()
    doc.escala = 50
    t = fdoc.FERRAMENTAS["Ferro genérico"](nivel=6, bitola=10.0)
    t.preparar(doc)
    t.raio_face = 0.08
    t.clicar(doc, [], (1.0, 0.03))
    t.clicar(doc, [], (2.95, 0.42))
    dif = t.concluir(doc)
    cd.aplicar(doc, dif)
    vista, copia = [o for o in doc.objetos if o.ferro is not None]
    assert vista.ferro.vinculo == copia.id and copia.ferro.cotas_trechos and vista.ferro.marca == copia.ferro.marca == 1
    # 1 m (2 cm de papel em 1:50) abaixo da face de baixo, em que a barra foi encostada
    assert max(y for _x, y in copia.ferro.pontos) == pytest.approx(-1.0)
    assert [i for i, _f in rf._ferros(doc)] == [copia.id]                              # só a cópia conta
    textos = [a.texto for a in fdz.representacao(copia.ferro, 50).textos]
    assert "197" in textos and "39" in textos
    # o grip na vista leva a cópia junto
    dif = cd.mover_vertice(doc, vista.id, 2, (2.96, 0.30))
    cd.aplicar(doc, dif)
    copia2 = next(o for o in doc.objetos if o.id == copia.id)
    assert copia2.ferro.pontos[2] == pytest.approx((2.96, 0.30 + (copia.ferro.pontos[0][1] - 0.04)))
    # um ferro igual inserido depois recebe a mesma marca; um diferente, a seguinte
    t2 = fdoc.FERRAMENTAS["Ferro reto"](nivel=6, bitola=12.5)
    cd.aplicar(doc, t2.clicar(doc, [], (0.0, 3.0)) or t2.clicar(doc, [], (1.0, 3.0)))
    assert [o.ferro.marca for o in doc.objetos if o.ferro is not None][-1] == 2
