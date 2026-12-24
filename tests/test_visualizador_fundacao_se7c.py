"""SE.7c: o pórtico com a fundação no visualizador de esforços."""
import pytest

pytest.importorskip("PySide6")
pytest.importorskip("vtkmodules")

from estructo.analitico import molas_blocos as mbl
from estructo.fundacoes.interacao import portico_com_fundacao as pf
from estructo_ui.janelas import esforcos_fundacao as ef
from estructo_ui.janelas.visualizador_esforcos import VisualizadorEsforcos
from tests.test_modelo_conjunto_se7 import quatro, resolver
from tests.test_portico_com_fundacao_se7c import FORCAS, MOLAS, montado


@pytest.fixture
def janela(qtbot):
    ed, projeto, _m = quatro(fatores=MOLAS)

    def resolve(p, e, chave):
        return montado(e, p, chave[len(ef.PREFIXO):]) if ef.e_da_fundacao(chave) else resolver(FORCAS)(p, e)
    j = VisualizadorEsforcos(projeto, ed, ef.PREFIXO + mbl.MINIMO, "N", resolver=resolve, em_segundo_plano=False)
    qtbot.addWidget(j)
    return j


def _escolher(j, nome):
    j.combinacao.setCurrentIndex(next(i for i in range(j.combinacao.count()) if tuple(j.combinacao.itemData(i)) == ("comb", nome)))


def _tabela(j):
    return [[j.tabela.item(r, c).text() for c in range(j.tabela.columnCount())] for r in range(j.tabela.rowCount())]


def _numero(t):
    return float(t.replace(" ", "").replace(",", "."))


def test_modelos_na_lista_e_diagramas_das_estacas(janela):
    j = janela
    assert [j.modelo.itemText(i) for i in range(3)] == ["Pórtico espacial", "Pórtico com a fundação (molas mínimas)",
                                                       "Pórtico com a fundação (molas máximas)"]
    assert not j._widgets_grupos["Interação com o solo"][0].isHidden() and not j.acao_recalques.isEnabled()
    estacas = {b.id for b in j.dados[0].barras if b.tipo == pf.ESTACA}
    pilares = {b.id for b in j.dados[0].barras if b.tipo == "portico"}
    assert estacas and pilares and set(j.cena.diagramas) == estacas | pilares
    assert {"estaca", "bloco", "pilar"} <= set(j.vista._atores_analiticos)
    textos = [j.arvore.topLevelItem(0).child(i).text(0) for i in range(j.arvore.topLevelItem(0).childCount())]
    assert "B1 (4 estacas)" in textos
    j.acoes_tipos["estaca"].setChecked(False)
    assert set(j.cena.diagramas) == pilares


def test_somente_a_fundacao(janela):
    j = janela
    j.acao_so_fundacao.setChecked(True)
    estacas = {b.id for b in j.dados[0].barras if b.tipo == pf.ESTACA}
    assert set(j.cena.diagramas) == estacas and "pilar" not in j.vista._atores_analiticos
    j.acao_so_fundacao.setChecked(False)
    assert "pilar" in j.vista._atores_analiticos


def test_reacoes_do_solo_e_tabela_da_estaca(janela):
    """Ligar as reações sai da envoltória; a soma de Rz das quatro tabelas é a carga da combinação, em tf."""
    j = janela
    j.acao_reacoes_solo.setChecked(True)
    assert j.combinacao.currentData()[0] == "comb" and j._atores["reacoes_solo"]
    _escolher(j, "ELU1")
    soma = 0.0
    for i in range(4):
        j.escolher(pf.elemento_da_estaca(j.edificio.pavimentos[0].blocos[0], i))
        linhas = _tabela(j)
        assert len(linhas) == len(j._molas) // 4
        soma += sum(_numero(x[3]) for x in linhas)
    from tests.test_portico_molas_reacoes_se3e import PESO
    from estructo import unidades as un
    total = 1.4 * (1200.0 + PESO)
    assert soma == pytest.approx(un.de_interna(total, "forca", un.unidade_de_apresentacao("forca")), abs=0.005 * len(j._molas))
    j.acao_reacoes_solo.setChecked(False)
    assert "reacoes_solo" not in j._atores and j._atores


def test_tabela_de_esforcos_da_estaca(janela):
    """Sem as reações ligadas, a tabela lista os esforços da estaca; a maior normal no PP é a carga ÷ 4 (menos a mola da cabeça)."""
    from estructo import unidades as un
    from tests.test_portico_molas_reacoes_se3e import PESO
    j = janela
    j.combinacao.setCurrentIndex(next(i for i in range(j.combinacao.count()) if tuple(j.combinacao.itemData(i)) == ("caso", "PP")))
    j.escolher(pf.elemento_da_estaca(j.edificio.pavimentos[0].blocos[0], 0))
    normais = [_numero(x[2]) for x in _tabela(j)]
    assert normais and max(map(abs, normais)) == pytest.approx(
        un.de_interna((1000.0 + PESO) / 4, "forca", un.unidade_de_apresentacao("forca")), rel=0.02)


def test_mola_do_solo_em_ziguezague(janela):
    """SE.7d: cada nó de estaca tem uma mola horizontal e uma vertical presas nele, e some com «Molas» desligado ou com as setas das reações."""
    from estructo_ui.vista3d import analitico as an
    segs = an.mola_do_solo((1.0, 2.0, -3.0), 0.5)
    dos_fios = [s for s in segs if s[0] == (1.0, 2.0, -3.0)]
    assert len(dos_fios) == 2 and all(p[1] == 2.0 for s in segs for p in s)
    assert max(p[0] for s in segs for p in s) == pytest.approx(2.1) and min(p[2] for s in segs for p in s) == pytest.approx(-4.1)      # 2,2 · 0,5 m
    j = janela

    molas, = j.vista._atores_analiticos["molas_solo"]
    assert molas.GetMapper().GetInput().GetNumberOfCells() == len(j._molas) * len(segs) and molas.GetVisibility()
    j.acao_reacoes_solo.setChecked(True)
    j.acoes_camadas["apoios"].setChecked(False)
    j.acoes_camadas["apoios"].setChecked(True)
    assert not j.vista._atores_analiticos["molas_solo"][0].GetVisibility()
    j.acao_reacoes_solo.setChecked(False)
    assert j.vista._atores_analiticos["molas_solo"][0].GetVisibility()
    j.acoes_apoios["mola"].setChecked(False)
    assert "molas_solo" not in j.vista._atores_analiticos


def test_coeficientes_sob_o_cursor(janela):
    j = janela
    no_id, (n, k) = next(iter(j._molas.items()))
    j.vista.resize(900, 700)
    x, y = j.vista.pixels_dos_pontos([(n.x, n.y, n.z)])[0]
    assert j.mola_no_pixel(x, y) in j._molas
    assert j.mola_no_pixel(x + 5000, y) is None
    texto = ef.texto_da_mola("B1 E1", n, k, (1.0, 2.0, 3.0))
    assert "Mola X" in texto and "Mola Z" in texto and "Reação do solo" in texto


def test_sem_sondagem_volta_ao_modelo_da_tela(qtbot):
    """Achado da revisão: a lista ficava no pórtico com a fundação, com os diagramas do comum."""
    from estructo_ui.janelas.visualizador_esforcos import resolver_modelo
    ed, projeto, _m = quatro(fatores=MOLAS)
    ed.pavimentos[0].sondagens.clear()
    j = VisualizadorEsforcos(projeto, ed, "", "N", resolver=resolver_modelo, em_segundo_plano=False)
    qtbot.addWidget(j)
    j.modelo.setCurrentIndex(2)
    assert j.modelo.currentData() == "" and "não calculado" in j.titulo_dados.text() and not j._molas


def test_mesma_combinacao_nas_molas_maximas(janela):
    j = janela
    _escolher(j, "ELU2")
    j.acao_reacoes_solo.setChecked(True)
    j.modelo.setCurrentIndex(2)
    assert tuple(j.combinacao.currentData()) == ("comb", "ELU2") and j._atores["reacoes_solo"]


def test_portico_comum_nao_muda(janela):
    j = janela
    j.acao_reacoes_solo.setChecked(True)
    j.modelo.setCurrentIndex(0)
    assert not j._molas and not j.acao_reacoes_solo.isChecked() and j._widgets_grupos["Interação com o solo"][0].isHidden()
    assert j.piso_inicial.isEnabled() and j.acao_recalques.isEnabled()
