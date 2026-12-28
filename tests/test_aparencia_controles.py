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
            j.registro.obter(id_)
        except KeyError:
            continue
        if j.registro.implementado(id_) and not (id_ in DICAS or id_ in extras or id_ in DICAS_BOTOES):
            sem.append(id_)
    assert sem == []
    assert all(len(t) <= 260 for t in DICAS_BOTOES.values())
    assert "Clique dois cantos opostos do radier" in dica(j.registro.obter("lajes.radier"))


def test_central_de_criterios_explica_cada_criterio(qtbot):
    """Lote 3 (D-640): ⓘ no nome do critério, com padrão, faixa, origem, onde se define e o que refaz."""
    from estructo import criterios as cr
    from estructo.modelo import Projeto
    from estructo_ui.janelas.criterios import JanelaCriterios
    j = JanelaCriterios(Projeto())
    qtbot.addWidget(j)
    d = cr.POR_CHAVE["gama_c"]
    linha = [x.chave for x in cr.CATALOGO].index("gama_c")
    item = j.lista.item(linha, 0)
    assert not item.icon().isNull()
    dica = item.toolTip()
    assert f"<b>{d.rotulo}</b>" in dica and "Padrão: " in dica and d.item in dica
    assert "dimensionamento de vigas" in dica                    # o que muda quando o critério muda


def test_f1_abre_a_ajuda_no_comando_e_executa(qtbot):
    """Lote 3 (D-640): F1 abre a ajuda dos comandos; busca, detalhe e Executar."""
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    assert j.registro.atalho("programa.ajuda") == "F1"
    ajuda = j.abrir_ajuda_comandos("lajes.radier")
    qtbot.addWidget(ajuda)
    assert ajuda.comando_atual() == "lajes.radier"
    html = ajuda.texto.toPlainText()
    assert "Radier" in html and "Modelo › Lajes › Radier" in html and "pronto para uso" in html
    ajuda.busca.setText("cortina")                            # busca por nome e palavras-chave
    nomes = [ajuda.lista.item(i).text() for i in range(ajuda.lista.count())]
    assert nomes and any("ortina" in n for n in nomes) and len(nomes) < 10
    ajuda.busca.setText("zzzz-nada")
    assert ajuda.lista.count() == 0 and "Nenhum comando" in ajuda.texto.toPlainText()
    ajuda.busca.clear()
    executados = []
    j.registro.executado.connect(executados.append)
    ajuda.mostrar_comando("ver.tema")
    ajuda.botao_executar.click()
    assert executados == ["ver.tema"] and not ajuda.isVisible()


def test_ocultar_comandos_em_construcao(qtbot):
    """Lote 4 (D-640): com a preferência, o comando em construção some do ribbon e o grupo sem nenhum some junto;
    desligada, volta tudo, bloqueado em cinza."""
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.preferencias import Preferencias
    assert Preferencias().ocultar_em_construcao is False
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    r = j.ribbon
    em_obra = [i for i, b in r.botoes.items() if not b.isEnabled() and not b.isHidden()]
    prontos = [i for i, b in r.botoes.items() if b.isEnabled() and not b.isHidden()]
    assert em_obra and prontos
    r.definir_ocultar_em_construcao(True)
    assert all(r.botoes[i].isHidden() for i in em_obra)
    assert not any(r.botoes[i].isHidden() for i in prontos if i not in r._funcionalidade_do_botao)
    # os grupos que o tipo de estrutura tira (IU.RM1: a metálica) ficam escondidos com ou sem a preferência
    vazios = [g for g in r._grupos if all(b.isHidden() for i, b in g.botoes.items() if i not in g.ocultos)
              and not set(g.botoes) <= r.fora_do_tipo]
    assert vazios and all(g.isHidden() for g in vazios)          # ex.: Colisões › Verificar
    assert all(g.separador is None or g.separador.isHidden() for g in vazios)
    r.definir_ocultar_em_construcao(False)
    assert not any(r.botoes[i].isHidden() for i in em_obra if i not in r._funcionalidade_do_botao)
    assert not any(g.isHidden() for g in vazios)


def test_secao_vazia_diz_o_proximo_passo(qtbot):
    """Lote 5 (D-640): a seção vazia dos Itens da pasta diz como ela ganha itens."""
    from estructo_ui.navegador import PainelItens, Secao, proximo_passo
    assert "Gerar detalhamento" in proximo_passo("Desenhos de fôrma")
    assert "Detalhar elementos" in proximo_passo("Armação de vigas")
    assert "F5" in proximo_passo("Listagens")
    assert proximo_passo("Auditoria final") == ""
    p = PainelItens()
    qtbot.addWidget(p)
    p.mostrar([], [Secao("Listagens"), Secao("Auditoria final")])
    textos = [p.lista.topLevelItem(i).child(0).text(0) for i in range(2)]
    assert "Nenhum item ainda" in textos[0] and "Processar" in textos[0]
    assert textos[1].strip() == "Nenhum item ainda."


def test_icone_pequeno_tem_traco_mais_grosso(qtbot):
    """Lote 6 (D-640): a 16 px o traço sobe de 1,5 para 1,8 (na grade de 24), para não virar 1 px cinza."""
    from PySide6.QtCore import QSize
    from PySide6.QtGui import QIcon

    from estructo_ui.tema.qt import icone

    def escuros(tamanho: int) -> float:
        img = icone("carga_pontual").pixmap(QSize(tamanho, tamanho), QIcon.Mode.Normal).toImage()
        pts = [img.pixelColor(x, y) for x in range(img.width()) for y in range(img.height())]
        return sum(c.alphaF() for c in pts) / (img.width() * img.height())

    # cobertura relativa (tinta por área) a 16 px fica acima da de 48 px, que mantém o traço original
    assert escuros(16) > escuros(48) * 1.05
