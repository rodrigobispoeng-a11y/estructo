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
    a.vista.confirmar_exclusao = lambda _texto: True
    a.hist, a.s1, a.ed, a.projeto_teste = hist, s1, ed, projeto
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
    k = vista.escala()                                 # centerOn arredonda ao pixel (no Windows, ~0,7 px)
    assert vista._centro() == pytest.approx((p.largura / 2, p.altura / 2), abs=2.0 / k)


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
    # 04/12/2026: o desenho de armadura aceita a chamada de detalhe ampliado
    assert list(acoes) == ["Abrir no editor", "Criar chamada de detalhe", "Mover", "Copiar", "Excluir"]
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
    vista.menu_da_vista(QPointF(145.0, 524.0)).actions()[5].trigger()     # Copiar (após a chamada de detalhe e o separador)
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
    aba.vista.confirmar_exclusao = lambda _texto: True
    assert aba.inserir_documento() and len(ed.vistas_folha) == 1
    assert j.apagar_selecao() and ed.vistas_folha == []                # Delete com o detalhe escolhido
    j.pilha_desfazer.undo()
    assert len(ed.vistas_folha) == 1
    j.caminho_projeto = str(tmp_path / "p.estr")
    aba.perguntar_sair = lambda: "salvar"           # 26/11/2026: «Sair» pergunta; Salvar grava e deixa aguardando
    assert aba.sair_e_salvar()
    assert (tmp_path / "p.estr").exists() and ed.folhas[0].status == "Aguardando emissão"
    assert all(not isinstance(j.abas_centrais.widget(i), AbaFolha) for i in range(j.abas_centrais.count()))


def _janela_com_folha(qtbot, tmp_path):
    from estructo.modelo import Obra, Projeto, adicionar_edificio
    from estructo.modelo.emissao import Folha
    from estructo_ui.janela_principal import JanelaPrincipal
    from tests.test_elementos_fisicos import _edificio
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.show()
    projeto = Projeto(obra=Obra("X", autores=["A"]))
    ed = adicionar_edificio(projeto, _edificio())
    ed.folhas.append(Folha("Fundações", "Armação de fundações", "A1"))
    ed.documentos.append(_doc("S1"))
    ed.documentos.append(_doc("S2"))
    j.definir_projeto(projeto)
    j.caminho_projeto = str(tmp_path / "p.estr")
    return j, ed


def test_sair_unico_pergunta_salvar_ou_descartar(qtbot, tmp_path):
    """Pedido de 26/11/2026 22h56 Cuiabá: «Salvar folha» e «Sair e salvar» viraram um botão só, «Sair», que pergunta
    se salva ou descarta. Descartar desfaz o que a folha fez e fecha sem gravar; Cancelar fica; sem nada a salvar,
    fecha sem perguntar. O X da aba faz o mesmo."""
    from estructo_ui.folha.vista_folha import AbaFolha
    j, ed = _janela_com_folha(qtbot, tmp_path)
    aba = j.abrir_folha(ed.id, ed.folhas[0].id)
    assert aba.botao_sair.text() == "Sair" and not aba.botao_salvar.isVisibleTo(aba)
    perguntas = []
    aba.perguntar_sair = lambda: perguntas.append(1) or "cancelar"
    assert aba.sair_e_salvar() and not perguntas                     # nada feito: fecha direto
    aba = j.abrir_folha(ed.id, ed.folhas[0].id)
    respostas = iter(["cancelar", "descartar"])
    aba.perguntar_sair = lambda: next(respostas)
    for doc in ed.documentos:
        aba.documentos.setCurrentIndex(aba.documentos.findData(doc.id))
        assert aba.inserir_documento()
    assert len(ed.vistas_folha) == 2 and aba.alteracoes_feitas() == 2
    assert not aba.sair_e_salvar() and len(ed.vistas_folha) == 2      # Cancelar: a folha fica aberta
    assert j.abas_centrais.indexOf(aba) > 0
    j.fechar_editor(j.abas_centrais.indexOf(aba))                    # o X da aba: Descartar
    assert ed.vistas_folha == [] and ed.folhas[0].status == "Em edição"
    assert not (tmp_path / "p.estr").exists()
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


# --- alinhamento ao mover e detalhe típico (pedidos de 25/11/2026, 23h27 Cuiabá) ----------------------------------
def test_alinhar_bordas_e_centros():
    """Cálculo manual. Vizinho V = (100, 3, 150, 23) mm; tolerância 5 mm.
    - R = (0, 0, 40, 20), à esquerda de V: base 0 contra base 3 (3 mm), centro 10 contra 13 (3), topo 20 contra 23
      (3); vale o primeiro par mais próximo, base com base: dy = +3; em x nenhum par a 5 mm (0/20/40 contra
      100/125/150): dx = 0. Guia horizontal em y = 3, de x = 0 a 150.
    - R = (98, 40, 138, 60), acima de V: esquerda 98 contra 100 (2 mm): dx = +2; guia vertical em x = 100, de y = 3
      a 60. Em y nada a 5 mm (40/50/60 contra 3/13/23).
    - Longe de tudo (dx, dy) = (0, 0) e nenhuma guia."""
    viz = [(100.0, 3.0, 150.0, 23.0)]
    a = fl.alinhar((0.0, 0.0, 40.0, 20.0), viz, 5.0)
    assert (a.dx, a.dy) == pytest.approx((0.0, 3.0)) and a.guias == [pytest.approx((0.0, 3.0, 150.0, 3.0))]
    b = fl.alinhar((98.0, 40.0, 138.0, 60.0), viz, 5.0)
    assert (b.dx, b.dy) == pytest.approx((2.0, 0.0)) and b.guias == [pytest.approx((100.0, 3.0, 100.0, 60.0))]
    c = fl.alinhar((300.0, 300.0, 340.0, 320.0), viz, 5.0)
    assert (c.dx, c.dy, c.guias) == (0.0, 0.0, [])


def test_arrastar_encosta_no_alinhamento_e_mostra_a_guia(aba):
    """S1 (40 × 20 mm) em (35, 554) e S2 inserida à direita em (95, 554). Arrastar S2 3 mm para baixo e 100 mm para
    baixo... só 3 mm: base 551 contra 554 da S1 (3 mm, dentro dos 8 px da tela) volta a 554; ao soltar fica em
    (95, 554) com a guia sumindo."""
    vista = aba.vista
    aba.hist.executar(fl.documento_no_projeto(aba.ed, _doc("S2")))
    aba._atualizar()
    assert aba.montar_automaticamente()
    nomes = {d.id: d.nome for d in aba.ed.documentos}
    s2 = next(v for v in vista.vistas() if nomes[v.documento_id] == "S2")
    assert s2.posicao == pytest.approx((95.0, 554.0))
    vista.enquadrar()
    tol = 8.0 / vista.escala()
    assert tol > 3.0                                   # a tela da folha A1 inteira: 8 px valem mais de 3 mm
    vista.pressionar(QPointF(105.0, 564.0), QPointF(100, 100))
    vista.arrastar_vista(QPointF(135.0, 561.0), QPointF(160, 106))     # 30 mm à direita, 3 mm para baixo
    assert vista.guias()                                               # linha auxiliar na tela
    vista.soltar(QPointF(135.0, 561.0))
    s2 = next(v for v in vista.vistas() if v.id == s2.id)
    assert s2.posicao[1] == pytest.approx(554.0) and not vista.guias()


def test_adicionar_detalhe_tipico_no_pe_da_folha(aba):
    """Detalhe típico de 2 × 1 m a 1:20 = 100 × 50 mm. Folha A1 de armação sem área reservada aos típicos: moldura
    (25, 10, 831, 584), afastamento 10 mm; o primeiro lugar de baixo para cima, da esquerda para a direita, é
    (35, 20), longe do carimbo (canto direito). Entra como vista comum (um documento novo do projeto, tipo
    detalhe_tipico), escolhida; um Ctrl+Z tira a vista e o documento."""
    from estructo.desenho import detalhes_tipicos as dt
    tipico = dt.DetalheTipico(nome="Gancho típico", escala=20,
                              primitivas=[dt.Primitiva("Linha", [(0.0, 0.0), (2.0, 1.0)])])
    p = fl.papel_da_folha(aba.vista.folha, aba.vista.criterios)
    assert "detalhes_tipicos" not in (p.reservas or {}) and p.moldura == (25.0, 10.0, 831.0, 584.0)
    n_docs = len(aba.ed.documentos)
    assert aba.adicionar_detalhe_tipico(tipico)
    doc = aba.ed.documentos[-1]
    assert doc.tipo == "detalhe_tipico" and doc.nome == "Gancho típico" and doc.id != tipico.id
    v = next(x for x in aba.vista.vistas() if x.documento_id == doc.id)
    caixa = fl.caixa_no_papel(v, doc)
    assert caixa == pytest.approx((35.0, 20.0, 135.0, 70.0)) and aba.vista.selecionada == v.id
    assert aba.adicionar_detalhe_tipico(tipico)                       # o mesmo detalhe de novo: outra cópia
    assert len(aba.ed.documentos) == n_docs + 2
    aba.hist.desfazer()
    aba.hist.desfazer()
    assert len(aba.ed.documentos) == n_docs and not any(x.documento_id == doc.id for x in aba.ed.vistas_folha)


def test_detalhe_tipico_na_area_reservada():
    """Com a área reservada aos típicos no pé (critério ligado), ele entra no canto dela: (x0 + 10, y0 + 10)."""
    import dataclasses

    from estructo.desenho import detalhes_tipicos as dt
    from estructo.modelo.pranchas import CriteriosPranchas
    projeto, ed, folha, hist, s1, executar = _montar()
    c = dataclasses.replace(CriteriosPranchas(), reservar_detalhes_tipicos=True,
                            altura_detalhes_tipicos_armaduras=100.0, altura_detalhes_tipicos=100.0)
    area = fl.papel_da_folha(folha, c).reservas["detalhes_tipicos"]
    tipico = dt.DetalheTipico(nome="T", escala=20, primitivas=[dt.Primitiva("Linha", [(0.0, 0.0), (2.0, 1.0)])])
    hist.executar(fl.adicionar_detalhe_tipico(ed, folha.id, tipico, c))
    v = ed.vistas_folha[-1]
    r = fl.caixa_no_papel(v, ed.documentos[-1])
    assert (r[0], r[1]) == pytest.approx((area[0] + 10.0, area[1] + 10.0))
    assert not any("detalhes típicos" in a for a in fl.problemas_da_folha(ed, folha, c))


def test_detalhes_tipicos_varios_com_fora_da_folha():
    """Folha A4 de armação (297 × 210 mm). Detalhe de 2 × 1 m a 1:20 = 100 × 50 mm. A área útil (moldura menos o
    carimbo e o afastamento) dá lugar a poucos; os que sobram ficam do lado de fora, à direita do papel
    (x = 297 + 20 = 317), não saem nas vistas impressas e não são conflito."""
    from estructo.desenho import detalhes_tipicos as dt
    projeto, ed, folha, hist, s1, executar = _montar()
    folha.formato = "A4"
    tipicos = [dt.DetalheTipico(nome=f"T{k}", escala=20, primitivas=[dt.Primitiva("Linha", [(0.0, 0.0), (2.0, 1.0)])])
               for k in range(8)]
    dif, fora = fl.adicionar_detalhes_tipicos(ed, folha.id, tipicos)
    hist.executar(dif)
    assert fora and len(ed.documentos) == 1 + 8
    docs = {d.id: d for d in ed.documentos}
    fora_vistas = fl.fora_do_papel(ed, folha)
    assert {v.documento_id for v in fora_vistas} == set(fora)
    assert all(fl.caixa_no_papel(v, docs[v.documento_id])[0] == pytest.approx(317.0) for v in fora_vistas)
    assert not {v.id for v in fora_vistas} & {v.id for v in fl.vistas_impressas(ed, folha)}
    assert fl.conflitos_da_folha(ed, folha) == []                    # fora do papel não trava; dentro, sem sobrepor


def test_conflito_trava_salvar_e_emitir(aba, tmp_path):
    """S1 inserida em (35, 554); arrastada para cima do carimbo / fora da prancha / sobre a S2: a folha mostra o
    conflito em vermelho, não salva e a emissão pula a folha. Tirando o conflito, salva."""
    from estructo.desenho import emitir as emt
    vista = aba.vista
    assert aba.inserir_documento()
    v = vista.vistas()[0]
    assert vista.mover(v.id, 900.0, 0.0)                              # fora da prancha (à direita do papel)
    assert vista.conflitos() and "fora da prancha" in vista.conflitos()[0]
    assert v.id in fl.vistas_em_conflito(aba.ed, vista.folha)
    assert not aba.salvar_folha() and "resolva os conflitos" in aba.avisos.text()
    r = emt.emitir(aba.projeto_teste, aba.ed, [vista.folha.id], tmp_path, "25/11/2026")
    assert not r.arquivos and any("travada" in a for a in r.avisos)
    aba.hist.desfazer()
    vista.redesenhar()
    assert vista.conflitos() == [] and aba.salvar_folha()



def test_excluir_pede_confirmacao_e_poe_a_tarja(aba):
    """Pedido de 25/11/2026: excluir o detalhe da folha pede confirmação (sem ela, nada muda); confirmado, o detalhe de
    armadura que ficou sem folha ganha a tarja «Desenho fora do projeto» (nível 251, que não vai à folha), a montagem
    automática não o traz de volta e um Ctrl+Z desfaz a exclusão e a tarja juntas. Inserido de novo, a tarja sai."""
    from estructo.desenho import montagem as mt
    from estructo.desenho import tarja_igualado as tj
    vista = aba.vista
    assert aba.inserir_documento()
    perguntas = []
    vista.confirmar_exclusao = lambda texto: perguntas.append(texto) or False
    assert not vista.apagar_selecionada() and len(vista.vistas()) == 1          # cancelado
    assert "FORA DA EMISSÃO" in perguntas[0]
    vista.confirmar_exclusao = lambda _texto: True
    assert vista.apagar_selecionada() and not vista.vistas()
    doc = next(d for d in aba.ed.documentos if d.id == aba.s1.id)
    assert tj.fora_do_projeto(doc)
    assert any(o.anotacao is not None and o.anotacao.texto == tj.TEXTO_FORA for o in doc.objetos)
    assert all(o.nivel != tj.N_TARJA_FORA for o in fl.na_folha(doc).objetos)
    assert mt.montar(aba.ed, [vista.folha.id]).diferenca.vazia                   # não volta sozinho
    aba.hist.desfazer()
    doc = next(d for d in aba.ed.documentos if d.id == aba.s1.id)
    assert len(vista.vistas()) == 1 and not tj.fora_do_projeto(doc)
    vista.selecionar_vista(vista.vistas()[0].id)
    assert vista.apagar_selecionada() and tj.fora_do_projeto(next(d for d in aba.ed.documentos if d.id == aba.s1.id))
    assert aba.inserir_documento()                                              # de volta à folha: sem tarja
    doc = next(d for d in aba.ed.documentos if d.id == aba.s1.id)
    assert not tj.fora_do_projeto(doc)
    assert fl.caixa_no_papel(vista.vistas()[0], doc) == pytest.approx((35.0, 554.0, 75.0, 574.0))


# --- espaçamentos à mão (pedido de 25/11/2026, 23h36 Cuiabá) ---------------------------------------------------------
def _tres_na_folha(aba):
    for nome in ("S2", "S10"):
        aba.hist.executar(fl.documento_no_projeto(aba.ed, _doc(nome)))
    aba._atualizar()
    assert aba.montar_automaticamente()
    nomes = {d.id: d.nome for d in aba.ed.documentos}
    return lambda: {nomes[v.documento_id]: v.posicao for v in aba.vista.vistas()}


def test_espacamentos_na_barra_reorganizam_a_folha(aba):
    """S1, S2, S10 (40 × 20 mm) montadas com 20 mm entre desenhos em (35, 554), (95, 554), (155, 554). Mudando o
    espaçamento entre desenhos para 30 mm e aceitando reorganizar: S2 em 35 + 40 + 30 = 105 e S10 em 105 + 70 = 175.
    Depois a borda para 20 mm: x0 = 25 + 20 = 45 e topo 584 − 20 = 564, base 564 − 20 = 544: S1 (45, 544),
    S2 (115, 544), S10 (185, 544). Recusando a pergunta, os critérios mudam e os desenhos ficam onde estão."""
    posicoes = _tres_na_folha(aba)
    perguntas = []
    aba.perguntar_reorganizar = lambda: perguntas.append(1) or True
    assert aba.menu_espacamentos.actions() and aba.botao_espacamentos.menu() is aba.menu_espacamentos
    aba.campos_espacamento["horizontal"].setValue(30.0)
    aba.aplicar_espacamentos()
    assert aba.vista.criterios.espacamento_horizontal == 30.0 and perguntas
    assert posicoes() == {"S1": pytest.approx((35.0, 554.0)), "S2": pytest.approx((105.0, 554.0)),
                          "S10": pytest.approx((175.0, 554.0))}
    aba.campos_espacamento["borda"].setValue(20.0)
    aba.aplicar_espacamentos()
    assert posicoes() == {"S1": pytest.approx((45.0, 544.0)), "S2": pytest.approx((115.0, 544.0)),
                          "S10": pytest.approx((185.0, 544.0))}
    aba.perguntar_reorganizar = lambda: False
    aba.campos_espacamento["vertical"].setValue(40.0)
    aba.aplicar_espacamentos()
    assert aba.vista.criterios.espacamento_vertical == 40.0
    assert posicoes()["S10"] == pytest.approx((185.0, 544.0))


def test_predefinicoes_de_espacamento(qtbot, tmp_path):
    """«Salvar como…» guarda os três números com nome num arquivo reutilizável; escolher a predefinição aplica os
    três de uma vez (e pergunta se reorganiza). O mesmo nome substitui; valor fora da faixa dos critérios é recusado."""
    from estructo.desenho import espacamentos_folha as ef
    from estructo_ui.folha.vista_folha import AbaFolha
    projeto, ed, folha, hist, s1, executar = _montar()
    arquivo = tmp_path / ef.NOME_ARQUIVO
    a = AbaFolha(projeto, ed, folha.id, executar, caminho_espacamentos=arquivo)
    qtbot.addWidget(a)
    a.perguntar_reorganizar = lambda: False
    a.campos_espacamento["horizontal"].setValue(15.0)
    a.campos_espacamento["borda"].setValue(5.0)
    assert a.aplicar_espacamentos()                                  # «Aplicar» do menu
    assert a.salvar_espacamentos("Compacto")
    assert [(e.nome, e.horizontal, e.vertical, e.borda) for e in ef.abrir(arquivo)] == [("Compacto", 15.0, 20.0, 5.0)]
    assert a.predefinicoes.itemText(0) == "Compacto"                     # a atual é igual a ela
    a.campos_espacamento["horizontal"].setValue(40.0)
    a.aplicar_espacamentos()
    assert a.predefinicoes.itemText(0) == "(personalizado)"
    assert a.usar_predefinicao("Compacto")
    c = projeto.criterios_pranchas
    assert (c.espacamento_horizontal, c.espacamento_vertical, c.afastamento_moldura) == (15.0, 20.0, 5.0)
    ef.salvar_como(arquivo, ef.Espacamentos("compacto", 10.0, 10.0, 10.0))      # mesmo nome: substitui
    assert [(e.nome, e.horizontal) for e in ef.abrir(arquivo)] == [("compacto", 10.0)]
    with pytest.raises(ValueError):
        ef.salvar_como(arquivo, ef.Espacamentos("Grande", 500.0, 20.0, 10.0))
    # outra folha, outro projeto: a mesma predefinição aparece
    projeto2, ed2, folha2, *_ = _montar()
    b = AbaFolha(projeto2, ed2, folha2.id, lambda d: True, caminho_espacamentos=arquivo)
    qtbot.addWidget(b)
    assert "compacto" in [b.predefinicoes.itemText(i) for i in range(b.predefinicoes.count())]


def test_barra_da_folha_dobra_sem_cortar_o_texto(aba):
    """Pedido de 26/11/2026 22h15 Cuiabá («texto escondido»): em janela estreita a barra passa a duas linhas e nenhum
    botão fica mais estreito que o texto; larga, volta a uma linha."""
    from PySide6.QtWidgets import QApplication, QPushButton
    from estructo_ui.folha.vista_folha import BarraDobravel
    barra = aba.findChild(BarraDobravel, "barraFolha")
    for largura, duas in ((900, True), (2400, False)):
        aba.resize(largura, 700)
        aba.show()
        QApplication.processEvents()
        assert barra.em_duas_linhas() is duas
        cortados = [b.text() for b in barra.findChildren(QPushButton)
                    if b.isVisible() and b.width() < b.sizeHint().width()]
        assert not cortados


def test_mesmo_desenho_nao_entra_duas_vezes(aba):
    """Pedido de 26/11/2026 22h16 Cuiabá: não pode inserir desenho repetido na folha. O comando recusa, a lista
    «Documento» só traz o que ainda não está em folha e soltar da árvore um desenho já posto não insere."""
    from estructo.modelo.comandos import ComandoRecusado
    ed = aba.ed
    aba._atualizar()
    assert aba.documentos.findData(aba.s1.id) >= 0 and aba.inserir_documento()
    v = next(x for x in ed.vistas_folha if x.documento_id == aba.s1.id)
    with pytest.raises(ComandoRecusado, match="já está na folha"):
        fl.inserir_vista(ed, aba.folha_id, v.documento_id, posicao=(10.0, 10.0))
    aba._atualizar()
    ids = [aba.documentos.itemData(k) for k in range(aba.documentos.count())]
    assert v.documento_id not in ids
    assert not aba.vista.aceita_detalhe(v.documento_id)
