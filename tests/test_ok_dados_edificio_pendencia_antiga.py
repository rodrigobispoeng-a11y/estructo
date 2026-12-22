"""Defeito relatado pelo Eng. Rodrigo (19/12/2026): no edifício importado do TQS, mudar só o cliente ou o endereço da
obra nos Dados do edifício deixava o OK cinza. Uma pendência que o modelo já tinha ao abrir a janela (aqui, um pilar com
seção zero, como o que uma importação pode trazer) travava o OK de qualquer mudança. Agora só a pendência criada pelo
que se mudou na janela trava; a antiga continua listada, à parte."""
from __future__ import annotations

from estructo.modelo import Obra, Projeto
from estructo_ui.janelas.edificio import JanelaEdificio
from tests.test_portico_espacial import _portico_simples


def _janela(qtbot):
    _proj, ed, p1, *_ = _portico_simples()
    p1.lances[0].b = 0.0                    # pendência que o modelo já tem ao abrir a janela
    j = JanelaEdificio(ed, projeto=Projeto(obra=Obra("Obra A", autores=["Eng. A"])))
    qtbot.addWidget(j)
    return j


def test_pendencia_antiga_nao_trava_o_ok_da_obra(qtbot):
    j = _janela(qtbot)
    assert not j.barra.botao_aplicar.isEnabled() and j.barra.motivo.text() == "Nada alterado"
    qtbot.waitUntil(lambda: bool(j.pendencias.text()))       # JA.8d: conferidas logo depois de a janela abrir
    assert "já tinha" in j.pendencias.text() and "P1" in j.pendencias.text()
    qtbot.keyClicks(j.campos_obra["endereco"], "Rua A, 1")
    assert j.barra.botao_aplicar.isEnabled()
    assert j.obra().endereco == "Rua A, 1"
    j.clientes_obra.adicionar("Fulano", "52998224725")
    assert j.barra.botao_aplicar.isEnabled() and j.obra().clientes == ["Fulano | 529.982.247-25"]


def test_pendencia_nova_continua_travando(qtbot):
    j = _janela(qtbot)
    qtbot.keyClicks(j.campos_obra["endereco"], "Rua A")
    assert j.barra.botao_aplicar.isEnabled()
    j.nome.clear()
    qtbot.keyClicks(j.nome, " ")             # nome em branco: pendência nova
    assert not j.barra.botao_aplicar.isEnabled()
    assert j.pendencias.text().startswith("Pendências: Edifício sem nome.")


def test_pendencias_ao_abrir_depois_da_janela_e_antes_de_editar(qtbot):
    """JA.8d (19/12/2026): a conferência das pendências de quando a janela abre roda logo depois de ela aparecer; uma
    edição antes disso faz a conferência na hora, com o edifício de antes da edição (a pendência antiga não trava)."""
    j = _janela(qtbot)
    assert j.pendencias.text() == "" and j._erros_originais is None
    qtbot.keyClicks(j.campos_obra["endereco"], "Rua A")      # edita antes da conferência adiada
    assert j._erros_originais and any("P1" in m for m in j._erros_originais)
    assert j.barra.botao_aplicar.isEnabled() and "já tinha" in j.pendencias.text()
    k = _janela(qtbot)
    qtbot.waitUntil(lambda: k._erros_originais is not None)
    assert k._erros_originais == j._erros_originais
