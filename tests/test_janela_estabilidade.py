"""S.11c2: janela «Estabilidade global» (aba Análise › Estabilidade). O cálculo é o de `estabilidade.do_edificio`,
testado em `test_estabilidade_favt`; aqui só a tela: linhas, unidades, árvore de explicação e o botão."""
import pytest
from PySide6.QtCore import QSettings

from estructo.analitico import estabilidade as es
from estructo.unidades import KN_POR_TF
from estructo_ui.janelas import em_segundo_plano
from estructo_ui.janelas.estabilidade_global import JanelaEstabilidadeGlobal, situacao_dos_deslocamentos
from test_estabilidade_alfa import _balanco


@pytest.fixture(scope="module")
def relatorio():
    proj, ed = _balanco()
    return es.do_edificio(proj, ed)


def test_tabelas_unidades_e_explicacao(qtbot, relatorio):
    j = JanelaEstabilidadeGlobal(relatorio, "C")
    qtbot.addWidget(j)
    assert j.casos.topLevelItemCount() == len(relatorio.casos) == 1
    assert j.combinacoes.topLevelItemCount() == len(relatorio.combinacoes) > 0
    caso = relatorio.casos[0]
    item = j.casos.topLevelItem(0)
    assert item.text(0) == "Vento 0°"
    assert item.text(2) == f"{caso.ctot / KN_POR_TF:.1f}".replace(".", ",")          # tf na tela
    assert j.casos.headerItem().text(2) == "CTot (tf)"
    assert item.text(7) == f"{caso.alfa.valor:.3f}".replace(".", ",")
    assert "nós fixos (α)" in item.text(9)
    j.unidades.setCurrentIndex(1)                                                      # kN
    assert j.casos.topLevelItem(0).text(2) == f"{caso.ctot:.1f}".replace(".", ",")
    assert j.casos.headerItem().text(4) == "M1 (kN·m)"
    # a primeira combinação vem selecionada com a explicação aberta
    linhas = j.texto_explicacao()
    assert linhas[0].startswith("FAVt da ") and any("15.5.3" in t for t in linhas)
    j.casos.setCurrentItem(j.casos.topLevelItem(0))
    linhas = j.texto_explicacao()
    assert linhas[0].startswith("γz do Vento 0°") and any("15.5.2" in t for t in linhas)
    assert any(t.strip().startswith("CTot = ") and t.rstrip().endswith("kN (verticais × 1)") for t in linhas)
    j.unidades.setCurrentIndex(0)                                                      # tf também na explicação
    assert any(t.strip() == f"CTot = {caso.ctot / KN_POR_TF:.4g} tf (verticais × 1)".replace(".", ",")
               for t in j.texto_explicacao())
    assert j.combinacoes.currentItem() is None
    assert "o vento <b>entra</b> no dimensionamento" in j.resumo.text() and "desaprumo fica fora do pórtico" in j.resumo.text()   # D-2242


def test_botao_da_aba_analise(qtbot, tmp_path, monkeypatch, relatorio):
    from estructo.modelo import Obra
    from estructo_ui.janela_principal import JanelaPrincipal
    monkeypatch.setattr(em_segundo_plano, "executar", lambda funcao, _texto, _pai=None: funcao())
    j = JanelaPrincipal(QSettings(str(tmp_path / "pref.ini"), QSettings.Format.IniFormat))
    qtbot.addWidget(j)
    proj, _ed = _balanco()
    proj.obra = Obra("X", autores=["A"])
    j.definir_projeto(proj)
    assert j.registro.implementado("analise.estabilidade")
    janela = j.abrir_estabilidade_global(calcular=lambda: relatorio)
    qtbot.addWidget(janela)
    assert janela.isVisible() and janela.casos.topLevelItemCount() == 1


def test_grafico_polar(qtbot, relatorio):
    j = JanelaEstabilidadeGlobal(relatorio, "C")
    qtbot.addWidget(j)
    j.show()
    caso = relatorio.casos[0]
    assert j.polar.pontos == [(0.0, caso.gama_z, "Vento 0°")]
    assert j.polar.maximo() == pytest.approx(1.35)                 # 1,3 + 0,05, múltiplo de 0,05
    j.grandeza_polar.setCurrentIndex(1)
    assert j.polar.titulo == "FAVt" and j.polar.pontos[0][1] == pytest.approx(max(ln.favt for ln in relatorio.combinacoes))
    j.grandeza_polar.setCurrentIndex(2)
    assert j.polar.pontos[0][1] == pytest.approx(max(ln.gama_z for ln in relatorio.combinacoes))
    assert not j.polar.grab().isNull()


def test_tabela_de_deslocamentos_de_servico(qtbot, relatorio):
    """S.11d: uma linha por caso de vento, em cm, com o pior piso e a explicação por piso."""
    j = JanelaEstabilidadeGlobal(relatorio, "C")
    qtbot.addWidget(j)
    [d] = relatorio.deslocamentos
    assert j.deslocamentos.topLevelItemCount() == 1
    item = j.deslocamentos.topLevelItem(0)
    v = d.verificacao
    assert item.text(0) == "Vento 0°"
    assert item.text(1) == f"{100 * v.topo:.3f}".replace(".", ",")
    assert item.text(3) == f"{100 * v.limite_topo:.3f}".replace(".", ",")
    assert item.text(7) == situacao_dos_deslocamentos(d)
    j.deslocamentos.setCurrentItem(item)
    linhas = j.texto_explicacao()
    assert linhas[0].startswith("Deslocamentos de serviço do Vento 0°")
    assert any("ψ1 = 0,3" in t for t in linhas) and any("D-371" in t for t in linhas)
    assert sum("hi/850 = " in t for t in linhas) == len(v.pisos)
    assert j.casos.currentItem() is None and j.combinacoes.currentItem() is None


def test_coluna_rm2m1(qtbot, relatorio):
    """S.11e: RM2M1 na tabela das combinações (traço quando o P-Δ não foi calculado) e a situação com o P-Δ."""
    from dataclasses import replace
    from estructo_ui.janelas.estabilidade_global import COLUNAS_COMB, situacao_da_combinacao
    col = COLUNAS_COMB.index("RM2M1")
    j = JanelaEstabilidadeGlobal(relatorio, "C")
    qtbot.addWidget(j)
    assert j.combinacoes.topLevelItem(0).text(col) == "—"           # γz ≤ 1,3: o padrão não calcula
    ln = replace(relatorio.combinacoes[0], fator=None, rm2m1=1.3456)
    assert situacao_da_combinacao(ln) == "γz acima de 1,3: P-Δ (RM2M1 = 1,346)"
    rel = replace(relatorio, combinacoes=(replace(relatorio.combinacoes[0], rm2m1=1.0512),))
    j2 = JanelaEstabilidadeGlobal(rel, "C")
    qtbot.addWidget(j2)
    assert j2.combinacoes.topLevelItem(0).text(col) == "1,051"
    ins = replace(relatorio.combinacoes[0], fator=None, avisos=("S11-PDELTA-INSTAVEL: x",))
    assert situacao_da_combinacao(ins) == "instável na 2ª ordem (P-Δ)"
