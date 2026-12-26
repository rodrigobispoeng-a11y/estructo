"""PRE.5a na tela: a janela da consistência mostra o apoio fora da cota e o corrige."""
import pytest

pytest.importorskip("PySide6")
from PySide6.QtWidgets import QPushButton

from estructo.modelo import apoios_pre_moldados as ap
from tests.test_apoio_viga_pre5a import vao
from tests.test_peca_pre_moldada_tela_pre4 import _janela_com


def _textos(jc):
    return [jc.lista.item(k).text() for k in range(jc.lista.count())]


def _linha(jc, trecho):
    return next(k for k, t in enumerate(_textos(jc)) if trecho in t)


def _botoes(jc):
    return {b.text(): b for b in jc.faixa_correcoes.findChildren(QPushButton) if not b.isHidden()}


def test_corrigir_pela_janela_da_consistencia(qtbot):
    p, e, v = vao(0.40)
    j = _janela_com(qtbot, p)
    j.mostrar_janela_consistencia()
    jc = j.janela_consistencia
    k = _linha(jc, "V1 fora da cota no topo do P1")
    jc.lista.setCurrentRow(k)
    assert "Impede o processamento" in jc.lista.item(k).toolTip()      # PRE.5c: erro, no alto da lista
    jc.lista.itemDoubleClicked.emit(jc.lista.item(k))
    assert set(_botoes(jc)) == set(ap.CORRECOES) - {ap.NIVEL} and jc.faixa_correcoes.isVisible()
    assert j._selecao_3d == frozenset({v.id, e.pilares[0].id})
    # só no P1: o P2 continua na lista
    _botoes(jc)[ap.TOPO].click()
    assert [q.desnivel_topo for q in e.pilares] == pytest.approx([0.61, 0.40])
    assert not any("topo do P1" in t for t in _textos(jc)) and any("topo do P2" in t for t in _textos(jc))
    j.pilha_desfazer.undo()
    # em todos os apoios, num Ctrl+Z só
    j.mostrar_janela_consistencia()
    jc.lista.setCurrentRow(_linha(jc, "topo do P1"))
    jc.em_todos.setChecked(True)
    qtbot.wait(20)                       # os botões novos aparecem na volta seguinte do laço
    _botoes(jc)[ap.DENTE].click()
    v = e.pavimentos[1].vigas[0]
    assert (v.dente_inicio_h, v.dente_fim_h) == pytest.approx((0.39, 0.39))
    assert not any("fora da cota" in t for t in _textos(jc)) and not _botoes(jc)
    j.pilha_desfazer.undo()
    assert e.pavimentos[1].vigas[0].dente_inicio_h == 0.0
    jc.close()


def test_modelo_alterado_com_a_janela_aberta(qtbot):
    from estructo.modelo import comandos as cmd
    p, e, _v = vao(0.40)
    j = _janela_com(qtbot, p)
    j.mostrar_janela_consistencia()
    jc = j.janela_consistencia
    jc.lista.setCurrentRow(_linha(jc, "topo do P1"))
    for q in list(e.pilares):
        assert j._executar_dominio(cmd.alterar(e, q.id, desnivel_topo=0.61))
    _botoes(jc)[ap.MOVER].click()
    assert e.pavimentos[1].vigas[0].dfs == 0.0 and "não vale mais" in j.statusBar().currentMessage()
    assert not any("topo do P" in t for t in _textos(jc))
    jc.close()


def test_apoio_em_outra_viga_e_aviso_na_lista(qtbot):
    from tests.test_apoio_viga_pre5c import T_INV, planta
    p, e, _v = planta(alt=0.50, **T_INV)
    for q in e.pilares:
        q.desnivel_topo = 0.61
    j = _janela_com(qtbot, p)
    j.mostrar_janela_consistencia()
    jc = j.janela_consistencia
    k = _linha(jc, "V2 fora da cota na aba da V3")
    assert "Impede" not in jc.lista.item(k).toolTip()
    jc.lista.setCurrentRow(k)
    assert set(_botoes(jc)) == {ap.MOVER, ap.DENTE}
    jc.em_todos.setChecked(True)
    _botoes(jc)[ap.DENTE].click()
    assert not any("V2" in t for t in _textos(jc))
    jc.close()


def test_edificio_moldado_no_local_nao_muda(qtbot):
    from estructo.modelo import pre_moldado as pm
    p, _e, _v = vao(0.40, tipo=pm.MOLDADA_NO_LOCAL)
    j = _janela_com(qtbot, p)
    assert j._itens_dos_apoios() == []
    j.mostrar_janela_consistencia()
    assert not j.janela_consistencia.faixa_correcoes.isVisible()
    j.janela_consistencia.close()
