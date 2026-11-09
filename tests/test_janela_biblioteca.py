"""C.8: salvar biblioteca a partir do projeto e aplicar com comparação antes/depois."""
from estructo.modelo import Criterio, Material, Obra, Projeto
from estructo.modelo import biblioteca as bib
from estructo_ui.janelas.biblioteca import JanelaAplicarBiblioteca


def _projeto():
    return Projeto(obra=Obra("X"), materiais=[Material("C30", "concreto", 30.0)],
                   criterios=[Criterio("gama_c", 1.5, "escritório")])


def test_janela_lista_diferencas_e_invalidados(qtbot):
    b = bib.Biblioteca("Padrão", [Material("C30", "concreto", 30.0), Material("C40", "concreto", 40.0)],
                       [Criterio("gama_c", 1.4, "escritório")])
    j = JanelaAplicarBiblioteca(_projeto(), b)
    qtbot.addWidget(j)
    acoes = [j.tabela.item(r, 2).text() for r in range(j.tabela.rowCount())]
    assert acoes == ["igual", "novo", "substitui"]
    assert "2 alteração(ões)" in j.resumo.text() and "dimensionamento de vigas" in j.resumo.text()
    assert j.barra.botao_aplicar.isEnabled()
    # perfil TQS: γ = 25 kN/m³ = 2,549 tf/m³ (÷ 9,80665); critério com vírgula decimal
    assert j.tabela.item(0, 3).text() == "concreto, 30,0 MPa, granito ou gnaisse, E da norma, γ = 2,549 tf/m³"
    assert (j.tabela.item(2, 3).text(), j.tabela.item(2, 4).text()) == ("1,500", "1,400")
    assert j.tabela.item(1, 3).text() == "—"


def test_biblioteca_sem_mudanca_nao_aplica(qtbot):
    j = JanelaAplicarBiblioteca(_projeto(), bib.do_projeto(_projeto(), "mesma"))
    qtbot.addWidget(j)
    assert not j.barra.botao_aplicar.isEnabled()
    assert "não muda nada" in j.resumo.text()


def test_janela_principal_salva_aplica_e_desfaz(qtbot, monkeypatch, tmp_path):
    from estructo_ui.janela_principal import JanelaPrincipal
    jp = JanelaPrincipal()
    qtbot.addWidget(jp)
    origem = Projeto(obra=Obra("A"), materiais=[Material("C35", "concreto", 35.0)],
                     criterios=[Criterio("flecha_denominador", 300.0, "escritório")])
    jp.definir_projeto(origem)
    caminho = str(tmp_path / ("escritorio" + bib.EXTENSAO))
    assert jp.salvar_biblioteca(caminho)
    assert bib.abrir(caminho).nome == "escritorio"

    destino = _projeto()
    jp.definir_projeto(destino)
    monkeypatch.setattr(JanelaAplicarBiblioteca, "exec", lambda self: 1)
    assert jp.aplicar_biblioteca(caminho)
    assert [m.nome for m in destino.materiais] == ["C30", "C35"]
    assert {(c.chave, c.valor) for c in destino.criterios} == {("gama_c", 1.5), ("flecha_denominador", 300.0)}
    assert not jp.pilha_desfazer.canUndo()   # MOD-21: configuração fica fora do Ctrl+Z
    jp.pilha_configuracoes.undo()
    assert [m.nome for m in destino.materiais] == ["C30"]


def test_arquivo_invalido_nao_aplica(qtbot, tmp_path):
    from estructo_ui.janela_principal import JanelaPrincipal
    jp = JanelaPrincipal()
    qtbot.addWidget(jp)
    jp.definir_projeto(_projeto())
    ruim = tmp_path / "ruim.json"
    ruim.write_text("{", encoding="utf-8")
    assert not jp.aplicar_biblioteca(str(ruim))


def test_biblioteca_com_erro_nao_aplica(qtbot):
    b = bib.Biblioteca("ruim", [Material("C40", "concreto", 40.0)], [Criterio("gama_c", 9.0, "escritório")])
    j = JanelaAplicarBiblioteca(_projeto(), b)
    qtbot.addWidget(j)
    assert not j.barra.botao_aplicar.isEnabled()
    assert "erros" in j.resumo.text()
