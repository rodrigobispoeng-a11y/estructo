"""Grips de ajuste nas tags e cotas do Detalhe BIM (Eng. Rodrigo, 05/12/2026: «É possível editar a posição dessas
tags?» → «Sim, faça grips de ajuste»). Oráculos (geometria à mão):

- a tag escolhida tem dois grips, na tela da ponta (âncora) e do texto (posição); arrastar o da ponta para o pixel
  de um ponto P do modelo leva a âncora a P (no vazio, no plano da tela que passa pela âncora: a projeção de volta dá
  o mesmo pixel) e o texto não sai do lugar;
- a cota de (0,0,0) a (0,0,3) com a linha afastada 1 m em x tem três grips: a, b e o meio da linha (1, 0, 1,5);
  arrastar o meio da linha para o pixel de (2, 0, 1,5) faz a linha de cota passar por esse pixel (a linha só corre
  perpendicular a a→b, como no 3º clique da cota), sem mudar a e b, e a medida continua «300»;
  arrastar o grip b sobre a face da peça no ponto (0, 0, 2) mede «200» com a linha ainda em x = 1;
- Ctrl+Z volta um passo de cada vez (arrasto, inserção); Delete apaga a escolhida; Esc solta.
"""
from __future__ import annotations

import pytest


@pytest.fixture
def modelo(qtbot):
    from estructo.modelo import arquivo
    from estructo_ui.vista3d.janela import JanelaVista3D
    projeto = arquivo.abrir("exemplos/Edificio-exemplo-3D" + arquivo.EXTENSAO)
    j = JanelaVista3D(projeto.edificios[0])
    qtbot.addWidget(j)
    j.resize(1200, 800)
    j.show()
    j.vista.desenhar_agora()
    ed = j.editor_bim
    ed.botao_travar.setChecked(True)
    # sem superfície sob o cursor: os pontos ficam no plano da tela (a conta do oráculo)
    j.vista.renderer.ponto_na_superficie = lambda x, y: None
    return j


def _px(j, p):
    return j.vista.renderer.ponto_na_tela(p)


def _arrastar(ed, de, para):
    ed.apertou(*de)
    ed.moveu(*para)
    ed.soltou()


def test_tag_ponta_e_texto(modelo):
    ed = modelo.editor_bim
    t = ed.inserir_tag(("P1", (0.0, 0.0, 3.0), "P1"), 200, 200, texto="PILAR P1")
    ed.escolher(("tag", 0))
    nomes = [n for n, _p in ed.camada.grips()]
    assert nomes == ["ponta", "texto"]
    ponta = _px(modelo, t.ancora)
    destino = _px(modelo, (0.0, 0.0, 1.0))
    _arrastar(ed, ponta, destino)
    nova = ed.tags[0]
    assert _px(modelo, nova.ancora) == pytest.approx(destino, abs=0.5) and nova.posicao == t.posicao
    assert ed.desfazer() and ed.tags[0].ancora == t.ancora
    # o texto também: pelo grip ou pelo próprio texto
    texto = _px(modelo, t.posicao)
    _arrastar(ed, texto, (texto[0] + 40, texto[1] - 30))
    assert _px(modelo, ed.tags[0].posicao) == pytest.approx((texto[0] + 40, texto[1] - 30), abs=0.5)
    assert ed.tags[0].ancora == t.ancora


def test_cota_linha_e_pontos(modelo):
    ed = modelo.editor_bim
    c = ed.inserir_cota((0.0, 0.0, 0.0), (0.0, 0.0, 3.0), (1.0, 0.0, 0.0))
    assert c.deslocamento == pytest.approx((1.0, 0.0, 0.0))
    meio = _px(modelo, (1.0, 0.0, 1.5))
    ed.apertou(*meio)                                          # clique na linha escolhe a cota
    ed.soltou()
    assert ed.camada.escolha == ("cota", 0) and [n for n, _p in ed.camada.grips()] == ["a", "b", "linha"]
    alvo = _px(modelo, (2.0, 0.0, 1.5))
    _arrastar(ed, meio, alvo)
    nova = ed.cotas[0]
    (x0, y0), (x1, y1) = (_px(modelo, q) for q in nova.linha)
    dist = abs((x1 - x0) * (y0 - alvo[1]) - (x0 - alvo[0]) * (y1 - y0)) / ((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5
    assert dist < 0.5 and nova.texto == "300"
    assert nova.deslocamento[2] == pytest.approx(0.0, abs=1e-9) and nova.a == c.a and nova.b == c.b
    ed.desfazer()
    ed.escolher(("cota", 0))
    modelo.vista.renderer.ponto_na_superficie = lambda x, y: ((0.0, 0.0, 2.0), "P1")      # a face sob o cursor
    _arrastar(ed, _px(modelo, (0.0, 0.0, 3.0)), _px(modelo, (0.0, 0.0, 2.0)))
    nova = ed.cotas[0]
    assert nova.b == pytest.approx((0.0, 0.0, 2.0), abs=1e-6) and nova.texto == "200"
    assert nova.deslocamento == pytest.approx((1.0, 0.0, 0.0), abs=1e-6)


def test_delete_esc_e_ctrl_z(modelo):
    ed = modelo.editor_bim
    ed.inserir_tag(("P1", (0.0, 0.0, 3.0), "P1"), 200, 200, texto="A")
    ed.inserir_cota((0.0, 0.0, 0.0), (0.0, 0.0, 3.0), (1.0, 0.0, 0.0))
    assert ed.atalhos["desfazer"].isEnabled() and not ed.atalhos["apagar"].isEnabled()
    ed.escolher(("cota", 0))
    assert ed.atalhos["apagar"].isEnabled() and ed.atalhos["soltar"].isEnabled()
    ed.atalhos["soltar"].activated.emit()
    assert ed.camada.escolha is None and not ed.atalhos["apagar"].isEnabled()
    ed.escolher(("tag", 0))
    ed.atalhos["apagar"].activated.emit()
    assert ed.tags == [] and len(ed.cotas) == 1
    ed.atalhos["desfazer"].activated.emit()
    assert [t.texto for t in ed.tags] == ["A"]
    ed.desfazer()
    ed.desfazer()
    assert ed.tags == [] and ed.cotas == [] and not ed.desfazer()
    ed.botao_travar.setChecked(False)                          # destravada: os atalhos desligam
    assert not any(a.isEnabled() for a in ed.atalhos.values())
