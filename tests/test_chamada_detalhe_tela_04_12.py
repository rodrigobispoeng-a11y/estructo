"""Chamada de detalhe no editor da folha (pedido do Eng. Rodrigo de 04/12/2026): botão «Chamada de detalhe» (ou o menu
do botão direito na vista), dois cliques nos cantos da região dentro do desenho; o ampliado entra na mesma folha e
fica selecionado; Esc cancela. No editor do ampliado, o original fica no fundo e dá snap.

Posições à mão: a vista de L1 (4 × 2 m a 1:50) em (100, 300) mm ocupa (100, 300)–(180, 340); os cliques em (120, 310)
e (140, 320) mm marcam a região (1,0; 0,5)–(2,0; 1,0) m (10 mm × 50 = 0,5 m).
"""
from __future__ import annotations

import pytest
from PySide6.QtCore import QPointF, Qt

from estructo.desenho import chamada_detalhe as ch
from estructo.desenho import folha as fl
from tests.test_chamada_detalhe_04_12 import _projeto


@pytest.fixture
def aba(qtbot):
    from estructo_ui.folha.vista_folha import AbaFolha
    projeto, ed, hist, doc, v = _projeto()
    a = AbaFolha(projeto, ed, ed.folhas[0].id, hist.executar)
    qtbot.addWidget(a)
    a.resize(1200, 800)
    a.show()
    a.avisos_dados = []
    a.vista.avisar = a.avisos_dados.append
    a.descricoes = []                                   # respostas da caixa «Descrição do detalhe» (vazio = "")
    a.vista.pedir_descricao = lambda atual: a.descricoes.pop(0) if a.descricoes else ""
    a.hist, a.ed, a.doc, a.v = hist, ed, doc, v
    a.vista.redesenhar()
    return a


def test_botao_dois_cliques_cria_e_seleciona(aba):
    vista = aba.vista
    vista.selecionar_vista(aba.v.id)
    aba.botao_chamada.click()
    assert vista.em_chamada() and aba.dica.isVisible()
    vista.clique_chamada(QPointF(120.0, 310.0))
    vista.esticar_chamada(QPointF(135.0, 318.0))
    assert vista.clique_chamada(QPointF(140.0, 320.0))
    assert not vista.em_chamada() and not aba.dica.isVisible()
    amp = aba.ed.documentos[-1]
    assert ch.regiao(amp) == pytest.approx((1.0, 0.5, 2.0, 1.0))
    nova = aba.ed.vistas_folha[-1]
    assert vista.selecionada == nova.id and nova.escala == 25
    assert aba.escala.currentText() == "25"
    # a escala pela barra refaz o título
    assert aba.trocar_escala("20")
    amp = next(d for d in aba.ed.documentos if d.id == amp.id)
    assert any(o.anotacao is not None and o.anotacao.texto == "1:20" for o in amp.objetos)


def test_menu_esc_e_recusa(aba):
    vista = aba.vista
    menu = vista.menu_da_vista(QPointF(110.0, 305.0))
    assert "Criar chamada de detalhe" in [a.text() for a in menu.actions()]
    next(a for a in menu.actions() if a.text() == "Criar chamada de detalhe").trigger()
    assert vista.em_chamada()
    vista.clique_chamada(QPointF(120.0, 310.0))
    vista.redesenhar()                                  # o retângulo da chamada sobrevive ao redesenho
    vista.cancelar_chamada()
    assert not vista.em_chamada() and len(aba.ed.documentos) == 1
    # região pequena: aviso, nada criado
    vista.comecar_chamada(aba.v.id)
    vista.clique_chamada(QPointF(120.0, 310.0))
    assert not vista.clique_chamada(QPointF(121.0, 311.0))
    assert aba.avisos_dados and "pequena" in aba.avisos_dados[-1] and len(aba.ed.documentos) == 1
    # o ampliado não leva chamada de si mesmo
    vista.comecar_chamada(aba.v.id)
    vista.clique_chamada(QPointF(120.0, 310.0))
    vista.clique_chamada(QPointF(140.0, 320.0))
    va = aba.ed.vistas_folha[-1]
    assert not vista.aceita_chamada(va.id)
    caixa = fl.caixa_no_papel(va, aba.ed.documentos[-1])
    menu = vista.menu_da_vista(QPointF((caixa[0] + caixa[2]) / 2, (caixa[1] + caixa[3]) / 2))
    assert "Criar chamada de detalhe" not in [a.text() for a in menu.actions()]


def test_editor_do_ampliado_mostra_o_original_e_da_snap(aba, qtbot):
    from estructo_ui.desenho2d.documento_vista import VistaDocumento
    aba.hist.executar(ch.criar_chamada(aba.ed, aba.v.id, (1.0, 0.5, 2.0, 1.0)))
    amp = aba.ed.documentos[-1]
    v = VistaDocumento(amp)
    qtbot.addWidget(v)
    v.edificio_perspectiva = aba.ed
    v.redesenhar()
    assert v._itens_fundo and v._snaps_do_fundo
    refs = v.referencias_perto((1.5, 0.75))           # sobre a diagonal (0,0)–(4,2) do original
    segs = [tuple(tuple(round(float(c), 6) for c in p) for p in s) for s in refs.segmentos]
    assert ((0.0, 0.0), (4.0, 2.0)) in segs


def test_descricao_na_criacao_e_no_menu(aba):
    """«DET. A - [DESCRIÇÃO]»: a descrição é pedida ao criar (Cancelar desiste) e editada pelo menu da vista."""
    vista = aba.vista
    aba.descricoes = [None]                             # Cancelar: nada criado
    vista.comecar_chamada(aba.v.id)
    vista.clique_chamada(QPointF(120.0, 310.0))
    assert not vista.clique_chamada(QPointF(140.0, 320.0)) and len(aba.ed.documentos) == 1
    aba.descricoes = ["pilar p6"]
    vista.comecar_chamada(aba.v.id)
    vista.clique_chamada(QPointF(120.0, 310.0))
    assert vista.clique_chamada(QPointF(140.0, 320.0))
    amp, va = aba.ed.documentos[-1], aba.ed.vistas_folha[-1]
    textos = [o.anotacao.texto for o in amp.objetos if o.anotacao is not None]
    assert "DET. A - PILAR P6" in textos
    caixa = fl.caixa_no_papel(va, amp)
    menu = vista.menu_da_vista(QPointF((caixa[0] + caixa[2]) / 2, (caixa[1] + caixa[3]) / 2))
    aba.descricoes = ["encontro V3 x V7"]
    next(a for a in menu.actions() if a.text().startswith("Editar descrição")).trigger()
    amp = next(d for d in aba.ed.documentos if d.id == amp.id)
    textos = [o.anotacao.texto for o in amp.objetos if o.anotacao is not None]
    assert "DET. A - ENCONTRO V3 X V7" in textos and "DET. A - PILAR P6" not in textos


def test_editor_do_ampliado_mostra_a_linha_de_interrupcao(aba, qtbot):
    """CD.3 (05/12/2026; fila do HANDOFF: «hoje o editor mostra o limite reto»): o editor do ampliado troca o
    retângulo do limite pela linha de interrupção da folha. Região (1,5; 0,5)–(2,5; 1,0) m a 1:25 (oráculo à mão de
    `test_ampliado_com_linha_de_interrupcao_cinza`): a diagonal y = x/2 cruza o lado esquerdo em y = 0,75 m e o de cima
    em x = 2,0 m; zigue-zague de 4 × 2,5 mm de papel = 0,1 × 0,0625 m; no lado esquerdo os pontos (1,5; 0,8),
    (1,4375; 0,7667), (1,5625; 0,7333), (1,5; 0,7) m e no de cima (2,05; 1,0) e (1,95; 1,0) m: 12 vértices."""
    from ezdxf.colors import aci2rgb

    from estructo_ui.desenho2d.documento_vista import VistaDocumento
    aba.hist.executar(ch.criar_chamada(aba.ed, aba.v.id, (1.5, 0.5, 2.5, 1.0)))
    amp = aba.ed.documentos[-1]
    v = VistaDocumento(amp)
    qtbot.addWidget(v)
    v.edificio_perspectiva = aba.ed
    v.redesenhar()
    limite = ch.id_do_limite(amp)
    assert limite and limite not in v.itens                 # o retângulo reto não aparece
    item = v._item_interrupcao
    assert item is not None and item.scene() is v.cena
    caminho = item.path()
    pts = [(caminho.elementAt(i).x, caminho.elementAt(i).y) for i in range(caminho.elementCount())]
    assert len({(round(x, 9), round(y, 9)) for x, y in pts}) == 12
    for p in [(1.5, 0.8), (1.4375, 0.75 + 0.05 / 3), (1.5625, 0.75 - 0.05 / 3), (1.5, 0.7), (2.05, 1.0), (1.95, 1.0)]:
        assert any(q == pytest.approx(p) for q in pts), p
    assert item.pen().color().getRgb()[:3] == aci2rgb(ch.COR_RUPTURA)       # cinza médio, como na folha
    assert item.acceptedMouseButtons() == Qt.MouseButton.NoButton
    # igual ao contorno que a folha desenha
    from estructo.desenho import saida_folha as sf
    dxf = sf.dxf_da_vista(amp, edificio=aba.ed)
    cinza = next(e for e in dxf.modelspace() if e.dxftype() == "LWPOLYLINE" and e.dxf.color == ch.COR_RUPTURA)
    folha = [(x / 1000.0, y / 1000.0) for x, y in cinza.get_points("xy")]
    assert all(any(q == pytest.approx(p) for q in pts) for p in folha)
    # nível do limite desligado: a linha some junto
    next(n for n in amp.niveis if n.numero == ch.NIVEL_LIMITE).visivel = False
    v.redesenhar()
    assert v._item_interrupcao is None
    # sem o original no projeto: volta o retângulo do limite (a folha também o mantém)
    next(n for n in amp.niveis if n.numero == ch.NIVEL_LIMITE).visivel = True
    v.edificio_perspectiva = type("E", (), {"documentos": [amp]})()
    v.redesenhar()
    assert limite in v.itens and v._item_interrupcao is None
