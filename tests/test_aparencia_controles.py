"""Aparência dos controles, dicas e ícones (pedido do Eng. Rodrigo, 27/11/2026: «aprimore todos os ícones e botões do
programa, listas suspensas, ícones de ajuda, explicações»). Teste de tela, sem cálculo; oráculos: arquivos das setas e
marcas existem e entram na folha de estilo dos dois temas; a dica do botão traz nome, atalho, o que faz e onde mora;
dentro de uma mesma aba do ribbon, comandos diferentes não repetem o mesmo ícone."""
from __future__ import annotations

import re
from collections import Counter
from pathlib import Path

import pytest

from estructo_ui import ribbon as rb
from estructo_ui.tema import PASTA_ICONES, definir_tema, folha_de_estilo, tema_atual


@pytest.mark.parametrize("tema", ["claro", "escuro"])
def test_setas_marcas_e_dica_na_folha_de_estilo(tema):
    antes = tema_atual()
    definir_tema(tema)
    try:
        qss = folha_de_estilo()
    finally:
        definir_tema(antes)
    for seletor in ("QComboBox::down-arrow", "QCheckBox::indicator:checked", "QRadioButton::indicator:checked",
                    "QMenu::item:selected", "QToolTip", "QSpinBox::up-arrow", "QToolButton::menu-arrow"):
        assert seletor in qss, seletor
    assert f"chevron_baixo_{tema}.svg" in qss
    for caminho in re.findall(r'url\("([^"]+)"\)', qss):
        assert Path(caminho).is_file(), caminho


def test_icones_do_ribbon_existem_e_nao_se_repetem_na_mesma_aba():
    for etapa in rb.ETAPAS:
        for aba in etapa.abas:
            itens = [i for g in aba.grupos for i in g.itens]
            for i in itens:
                assert (PASTA_ICONES / f"{i.icone}.svg").is_file(), i.icone
            repetidos = {k for k, n in Counter(i.icone for i in itens).items() if n > 1}
            assert not repetidos, (etapa.nome, aba.nome, repetidos)
    # comandos de fundação que antes dividiam o mesmo desenho
    icones = {i.id: i.icone for e in rb.ETAPAS for a in e.abas for g in a.grupos for i in g.itens}
    fundacao = {icones[k] for k in ("modelagem.fundacao", "fundacoes.calcular_bloco", "fundacoes.calcular_sapata",
                                    "armaduras.sapata", "armaduras.alavanca", "calculadora.bloco")}
    assert len(fundacao) == 6


def test_dica_do_botao_tem_nome_atalho_explicacao_e_lugar(qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    dica = j.ribbon.botoes["modelagem.pilar"].toolTip()
    assert "<b>Pilar</b>" in dica and "(P)" in dica
    assert "ponto de inserção" in dica                       # o que o comando faz (dicas_comandos)
    assert "Modelo › Pilares › Criar" in dica                # onde ele mora
    # comando em construção: a dica diz isso, sem a explicação de uso
    em_obra = next(b for b in j.ribbon.botoes.values() if not b.isEnabled() and b.objectName())
    assert em_obra.toolTip().endswith("em construção")
    # as opções das listas suspensas do ribbon também mostram a dica
    menus = [m for g in j.ribbon._grupos for m in g.listas.values()]
    assert menus and all(m.toolTipsVisible() for m in menus)
    acao = next(a for m in menus for a in m.actions() if a.toolTip().startswith("<p"))
    assert "<b>" in acao.toolTip()


def test_todo_comando_pronto_do_ribbon_tem_explicacao_propria(qtbot):
    """Lote 2 (D-640): nenhum comando que já funciona mostra a frase genérica «Abre X: preencha ou confira…»."""
    from estructo_ui.dicas_botoes import DICAS_BOTOES
    from estructo_ui.dicas_comandos import DICAS, dica
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    extras = j.dicas_extras()
    sem = []
    for id_ in j.ribbon.botoes:
        try:
            comando = j.registro.obter(id_)
        except KeyError:
            continue
        if j.registro.implementado(id_) and not (id_ in DICAS or id_ in extras or id_ in DICAS_BOTOES):
            sem.append(id_)
    assert sem == []
    assert all(len(t) <= 260 for t in DICAS_BOTOES.values())
    assert "Clique dois cantos opostos do radier" in dica(j.registro.obter("lajes.radier"))
