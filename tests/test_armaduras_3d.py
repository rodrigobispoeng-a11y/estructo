"""P.4e2: janela dos ferros em 3D com o menu de avisos de colisão e a seleção ligada ao editor 2D.

Caso: viga 20 × 50 × 400 cm ao longo de x (cobrimento 2,5 cm) com dois ferros ø10 paralelos com eixos a 3 cm (livre
20 mm < 22,8 mm = 1,2 × dmáx 19 mm, NBR 6118 18.3.2.2): um aviso C2, cuja proposta afasta uma das barras 3 mm.
"""
from __future__ import annotations

import pytest

from estructo.colisao import barra3d as b3
from estructo.colisao import hospedeiro as hp
from estructo.desenho import documento as dc
from estructo.desenho.ferro_desenho import Ferro

VIGA = hp.Prisma("V1", contorno=((0, 0), (0.2, 0), (0.2, 0.5), (0, 0.5)), comprimento=4.0,
                 eixo_u=(0, 1, 0), eixo_v=(0, 0, 1))


def _barras():
    return [b3.Barra3D("A", ((0.05, 0.04, 0.04), (3.95, 0.04, 0.04)), bitola=10.0, elemento="V1"),
            b3.Barra3D("B", ((0.05, 0.07, 0.04), (3.95, 0.07, 0.04)), bitola=10.0, elemento="V1")]


@pytest.fixture
def janela(qtbot):
    from estructo_ui.vista3d.armaduras import JanelaArmaduras3D
    j = JanelaArmaduras3D(_barras(), [VIGA], titulo="V1")
    qtbot.addWidget(j)
    return j


def _c2(j):
    return [k for k in range(j.lista.count()) if j.lista.item(k).text().startswith("C2")]


def test_lista_tubos_e_marcadores(janela):
    assert len(_c2(janela)) == 1
    tipos = sorted({p.tipo for p in janela.vista.cena.prismas()})
    assert tipos == ["Colisão", "Ferro", "Hospedeiro"]
    assert {"A", "B", "hosp:V1"} <= set(janela.vista.cena.por_elemento)


def test_filtro_por_classe(janela):
    janela.filtro_classe.setCurrentIndex(janela.filtro_classe.findData("C1"))
    assert janela.lista.count() == 0 and "filtro" in janela.proposta.text()
    janela.filtro_classe.setCurrentIndex(janela.filtro_classe.findData("C2"))
    assert janela.lista.count() == 1


def test_aceitar_e_desfazer(janela):
    janela.filtro_classe.setCurrentIndex(janela.filtro_classe.findData("C2"))
    assert "3 mm" in janela.proposta.text()
    janela.aceitar()
    assert janela.lista.count() == 0
    b = next(x for x in janela.sessao.barras if x.id == "B")
    assert b.pontos[0][1] == pytest.approx(0.073)
    assert janela.botao_desfazer.isEnabled()
    janela.desfazer()
    assert janela.lista.count() == 1


def test_ir_para_colisao_poe_a_caixa_de_corte_e_seleciona(janela, qtbot):
    janela.filtro_classe.setCurrentIndex(janela.filtro_classe.findData("C2"))
    with qtbot.waitSignal(janela.barrasSelecionadas) as sinal:
        janela.ir_para_colisao()
    assert sorted(sinal.args[0]) == ["A", "B"]
    item = janela.sessao.pendentes(classe="C2")[0][0]
    caixa = janela.vista.cena.corte
    assert caixa.minimo == pytest.approx(tuple(c - 0.25 for c in item.ponto))
    assert janela.vista.cena.camera.alvo == pytest.approx(item.ponto)
    assert janela.vista.cena.selecao == frozenset({"A", "B"})
    janela.mostrar_tudo()
    assert janela.vista.cena.corte is None


def test_recusar_tira_da_lista(janela):
    n = janela.lista.count()
    janela.recusar()
    assert janela.lista.count() == n - 1


def test_clique_na_barra_emite_a_selecao(janela, qtbot):
    with qtbot.waitSignal(janela.barrasSelecionadas) as sinal:
        janela._clicado("A", False)
    assert sinal.args[0] == ["A"]
    with qtbot.waitSignal(janela.barrasSelecionadas) as sinal:
        janela._clicado("hosp:V1", False)
    assert sinal.args[0] == []


# --- ligado ao editor do documento -------------------------------------------------------------------------------
def _doc():
    doc = dc.DocumentoDesenho(tipo="detalhe_tipico", nome="Teste 3D")
    for y, n in ((0.04, 1), (0.07, 2)):
        doc.objetos.append(dc.ObjetoDesenho(ferro=Ferro(pontos=[(0.0, y), (3.9, y)], bitola=10.0, marca=n)))
    return doc


def test_editor_documento_liga_selecao_e_aplica_como_comando(qtbot):
    from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto
    doc = _doc()
    ed = JanelaDocumentoProjeto(doc)
    qtbot.addWidget(ed)
    j = ed.abrir_3d()
    assert ed.abrir_3d() is j
    ids = [o.id for o in ed.vista.doc.objetos]
    # 2D → 3D
    ed.vista.selecionar([ids[0]])
    assert j.vista.cena.selecao == frozenset({ids[0]})
    # 3D → 2D
    j._clicado(ids[1], False)
    assert ed.vista.selecionados == [ids[1]]
    # aceitar vira comando do documento; o desfazer do editor volta e a janela acompanha
    assert len(_c2(j)) == 1
    j.lista.setCurrentRow(_c2(j)[0])
    j.aceitar()
    assert _c2(j) == []
    assert ed.alterado()
    ed.vista.desfazer()
    assert len(_c2(j)) == 1
    assert not ed.alterado()
    ed.reject()
    assert ed.janela_3d is None or not ed.janela_3d.isVisible()


def test_reabrir_o_3d_nao_duplica_a_verificacao(qtbot, monkeypatch):
    """Revisão do P.4e2: abrir, fechar e reabrir a janela 3D não liga o documento duas vezes."""
    from PySide6.QtWidgets import QApplication
    from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto
    from estructo_ui.vista3d.armaduras import JanelaArmaduras3D
    ed = JanelaDocumentoProjeto(_doc())
    qtbot.addWidget(ed)
    ed.abrir_3d().close()
    j = ed.abrir_3d()
    assert j.isVisible()
    QApplication.processEvents()
    chamadas = []
    original = JanelaArmaduras3D.recarregar
    monkeypatch.setattr(JanelaArmaduras3D, "recarregar", lambda self, *a, **k: (chamadas.append(1),
                                                                                  original(self, *a, **k)))
    j.lista.setCurrentRow(_c2(j)[0])
    j.aceitar()
    assert len(chamadas) == 1
    j.close()


def test_documento_de_sapata_liga_pela_marca_e_nao_aceita(qtbot):
    from estructo.aplicacoes import sapata as sap
    from estructo.aplicacoes import sapata_desenho as sd
    from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto
    # no modo SapataCalc a perna da N2 arredondada para cima dá o C3 grave na lista (D-382)
    d = sap.SapataDados(nome="S1", B=2.0, L=3.0, h=0.6, cobrimento=0.05, aco="50A", compativel_sapatacalc=True,
                        malhas={"inferior_x": sap.Malha(12.5, 23, (3.00 - 0.10 - 0.0125) / 22),
                                "inferior_y": sap.Malha(12.5, 15, (2.00 - 0.10 - 0.0125) / 14)},
                        pilares=[("P1", [(-0.2, -0.2), (0.2, -0.2), (0.2, 0.2), (-0.2, 0.2)])])
    ed = JanelaDocumentoProjeto(sd.novo(d))
    qtbot.addWidget(ed)
    j = ed.abrir_3d()
    n2 = [o.id for o in ed.vista.doc.objetos if o.ferro is not None and o.ferro.marca == 2]
    ed.vista.selecionar(n2[:1])
    assert j.vista.cena.selecao == frozenset(f"N2#{k}" for k in range(1, 16))
    j._clicado("N1#3", False)
    assert set(ed.vista.selecionados) == {o.id for o in ed.vista.doc.objetos
                                          if o.ferro is not None and o.ferro.marca == 1}
    assert j.lista.count() >= 1 and not j.botao_aceitar.isEnabled() and "aplicação" in j.botao_aceitar.toolTip()
    # os alertas leves ficam fora até pedir
    n = j.lista.count()
    j.mostrar_leves.setChecked(True)
    assert j.lista.count() > n
    j.close()


def test_3d_abre_com_o_editor_modal(qtbot):
    """Eng. Rodrigo, 24/11/2026 («a janela de ferros em 3D não está abrindo», vigas): o editor do documento abre modal
    (exec); uma janela sem pai fica bloqueada atrás dele. O 3D é janela filha do editor (Qt.Window), fora do bloqueio."""
    from PySide6.QtCore import Qt
    from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto
    ed = JanelaDocumentoProjeto(_doc())
    qtbot.addWidget(ed)
    ed.setWindowModality(Qt.WindowModality.ApplicationModal)
    ed.show()
    j = ed.abrir_3d()
    assert j.isVisible() and j.isWindow() and j.parentWidget() is ed


def test_3d_vem_para_a_frente_ao_abrir_e_reabrir(qtbot, monkeypatch):
    """Eng. Rodrigo, 24/11/2026 («ao abrir a janela com o 3D ela fica atrás de outras janelas»): ao abrir, e ao pedir
    o 3D de novo com ele aberto (até minimizado), a janela sobe e é ativada."""
    from estructo_ui.folha import editor_documento as edm
    from estructo_ui.vista3d.armaduras import JanelaArmaduras3D
    chamadas = []
    monkeypatch.setattr(JanelaArmaduras3D, "raise_", lambda self: chamadas.append("raise"))
    monkeypatch.setattr(JanelaArmaduras3D, "activateWindow", lambda self: chamadas.append("ativa"))
    ed = edm.JanelaDocumentoProjeto(_doc())
    qtbot.addWidget(ed)
    ed.show()
    j = ed.abrir_3d()
    assert chamadas == ["raise", "ativa"]
    j.showMinimized()
    assert ed.abrir_3d() is j and not j.isMinimized() and chamadas == ["raise", "ativa"] * 2
