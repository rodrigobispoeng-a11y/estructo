"""SE.3f: a sapata em malha na janela da interação, no visualizador de esforços e no relatório. Os números são os do `modelo_conjunto`, testado à parte."""
import numpy as np
import pytest

pytest.importorskip("PySide6")
pytest.importorskip("vtkmodules")

from estructo import unidades as un
from estructo.analitico import molas_blocos as mbl
from estructo.analitico import molas_sapatas as msa
from estructo.desenho import relatorio_interacao as ri
from estructo.fundacoes.interacao import modelo_conjunto as mc
from estructo.fundacoes.interacao import portico_com_fundacao as pf
from estructo.fundacoes.interacao import sapatas_do_conjunto as sac
from estructo.modelo import Criterio
from estructo_ui.janelas import esforcos_fundacao as ef
from estructo_ui.janelas import interacao_solo_estrutura as ise
from estructo_ui.janelas import mapa_sapata as ms
from estructo_ui.janelas.visualizador_esforcos import VisualizadorEsforcos
from tests.test_modelo_conjunto_se7 import resolver
from tests.test_sapata_portico_se3f import FORCAS, modelo
from tests.test_visualizador_fundacao_se7c import _escolher, _numero, _tabela


def janela(qtbot, **opcoes):
    ed, projeto = modelo(profundidade=0.6, **opcoes)
    j = ise.JanelaInteracao(projeto, ed, configurar=lambda novos: setattr(projeto, "criterios", novos),
                            calcular=lambda: mc.calcular(projeto, ed, resolver(FORCAS), sapatas=True))
    qtbot.addWidget(j)
    return ed, projeto, j


def linha(t, i):
    return [t.item(i, c).text() for c in range(t.columnCount())]


def test_janela_so_com_sapata(qtbot):
    _ed, _p, j = janela(qtbot)
    j.processar()
    [e] = j.modelo.sapatas_no_solo
    assert [j.fundacoes.isTabVisible(i) for i in range(3)] == [False, False, True] and j.fundacoes.currentIndex() == 2
    texto = linha(j.tabela_sapatas, 0)
    assert texto[:3] == ["S1", "P1", "240 × 160 × 60"] and texto[3] == un.formatar_numero(un.em_apresentacao(e.pior.tensao, "pressao"), 2) and texto[8] == e.situacao
    assert j.tabela_estacas.rowCount() == len(e.casos) and "Sapata S1" in j.titulo_estacas.text()
    assert j.abas.tabText(0) == "Tensões em planta" and j.pilha.currentWidget() is j.mapa
    assert not j.abas.isTabVisible(1) and not j.abas.isTabVisible(j.abas.indexOf(j.aba_armadura))
    maior = float(sac.envoltoria_dos_nos(j.modelo, e.id)[1].max())
    assert j.mapa.maximo == pytest.approx(un.em_apresentacao(maior, "pressao"))
    assert j.tabela_molas.rowCount() == len(j.modelo.malha_da_sapata(e.id).areas)
    j.abas.setCurrentWidget(j.aba_tensoes)
    assert "Sapata S1" in j.texto_tensoes.text() and j.tabela_tensoes.rowCount()
    assert "A sapata" in j.estado.text() and j.botao_portico.isEnabled() and j.botao_agregar.isEnabled() and "o peso da sapata" in j.nota.text()
    j.combinacao.setCurrentIndex(j.combinacao.findData("CAR1"))
    assert "CAR1" in j.mapa.legenda
    j.grab()


def test_sapata_na_base_dos_criterios(qtbot):
    ed, projeto, j = janela(qtbot)
    projeto.criterios.append(Criterio(msa.CRITERIO, msa.DOS_CRITERIOS, "edifício", ed.id))
    j.processar()
    assert not j.modelo.sapatas_no_solo and linha(j.tabela_sapatas, 0)[8] == "Base dos critérios" and j.tabela_blocos.rowCount() == 0
    assert "Nenhuma fundação" in j.estado.text() and not j.botao_portico.isEnabled()


def test_mapa_interpola_na_sapata_girada():
    """Um campo linear nos nós sai linear em qualquer ponto; fora da sapata, vazio."""
    ed, projeto = modelo(angulo=0.4, origem=(1.0, 2.0))
    m = mc.calcular(projeto, ed, resolver(FORCAS), sapatas=True)
    malha = m.malha_da_sapata(ed.pavimentos[0].sapatas[0].id)
    nos = malha.nos[malha.pilares:, :2]
    valores = 3.0 + 2.0 * nos[:, 0] - 5.0 * nos[:, 1]
    z = ms.na_grade(malha, valores, [1.1, 0.7, 9.0], [2.2, 1.8])
    assert z[:, :2] == pytest.approx(np.array([[3.0 + 2.0 * x - 5.0 * y for x in (1.1, 0.7)] for y in (2.2, 1.8)])) and np.isnan(z[:, 2]).all()


def test_reacoes_da_sapata_no_visualizador(qtbot):
    """A soma de Rz da tabela é a carga da combinação com o peso da sapata, em tf."""
    ed, projeto = modelo(profundidade=0.6)

    def resolve(p, e, chave):
        if not ef.e_da_fundacao(chave):
            return resolver(FORCAS)(p, e)
        q = mc.com_fundacao_discretizada(p, e, sapatas=True)
        return pf.montar(q, e, resolver(FORCAS)(q, e), chave[len(ef.PREFIXO):])
    j = VisualizadorEsforcos(projeto, ed, ef.PREFIXO + mbl.MINIMO, "N", resolver=resolve, em_segundo_plano=False)
    qtbot.addWidget(j)
    raiz = j.arvore.topLevelItem(0)
    assert "Sapatas (1)" in [raiz.child(i).text(0) for i in range(raiz.childCount())]
    j.acao_so_fundacao.setChecked(True)
    assert set(j.cena.diagramas) == {b.id for b in j.dados[0].barras if b.tipo == pf.MALHA}
    assert "molas_solo" in j.vista._atores_analiticos and "bloco" in j.vista._atores_analiticos
    j.acao_reacoes_solo.setChecked(True)
    _escolher(j, "ELU1")
    sapata = ed.pavimentos[0].sapatas[0]
    j.escolher(sapata.id)
    linhas = _tabela(j)
    assert j.tabela.horizontalHeaderItem(0).text() == "X (m)" and len(linhas) == len(j._molas) and j._atores["reacoes_solo"]
    parcelas = dict(j._combinacao().parcelas)
    total = parcelas["PP"] * (600.0 + 25.0 * 2.4 * 1.6 * 0.6) + parcelas["Variável"] * 150.0
    assert sum(_numero(x[4]) for x in linhas) == pytest.approx(un.de_interna(total, "forca", un.unidade_de_apresentacao("forca")), abs=0.005 * len(linhas))
    assert "Mola Z" in ef.texto_da_mola("S1", *next(iter(j._molas.values())))


def test_relatorio(tmp_path):
    from pypdf import PdfReader
    ed, projeto = modelo(lx=4.4, pilares=(-1.2, 1.2), profundidade=0.6)
    m = mc.calcular(projeto, ed, resolver({"PP": [(0.0, 700.0), (0.0, 400.0)], "Variável": [(25.0, 300.0), (0.0, 80.0)]}), sapatas=True)
    folhas = ri.gerar_pdf(projeto, ed, m, tmp_path / "r.pdf", "24/12/2026")
    leitor = PdfReader(tmp_path / "r.pdf")
    texto = " ".join("\n".join(p.extract_text() for p in leitor.pages).split())
    [e] = m.sapatas_no_solo
    assert folhas == len(leitor.pages) and "Sapata S1" in texto and "440 × 160 × 60" in texto and "Maior tensão característica na malha" in texto
    assert ri._p(e.pior.tensao) in texto and "Blocos sobre estacas" not in texto


def test_mola_da_sapata_embaixo_do_no():
    from estructo_ui.vista3d import analitico as an
    segs = an.molas_da_sapata([(0.0, 0.0, -1.0), (0.2, 0.0, -1.0), (0.0, 0.3, -1.0)])
    pontos = np.array([p for s in segs for p in s])
    assert pontos[:, 2].max() == -1.0 and pontos[:, 2].min() == pytest.approx(-1.4)
    da_origem = pontos[(np.abs(pontos[:, 0]) < 0.1) & (pontos[:, 1] == 0.0)]
    assert len(da_origem) == 16 and np.ptp(da_origem[:, 0]) < 0.2             # não encosta na do vizinho


def test_casos_que_mandam():
    """O relatório não perde o pior nem o que não atende."""
    ed, projeto = modelo(profundidade=0.6, tensao_admissivel=100.0)
    [e] = mc.calcular(projeto, ed, resolver(FORCAS), sapatas=True).sapatas_no_solo
    assert ri._casos_que_mandam(e) == list(e.casos)
    from dataclasses import replace
    casos = tuple(replace(e.casos[0], combinacao=f"C{i}", n=n, mx=10.0, my=0.0, maxima=q, verificacao=replace(e.casos[0].verificacao, admissivel=1000.0))
                  for i, (n, q) in enumerate([(100.0, 450.0), (150.0, 460.0), (200.0, 470.0), (300.0, 480.0)]))
    assert [c.combinacao for c in ri._casos_que_mandam(replace(e, casos=casos))] == ["C0", "C3"]
