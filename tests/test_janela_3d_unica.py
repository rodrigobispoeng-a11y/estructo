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
    modelo.enviar_prancha = lambda jpeg, w, h, lm, nome, **op: recebido.update(w=w, lm=lm, nome=nome, **op) or "ok"
    assert modelo.enviar_a_prancha() == "ok"
    tw = modelo.vista.renderer.janela.GetSize()[0]
    assert recebido["w"] % tw == 0 and recebido["w"] >= 3 * tw and recebido["lm"] > 0
    assert recebido["escala"] is None and recebido["anotacoes"] == []          # fora do Detalhe BIM: escala que cabe


def test_detalhe_bim_abre_ortogonal_e_devolve_a_projecao(modelo, ferros):
    """Por padrão o Detalhe BIM fica em projeção ortogonal (Eng. Rodrigo, 01/12/2026); desligar devolve a de antes."""
    for j in (modelo, ferros):
        j.botoes["projecao"].setChecked(False)
        j.botoes["detalhe_bim"].click()
        assert j.botoes["projecao"].isChecked() and j.vista.renderer.ren.GetActiveCamera().GetParallelProjection()
        j.botoes["detalhe_bim"].click()
        assert not j.botoes["projecao"].isChecked()


def test_painel_detalhe_bim_travar_tag_cota_e_salvar(modelo):
    """Fluxo do Eng. Rodrigo (01/12/2026): posiciona, trava, insere tag e cota, título; salva no modelo. Na tela o
    texto tem a altura impressa: 2,5 mm a 1:25 com a vista de L m em W px → 2,5 × W / (L × 1000 / 25) px."""
    from estructo.desenho import detalhe3d_folha as d3
    ed = modelo.editor_bim
    assert "detalhe_bim" in modelo.acoes_trilho and not ed.botao_tag.isEnabled()
    ed.botao_travar.setChecked(True)
    assert modelo.detalhe_bim() and ed.travada and ed.botao_tag.isEnabled()
    assert not modelo.botoes["projecao"].isEnabled() and not modelo.botoes["vistas"].isEnabled()
    cam = modelo.vista.renderer.ren.GetActiveCamera()
    antes = cam.GetPosition()
    it = modelo.vista.interator
    if it is not None:                                                         # sem interator na tela fora (CI)
        estilo = it.GetInteractorStyle()
        it.SetEventPosition(300, 300)
        estilo.InvokeEvent("LeftButtonPressEvent")
        it.SetEventPosition(500, 400)
        estilo.InvokeEvent("MouseMoveEvent")
        estilo.InvokeEvent("LeftButtonReleaseEvent")
    assert cam.GetPosition() == antes                                          # travada: a câmera não gira
    t = ed.inserir_tag(("P1", (0.0, 0.0, 3.0), "P1"), 200, 200, texto="PILAR P1")
    c = ed.inserir_cota((0.0, 0.0, 0.0), (0.0, 0.0, 3.0), (1.0, 0.0, 0.0))
    assert t.texto == "PILAR P1" and c.texto == "300" and ed.camada.chamadas == [t] and ed.camada.cotas == [c]
    from estructo_ui.vista3d.anotacoes_bim import largura_da_vista
    L, W = largura_da_vista(modelo.vista.renderer)
    assert ed.camada.altura_na_tela() == pytest.approx(2.5 * W / (L * 1000.0 / 25))
    ed.titulo.setText("Detalhe do pilar")
    ed.subtitulo.setText("Vista isométrica")
    salvos = []
    modelo.salvar_detalhe_bim = lambda doc, substituir=None: salvos.append((doc, substituir)) or "salvo"
    doc = ed.salvar()
    assert salvos == [(doc, None)] and ed.salvo_id == doc.id and d3.e_detalhe_bim_salvo(doc)
    estado = doc.aplicacao["detalhe_bim"]
    assert estado["escala"] == 25 and estado["titulo"] == "Detalhe do pilar" and len(estado["tags"]) == 1
    textos = [o.anotacao.texto for o in doc.objetos if o.anotacao is not None]
    assert {"PILAR P1", "300", "DETALHE DO PILAR", "Vista isométrica"} <= set(textos)      # vetoriais
    assert all(o.anotacao.altura_texto == 2.5 for o in doc.objetos
               if o.anotacao is not None and o.nivel == d3.NIVEL_ANOTACOES)
    # reabrir para editar: volta travada, com as mesmas tags e cotas
    ed.tags, ed.cotas = [], []
    ed.botao_travar.setChecked(False)
    ed.restaurar(estado, doc.id)
    assert ed.travada and [x.texto for x in ed.tags] == ["PILAR P1"] and ed.cotas == [c]
    ed.botao_travar.setChecked(False)
    assert modelo.botoes["projecao"].isEnabled()
