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
    jp.pilha_desfazer.undo()
    assert [m.nome for m in destino.materiais] == ["C30"]


def test_arquivo_invalido_nao_aplica(qtbot, tmp_path):
    from estructo_ui.janela_principal import JanelaPrincipal
    jp = JanelaPrincipal()
    qtbot.addWidget(jp)
    jp.definir_projeto(_projeto())
    ruim = tmp_path / "ruim.json"
    ruim.write_text("{", encoding="utf-8")
    assert not jp.aplicar_biblioteca(str(ruim))


def test_invalidados_so_do_que_muda_e_incluem_materiais(qtbot):
    # Revisão C.8: critério "igual" não invalida; material novo/substituído invalida.
    from estructo.criterios import afetados
    projeto = Projeto(obra=Obra("X"), materiais=[Material("C30", "concreto", 30.0)],
                      criterios=[Criterio("gama_c", 1.5, "escritório"), Criterio("gama_s", 1.15, "escritório")])
    # gama_c igual, gama_s muda: só os efeitos de gama_s
    b = bib.Biblioteca("B", [], [Criterio("gama_c", 1.5, "escritório"), Criterio("gama_s", 1.2, "escritório")])
    j = JanelaAplicarBiblioteca(projeto, b)
    qtbot.addWidget(j)
    assert j.resumo.text().endswith("Serão invalidados: " + "; ".join(afetados({"gama_s"})) + ".")
    # só um material novo, critérios iguais: há invalidação (efeito de materiais)
    b2 = bib.Biblioteca("B2", [Material("C40", "concreto", 40.0)], [Criterio("gama_c", 1.5, "escritório")])
    j2 = JanelaAplicarBiblioteca(projeto, b2)
    qtbot.addWidget(j2)
    esperado = bib.afetados_por_aplicacao(projeto, b2)
    assert esperado and "Serão invalidados: " + "; ".join(esperado) in j2.resumo.text()


def test_erro_inesperado_na_leitura_vira_mensagem_sem_alterar_projeto(qtbot, monkeypatch, tmp_path):
    # Revisão C.8: qualquer erro ao abrir a biblioteca vira mensagem; o projeto fica como estava.
    from PySide6.QtWidgets import QMessageBox
    from estructo_ui.janela_principal import JanelaPrincipal
    jp = JanelaPrincipal()
    qtbot.addWidget(jp)
    projeto = _projeto()
    jp.definir_projeto(projeto)
    antes = (list(projeto.materiais), list(projeto.criterios))
    mensagens = []
    abrir_original = bib.abrir
    monkeypatch.setattr(QMessageBox, "critical", staticmethod(lambda *a, **k: mensagens.append(a[2])))
    for erro in (TypeError("tipo ruim"), ValueError("abc"), KeyError("x")):
        def falhar(_caminho, erro=erro):
            raise erro
        monkeypatch.setattr(bib, "abrir", falhar)
        assert not jp.aplicar_biblioteca(str(tmp_path / "qualquer.json"))
    assert len(mensagens) == 3 and all("qualquer.json" in m for m in mensagens)
    assert (projeto.materiais, projeto.criterios) == antes
    assert jp.pilha_desfazer.count() == 0
    # arquivo malformado (JSON quebrado) também só mostra mensagem
    ruim = tmp_path / "ruim.json"
    ruim.write_text("{", encoding="utf-8")
    monkeypatch.setattr(bib, "abrir", abrir_original)
    assert not jp.aplicar_biblioteca(str(ruim))
    assert len(mensagens) == 4 and jp.pilha_desfazer.count() == 0


def test_biblioteca_antiga_com_flecha_avisa_a_migracao(qtbot, monkeypatch, tmp_path):
    # C.10.1b (DUVIDAS D-06): biblioteca no formato 1 com sobrescrita da flecha única é migrada
    # (cópia para vigas) e o usuário é avisado antes da comparação.
    import json
    from PySide6.QtWidgets import QMessageBox
    from estructo_ui.janela_principal import JanelaPrincipal
    jp = JanelaPrincipal()
    qtbot.addWidget(jp)
    origem = Projeto(obra=Obra("A"), criterios=[Criterio("flecha_denominador", 300.0, "escritório")])
    jp.definir_projeto(origem)
    caminho = tmp_path / ("antiga" + bib.EXTENSAO)
    assert jp.salvar_biblioteca(str(caminho))
    dados = json.loads(caminho.read_text(encoding="utf-8"))
    dados["versao_formato"] = 1
    caminho.write_text(json.dumps(dados), encoding="utf-8")

    mostrados = []
    monkeypatch.setattr(QMessageBox, "information", lambda *a, **k: mostrados.append(a[2]))
    monkeypatch.setattr(JanelaAplicarBiblioteca, "exec", lambda self: 1)
    destino = _projeto()
    jp.definir_projeto(destino)
    assert jp.aplicar_biblioteca(str(caminho))
    assert len(mostrados) == 1 and "vigas" in mostrados[0]
    chaves = {c.chave for c in destino.criterios}
    assert {"flecha_denominador", "flecha_denominador_vigas"} <= chaves
