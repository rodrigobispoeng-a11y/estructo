"""LP.1b: editor de lajes protendidas do pavimento (janela, Criar RPU, Inserir RTE, consistência, desfazer)."""
from __future__ import annotations

import pytest
from PySide6.QtCore import QPointF, Qt

from estructo.modelo import protensao_lajes as pl


@pytest.fixture
def editor(qtbot):
    from tools.exemplo_3d import projeto_exemplo
    from estructo_ui.janelas.lajes_protendidas import JanelaLajesProtendidas
    proj = projeto_exemplo()
    ed = proj.edificios[0]
    pav = next(p for p in ed.pavimentos if p.lajes)
    pav.protendido = True
    j = JanelaLajesProtendidas(proj, ed, pav.id)
    qtbot.addWidget(j)
    j.show()
    qtbot.waitExposed(j)
    return j


def _clicar(qtbot, area, x, y, botao=Qt.MouseButton.LeftButton):
    qtbot.mouseClick(area, botao, pos=area.para_tela(x, y).toPoint())


def test_abas_do_eaglpro_e_modo_planta(editor):
    assert [editor.faixa.tabText(i) for i in range(editor.faixa.count())] == ["Geral", "Planta", "Elevação", "Cabos"]
    assert editor.faixa.tabText(editor.faixa.currentIndex()) == "Planta"
    assert editor.botoes["criar_rpu"].isEnabled() and not editor.botoes["gerar_cabos"].isEnabled()


def test_criar_rpu_pelos_pontos_com_os_dados_da_proxima_e_desfazer(editor, qtbot):
    """Dados da próxima RPU (largura 300 cm, alinhada à esquerda) → clique em 2 pontos e Enter: a RPU nasce no
    pavimento com esses dados e a linha clicada; Ctrl+Z tira."""
    pav = editor.pavimento
    x0, y0, x1, y1 = (min(p[0] for la in pav.lajes for p in la.contorno), min(p[1] for la in pav.lajes for p in la.contorno),
                      max(p[0] for la in pav.lajes for p in la.contorno), max(p[1] for la in pav.lajes for p in la.contorno))
    editor.proxima.largura, editor.proxima.alinhamento = 3.0, "Esquerda"
    editor.criar_rpu()
    a = (round(x0 + 1.0, 2), round((y0 + y1) / 2, 2))
    b = (round(x1 - 1.0, 2), a[1])
    _clicar(qtbot, editor.area, *a)
    _clicar(qtbot, editor.area, *b)
    qtbot.keyClick(editor.area, Qt.Key.Key_Return)
    assert len(pav.rpus) == 1
    r = pav.rpus[0]
    assert r.nome == "RPU 1" and r.largura == 3.0 and r.alinhamento == "Esquerda"
    assert r.pontos[0] == pytest.approx(a, abs=0.02) and r.pontos[1] == pytest.approx(b, abs=0.02)
    assert editor.proxima.nome == "RPU 2"
    editor.desfazer()
    assert pav.rpus == []


def test_rte_pelo_contorno_da_rpu_e_consistencia(editor, qtbot):
    """«C» e um clique na RPU: RTE com o contorno dela e 100 %. Consistência limpa; a divisão em 60 % acusa erro."""
    pav = editor.pavimento
    la = pav.lajes[0]
    xs, ys = [p[0] for p in la.contorno], [p[1] for p in la.contorno]
    meio_y = (min(ys) + max(ys)) / 2
    assert editor.criar_rpu_com([(min(xs) + 0.5, meio_y), (max(xs) - 0.5, meio_y)])
    r = pav.rpus[0]
    editor.inserir_rte()
    qtbot.keyClick(editor.area, Qt.Key.Key_C)
    _clicar(qtbot, editor.area, (min(xs) + max(xs)) / 2, meio_y)
    assert len(pav.rtes) == 1 and pav.rtes[0].divisao == {r.id: 100.0}
    assert editor.consistencia() == []
    assert "000 aviso(s) / 000 erro(s)" in editor.rodape.text()
    editor._executar_dif(__import__("estructo.modelo.comandos", fromlist=["x"]).alterar(
        editor.edificio, pav.rtes[0].id, divisao={r.id: 60.0}))
    assert [g for g, _, _ in editor.consistencia()] == ["erro"]
    assert editor.mensagens.count() == 1


def test_dialogo_dados_rpu_devolve_unidades_internas(editor):
    d = editor.dados_rpu()
    d.largura.setValue(250.0)
    d.bordas["borda_direita"].buttons()[1].setChecked(True)
    v = d.valores()
    assert v["largura"] == pytest.approx(2.5) and v["borda_direita"] == "Inteiro"
    assert v["cobrimento_superior"] == pytest.approx(0.035) and v["perda_estimada"] == pytest.approx(0.15)
    d.accept()
    assert editor.proxima.largura == pytest.approx(2.5)


def test_abre_pela_janela_principal_no_pavimento_atual(qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    from tools.exemplo_3d import projeto_exemplo
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.definir_projeto(projeto_exemplo())
    ed = j._edificio_de_trabalho()
    pav = next(p for p in ed.pavimentos if p.lajes)
    j.pavimento_atual = pav.id
    editor = j.abrir_lajes_protendidas()
    assert editor is not None and editor.pavimento is pav
    assert editor.criar_rpu_com([pav.lajes[0].contorno[0], pav.lajes[0].contorno[1]])
    pilha = j.pilha_da_chave((ed.id, pav.id))
    assert pilha.canUndo()                     # pela pilha do projeto, a do pavimento do editor
    pilha.undo()
    assert pav.rpus == []
    editor.close()
