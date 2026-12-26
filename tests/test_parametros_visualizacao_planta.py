"""Parâmetros de visualização da planta (pedidos do Eng. Rodrigo de 11/11/2026 10h02 e 10h16; modelo: a janela do TQS)."""
from estructo.desenho import esquema_plotagem as ep
from estructo.desenho import parametros_visualizacao as pv


def test_cada_parte_do_esquema_tem_um_item():
    """Toda parte do esquema de plotagem cai em exatamente um item; nenhum item aponta para parte inexistente."""
    partes = [(o, p) for o, ps in ep.PARTES.items() for p in ps]
    citadas = [parte for _r, ps in pv.ITENS.values() for parte in ps]
    assert len(citadas) == len(set(citadas))
    assert set(citadas) == set(partes)


def test_grupos_do_esquema_seguem_os_estados():
    """Oráculo pelo pedido de 11/11 00h57: eixo e nós da viga são do modelador e da verificação, não das fôrmas; a face
    da viga aparece nos três."""
    esquema = ep.padrao()
    modelo, formas, verif = (pv.do_estado(esquema, e) for e in ("modelador", "formas", "verificacao"))
    assert modelo["viga.eixos"] and verif["viga.eixos"] and not formas["viga.eixos"]
    assert verif["viga.nos"] and not formas["viga.nos"]
    assert modelo["viga.faces"] and formas["viga.faces"] and verif["viga.faces"]


def test_ler_conjunto_gravado():
    base = pv.limpos()
    lido = pv.ler({"viga.eixos": True, "inexistente": True, "pilar.titulo": "sim"}, base)
    assert lido["viga.eixos"] is True and "inexistente" not in lido and lido["pilar.titulo"] is False
    assert pv.ler(None, base) == base


def test_janela_grupos_e_padrao(qtbot):
    from estructo_ui.janelas.parametros_planta import JanelaParametrosPlanta
    esquema = ep.padrao()
    j = JanelaParametrosPlanta(pv.do_estado(esquema, "formas"), esquema, {})
    qtbot.addWidget(j)
    assert set(j.caixas) == set(pv.ITENS)
    assert [j.abas.tabText(i) for i in range(j.abas.count())] == list(pv.ABAS)
    assert not j.caixas["viga.eixos"].isChecked() and j.barra.motivo.text() == "Nada alterado"
    j.botoes["Verificação"].click()
    assert j.caixas["viga.eixos"].isChecked() and j.caixas["viga.nos"].isChecked() and j.alterado()
    gravados = []
    j.grupoGravado.connect(lambda n, v: gravados.append((n, v)))
    j.botoes["gravar Predefinido 1"].click()
    assert gravados[-1][0] == "Predefinido 1" and gravados[-1][1]["viga.nos"] is True
    j.botoes["limpar"].click()
    assert not any(c.isChecked() for c in j.caixas.values())
    j.botoes["Predefinido 1"].click()
    assert j.caixas["viga.nos"].isChecked()
    j.botoes["ler"].click()                                  # padrão ainda não gravado: nada muda
    assert "ainda não foi gravado" in j.barra.motivo.text() and j.caixas["viga.nos"].isChecked()
    j.botoes["gravar"].click()
    assert gravados[-1][0] == "padrao"


def test_grupos_gravados_no_programa(janela_planta):  # noqa: F811
    janela, planta, ed, tipo = janela_planta
    janela.gravar_grupo_parametros_planta("Predefinido 2", {"viga.eixos": True})
    assert janela.grupos_parametros_planta()["Predefinido 2"] == {"viga.eixos": True}


from tests.test_lancamento import janela_planta  # noqa: E402,F401  (fixture)


def test_coluna_dos_grupos_com_largura_fixa(qtbot):
    """Pedido do Eng. Rodrigo (05/12/2026 22h52 Cuiabá): a coluna «Grupos padrão» não muda de largura com o texto de
    estado de cada botão."""
    from estructo.desenho import esquema_plotagem as ep
    from estructo.desenho import parametros_visualizacao as pv
    from estructo_ui.janelas.parametros_planta import LARGURA_COLUNA_GRUPOS, JanelaParametrosPlanta
    from PySide6.QtWidgets import QWidget
    esquema = ep.padrao()
    j = JanelaParametrosPlanta(pv.do_estado(esquema, "modelador"), esquema)
    qtbot.addWidget(j)
    j.show()
    coluna = j.findChild(QWidget, "colunaGruposPadrao")
    larguras = set()
    for nome in ("Modelo", "Fôrmas", "Predefinido 1", "padrao"):
        j.carregar_grupo(nome) if nome != "Modelo" else j.botoes[nome].click()
        qtbot.wait(10)
        larguras.add(coluna.width())
    j.limpar()
    qtbot.wait(10)
    larguras.add(coluna.width())
    assert larguras == {LARGURA_COLUNA_GRUPOS}
