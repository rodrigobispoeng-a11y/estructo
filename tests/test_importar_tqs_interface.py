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


def test_importar_cria_o_edificio_e_abre_o_modelador(janela_planta, pasta):  # noqa: F811
    janela, *_ = janela_planta
    from estructo.tqs.edificio_pasta import ler_pasta
    n = len(janela.projeto.edificios)
    mostrado = {}
    janela.comandos_modelador.pedir_importacao_tqs = lambda fck: (ler_pasta(pasta), "EDIF-T", 30.0)
    janela.comandos_modelador.mostrar_consulta = lambda titulo, linhas, nota="": mostrado.update(
        titulo=titulo, linhas=linhas, nota=nota)
    assert janela.registro.executar("bim.importar_tqs") is not False
    assert len(janela.projeto.edificios) == n + 1
    novo = janela.projeto.edificios[-1]
    assert novo.nome == "EDIF-T" and [p.nome for p in novo.pavimentos] == ["Fundacao", "Cobertura"]
    assert {p.nome for p in novo.pilares} == {"PA", "PB", "PC"}
    assert mostrado["titulo"] == "Importar do TQS: EDIF-T"
    assert mostrado["linhas"][0][0] == "Fundacao (Fundação, cota 0.00 m, pé-direito 0.00 m)"
    assert mostrado["linhas"][-1][0].startswith("Aviso") or mostrado["linhas"][-1][0] == "Total"
    from estructo_ui.janelas.consultas import JanelaResultadoConsulta
    JanelaResultadoConsulta(mostrado["titulo"], mostrado["linhas"], mostrado["nota"]).deleteLater()   # abre sem erro
    assert "Nada foi gravado" in mostrado["nota"]
    # o modelador abre na primeira planta acima da fundação do edifício novo
    assert janela.pavimento_atual == next(p.id for p in novo.pavimentos if p.nome == "Cobertura")
    # mesmo nome de novo: o segundo vira «EDIF-T (2)»
    janela.registro.executar("bim.importar_tqs")
    assert janela.projeto.edificios[-1].nome == "EDIF-T (2)"


def test_cancelar_nao_muda_o_projeto(janela_planta):  # noqa: F811
    janela, *_ = janela_planta
    n = len(janela.projeto.edificios)
    janela.comandos_modelador.pedir_importacao_tqs = lambda fck: None
    assert not janela.comandos_modelador.importar_tqs()
    assert len(janela.projeto.edificios) == n
