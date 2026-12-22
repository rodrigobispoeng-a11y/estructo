"""T.1 (pedido de 22/11/2026): BIM › TQS › Importar do TQS no modelador. Pasta inventada (a do teste do leitor);
nenhum arquivo do TQS no repositório."""
from __future__ import annotations

import pytest

from tests.test_lancamento import janela_planta  # noqa: F401  (fixture)
from tests.test_tqs_edificio_pasta import pasta  # noqa: F401  (fixture)


def test_comando_deixa_de_estar_em_construcao(janela_planta):  # noqa: F811
    janela, *_ = janela_planta
    assert janela.registro.implementado("bim.importar_tqs")


def test_janela_le_a_pasta_e_libera_o_importar(qtbot, pasta):  # noqa: F811
    from PySide6.QtWidgets import QDialogButtonBox
    from estructo_ui.janelas.importar_tqs import DialogoImportarTQS
    d = DialogoImportarTQS(25.0)
    qtbot.addWidget(d)
    ok = d.botoes.button(QDialogButtonBox.StandardButton.Ok)
    assert not ok.isEnabled()
    assert not d.carregar(str(pasta / "nao-existe")) and "Não foi possível" in d.avisos.toPlainText()
    assert d.carregar(str(pasta)) and ok.isEnabled()
    assert d.nome.text() == "EDIF-T" and d.tabela.rowCount() == 2
    assert [d.tabela.item(k, 0).text() for k in range(2)] == ["Fundacao", "Cobertura"]
    # pé-direito até a planta de baixo (26/11/2026): a Fundação com zero e a Cobertura a 3,00 dela
    assert [d.tabela.cellWidget(k, 5).value() for k in range(2)] == [0.0, 3.0]
    # o engenheiro corrige o pé-direito da Cobertura na tabela: a cota dela acompanha e vale no resultado (a leitura
    # guarda a altura até a planta de cima: a da Fundação vira 2,75 e a da Cobertura, a mais alta, o pé-direito dela)
    d.tabela.cellWidget(1, 5).setValue(2.75)
    assert d.tabela.cellWidget(1, 4).value() == 2.75
    d.tabela.cellWidget(1, 3).setCurrentText("Ático")
    ed, nome, fck = d.resultado()
    assert (nome, fck) == ("EDIF-T", 25.0)
    assert [(p.tipo, p.cota, p.altura, p.repeticoes) for p in ed.plantas] == [
        ("Fundação", 0.0, 2.75, 1), ("Ático", 2.75, 2.75, 1)]


def test_importar_cria_obra_nova_e_abre_o_modelador(janela_planta, pasta):  # noqa: F811
    """Pedido do Eng. Rodrigo (05/12/2026): o edifício importado do TQS entra numa obra nova, não na obra aberta."""
    janela, *_ = janela_planta
    from estructo.tqs.edificio_pasta import ler_pasta
    aberta = janela.projeto
    antes = [e.nome for e in aberta.edificios]
    mostrado, perguntas = {}, []
    janela.pode_descartar_alteracoes = lambda: perguntas.append(1) or True
    janela.comandos_modelador.pedir_importacao_tqs = lambda fck: (ler_pasta(pasta), "EDIF-T", 30.0)
    janela.comandos_modelador.mostrar_consulta = lambda titulo, linhas, nota="": mostrado.update(
        titulo=titulo, linhas=linhas, nota=nota)
    assert janela.registro.executar("bim.importar_tqs") is not False
    assert perguntas == [1]                                   # a obra aberta pode ter alterações: pergunta antes
    assert janela.projeto is not aberta and [e.nome for e in aberta.edificios] == antes   # a aberta fica intacta
    assert janela.projeto.obra.nome == "EDIF-T" and len(janela.projeto.edificios) == 1
    novo = janela.projeto.edificios[0]
    assert novo.nome == "EDIF-T" and [p.nome for p in novo.pavimentos] == ["Fundacao", "Cobertura"]
    assert {p.nome for p in novo.pilares} == {"PA", "PB", "PC"}
    assert janela.projeto.criterios                         # critérios do edifício criados, como no Novo projeto
    assert mostrado["titulo"] == "Importar obra do TQS: EDIF-T"
    assert mostrado["linhas"][0][0] == "Fundacao (Fundação, cota 0.00 m, pé-direito 0.00 m)"
    assert mostrado["linhas"][-1][0].startswith("Aviso") or mostrado["linhas"][-1][0] == "Total"
    from estructo_ui.janelas.consultas import JanelaResultadoConsulta
    JanelaResultadoConsulta(mostrado["titulo"], mostrado["linhas"], mostrado["nota"]).deleteLater()   # abre sem erro
    assert "Nada foi gravado" in mostrado["nota"] and "obra nova" in mostrado["nota"]
    # o modelador abre na primeira planta acima da fundação do edifício novo
    assert janela.pavimento_atual == next(p.id for p in novo.pavimentos if p.nome == "Cobertura")


def test_importar_cancelado_no_salvar_mantem_a_obra_aberta(janela_planta, pasta):  # noqa: F811
    janela, *_ = janela_planta
    from estructo.tqs.edificio_pasta import ler_pasta
    aberta = janela.projeto
    janela.pode_descartar_alteracoes = lambda: False          # «Cancelar» na pergunta de salvar
    janela.comandos_modelador.pedir_importacao_tqs = lambda fck: (ler_pasta(pasta), "EDIF-T", 30.0)
    assert not janela.comandos_modelador.importar_tqs()
    assert janela.projeto is aberta


def test_importar_sem_obra_aberta(qtbot, pasta):  # noqa: F811
    from estructo.tqs.edificio_pasta import ler_pasta
    from estructo_ui.janela_principal import JanelaPrincipal
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    janela.comandos_modelador.pedir_importacao_tqs = lambda fck: (ler_pasta(pasta), "EDIF-T", 30.0)
    janela.comandos_modelador.mostrar_consulta = lambda *a, **k: None
    assert janela.comandos_modelador.importar_tqs()
    assert janela.projeto.obra.nome == "EDIF-T" and [e.nome for e in janela.projeto.edificios] == ["EDIF-T"]


def test_cancelar_nao_muda_o_projeto(janela_planta):  # noqa: F811
    janela, *_ = janela_planta
    n = len(janela.projeto.edificios)
    janela.comandos_modelador.pedir_importacao_tqs = lambda fck: None
    assert not janela.comandos_modelador.importar_tqs()
    assert len(janela.projeto.edificios) == n


def test_resumo_grande_cabe_na_tela_com_filtro(qtbot):
    """11/12/2026 (Rodrigo: a janela do resumo da importação «fica muito grande na tela»): com 160 linhas a janela
    não passa de 70 % da altura disponível, o valor quebra em linhas (sem «…») e o filtro esconde o que não casa."""
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication
    from estructo_ui.janelas import consultas as cs
    linhas = [("Terreo (pavimento)", "12 vigas, 8 lajes")] + [
        (f"Aviso {k}", f"Fundacao: sapata S{k} com a base fora do terreno informado; adotada a cota do TQS e " * 2)
        for k in range(1, 160)]
    j = cs.JanelaResultadoConsulta("Importar obra do TQS: X", linhas)
    qtbot.addWidget(j)
    disponivel = QApplication.primaryScreen().availableGeometry()
    assert j.height() <= cs.FRACAO_ALTURA_TELA * disponivel.height() + 1
    assert j.width() == min(cs.LARGURA_MAXIMA, int(0.9 * disponivel.width()))
    assert j.tabela.wordWrap() and j.tabela.textElideMode() == Qt.TextElideMode.ElideNone
    assert not j.filtro.isHidden()
    j.filtro.setText("sapata S12 com")
    visiveis = [k for k in range(j.tabela.rowCount()) if not j.tabela.isRowHidden(k)]
    assert [j.tabela.item(k, 0).text() for k in visiveis] == ["Aviso 12"]
    j.filtro.clear()
    assert not any(j.tabela.isRowHidden(k) for k in range(j.tabela.rowCount()))
    curta = cs.JanelaResultadoConsulta("Área e CG", [("Área", "1,00 m²")])
    qtbot.addWidget(curta)
    assert curta.filtro.isHidden() and curta.width() == cs.LARGURA_PADRAO
