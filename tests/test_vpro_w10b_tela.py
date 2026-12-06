"""W.10b: tela da calculadora de viga protendida igual ao V-PRO (estructo_ui/janelas/calculadora_vpro.py)."""
from __future__ import annotations

import pytest

from estructo.protensao import vpro


def test_botao_da_viga_abre_a_avulsa_sem_viga_escolhida(qtbot, monkeypatch):
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas import calculadora_vpro as cv
    monkeypatch.setattr(cv.DialogoVigaAvulsa, "exec", lambda self: 1)
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.registro.executar("calculadora.viga_protendida")
    jan = j._calculadoras_vpro[-1]
    assert jan.res is not None, jan.erro
    assert jan.viga.origem == "avulsa" and jan.viga.comprimento == pytest.approx(1030.0)
    assert [jan.itens[n].text(0) for n in cv.ITENS] == list(cv.ITENS)
    jan.close()


def test_janela_arvore_resultados_e_passiva(qtbot, monkeypatch):
    from estructo_ui.janelas import calculadora_vpro as cv
    v = vpro.viga_avulsa("V1", 1000.0, 30.0, 30.0, 30.0, 50.0, 25.0, 140.0, 60.0)
    jan = cv.JanelaCalculadoraVPro(v)
    qtbot.addWidget(jan)
    for nome in cv.ITENS:
        jan.arvore.setCurrentItem(jan.itens[nome])
        jan.area.grab()                                  # desenha sem erro
    assert jan.area.item == "Armadura passiva"
    # tabelas com uma linha por seção e as colunas do V-PRO
    abas = cv.tabelas_flexao(jan.res)
    assert [a[0] for a in abas] == ["Armadura inferior (As,inf)", "Armadura superior (As,sup)", "Armadura ELU-ATO"] and len(abas[0][2]) == 13
    assert cv.tabela_cisalhamento(jan.res)[0][1][-1] == "Asw/s (cm²/m)"
    t = cv.DialogoTensao(jan.res, jan)
    t.res.setCurrentText("ELS-D")
    assert "M<sub>s</sub>" in t.resumo.text()
    # botão «Detalhar armadura passiva»: o documento das vigas do Estructo
    jan.detalhar_passiva()
    assert jan.detalhe is not None and jan.detalhe.documento.objetos
    jan.detalhe.close()
    # VP.6: botão «Detalhar cabos» (elevação e cortes no padrão do FNSvigas)
    jan.detalhar_cabos()
    assert jan.detalhe_cabos is not None and jan.detalhe_cabos.documento.objetos
    jan.detalhe_cabos.close()


def test_editor_de_cabos_grips_so_com_o_cabo_selecionado(qtbot):
    from PySide6.QtCore import QPointF, Qt
    from estructo_ui.janelas import calculadora_vpro as cv
    v = vpro.viga_avulsa("V1", 1000.0, 30.0, 30.0, 30.0, 50.0, 25.0, 100.0, 20.0)
    d = cv.DialogoCabos(v)
    qtbot.addWidget(d)
    d.resize(1400, 800)
    d.show()
    el = d.elev
    assert not el.selecionado
    t = el._tela()
    x = vpro.grips(v)[3]
    q = t.p(x, el.cabos[0].z(x))
    assert el._perto(q) is None                             # sem seleção, sem grip
    qtbot.mouseClick(el, Qt.MouseButton.LeftButton, pos=q.toPoint())
    assert el.selecionado and el._perto(q) == ("grip", x)
    # arrasto do grip para baixo da viga: para no cobrimento ou no raio mínimo, nunca fora
    el._arrasto = ("grip", x)
    from PySide6.QtGui import QMouseEvent
    from PySide6.QtCore import QEvent
    ev = QMouseEvent(QEvent.Type.MouseMove, QPointF(q.x(), t.p(x, -20.0).y()), QPointF(), Qt.MouseButton.LeftButton,
                     Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
    el.mouseMoveEvent(ev)
    assert d.cabos[0].z(x) >= vpro.Z_MIN - 1e-9
    assert vpro.raio_minimo(d.cabos[0]) >= vpro.R_MIN_PADRAO - 1e-3
    assert d.tab_elev.rowCount() == len(d.cabos[0].elevacao) > 5      # a tabela acompanha o desenho
    d._novo()
    assert [c.nome for c in d.cabos] == ["C1", "C2"]
