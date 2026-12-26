"""PRE.10d: as combinações das etapas de montagem na lista «Resultado» da interação solo-estrutura, e a lista «Modelo» do visualizador de esforços
que acompanha as etapas.

Oráculo da interação: a etapa com tudo montado, γf 1,40 e o dobro da permanente é o edifício com o dobro da carga, calculado sozinho."""
import copy
import time

import numpy as np
import pytest
from PySide6.QtCore import QSettings, QTimer

from estructo.fundacoes.interacao import bacia as ba
from estructo.fundacoes.interacao import modelo_conjunto as mc
from estructo.fundacoes.interacao import sapatas_do_conjunto as sac
from estructo.modelo import etapas_montagem as em
from estructo.modelo.ids import novo_id
from estructo_ui.janelas import interacao_solo_estrutura as ise
from estructo_ui.janelas import visualizador_esforcos as jv
from estructo_ui.janelas.etapas_montagem import DefinirEtapas
from tests.test_etapas_no_calculo_pre10 import _etapa, _resolver
from tests.test_etapas_nos_resultados_pre10b import _sapata, _sobre_o_solo, _tudo


def _janela(qtbot, projeto, ed):
    j = ise.JanelaInteracao(projeto, ed, calcular=lambda: mc.calcular(projeto, ed, sapatas=True))
    qtbot.addWidget(j)
    j.processar()
    assert j.modelo is not None, j.estado.text()
    return j


def _itens(combo):
    return [(combo.itemText(i), combo.itemData(i)) for i in range(combo.count()) if combo.itemText(i)]             # sem os separadores


def _escolher(j, nome):
    k = j.combinacao.findData(nome)
    assert k >= 0, nome
    j.combinacao.setCurrentIndex(k)


def _linhas(t):
    return [[t.item(i, c).text() for c in range(t.columnCount())] for i in range(t.rowCount())]


# --- interação solo-estrutura ----------------------------------------------------------------------------------------------------------------
def test_lista_traz_as_combinacoes_de_cada_etapa(qtbot):
    j = _janela(qtbot, *_sobre_o_solo("bloco", [_tudo(), _tudo(nome="Içamento", permanente=2.0)]))
    itens, m = _itens(j.combinacao), j.modelo
    n = len(m.combinacoes)
    assert [t for t, _d in itens[:2]] == [t for t, _f in ise.ENVOLTORIAS] and [d for _t, d in itens[2:2 + n]] == [c.nome for c in m.combinacoes]
    assert itens[2 + n:] == [(f"{c.nome} ({e}) ({c.finalidade})", f"{c.nome} ({e})") for e, x in m.etapas for c in x.combinacoes]
    assert {e for e, _x in m.etapas} == {"Etapa 1", "Içamento"}


def test_sem_etapas_a_lista_fica_como_era(qtbot):
    j = _janela(qtbot, *_sobre_o_solo("bloco"))
    assert j.combinacao.count() == 2 + len(j.modelo.combinacoes) and not j.sem_etapa.text()


@pytest.mark.parametrize("fundacao", ("tubulão", "bloco"))
def test_combinacao_da_etapa_e_a_do_edificio_com_o_dobro_da_carga(qtbot, fundacao):
    """Diagramas, maiores esforços e molas do solo de cada combinação da etapa. Sem carga variável, as de mesmo nome têm as mesmas parcelas."""
    j, d = _janela(qtbot, *_sobre_o_solo(fundacao, [_tudo(permanente=2.0)])), _janela(qtbot, *_sobre_o_solo(fundacao, q=600.0))
    aba = 1 if fundacao == "tubulão" else 0
    assert j.fundacoes.currentIndex() == d.fundacoes.currentIndex() == aba
    (_nome, da_etapa), = j.modelo.etapas
    assert len(da_etapa.combinacoes) == 5
    for c in da_etapa.combinacoes:
        _escolher(j, f"{c.nome} (Etapa 1)")
        _escolher(d, c.nome)
        for g in ise.DIAGRAMAS:
            assert j.figura.extremos(g) == pytest.approx(d.figura.extremos(g), rel=1e-6, abs=1e-6)
        assert [x[:4] for x in _linhas(j.tabela_extremos)] == [x[:4] for x in _linhas(d.tabela_extremos)]
        assert {x[4] for x in _linhas(j.tabela_extremos)} == {f"{c.nome} (Etapa 1)"}
        assert _linhas(j.tabela_molas) == _linhas(d.tabela_molas)
    j.abas.setCurrentWidget(j.aba_tensoes)
    d.abas.setCurrentWidget(d.aba_tensoes)
    if fundacao == "bloco":
        assert "(Etapa 1)" in j.texto_tensoes.text() and [x[:5] for x in _linhas(j.tabela_tensoes)] == [x[:5] for x in _linhas(d.tabela_tensoes)]


def test_sapata_na_combinacao_da_etapa(qtbot):
    j, d = _janela(qtbot, *_sapata([_tudo(permanente=2.0)])), _janela(qtbot, *_sapata(q=120.0))
    c = next(c.nome for c in j.modelo.combinacoes if c.finalidade == ise.cb.CARACTERISTICA)
    _escolher(j, f"{c} (Etapa 1)")
    _escolher(d, c)
    assert _linhas(j.tabela_molas) == _linhas(d.tabela_molas) and j.tabela_molas.rowCount() > 4


def test_sapata_com_a_malha_da_etapa(qtbot):
    """Só o P1 de pé: a malha da etapa é outra, e a tabela sai nos nós dela, com a resultante no solo igual ao N no fundo."""
    projeto, ed = _sapata([_etapa({"A": 1, "B": -1}, {"A": 0, "B": -1})], altura=0.30)
    ed.pre_moldado.regioes.append(em.RegiaoMontagem("B", "B"))
    ed.pilares[1].regiao = ed.pavimentos[1].vigas[0].regiao = "B"
    for lance in ed.pilares[1].lances:
        lance.b = lance.h = 0.15
    j = _janela(qtbot, projeto, ed)
    (e,), (_nome, da_etapa), = j.modelo.sapatas_no_solo, *j.modelo.etapas
    c = next(c for c in e.casos if c.combinacao.endswith("(Etapa 1)"))
    _escolher(j, c.combinacao)
    malha = da_etapa.malha_da_sapata(e.id, c.modelo)
    assert j.tabela_molas.rowCount() == len(malha.locais) != len(j.modelo.malha_da_sapata(e.id, c.modelo).locais)
    q, _q = sac.envoltoria_dos_nos(da_etapa, e.id, c.combinacao.removesuffix(" (Etapa 1)"), c.modelo)
    assert float(np.dot(q, malha.areas)) == pytest.approx(c.n, rel=1e-6)
    j.grab()


def test_fundacao_ainda_sem_pilar_na_etapa(qtbot):
    """Um bloco sob cada pilar e o P2 ainda não montado na etapa: o bloco dele diz por que não tem resultado."""
    projeto, ed = _sobre_o_solo("bloco", [_etapa({"A": 1, "B": -1}, {"A": 0, "B": -1})])
    um, = ed.pavimentos[0].blocos
    dois = copy.deepcopy(um)
    dois.id, dois.nome, dois.origem = novo_id(), "B2", (8.0, 0.0)
    um.origem, um.pilares, dois.pilares = (0.0, 0.0), [ed.pilares[0].id], [ed.pilares[1].id]
    ed.pavimentos[0].blocos.append(dois)
    ed.pilares[1].x = 8.0
    ed.pavimentos[1].vigas[0].pontos = [(0.0, 0.0), (8.0, 0.0)]
    ed.pre_moldado.regioes.append(em.RegiaoMontagem("B", "B"))
    ed.pilares[1].regiao = ed.pavimentos[1].vigas[0].regiao = "B"
    j = _janela(qtbot, projeto, ed)
    (_nome, da_etapa), = j.modelo.etapas
    nela = {e.id for e in da_etapa.elementos}
    linhas = {j.tabela_blocos.item(i, 0).data(ise.DADO).id: i for i in range(j.tabela_blocos.rowCount())}
    fora, = set(linhas) - nela
    dentro, = nela
    nome = next(n for n, f in j.modelo.combinacoes_das_etapas()[0] if f == ise.cb.CARACTERISTICA)
    _escolher(j, nome)
    j.tabela_blocos.selectRow(linhas[fora])
    assert not j.sem_etapa.isHidden() and "ainda não há pilar de pé" in j.sem_etapa.text() and j.figura.vazia == j.sem_etapa.text() and nome in j.sem_etapa.text() and j.tabela_extremos.rowCount() == 0
    j.abas.setCurrentWidget(j.aba_tensoes)
    assert "ainda não há pilar de pé" in j.texto_tensoes.text() and j.tabela_tensoes.rowCount() == 0
    j.tabela_blocos.selectRow(linhas[dentro])
    assert j.sem_etapa.isHidden() and j.tabela_extremos.rowCount() > 0 and j.tabela_tensoes.rowCount() > 0
    j.grab()


def test_bacia_so_da_estrutura_acabada(qtbot):
    j = _janela(qtbot, *_sobre_o_solo("bloco", [_tudo(permanente=2.0)]))
    j.abas.setCurrentWidget(j.bacia)
    assert j.bacia.pilares.rowCount() == 2
    nome = next(n for n, f in j.modelo.combinacoes_das_etapas()[0] if f == ise.cb.CARACTERISTICA)
    _escolher(j, nome)
    assert "estrutura acabada" in j.bacia.texto.text() and j.bacia.pilares.rowCount() == 0
    with pytest.raises(ValueError, match="estrutura acabada"):
        ba.calcular(j.modelo, nome)
    j.combinacao.setCurrentIndex(1)
    assert j.bacia.pilares.rowCount() == 2


# --- visualizador de esforços ------------------------------------------------------------------------------------------------------------------
@pytest.fixture
def visualizador(qtbot, tmp_path):
    QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope, str(tmp_path))
    p, e, _r = _resolver(_etapa({"A": 3, "B": 3}, {"A": 1, "B": 1}))
    j = jv.VisualizadorEsforcos(p, e, "", "Fx", em_segundo_plano=False)
    qtbot.addWidget(j)
    return j


def _montagem(j):
    return [t for t, d in _itens(j.modelo) if str(d).startswith(jv.ETAPA)]


def _conferir(j):
    """Duas voltas do relógio: o conteúdo só é conferido quando os comandos param. Sem depender da carga da máquina (PRE.10e)."""
    j._tempo_do_conteudo = 0.0
    j.conferir_modelos()
    j.conferir_modelos()


def _definir(j, etapas):
    comando = DefinirEtapas(j.projeto, j.edificio, j.edificio.pre_moldado.regioes, etapas)
    comando.redo()
    _conferir(j)
    return comando


def _mostrar(j, trecho):
    j.modelo.setCurrentIndex(next(i for i in range(j.modelo.count()) if trecho in j.modelo.itemText(i)))


def _topo(j):
    return max(n.z for n in j.dados[0].nos)


def test_lista_acompanha_a_etapa_nova_renomeada_e_apagada(visualizador):
    j = visualizador
    antes, um = j.dados, copy.deepcopy(j.edificio.pre_moldado.etapas[0])
    dois = _etapa({"A": 5, "B": 5}, {"A": 5, "B": 5}, nome="Etapa 2")
    _definir(j, [um, dois])
    assert _montagem(j) == ["Pórtico na montagem (Etapa 1)", "Pórtico na montagem (Etapa 2)"]
    um = copy.deepcopy(um)
    um.nome = "Torre"
    comando = _definir(j, [dois, um])
    assert _montagem(j) == ["Pórtico na montagem (Etapa 2)", "Pórtico na montagem (Torre)"]
    comando.undo()
    j.conferir_modelos()
    assert _montagem(j) == ["Pórtico na montagem (Etapa 1)", "Pórtico na montagem (Etapa 2)"]
    _definir(j, [])
    assert not _montagem(j)
    assert j.dados is antes and j.modelo.currentText() == "Pórtico espacial" and j.botao_recalcular.isHidden()      # nada foi calculado de novo


def test_etapa_na_tela_que_muda_oferece_o_calculo(visualizador):
    j = visualizador
    _mostrar(j, "Etapa 1")
    assert _topo(j) == pytest.approx(12.0) and j.botao_recalcular.isHidden()
    j.combinacao.setCurrentIndex(j.combinacao.count() - 1)
    antes, combinacao = j.dados, j.combinacao.currentText()
    nova = copy.deepcopy(j.edificio.pre_moldado.etapas[0])
    nova.montada = {"A": 1, "B": 1}
    _definir(j, [nova])
    assert j.dados is antes and not j.botao_recalcular.isHidden()
    j.botao_recalcular.click()
    assert _topo(j) == pytest.approx(4.0) and j.botao_recalcular.isHidden() and j.combinacao.currentText() == combinacao


def test_etapa_na_tela_que_e_apagada(visualizador):
    """Fica na tela e na lista, marcada, até se escolher outro modelo; desfeita a exclusão, volta ao nome dela."""
    j = visualizador
    _mostrar(j, "Etapa 1")
    antes = j.dados
    comando = _definir(j, [])
    assert j.modelo.currentText() == "Pórtico na montagem (Etapa 1) (não existe mais)" and j.dados is antes and j.botao_recalcular.isHidden()
    comando.undo()
    _conferir(j)
    assert j.modelo.currentText() == "Pórtico na montagem (Etapa 1)" and j.dados is antes and j.botao_recalcular.isHidden()     # o modelo é o mesmo
    comando.redo()
    j.conferir_modelos()
    _mostrar(j, "Pórtico espacial")
    assert not _montagem(j)


def test_relogio_durante_o_calculo_nao_solta_a_lista_do_que_esta_na_tela(qtbot, tmp_path):
    """O relógio da lista anda no laço de espera do cálculo: escolher a etapa logo depois de um comando não pode deixar a lista num modelo e a tela
    com os esforços de outro."""
    QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope, str(tmp_path))
    p, e, _r = _resolver(_etapa({"A": 3, "B": 3}, {"A": 1, "B": 1}))
    j = jv.VisualizadorEsforcos(p, e, "", "Fx", em_segundo_plano=True)
    qtbot.addWidget(j)
    resolver, passou = j._resolver, []

    def devagar(*args):
        time.sleep(0.5)
        return resolver(*args)
    j._resolver = devagar
    um = copy.deepcopy(e.pre_moldado.etapas[0])
    DefinirEtapas(p, e, e.pre_moldado.regioes, [um, _etapa({"A": 5, "B": 5}, {"A": 5, "B": 5}, nome="Etapa 2")]).redo()
    QTimer.singleShot(100, lambda: (j.conferir_modelos(), passou.append(j.modelo.currentText())))
    _mostrar(j, "Etapa 1")
    assert passou == ["Pórtico na montagem (Etapa 1)"] == [j.modelo.currentText()]
    assert _topo(j) == pytest.approx(12.0) and j.modelo.currentData() == j._chave_aberta
    j.conferir_modelos()
    assert len(_montagem(j)) == 2 and j.modelo.currentData() == j._chave_aberta


def test_recalcular_traz_os_nomes_e_as_pecas_de_agora(visualizador):
    j = visualizador
    _mostrar(j, "Etapa 1")
    pilar = j.edificio.pilares[0]
    cargas = []
    original = j.vista.cena.carregar
    j.vista.cena.carregar = lambda e: (cargas.append(e), original(e))
    pilar.nome = "P77"
    nova = copy.deepcopy(j.edificio.pre_moldado.etapas[0])
    nova.montada = {"A": 1, "B": 1}
    _definir(j, [nova])
    assert not cargas                                  # nada se refaz antes do botão
    j.botao_recalcular.click()
    assert cargas == [j.edificio] and j.vista.nomes_elementos[pilar.id] == "P77"
    _mostrar(j, "Pórtico espacial")
    _mostrar(j, "Etapa 1")
    assert len(cargas) == 1                            # sem mudança, a cena fica
