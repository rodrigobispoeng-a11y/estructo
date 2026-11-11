"""J.14c: janela do esquema de plotagem (três estados, conversão, exportar e importar)."""
from __future__ import annotations

import pytest
from PySide6.QtCore import Qt

from estructo.desenho import esquema_plotagem as ep
from estructo_ui.janelas.esquema_plotagem import JanelaEsquemaPlotagem


def test_janela_grava_so_a_diferenca_nos_tres_estados(qtbot, tmp_path):
    """Oráculo: partindo do padrão (sobreposição vazia), mudar o nível do contorno do pilar no modelador para 3, ocultar
    o título da viga na verificação e a pena do nível 1 para 0,60 mm dá exatamente essas três diferenças; os outros
    estados da mesma parte ficam como no padrão."""
    janela = JanelaEsquemaPlotagem({})
    qtbot.addWidget(janela)
    assert janela.sobreposicao() == {} and not janela.alterado()
    i = janela.linha_da_parte("Pilar", "contorno")
    janela.tabela_partes.cellWidget(i, 3).setValue(3)
    janela.estado.setCurrentIndex(ep.ESTADOS.index("verificacao"))
    assert janela.tabela_partes.cellWidget(i, 3).value() == ep.padrao().propriedades("Pilar", "contorno",
                                                                                      "verificacao").nivel
    j = janela.linha_da_parte("Viga", "titulo")
    janela.tabela_partes.item(j, 2).setCheckState(Qt.CheckState.Unchecked)
    janela.tabela_conversao.cellWidget(0, 3).setValue(0.60)
    cor1 = ep.padrao().pena_impressa(1).cor
    assert janela.sobreposicao() == {
        "partes": {"Pilar": {"contorno": {"modelador": {"nivel": 3}}},
                   "Viga": {"titulo": {"verificacao": {"visivel": False}}}},
        "conversao": {"1": {"cor": cor1, "espessura_mm": 0.6}}}
    janela.estado.setCurrentIndex(0)                     # voltar ao modelador mostra o 3
    assert janela.tabela_partes.cellWidget(i, 3).value() == 3
    # exportar e importar de novo dá a mesma sobreposição
    caminho = janela.exportar(tmp_path / "meu.LAYER")
    outra = JanelaEsquemaPlotagem({})
    qtbot.addWidget(outra)
    assert outra.importar(caminho) and outra.sobreposicao() == janela.sobreposicao()
    outra.restaurar_padrao()
    assert outra.sobreposicao() == {}


def test_cor_impressa_invalida_e_arquivo_ruim(qtbot, tmp_path, monkeypatch):
    janela = JanelaEsquemaPlotagem({})
    qtbot.addWidget(janela)
    avisos = []
    monkeypatch.setattr(janela, "_avisar", lambda t, x: avisos.append(x))
    janela.tabela_conversao.item(4, 2).setText("vermelho")
    with pytest.raises(ValueError, match="nível 5"):
        janela.esquema()
    janela._aceitar()
    assert avisos and janela.result() == 0
    ruim = tmp_path / "ruim.LAYER"
    ruim.write_text("{nada", encoding="utf-8")
    assert not janela.importar(ruim) and len(avisos) == 2


def test_esquema_aplicado_no_edificio_e_desfeito(qtbot):
    """Menu Projeto › Esquema de plotagem: a sobreposição vai para o edifício pela pilha das configurações, a planta
    redesenha com a cor nova (nível 3 = verde na ACI) e o Ctrl+Z das configurações volta."""
    from tests.test_cortes_edicao import _janela
    janela, planta, ed, tipo = _janela(qtbot)

    def editar(j):
        j.tabela_partes.cellWidget(j.linha_da_parte("Pilar", "contorno"), 3).setValue(3)
        return True
    janela.executar_janela_esquema = editar
    assert janela.registro.implementado("projeto.esquema_plotagem")
    assert janela.editar_esquema_plotagem()
    assert ed.esquema_plotagem == {"partes": {"Pilar": {"contorno": {"modelador": {"nivel": 3}}}}}
    assert planta.cor_parte("Pilar", "contorno").upper() == ep.cor_aci(3, planta.fundo_e_escuro()).upper()
    janela.pilha_configuracoes.undo()
    assert ed.esquema_plotagem == {}
    padrao = ep.padrao().propriedades("Pilar", "contorno", "modelador").nivel
    assert planta.cor_parte("Pilar", "contorno").upper() == ep.cor_aci(padrao, planta.fundo_e_escuro()).upper()
