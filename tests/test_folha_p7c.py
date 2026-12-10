"""P.7c: editor de folhas na tela. A folha desenhada (papel, moldura, carimbo, reservas e vistas), inserir documento,
selecionar, arrastar (mover_vista ao soltar), trocar a escala, apagar e o duplo clique que pede o documento; na janela
principal, a aba por folha e o desfazer pelos comandos de domínio.

Oráculo das posições (P.7a, com o afastamento de 10 mm da moldura): documento de 2 × 1 m a 1:50 entra em (35, 554) mm;
arrastado 100 mm para a direita e 50 mm para baixo vai para (135, 504); trocar para 1:25 mantém o centro (55, 564) e
leva o canto a (15, 544).
"""
from __future__ import annotations

import pytest
from PySide6.QtCore import QPointF

from estructo.desenho import folha as fl
from estructo.modelo import Obra, Projeto, adicionar_edificio
from estructo.modelo import comandos as cm
from estructo.modelo.emissao import Folha
from tests.test_folha_p7a import _doc


def _montar():
    from tests.test_elementos_fisicos import _edificio
    projeto = Projeto(obra=Obra("Obra", autores=["A"]))
    ed = adicionar_edificio(projeto, _edificio())
    # liberada para obra: a tarja «projeto não liberado» (25/11/2026) tem teste próprio e não entra na cena destes
    ed.folhas.append(Folha("Fundações", "Armação de fundações", "A1", fase="Liberado para obra"))
    hist = cm.Historico(projeto)
    s1 = _doc("S1")
    hist.executar(fl.documento_no_projeto(ed, s1))

    def executar(dif):
        hist.executar(dif)
        return True
    return projeto, ed, ed.folhas[0], hist, s1, executar


@pytest.fixture
def aba(qtbot):
    from estructo_ui.folha.vista_folha import AbaFolha
    projeto, ed, folha, hist, s1, executar = _montar()
    a = AbaFolha(projeto, ed, folha.id, executar)
    qtbot.addWidget(a)
    a.resize(1200, 800)
    a.show()
    a.vista.confirmar_exclusao = lambda _texto: True     # 25/11/2026: a exclusão pede confirmação
    a.hist, a.s1, a.ed = hist, s1, ed
    return a


def test_inserir_selecionar_arrastar_escala_e_apagar(aba, qtbot):
    vista = aba.vista
    assert aba.documentos.count() == 1 and not vista.vistas()
    assert aba.inserir_documento()
    v = vista.vistas()[0]
    assert v.posicao == pytest.approx((35.0, 554.0)) and vista.selecionada == v.id and aba.escala.isEnabled()
    assert vista.vista_em(QPointF(45.0, 574.0)) == v.id and vista.vista_em(QPointF(400.0, 300.0)) == ""
    # arrastar: pressionar dentro, mover, soltar
    vista.pressionar(QPointF(45.0, 574.0), QPointF(100, 100))
    vista.arrastar_vista(QPointF(145.0, 524.0), QPointF(300, 200))
    vista.soltar(QPointF(145.0, 524.0))
    assert vista.vistas()[0].posicao == pytest.approx((135.0, 504.0))
    aba.hist.desfazer()
    vista.redesenhar()
    assert vista.vistas()[0].posicao == pytest.approx((35.0, 554.0))
    # clique sem arrastar só seleciona
    vista.pressionar(QPointF(45.0, 574.0), QPointF(100, 100))
    vista.soltar(QPointF(45.0, 574.0))
    assert vista.vistas()[0].posicao == pytest.approx((35.0, 554.0))
    assert aba.trocar_escala("25")
    v = vista.vistas()[0]
    assert (v.escala, v.nome) == (25, "S1 1:25") and v.posicao == pytest.approx((15.0, 544.0))
    assert aba.avisos.isVisibleTo(aba) and "fora da moldura" in aba.avisos.text()
    assert vista.apagar_selecionada() and not vista.vistas()


def test_duplo_clique_pede_o_documento(aba, qtbot):
    aba.inserir_documento()
    with qtbot.waitSignal(aba.vista.abrirDocumento) as sinal:
        aba.vista.duplo_clique(QPointF(45.0, 574.0))
    assert sinal.args == [aba.s1.id]


def test_desenha_carimbo_reservas_e_documento(aba):
    from PySide6.QtWidgets import QGraphicsSimpleTextItem
    aba.inserir_documento()
    textos = {i.text() for i in aba.vista.cena.items() if isinstance(i, QGraphicsSimpleTextItem)}
    # P.7m5: no carimbo do escritório a folha sai como «001» (número da folha com três dígitos, referência 004)
    assert {"001-SCO-LO-ARM-", "FUN-LOC-R00", "001", "Notas (reservado)", "S1 1:50"} <= textos   # sem obra (D-1350)
    from PySide6.QtWidgets import QGraphicsItemGroup
    grupos = [i for i in aba.vista.cena.items() if isinstance(i, QGraphicsItemGroup)]
    r = grupos[0].sceneBoundingRect()                     # P.7c2: o DXF da vista; a linha de (0, 0) a (2, 1) m a 1:50
    assert (r.left(), r.top(), r.right(), r.bottom()) == pytest.approx((35.0, 554.0, 75.0, 574.0), abs=0.3)
    assert grupos[0].childItems()                         # a linha, desenhada pelo ezdxf


def test_documento_grande_recusado_avisa(aba):
    grande = _doc("Grande", 60.0, 40.0)
    aba.hist.executar(fl.documento_no_projeto(aba.ed, grande))
    aba.vista.redesenhar()
    aba.documentos.setCurrentIndex(aba.documentos.findData(grande.id))
    assert not aba.inserir_documento()
    assert "não cabe" in aba.avisos.text()


def test_janela_abre_a_folha_e_desfaz(qtbot):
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
    assert isinstance(aba, AbaFolha) and j.abas_centrais.currentWidget() is aba
    assert j.abrir_folha(ed.id, ed.folhas[0].id) is aba                    # uma aba por folha
    assert aba.inserir_documento() and len(ed.vistas_folha) == 1
    j.pilha_desfazer.undo()
    assert ed.vistas_folha == [] and aba.vista.itens_vista == {}           # desfazer redesenha a folha
    j.alternar_plotagem()                                                  # no estado fôrmas a folha também edita
    assert aba.inserir_documento() and len(ed.vistas_folha) == 1


def test_montar_automaticamente_na_aba(aba):
    s2, s10 = _doc("S10"), _doc("S2")
    aba.hist.executar(fl.documento_no_projeto(aba.ed, s2))
    aba.hist.executar(fl.documento_no_projeto(aba.ed, s10))
    aba.vista.redesenhar()
    assert aba.montar_automaticamente()
    nomes = {d.id: d.nome for d in aba.ed.documentos}
    assert [(nomes[v.documento_id], v.posicao) for v in aba.vista.vistas()] == [
        ("S1", pytest.approx((35.0, 554.0))), ("S2", pytest.approx((95.0, 554.0))),
        ("S10", pytest.approx((155.0, 554.0)))]
    assert not aba.montar_automaticamente() and "Nenhum documento novo" in aba.avisos.text()


def test_exportar_dxf_e_pdf_pela_aba(aba, tmp_path):
    aba.inserir_documento()
    assert aba.exportar(str(tmp_path / "f.dxf")) and (tmp_path / "f.dxf").read_text(errors="ignore").find("INSERT") > 0
    assert aba.exportar(str(tmp_path / "f.pdf")) and (tmp_path / "f.pdf").read_bytes().startswith(b"%PDF")
    assert "exportada" in aba.avisos.text()
