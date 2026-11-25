"""Pedidos de 25/11/2026 na folha aberta pela lista de emissão: Pan com a roda pressionada e dois cliques na roda
enquadram a folha (como no editor de armaduras), «Sair e salvar», Delete na folha, menu do botão direito (Excluir,
Abrir no editor, Mover, Copiar), «Redistribuir» e a seção transversal com as barras em corte por cima da hachura.

Oráculos (cálculo manual):
- Pan: arrastar 50 px para a direita e 20 px para baixo leva o centro da vista −50/k em x e −20/k em y (k = px/mm,
  y do papel para cima), a mesma conta de `VistaDesenho2D.arrastar`.
- Enquadrar: folha A1 841 × 594 mm num viewport L × A px com margem de 8 %: k = min(L/841, A/594) × 0,84 e o centro
  em (420,5; 297).
- Redistribuir: a montagem põe S1, S2, S10 em (35, 554), (95, 554), (155, 554) (teste da P.7c, documentos de
  2 × 1 m a 1:50 = 40 × 20 mm com 20 mm de espaçamento); sem a S2, a S10 volta ao segundo lugar, (95, 554).
- Mover/Copiar: ponto base (45, 574) e clique em (145, 524): deslocamento (100, −50); S1 em (35, 554) vai a
  (135, 504); a cópia fica em (135, 504) e a original não sai do lugar.
"""
from __future__ import annotations

import pytest
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QMouseEvent

from estructo.desenho import folha as fl
from tests.test_folha_p7a import _doc
from tests.test_folha_p7c import _montar


@pytest.fixture
def aba(qtbot):
    from estructo_ui.folha.vista_folha import AbaFolha
    projeto, ed, folha, hist, s1, executar = _montar()
    a = AbaFolha(projeto, ed, folha.id, executar)
    qtbot.addWidget(a)
    a.resize(1200, 800)
    a.show()
    qtbot.waitExposed(a)
    a.hist, a.s1, a.ed = hist, s1, ed
    return a


def test_pan_com_a_roda_pressionada(aba):
    vista, canvas = aba.vista, aba.vista.canvas
    vista.enquadrar()
    k = vista.escala()
    cx, cy = vista._centro()
    canvas.comecar_arrasto(QPointF(100, 100))
    canvas.continuar_arrasto(QPointF(150, 120))       # antes: o arrasto da vista escondia o Pan (TypeError)
    canvas.terminar_arrasto()
    assert vista._centro() == pytest.approx((cx - 50 / k, cy + 20 / k), abs=2.0 / k)   # centerOn arredonda ao pixel
    assert vista.escala() == pytest.approx(k)


def test_dois_cliques_na_roda_enquadram_a_folha(aba):
    vista, canvas = aba.vista, aba.vista.canvas
    vista.zoom_em(QPointF(10, 10), 5.0)
    evento = QMouseEvent(QEvent.Type.MouseButtonDblClick, QPointF(300, 300), QPointF(300, 300),
                         Qt.MouseButton.MiddleButton, Qt.MouseButton.MiddleButton, Qt.KeyboardModifier.NoModifier)
    canvas.mouseDoubleClickEvent(evento)
    vp = canvas.viewport().rect()
    p = vista.papel()
    assert vista.escala() == pytest.approx(min(vp.width() / p.largura, vp.height() / p.altura) * 0.84)
    assert vista._centro() == pytest.approx((p.largura / 2, p.altura / 2), abs=1.0)


def test_redistribuir_depois_de_apagar(aba):
    for nome in ("S2", "S10"):
        aba.hist.executar(fl.documento_no_projeto(aba.ed, _doc(nome)))
    aba.vista.redesenhar()
    assert aba.montar_automaticamente()
    nomes = {d.id: d.nome for d in aba.ed.documentos}
    s2 = next(v for v in aba.vista.vistas() if nomes[v.documento_id] == "S2")
    aba.vista.selecionar_vista(s2.id)
    assert aba.vista.apagar_selecionada()
    assert aba.redistribuir_folha()
    assert {nomes[v.documento_id]: v.posicao for v in aba.vista.vistas()} == {
        "S1": pytest.approx((35.0, 554.0)), "S10": pytest.approx((95.0, 554.0))}
    assert not aba.redistribuir_folha() and "Nada a redistribuir" in aba.avisos.text()
    aba.hist.desfazer()                               # um Ctrl+Z desfaz a redistribuição toda
    aba.vista.redesenhar()
    assert {nomes[v.documento_id]: v.posicao for v in aba.vista.vistas()}["S10"] == pytest.approx((155.0, 554.0))


def test_menu_do_botao_direito(aba, qtbot):
    vista = aba.vista
    assert aba.inserir_documento()
    vista.selecionar_vista("")
    assert vista.menu_da_vista(QPointF(400.0, 300.0)) is None          # fora das vistas, sem menu
    menu = vista.menu_da_vista(QPointF(45.0, 574.0))
    v = vista.vistas()[0]
    assert vista.selecionada == v.id
    acoes = {a.text(): a for a in menu.actions() if a.text()}
    assert list(acoes) == ["Abrir no editor", "Mover", "Copiar", "Excluir"]
    with qtbot.waitSignal(vista.abrirDocumento) as sinal:
        acoes["Abrir no editor"].trigger()
    assert sinal.args == [aba.s1.id]
    # Mover: segue o cursor e o clique coloca
    acoes["Mover"].trigger()
    assert vista.movendo()
    vista.seguir(QPointF(100.0, 550.0))
    assert vista.colocar(QPointF(145.0, 524.0)) and not vista.movendo()
    assert vista.vistas()[0].posicao == pytest.approx((135.0, 504.0))
    # Copiar: a original fica, a cópia entra deslocada e escolhida
    vista.menu_da_vista(QPointF(145.0, 524.0)).actions()[3].trigger()     # Copiar
    assert vista.colocar(QPointF(245.0, 524.0))
    posicoes = sorted(x.posicao for x in vista.vistas())
    assert posicoes == [pytest.approx((135.0, 504.0)), pytest.approx((235.0, 504.0))]
    assert vista.selecionada == vista.vistas()[-1].id
    # Esc cancela o movimento sem mexer
    vista.comecar_movimento(vista.selecionada, QPointF(245.0, 524.0))
    vista.cancelar_movimento()
    assert sorted(x.posicao for x in vista.vistas())[1] == pytest.approx((235.0, 504.0))
    # Excluir
    menu = vista.menu_da_vista(QPointF(245.0, 524.0))
    next(a for a in menu.actions() if a.text() == "Excluir").trigger()
    assert len(vista.vistas()) == 1


def test_delete_e_sair_e_salvar_na_janela(qtbot, tmp_path, monkeypatch):
    from estructo.modelo import Obra, Projeto, adicionar_edificio
    from estructo.modelo.emissao import Folha
    from estructo_ui.folha.vista_folha import AbaFolha
    from estructo_ui.janela_principal import JanelaPrincipal
    from tests.test_elementos_fisicos import _edificio
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.show()
    projeto = Projeto(obra=Obra("X", autores=["A"]))
    ed = adicionar_edificio(projeto, _edificio())
    ed.folhas.append(Folha("Fundações", "Armação de fundações", "A1"))
    ed.documentos.append(_doc("S1"))
    j.definir_projeto(projeto)
    aba = j.abrir_folha(ed.id, ed.folhas[0].id)
    assert isinstance(aba, AbaFolha) and aba.botao_sair.isVisibleTo(aba)
    assert aba.inserir_documento() and len(ed.vistas_folha) == 1
    assert j.apagar_selecao() and ed.vistas_folha == []                # Delete com o detalhe escolhido
    j.pilha_desfazer.undo()
    assert len(ed.vistas_folha) == 1
    j.caminho_projeto = str(tmp_path / "p.estr")
    assert aba.sair_e_salvar()
    assert (tmp_path / "p.estr").exists()
    assert all(not isinstance(j.abas_centrais.widget(i), AbaFolha) for i in range(j.abas_centrais.count()))


def test_secao_com_hachura_cheia_mostra_as_barras(qtbot, monkeypatch):
    """A seção da viga: SOLID cheio na HACHURA (primeiro no DXF) e a barra (CIRCLE + SOLID) por cima. O centro da
    barra tem de sair escuro, e não na cor clara da hachura (pedido de 25/11/2026)."""
    import ezdxf
    from PySide6.QtCore import QRectF
    from PySide6.QtGui import QColor, QImage, QPainter
    from PySide6.QtWidgets import QGraphicsScene

    from estructo_ui.folha import desenho_vista as dv
    dxf = ezdxf.new()
    msp = dxf.modelspace()
    msp.add_solid([(0, 0), (200, 0), (0, 400), (200, 400)], dxfattribs={"layer": "HACHURA"})
    msp.add_solid([(90, 90), (110, 90), (90, 110), (110, 110)], dxfattribs={"layer": "LINHACOTA"})
    msp.add_circle((100, 100), 10, dxfattribs={"layer": "LINHACOTA"})
    monkeypatch.setattr(dv, "dxf_da_vista", lambda doc, criterios=None: dxf)
    grupo = dv.grupo_do_documento(object())
    cena = QGraphicsScene()
    cena.addItem(grupo)
    imagem = QImage(200, 400, QImage.Format.Format_RGB32)
    imagem.fill(QColor("white"))
    pintor = QPainter(imagem)
    cena.render(pintor, QRectF(0, 0, 200, 400), QRectF(0, 0, 200, 400))
    pintor.end()
    # a cena do grupo tem y para baixo: (100, 100) do DXF cai no pixel (100, 100) de cima, invertido pelo backend
    escuros = [imagem.pixelColor(x, y).lightness() < 80 for x in (100,) for y in (100, 300)]
    assert any(escuros), "a barra ficou embaixo da hachura"
    assert imagem.pixelColor(100, 200).lightness() > 200               # a hachura em si continua clara
