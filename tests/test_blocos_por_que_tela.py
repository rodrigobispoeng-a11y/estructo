"""Q.8b7: «Por quê?» no visualizador do bloco: clique na barra no 3D escolhe a linha da tabela; botão e duplo clique
abrem a árvore da barra."""
from __future__ import annotations

import pytest

pytest.importorskip("PySide6")

from estructo.fundacoes.blocos import por_que as pq  # noqa: E402
from estructo_ui.blocos import visualizador as vz  # noqa: E402


@pytest.fixture
def janela(qtbot):
    j = vz.exemplo()
    qtbot.addWidget(j)
    j.resize(1200, 800)
    j.vista3d.imagem(800, 600)                       # câmera e tamanho da janela do VTK definidos
    return j


def test_clique_no_meio_da_barra_escolhe_a_linha(janela):
    v3 = janela.vista3d
    tirante = next(b for b in v3.cena.barras if b.tipo == "tirante" and abs(b.forca) > 1e-6)
    meio = tuple((tirante.a[k] + tirante.b[k]) / 2 for k in range(3))
    x, y = v3.ponto_na_tela(meio)
    assert v3.barra_em(x, y) == tirante.nome
    assert v3.barra_em(-500, -500) is None           # longe de tudo: nenhuma
    recebidos = []
    v3.barraClicada.connect(recebidos.append)
    v3.barraClicada.emit(tirante.nome)               # o mesmo caminho do clique do interator
    assert recebidos == [tirante.nome]
    assert janela.destaque == tirante.nome
    assert janela.abas.currentWidget() is janela.tab_barras
    assert janela.botao_por_que.isEnabled()


def test_por_que_abre_a_arvore_da_barra_escolhida(janela, qtbot):
    assert not janela.botao_por_que.isEnabled()
    biela = next(b for b in janela.vista3d.cena.barras if b.tipo == "biela" and b.forca < 0)
    assert janela.escolher_barra(biela.nome)
    arv = janela.arvore_por_que()
    assert arv.titulo == biela.nome
    titulos = [f.titulo for f in arv.filhos]
    assert titulos[0] == "Combinação" and arv.filhos[0].valor == janela.explicacao.text()
    assert sum(t.startswith("Equilíbrio do nó") for t in titulos) == 2
    assert sum(t.startswith("Tensão") for t in titulos) == 2
    janela.botao_por_que.click()
    d = janela.dialogo_por_que
    qtbot.addWidget(d)
    assert d.lista.topLevelItem(0).text(0) == biela.nome
    assert d.copiar() == pq.texto(arv)
    assert not janela.escolher_barra("Tirante X–Y")


class _Evento:
    def __init__(self, x, y):
        self.p = (int(round(x)), int(round(y)))

    def GetEventPosition(self):  # noqa: N802 (nome do VTK)
        return self.p


def test_apertar_e_soltar_no_mesmo_lugar_e_clique_arrastar_e_orbita(janela):
    v3 = janela.vista3d
    tirante = next(b for b in v3.cena.barras if b.tipo == "tirante" and abs(b.forca) > 1e-6)
    x, y = v3.ponto_na_tela(tuple((tirante.a[k] + tirante.b[k]) / 2 for k in range(3)))
    recebidos = []
    v3.barraClicada.connect(recebidos.append)
    v3._aperta(_Evento(x, y), "")
    v3._solta(_Evento(x + 40, y), "")                # arrastou: órbita, sem escolha
    assert recebidos == []
    v3._aperta(_Evento(x, y), "")
    v3._solta(_Evento(x + 1, y), "")
    assert recebidos == [tirante.nome]


def test_por_que_do_no_e_da_reacao_pela_aba(janela, qtbot):
    janela.abas.setCurrentWidget(janela.tab_nos)
    assert not janela.botao_por_que.isEnabled()
    janela.tab_nos.selectRow(0)
    assert janela.alvo_por_que()[0] == "no" and janela.botao_por_que.isEnabled()
    assert janela.arvore_por_que().titulo.startswith("Nó ")
    janela.abas.setCurrentWidget(janela.tab_reacoes)
    janela.tab_reacoes.selectRow(1)
    assert janela.alvo_por_que() == ("reacao", "E2")
    janela.botao_por_que.click()
    d = janela.dialogo_por_que
    qtbot.addWidget(d)
    assert d.lista.topLevelItem(0).text(0) == "Reação da estaca E2"
