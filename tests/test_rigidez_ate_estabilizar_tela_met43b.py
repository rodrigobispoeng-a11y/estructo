"""MET.43b: o botão «Repetir até estabilizar» da lista e a janela com as repetições."""
from __future__ import annotations

import pytest
from test_ligacoes_do_projeto_tela_met29 import edificio, j  # noqa: F401 (fixture)
from test_rigidez_ate_estabilizar_met43b import com_lei
from test_rigidez_no_portico_met43 import EI, L
from test_rigidez_no_portico_tela_met43 import molas

from estructo.aplicacoes import rigidez_ate_estabilizar as rep
from estructo.modelo import ligacoes_projeto as lgp


@pytest.fixture
def lista(j):  # noqa: F811
    w = j.ligacoes.abrir_lista()
    assert not w.botoes["repetir"].isEnabled()
    w.sugerir_bt.click()
    return w


def com(monkeypatch, lei, **k) -> None:
    """Troca os elementos finitos pela lei e, se dado, o limite."""
    original = rep.repetir
    monkeypatch.setattr(rep, "repetir", lambda *a, **b: original(*a, **b, calcular=lei))
    for nome, valor in k.items():
        monkeypatch.setattr(rep, nome, valor)


def janela(j):  # noqa: F811
    from estructo_ui.janelas.repetir_rigidez import JanelaRepetirRigidez
    return next((w for w in j.ligacoes.lista.findChildren(JanelaRepetirRigidez)), None)


def test_estavel_vai_ao_modelo_num_desfazer_so(j, lista, qtbot, monkeypatch):  # noqa: F811
    com(monkeypatch, com_lei(lambda _m: 6 * EI / L))
    qtbot.waitUntil(lista.botoes["repetir"].isEnabled)
    lista.botoes["repetir"].click()
    w = janela(j)
    assert "estabilizou em 2 repetições" in w.estado.text() and w.usar_bt.isHidden()
    entram = [x for x in edificio(j).ligacoes_projeto if x.no in (lgp.MESA, lgp.BASE)]
    assert w.tabela.topLevelItemCount() == len(entram)
    da_viga = next(i for k in range(len(entram)) if (i := w.tabela.topLevelItem(k)).text(0) == next(x.nome for x in entram if x.no == lgp.MESA))
    linhas = [da_viga.child(k) for k in range(2)]
    assert linhas[0].text(1) == "engastada" and linhas[0].text(2).startswith("semirrígida, ") and linhas[1].text(1) == linhas[1].text(2) == linhas[0].text(2)
    assert len(molas(j)) == 1
    w.close()
    j.desfazer_modelo()
    assert not molas(j) and not any(x.resultado for x in edificio(j).ligacoes_projeto)


def test_no_limite_so_muda_com_o_botao(j, lista, qtbot, monkeypatch):  # noqa: F811
    com(monkeypatch, com_lei(lambda m: 20 * EI / L * max(0.05, 1 - m / 80), ini=20 * EI / L), LIMITE=2)
    qtbot.waitUntil(lista.botoes["repetir"].isEnabled)
    lista.botoes["repetir"].click()
    w = janela(j)
    assert "ainda muda depois de 2 repetições" in w.estado.text() and "Por resolver" in w.detalhes.text() and "O modelo não mudou" in w.detalhes.text()
    assert not molas(j) and not w.usar_bt.isHidden()
    w.usar_bt.click()
    assert molas(j) and w.usar_bt.isHidden() and "levada ao modelo" in w.detalhes.text()
    w.limite.setValue(12)
    w.repetir_bt.click()
    assert "estabilizou" in w.estado.text() and "Por resolver" not in w.detalhes.text()


def test_recusada_pelo_programa_a_repeticao_fica_na_janela(j, lista, qtbot, monkeypatch):  # noqa: F811
    com(monkeypatch, com_lei(lambda _m: 6 * EI / L))
    qtbot.waitUntil(lista.botoes["repetir"].isEnabled)
    with monkeypatch.context() as m:
        m.setattr(type(j.ligacoes), "executar", lambda *_a: False)
        lista.botoes["repetir"].click()
    w = janela(j)
    assert not molas(j) and "O modelo não mudou" in w.detalhes.text() and not w.usar_bt.isHidden()
    w.usar_bt.click()
    assert len(molas(j)) == 1


def test_cancelar_nao_muda_o_modelo(j, lista, qtbot, monkeypatch):  # noqa: F811
    from estructo_ui import ligacoes_tela

    def parar(*_a, **_k):
        raise ligacoes_tela._Parar
    monkeypatch.setattr(rep, "repetir", parar)
    qtbot.waitUntil(lista.botoes["repetir"].isEnabled)
    lista.botoes["repetir"].click()
    assert janela(j) is None and "cancelada" in lista.aviso.text() and not molas(j)
