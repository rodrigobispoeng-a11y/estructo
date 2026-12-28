"""IU.LM1: layers do modelador por tipo de elemento e a caixa que os oculta, reexibe, congela e bloqueia (pedido do Eng. Rodrigo de
25/12/2026)."""
from __future__ import annotations

import pytest

from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm
from estructo.modelo import layers_modelo as lm
from estructo.modelo.conjuntos_metalicos import PILAR, TESOURA, ConjuntoMetalico, lancar
from tests.test_lancamento import janela_planta  # noqa: F401  (fixture)


def _galpao(*macros):
    from estructo.modelo import Edificio, Pavimento
    from estructo.modelo import pre_moldado as pm
    e = Edificio("Galpão", "Residencial", tipo_estrutura=pm.METALICA,
                 pavimentos=[Pavimento("Fundação", 0.0, 1.0, "Fundação"), Pavimento("Cobertura", 6.0, 6.0, "Cobertura")])
    for c in macros:
        cm.aplicar(e, lancar(e, c))
    return e


# --- o layer de cada elemento -------------------------------------------------------------------------------------------
def test_toda_funcao_de_barra_tem_o_seu_layer():
    layers = [lm.DA_FUNCAO[f] for f in bm.FUNCOES]
    assert len(set(layers)) == len(layers)
    assert {lm.POR_CHAVE[c].grupo for c in layers} == {lm.ACO}


def test_todo_elemento_que_as_vistas_mostram_tem_layer():
    """Lista nova no pavimento ou tipo novo de sólido precisa de layer: os dados do cálculo e do desenho das folhas ficam fora."""
    sem_figura = {"DocumentoDesenho", "VistaFolha", "GrupoTitulosPlanta", "CotagemPlanta", "PerfilCatalogado", "RegiaoProtensaoUniforme",
                  "RegiaoTransferenciaEsforcos", "CaboLaje", "LinhaCotagemCabos", "FamiliaConsolo", "ConjuntoMetalico", "VistaTrabalho",
                  "PavimentoEnvoltoria", "CasoIgnorado", "DetalhamentoMetalico", "LigacaoMetalica", "LigacaoDeProjeto", "NumeracaoMetalica", "OrganizacaoMetalica", "GrupoOrganizador", "VistaDesenho"}
    proprios = {"pilares", "vigas", "lajes", "desenhos", "eixos", "barras_metalicas", "nos_metalicos", "chapas_metalicas", "parafusos_metalicos", "soldas_metalicas",
                "cargas_de_plano"}
    faltam = {t for t, lista in cm.LISTAS.items() if lista not in proprios and lista not in lm._DO_PAVIMENTO} - sem_figura  # noqa: SLF001
    assert not faltam
    assert set(lm._DO_PAVIMENTO.values()) | set(lm.DO_TIPO.values()) <= set(lm.POR_CHAVE)  # noqa: SLF001


def test_macro_poe_cada_peca_no_layer_da_funcao():
    tesoura = ConjuntoMetalico("TS1", tipo=TESOURA, pontos=[(0.0, 0.0, 6.0), (12.0, 0.0, 6.0)])
    pilar = ConjuntoMetalico("PT1", tipo=PILAR, pontos=[(0.0, 0.0, 0.0), (0.0, 0.0, 6.0)])
    e = _galpao(tesoura, pilar)
    mapa, por_id = lm.dos_elementos(e), {b.id: b for b in e.barras_metalicas}
    ts, pt = (next(c for c in e.conjuntos_metalicos if c.nome == n) for n in ("TS1", "PT1"))
    assert {(por_id[i].funcao, mapa[i]) for i in ts.barras.values()} == {
        ("Banzo", "banzos"), ("Banzo inferior", "banzos_inferiores"), ("Montante", "montantes"), ("Diagonal", "diagonais")}
    assert {("BZ" in k, mapa[i]) for k, i in pt.barras.items()} == {(True, "trelicado_banzos"), (False, "trelicado_travejamento")}


def test_trocar_a_funcao_ou_o_perfil_troca_o_layer(janela_planta):  # noqa: F811
    e = _galpao()
    barra = bm.BarraMetalica("B1", inicio=(0.0, 0.0, 6.0), fim=(6.0, 0.0, 6.0), perfil="W 200 × 26,6", funcao="Terça")
    cm.aplicar(e, cm.criar(e, barra))
    assert lm.dos_elementos(e)[barra.id] == "tercas"
    cm.aplicar(e, cm.alterar(e, barra.id, funcao="Contraventamento"))
    assert lm.dos_elementos(e)[barra.id] == "contraventamentos"
    _j, _p, ed, tipo = janela_planta
    v = tipo.vigas[0]
    assert lm.dos_elementos(ed)[v.id] == "vigas"
    cm.aplicar(ed, cm.alterar(ed, v.id, perfil="W 310 × 52,0"))
    assert lm.dos_elementos(ed)[v.id] == "vigas_metalicas"


# --- o estado ------------------------------------------------------------------------------------------------------------
def test_reexibir_todos_nao_descongela_e_o_estado_anterior_volta():
    s = lm.EstadoLayers()
    assert s.ocultar(["vigas", "nao_existe"]) and not s.ocultar(["vigas"])
    assert s.congelar(["lajes"]) and s.bloquear(["pilares"])
    assert s.reexibir() and s.fora == {"lajes"}
    assert s.isolar(["lajes"]) and s.congelados == frozenset() and s.ocultos == set(lm.POR_CHAVE) - {"lajes"}
    assert s.anterior() and s.fora == {"lajes"} and s.bloqueados == {"pilares"}
    lido = lm.EstadoLayers.de_dados(s.para_dados())
    assert (lido.ocultos, lido.congelados, lido.bloqueados) == (s.ocultos, s.congelados, s.bloqueados)
    assert lm.EstadoLayers.de_dados({"ocultos": 3, "congelados": [["x"]]}).padrao and lm.EstadoLayers.de_dados(None).padrao
    for _ in range(4):
        s.anterior()
    assert s.padrao and not s.anterior()


# --- a planta ------------------------------------------------------------------------------------------------------------
def test_ocultar_as_vigas_tira_as_da_planta_da_captura_e_da_selecao(janela_planta):  # noqa: F811
    janela, planta, _ed, tipo = janela_planta
    vigas, pilares = {v.id for v in tipo.vigas}, {f.elemento_id for f in planta.figuras if f.tipo == "Pilar" and f.camada == "ativo"}
    assert vigas & set(planta.itens)
    segmentos = len(planta.referencias.segmentos)
    janela._selecionar_do_3d({next(iter(vigas))})  # noqa: SLF001
    assert janela.layers.pela_selecao("ocultar")
    assert not vigas & set(planta.itens) and pilares <= set(planta.itens)
    assert not planta.selecao and len(planta.referencias.segmentos) < segmentos
    assert not planta.passa_no_filtro(next(iter(vigas)))
    assert planta.vazios is not None and len(planta.figuras) > 0          # o lançamento continua a conhecer as vigas
    assert janela.botao_layers.text() == "Layers: 1 oculto"
    assert janela.layers.aplicar("reexibir")
    assert vigas & set(planta.itens) and not janela.botao_layers.text()
    assert len(planta.referencias.segmentos) == segmentos


def test_redesenho_por_partes_com_layer_oculto_da_a_mesma_planta(janela_planta):  # noqa: F811
    janela, planta, ed, tipo = janela_planta
    janela.layers.aplicar("ocultar", ["lajes"])
    pilar = next(p for p in ed.pilares if p.id in planta.itens)
    assert janela._executar_dominio(cm.alterar(ed, pilar.id, x=pilar.x + 0.10))  # noqa: SLF001
    planta.atualizar_planta_adiada()
    antes = {k: len(v) for k, v in planta.itens.items()}
    assert planta._partes is not None and not {x.id for x in tipo.lajes} & set(antes)  # noqa: SLF001
    planta.redesenhar()
    assert antes == {k: len(v) for k, v in planta.itens.items()}


def test_congelado_sai_do_enquadrar_e_o_oculto_nao(janela_planta):  # noqa: F811
    janela, planta, ed, _tipo = janela_planta
    longe = cm.criar(ed, type(ed.pilares[0])(nome="P99", x=60.0, y=0.0, nasce_pavimento_id=ed.pilares[0].nasce_pavimento_id,
                                             morre_pavimento_id=ed.pilares[0].morre_pavimento_id, lances=ed.pilares[0].lances))
    assert janela._executar_dominio(longe)  # noqa: SLF001
    planta.redesenhar()
    inteira = planta._caixa_total()  # noqa: SLF001
    assert inteira[2] > 59.0
    janela.layers.aplicar("ocultar", ["pilares"])
    assert planta._caixa_total() == inteira  # noqa: SLF001
    janela.layers.aplicar("congelar", ["pilares"])
    assert planta._caixa_total()[2] < 30.0  # noqa: SLF001


def test_bloqueado_aparece_esmaecido_e_nao_se_altera(janela_planta):  # noqa: F811
    janela, planta, ed, tipo = janela_planta
    v = tipo.vigas[0]
    janela.layers.aplicar("bloquear", ["vigas"])
    assert planta.itens[v.id][0].opacity() < 0.5
    janela._ao_clicar_elemento(v.id, False)  # noqa: SLF001
    assert not janela._selecao_3d and "bloqueado" in janela.statusBar().currentMessage()  # noqa: SLF001
    assert not janela._executar_dominio(cm.apagar(ed, [v.id]))  # noqa: SLF001
    assert any(x.id == v.id for x in tipo.vigas) and "Vigas" in janela.statusBar().currentMessage()
    janela.layers.aplicar("desbloquear", ["vigas"])
    assert planta.itens[v.id][0].opacity() == 1.0
    assert janela._executar_dominio(cm.alterar(ed, v.id, nome="V77"))  # noqa: SLF001


def test_ctrl_p_e_a_emissao_mostram_tudo(janela_planta):  # noqa: F811
    from estructo_ui.planta import VistaPlanta
    janela, planta, ed, tipo = janela_planta
    janela.layers.aplicar("ocultar", ["vigas"])
    v = tipo.vigas[0].id
    assert v not in planta.itens
    planta.definir_estado_plotagem("formas")
    assert v in planta.itens
    planta.definir_estado_plotagem("modelador")
    assert v not in planta.itens
    outra = VistaPlanta()                                    # a da emissão e a das miniaturas
    outra.carregar(ed, tipo.id)
    assert v in outra.itens


def test_estado_fica_nas_preferencias_e_nao_no_projeto(janela_planta):  # noqa: F811
    from estructo_ui.layers_tela import ControleLayers
    janela, _planta, ed, _tipo = janela_planta
    janela.layers.aplicar("congelar", ["cotas"])
    assert ControleLayers(janela).do(ed).estado.congelados == {"cotas"}
    janela.layers.aplicar("descongelar")
    assert janela.configuracoes.value(f"layers/{ed.id}") is None


# --- o 3D e as vistas de trabalho ----------------------------------------------------------------------------------------
def test_3d_esconde_o_layer_e_o_mostrar_tudo_nao_mexe_nele():
    from estructo.cena3d import Cena3D
    from tools.exemplo_3d import edificio_exemplo
    e = edificio_exemplo()
    cena = Cena3D()
    cena.carregar(e)
    layers = lm.LayersDoEdificio(e)
    cena.layers_de = lambda _e: layers
    assert not cena.escondidos()
    layers.estado.ocultar(["vigas"])
    vigas = {v.id for p in e.pavimentos for v in p.vigas}
    assert cena.escondidos() == {i for i in vigas if cena.existe(i)}
    cena.mostrar_tudo()
    assert cena.escondidos()
    layers.estado.reexibir()
    assert not cena.escondidos()


def test_vista_de_trabalho_segue_os_layers(qtbot):
    from estructo_ui.vista_trabalho.janela import JanelaVistaTrabalho
    e = _galpao(ConjuntoMetalico("TS1", tipo=TESOURA, pontos=[(0.0, 0.0, 6.0), (12.0, 0.0, 6.0)]))
    layers = lm.LayersDoEdificio(e)
    w = JanelaVistaTrabalho(None, e, lambda _d: True, layers_de=lambda _e: layers)
    qtbot.addWidget(w)
    diagonais = {b.id for b in e.barras_metalicas if b.funcao == "Diagonal"}

    def mostradas():
        return {x.peca.id for x in w.quadro.conteudo.pecas}
    w.abrir_3d()
    assert diagonais <= mostradas()
    nos = len(w.quadro_3d.conteudo.nos)
    layers.estado.isolar(["diagonais"])
    w.layers_mudaram()
    assert mostradas() == diagonais and len(w.quadro_3d.conteudo.nos) <= nos and not w.quadro_3d.mostrar_nos
    layers.estado.reexibir()
    layers.estado.bloquear(["diagonais"])
    w.layers_mudaram()
    w._peca_clicada(next(iter(diagonais)), False)  # noqa: SLF001
    assert not w.selecao and "bloqueado" in w.statusBar().currentMessage()


# --- a caixa -------------------------------------------------------------------------------------------------------------
def test_caixa_de_layers(janela_planta):  # noqa: F811
    from estructo_ui.janelas import caixa_layers as cx
    janela, planta, _ed, tipo = janela_planta
    janela.registro.executar("modelo.layers")
    caixa = janela.layers.caixa
    assert caixa.isVisible() and not caixa.isModal()
    vigas = caixa.itens["vigas"]
    assert vigas.text(cx.QUANTOS) == str(sum(len(p.vigas) for p in planta.edificio.pavimentos))
    assert caixa.itens["tercas"].isHidden() and caixa.grupos[lm.ACO].isHidden()          # o edifício é de concreto
    caixa._clicado(vigas, cx.LAMPADA)  # noqa: SLF001
    assert tipo.vigas[0].id not in planta.itens
    caixa._clicado(vigas, cx.LAMPADA)  # noqa: SLF001
    assert tipo.vigas[0].id in planta.itens
    vigas.setSelected(True)
    for acao, conjunto in (("ocultar", "ocultos"), ("congelar", "congelados"), ("bloquear", "bloqueados")):
        caixa.botoes[acao].click()
        assert getattr(janela.layers.atual().estado, conjunto) == {"vigas"}
    for acao in ("reexibir", "descongelar", "desbloquear"):
        assert caixa.botoes[acao].isEnabled()
        caixa.botoes[acao].click()
    assert janela.layers.atual().estado.padrao and not caixa.botoes["todos"].isEnabled()
    caixa.botoes["isolar"].click()
    assert janela.layers.atual().ligado("vigas") and not janela.layers.atual().ligado("pilares")
    caixa.botoes["anterior"].click()
    assert janela.layers.atual().estado.padrao
    caixa._clicado(caixa.grupos[lm.CONCRETO], cx.LAMPADA)  # noqa: SLF001
    assert {"pilares", "vigas", "lajes"} <= janela.layers.atual().estado.ocultos
    caixa.busca.setText("laje")
    assert not caixa.itens["lajes"].isHidden() and caixa.itens["pilares"].isHidden()
    janela.layers.aplicar("reexibir")
    janela._selecionar_do_3d({tipo.lajes[0].id})  # noqa: SLF001
    assert caixa.marcar_da_selecao() == ["lajes"] and caixa.escolhidos() == ["lajes"]


@pytest.mark.parametrize("ident", ["modelo.layers", "ver.layers"])
def test_comando_no_ribbon(janela_planta, ident):  # noqa: F811
    janela, *_ = janela_planta
    assert janela.registro.implementado(ident)
