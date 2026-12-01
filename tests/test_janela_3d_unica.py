"""Janela 3D única (Eng. Rodrigo, 01/12/2026: «a mesma janela que abre o 3D no modelador é a janela que abre na
compatibilização BIM e que abre a armadura 3D ... todas terão os mesmos controles de caixa de corte, transparência,
cota e medida, cores, botão de render, enviar para prancha»). Oráculos: a classe e os botões da barra do alto são os
mesmos nos três contextos; o que depende do edifício (painéis Modelos, Camadas, Vistas, Organizador, Caixas; marcação,
IFC e configurações) só some nos ferros; o Detalhe BIM liga a sombra e volta ao estilo de antes."""
from __future__ import annotations

import pytest

COMUNS = ("camera", "selecao", "selecao_area", "medir", "corte", "renderizar", "detalhe_bim", "enviar_prancha",
          "vistas", "projecao", "mostrar_tudo", "fantasma", "visibilidade", "transparencia", "tela_cheia")


@pytest.fixture
def modelo(qtbot):
    from estructo.modelo import arquivo
    from estructo_ui.vista3d.janela import JanelaVista3D
    projeto = arquivo.abrir("exemplos/Edificio-exemplo-3D" + arquivo.EXTENSAO)
    j = JanelaVista3D(projeto.edificios[0])
    qtbot.addWidget(j)
    j.resize(1200, 800)
    j.show()
    j.vista.desenhar_agora()
    return j


@pytest.fixture
def ferros(qtbot):
    from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto
    from tests.test_pilar_desenho import _doc
    ed = JanelaDocumentoProjeto(_doc()[2])
    qtbot.addWidget(ed)
    j = ed.abrir_3d()
    qtbot.addWidget(j)
    return j


def test_mesma_janela_e_mesmos_controles(modelo, ferros):
    from estructo_ui.vista3d.janela import JanelaVista3D
    assert isinstance(ferros, JanelaVista3D) and ferros.contexto == "armaduras" and modelo.contexto == "modelo"
    for j in (modelo, ferros):
        assert set(COMUNS) <= set(j.botoes)
        assert all(j.acoes_barra[c].isVisible() for c in COMUNS)
    for chave in JanelaVista3D.SO_COM_EDIFICIO:
        assert modelo.acoes_trilho[chave].isVisible() and not ferros.acoes_trilho[chave].isVisible()
    for chave in JanelaVista3D.BOTOES_SO_COM_EDIFICIO:
        assert modelo.acoes_barra[chave].isVisible() and not ferros.acoes_barra[chave].isVisible()
    assert ferros.acoes_trilho["ferros"].isChecked() and ferros.acoes_trilho["colisoes"].isVisible()


def test_detalhe_bim_no_modelo_liga_e_volta(modelo):
    r = modelo.vista.renderer
    assert not r.detalhe_bim and not r._atores_sombra
    modelo.botoes["detalhe_bim"].click()
    assert r.detalhe_bim and r._atores_sombra
    modelo.botoes["detalhe_bim"].click()
    assert not r.detalhe_bim and not r._atores_sombra


def test_botao_da_barra_e_combo_dos_ferros_andam_juntos(ferros):
    ferros.botoes["detalhe_bim"].click()
    assert ferros.estilo.currentData() == "bim" and ferros.detalhe_bim()
    ferros.estilo.setCurrentIndex(ferros.estilo.findData("padrao"))
    assert not ferros.botoes["detalhe_bim"].isChecked()


def test_enviar_a_prancha_do_modelo(modelo):
    assert modelo.enviar_a_prancha() is None and "Enviar à prancha" in modelo.ultimo_aviso
    recebido = {}
    modelo.enviar_prancha = lambda jpeg, w, h, lm, nome: recebido.update(w=w, lm=lm, nome=nome) or "ok"
    assert modelo.enviar_a_prancha() == "ok"
    assert recebido["w"] == 3 * modelo.vista.renderer.janela.GetSize()[0] and recebido["lm"] > 0
