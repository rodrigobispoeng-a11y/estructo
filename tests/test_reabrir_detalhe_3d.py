"""Reabrir o detalhe 3D da prancha para editar (pedido do Eng. Rodrigo, 05/12/2026: o detalhe 3D gerado e enviado à
folha não reabria; «Abra o item de detalhe 3D (reabrir detalhe salvo)»). Oráculos à mão:

- o detalhe enviado guarda o estado da janela (estilo, câmera, corte/visibilidade, tags, cotas e textos); o duplo
  clique na folha (o mesmo caminho de «Editar detalhe 3D» no botão direito) reabre a janela 3D travada com as
  mesmas tags e o mesmo título, e as peças ocultas voltam ocultas;
- reenviar refaz O MESMO documento: mesmo id, mesma quantidade de documentos e de vistas na folha, título novo;
- reaberto de uma cópia de Detalhe BIM salvo, o envio refaz o salvo (o gancho de salvar recebe o id dele);
- nos ferros, a cor e as peças opacas voltam como estavam.
"""
from __future__ import annotations

import io

import pytest


def _jpeg():
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", (160, 90), (200, 200, 200)).save(buf, "JPEG")
    return buf.getvalue()


@pytest.fixture
def jp(qtbot):
    from estructo.modelo import arquivo
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.definir_projeto(arquivo.abrir("exemplos/Edificio-exemplo-3D" + arquivo.EXTENSAO))
    yield j
    for janela in list(j.janelas_3d):
        janela.close()


def test_enviado_reabre_com_o_mesmo_estado_e_atualiza_no_lugar(jp):
    from estructo.desenho import detalhe3d_folha as d3
    ed = jp.projeto.edificios[0]
    jp.render_para_folha(ed, _jpeg(), 160, 90, criar_folha=True)        # a folha de perspectivas
    j = jp.abrir_vista3d_em_janela(ed)
    j.vista.desenhar_agora()
    from estructo.cena3d import peca_de
    oculto = sorted(peca_de(p) for p in j.vista.cena.prismas() if p.tipo == "Pilar")[0]
    j.vista.cena.ocultos = frozenset({oculto})
    bim = j.editor_bim
    bim.botao_travar.setChecked(True)
    bim.escala.setCurrentIndex(bim.escala.findData(250))             # o edifício inteiro cabe na folha
    bim.inserir_tag(("P1", (0.0, 0.0, 3.0), "P1"), 200, 200, texto="PILAR P1")
    bim.titulo.setText("Detalhe do pilar")
    aviso = j.enviar_a_prancha()
    doc = ed.documentos[-1]
    assert "folha" in aviso.lower() and d3.e_reabrivel(ed, doc.id) and d3.detalhes_bim(ed) == []
    assert doc.aplicacao[d3.CHAVE_ESTADO]["contexto"] == "modelo"
    j.close()
    quantos = (len(ed.documentos), len(ed.vistas_folha))
    j2 = jp.abrir_documento_do_projeto(ed, doc.id)                     # o duplo clique na folha
    assert j2 is not None and j2 is not j and j2.detalhe_bim()
    b2 = j2.editor_bim
    assert b2.travada and [t.texto for t in b2.tags] == ["PILAR P1"] and b2.titulo.text() == "Detalhe do pilar"
    assert b2.escala_atual() == 250
    assert j2.botoes["enviar_prancha"].text() == "Atualizar na prancha" and j2.alvo_prancha == doc.id
    assert oculto in j2.vista.cena.ocultos
    b2.titulo.setText("Detalhe do pilar P1")
    j2.enviar_a_prancha()
    atual = next(d for d in ed.documentos if d.id == doc.id)
    assert (len(ed.documentos), len(ed.vistas_folha)) == quantos and atual.nome == "Detalhe do pilar P1"
    assert atual.aplicacao[d3.CHAVE_ESTADO]["titulo"] == "Detalhe do pilar P1"


def test_copia_do_salvo_refaz_o_salvo(jp):
    ed = jp.projeto.edificios[0]
    j = jp.abrir_vista3d_em_janela(ed)
    salvos = []
    j.salvar_detalhe_bim = lambda doc, substituir=None: salvos.append(substituir) or "salvo"
    estado = j.editor_bim.estado()
    j.editor_bim.restaurar(estado, "salvo-1", "copia-1")
    assert j.botoes["enviar_prancha"].text() == "Atualizar na prancha"
    j.enviar_a_prancha()
    assert salvos == ["salvo-1"]


def test_ferros_voltam_com_a_cor_e_as_pecas_opacas(qtbot):
    from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto
    from tests.test_pilar_desenho import _doc
    ed = JanelaDocumentoProjeto(_doc()[2])
    qtbot.addWidget(ed)
    j = ed.abrir_3d()
    qtbot.addWidget(j)
    assert j.documento_origem == ed.original.id
    j.botoes["detalhe_bim"].click()
    pecas = [j.opacas.item(k).text() for k in range(j.opacas.count())]
    j.cor.setCurrentIndex(j.cor.findData("bitola"))
    for k in range(j.opacas.count()):
        j.opacas.item(k).setCheckState(j.opacas.item(k).checkState().__class__.Checked)
    estado = j.editor_bim.estado()
    assert estado["origem"] == ed.original.id and estado["janela"]["opacas"] == sorted(pecas)
    for k in range(j.opacas.count()):
        j.opacas.item(k).setCheckState(j.opacas.item(k).checkState().__class__.Unchecked)
    j.cor.setCurrentIndex(j.cor.findData("aco"))
    j.editor_bim.restaurar(estado, None, "doc-1")
    assert j.cor.currentData() == "bitola" and j.pecas_opacas() == set(pecas)


def test_folha_botao_direito_e_duplo_clique(qtbot):
    """Na folha, o detalhe 3D que reabre tem «Editar detalhe 3D» no botão direito; o duplo clique pede o documento."""
    from estructo.desenho import detalhe3d_folha as d3
    from estructo.desenho import folha as fl
    from estructo_ui.folha.vista_folha import AbaFolha
    from tests.test_folha_p7c import _montar
    projeto, ed, folha, hist, s1, executar = _montar()
    hist.executar(fl.inserir_vista(ed, folha.id, s1.id))
    hist.executar(d3.enviar_detalhe_3d(ed, s1.id, _jpeg(), 160, 90, 2.0, "S1", escala=50,
                                       estado_janela={"escala": 50, "contexto": "armaduras", "origem": s1.id}))
    doc = ed.documentos[-1]
    a = AbaFolha(projeto, ed, folha.id, executar)
    qtbot.addWidget(a)
    a.resize(1200, 800)
    a.show()
    vista = next(v for v in a.vista.vistas() if v.documento_id == doc.id)
    assert a.vista.e_detalhe_3d(vista.id) and not a.vista.e_detalhe_3d(a.vista.vistas()[0].id)
    from PySide6.QtCore import QPointF
    c = fl.caixa_no_papel(vista, doc)
    menu = a.vista.menu_da_vista(QPointF((c[0] + c[2]) / 2, (c[1] + c[3]) / 2))
    textos = [x.text() for x in menu.actions() if x.text()]
    assert textos[0] == "Editar detalhe 3D" and "Abrir no editor" not in textos
    pedidos = []
    a.vista.abrirDocumento.connect(pedidos.append)
    a.vista.abrir_no_editor(vista.id)
    assert pedidos == [doc.id]


def test_detalhes_tipicos_editar_reabre_o_salvo(qtbot, tmp_path):
    from estructo.desenho import detalhes_tipicos as dt
    from estructo_ui.janelas.detalhes_tipicos import JanelaDetalhesTipicos
    item = dt.DetalheTipico(nome="Nó", categoria=dt.CATEGORIA_BIM, escala=25, parametros={"detalhe_bim": "s-1"},
                            id="s-1")
    pedidos = []
    j = JanelaDetalhesTipicos(tmp_path / "b.dtip", None, do_modelo=[item], editar_bim=pedidos.append)
    qtbot.addWidget(j)
    assert j.detalhe_atual().id == "s-1" and j.botao_editar.isEnabled() and not j.botao_apagar.isEnabled()
    assert j.editar() and pedidos == ["s-1"]
    sem = JanelaDetalhesTipicos(tmp_path / "c.dtip", None, do_modelo=[item])
    qtbot.addWidget(sem)
    assert not sem.botao_editar.isEnabled() and not sem.editar()


def test_ferros_reabrem_pelo_detalhe_2d_de_origem(jp, monkeypatch):
    """Nos ferros, o detalhe reabre abrindo o editor do detalhe 2D de origem e, nele, a janela 3D restaurada."""
    from PySide6.QtWidgets import QApplication

    from estructo.desenho import detalhe3d_folha as d3
    from estructo.desenho import folha as fl
    from estructo.modelo import comandos as cm
    from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto
    from tests.test_pilar_desenho import _doc
    ed = jp.projeto.edificios[0]
    s2d = _doc()[2]
    cm.aplicar(ed, fl.documento_no_projeto(ed, s2d))
    estado = {"escala": 25, "titulo": "Arranque", "contexto": "armaduras", "origem": s2d.id, "tags": [], "cotas": [],
              "janela": {"cor": "bitola"}}
    det = d3.documento_do_detalhe(_jpeg(), 160, 90, 1.0, "P", 25, titulo="Arranque", estado_janela=estado)
    cm.aplicar(ed, fl.documento_no_projeto(ed, det))
    abertos = []

    def exec_(self):
        abertos.append(self)
        QApplication.processEvents()                 # o QTimer do «ao abrir» roda com o editor aberto
        return 0
    monkeypatch.setattr(JanelaDocumentoProjeto, "exec", exec_)
    j = jp.reabrir_detalhe_3d(ed, det.id)
    assert abertos and abertos[0].original.id == s2d.id
    assert j is not None and j.contexto == "armaduras" and j.alvo_prancha == det.id
    assert j.editor_bim.titulo.text() == "Arranque" and j.cor.currentData() == "bitola" and j.detalhe_bim()
    j.close()
    cm.aplicar(ed, cm.apagar(ed, [s2d.id]))         # sem o 2D de origem: avisa e não abre
    assert jp.reabrir_detalhe_3d(ed, det.id) is None and "origem" in jp.statusBar().currentMessage()
