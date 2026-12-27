"""MET.32: a janela «Posição do perfil», na janela principal e na vista de trabalho."""
from __future__ import annotations

import math

import pytest
from PySide6.QtCore import QPoint, Qt

from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm
from estructo.modelo import posicao_perfis as pp
from estructo_ui.janelas.croqui_perfil_metalico import contornos
from estructo_ui.janelas.posicao_perfis import JanelaPosicao
from tests.test_barras_no_portico_met20c2 import _barra
from tests.test_vistas_de_trabalho_met20c import W, _galpao

H, B = 0.310, 0.165


@pytest.fixture
def janela(qtbot):
    p, e = _galpao()
    a, b = (_barra(e, (0.0, y, 2.0), (6.0, y, 2.0)) for y in (0.0, 5.0))
    h = cm.Historico(p)

    def executor(dif) -> bool:
        h.executar(dif)
        return True
    j = JanelaPosicao(e, [a.id], executor)
    qtbot.addWidget(j)
    j.show()
    return j, e, a, b, h


def _digitar(campo, texto: str) -> None:
    campo.editor.setText(texto)
    campo.editor.textEdited.emit(texto)
    campo.editor.editingFinished.emit()


def test_clique_na_figura_poe_o_perfil_no_lugar(janela, qtbot):
    j, _e, a, _b, h = janela
    j.figura.grab()
    onde = j.figura.alvo(bm.DIREITA, bm.ABAIXO)
    qtbot.mouseClick(j.figura, Qt.MouseButton.LeftButton, pos=QPoint(round(onde.x()), round(onde.y())))
    assert (a.pos_plano, a.pos_altura) == ("Direita", "Abaixo") and j.lugar.text() == "Perfil à direita e abaixo da linha"
    h.desfazer()
    j.recarregar()
    assert j.lugar.text() == "Perfil no meio da linha"


def test_campos_giro_e_setas(janela):
    j, _e, a, _b, _h = janela
    _digitar(j.campos["desloc_lateral"], "25")
    _digitar(j.campos["ponta_fim"], "-100")
    assert (a.desloc_lateral, a.ponta_fim) == (0.025, -0.1)
    j.giros[0].click()
    assert a.angulo == pytest.approx(math.pi / 2)
    j.passo.definir_valor(5.0)
    j.setas["esquerda"].click()
    j.setas["cima"].click()
    assert (a.desloc_lateral, a.desloc_altura) == pytest.approx((0.020, 0.005))
    j.botao_restaurar.click()
    assert bm.posicao_de(a) == ()


def test_o_que_cada_peca_aceita(janela):
    j, e, a, b, _h = janela
    j.definir_selecao([e.pavimentos[1].vigas[0].id])
    assert not j.campos["ponta_fim"].isEnabled() and not j.giros[0].isEnabled() and j.setas["cima"].isEnabled()
    j.definir_selecao([e.pilares[0].id])
    assert len(j.figura.lugares()) == 5 and not j.setas["cima"].isEnabled() and j.giros[0].isEnabled()
    a.desloc_altura = 0.05
    j.definir_selecao([a.id, b.id])
    assert j.campos["desloc_altura"].editor.placeholderText() == "(vários)" and j.titulo.text() == "2 peças"
    j.aplicar(pos_altura="Acima")
    assert a.pos_altura == b.pos_altura == "Acima" and (a.desloc_altura, b.desloc_altura) == (0.05, 0.0)
    j.definir_selecao([])
    assert not j.figura.isEnabled()


def test_encostar_pelo_clique_na_peca_de_apoio(janela, qtbot):
    j, e, a, _b, _h = janela
    voltou = []
    j.selecionar = voltou.append
    j.lado.definir_valor(pp.A_DIREITA)
    j.botao_apoio.click()
    j.definir_selecao([e.pilares[0].id])
    assert a.pos_plano == "Direita" and a.desloc_lateral > 0.1 and not j.esperando
    qtbot.waitUntil(lambda: voltou == [frozenset({a.id})])
    j.lado.definir_valor(pp.EM_CIMA)
    j.botao_apoio.click()
    j.definir_selecao([a.id, e.pilares[0].id])
    assert "corre na direção" in j.aviso.text()


def test_encostar_a_viga_do_pavimento_pela_janela(janela):
    j, e, a, _b, _h = janela
    v = e.pavimentos[1].vigas[0]
    j.definir_selecao([e.pilares[0].id])
    assert not j.grupo_encostar.isVisible()
    j.definir_selecao([v.id])
    assert j.grupo_encostar.isVisible() and j.grupo_encostar.isEnabled()
    j.lado.definir_valor(pp.A_ESQUERDA)
    j.botao_apoio.click()
    j.definir_selecao([e.pilares[0].id])
    assert v.alinhamento == "Face inferior" and v.excentricidade > 0.1 and j.lugar.text().startswith("Perfil à esquerda")


def test_figura_desenha_a_secao_no_lugar(janela):
    """O retângulo que envolve a figura é o do perfil: no canto direito de baixo, de 0 a B e de −H a 0; girado, de 0 a H e de −B a 0."""
    _j, _e, a, _b, _h = janela
    a.pos_plano, a.pos_altura = "Direita", "Abaixo"
    for giro, (x, y) in ((0.0, (B, H)), (math.pi / 2, (H, B))):
        a.angulo = giro
        q, _meias, _centro = pp.secao_no_quadro("BarraMetalica", a, contornos(W)[0])
        assert (min(p[0] for p in q), max(p[0] for p in q)) == pytest.approx((0.0, x), abs=1e-9)
        assert (min(p[1] for p in q), max(p[1] for p in q)) == pytest.approx((-y, 0.0), abs=1e-9)


def test_janela_principal_e_vista_de_trabalho(qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    p, _e = _galpao()
    _barra(_e, (0.0, 0.0, 2.0), (6.0, 0.0, 2.0))
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.definir_projeto(p)
    e = j.projeto.edificios[0]
    b = e.barras_metalicas[0]
    janela = j.posicionar_perfis()
    j._selecionar_do_3d(frozenset({b.id}))
    assert janela.titulo.text().startswith(b.nome)
    assert janela.aplicar(pos_altura="Acima") and b.pos_altura == "Acima"
    j.desfazer_modelo()
    assert b.pos_altura == "Meio" and janela.lugar.text() == "Perfil no meio da linha"
    janela.close()
    assert j.janela_posicao is None
    vista = j.abrir_vista_de_trabalho()
    outra = vista.abrir_posicao()
    vista._peca_clicada(b.id, False)
    assert outra.aplicar(pos_plano="Direita") and b.pos_plano == "Direita"
    outra.close()
    vista.close()


def test_painel_propriedades_muda_a_posicao():
    from estructo_ui.janelas import elementos as je
    p, e = _galpao()
    b = _barra(e, (0.0, 0.0, 2.0), (6.0, 0.0, 2.0))
    o = je.AtributosBarraMetalica(b, e)
    assert {"pos_plano", "ponta_inicio"} <= {q.chave for q in je.descricao_barra_metalica(e, [o]).propriedades}
    assert o.get("ponta_inicio") == 0.0
    cm.Historico(p).executar(o.comando(e, [o], {"pos_plano": "Direita", "ponta_inicio": -0.2}))
    assert b.pos_plano == "Direita" and b.ponta_inicio == -0.2 and o.get("comprimento").startswith("5,8")
