"""P.16a: os modos da aba «Colocar» (pilar, viga, laje) e os comandos do modelador que já tinham o motor deixam de
estar «em construção»: Editar pilar/viga/laje, Dados e Alterar fundação, Aberturas, Distância e Vista 3D."""
from __future__ import annotations

import pytest

from tests.test_lancamento import janela_planta  # noqa: F401  (fixture)

LIGADOS = ("colocar.pilar.ponto", "colocar.viga.linha", "colocar.laje.contorno", "colocar.laje.ponto_interno",
           "colocar.laje.retangulo", "pilares.editar", "vigas.editar", "lajes.editar", "fundacoes.dados",
           "fundacoes.alterar", "lajes.aberturas", "ver.distancia", "ver.vista3d", "colocar.viga.cadeia",
           "vigas.inserir_face_inferior", "vigas.inserir_face_superior", "pilares.ponto_insercao", "pilares.rotacionar")


def test_comandos_deixam_de_estar_em_construcao(janela_planta):  # noqa: F811
    janela, *_ = janela_planta
    assert all(janela.registro.implementado(i) for i in LIGADOS)
    for g in janela.ribbon._grupos:
        for i in set(LIGADOS) & set(g.botoes):
            assert g.botoes[i].isEnabled() and "em construção" not in g.botoes[i].toolTip()


def test_laje_por_retangulo_de_dois_cantos(janela_planta):  # noqa: F811
    """Oráculo à mão: cantos (20; 0) e (24; 3), fora do edifício: retângulo 4 × 3 = 12 m², vértices na ordem
    (20;0) (24;0) (24;3) (20;3). O clique seguinte, dentro, posiciona o título e cria a laje (um pilar no meio é o
    apoio, como em test_laje_com_contorno_desenhado)."""
    from estructo.geometria import poligonos as pg
    from tests.apoios_de_teste import pilares_em
    janela, planta, ed, tipo = janela_planta
    pilares_em(ed, (22.0, 1.0))
    n = len(tipo.lajes)
    janela.registro.executar("colocar.laje.retangulo")
    assert planta.comando == "laje" and planta.modo_laje == "retangulo"
    janela.barra_opcoes.campos["h"].definir_valor(0.10)
    planta.ponto_escolhido((20.0, 0.0))
    planta.ponto_cursor = (24.0, 3.0)
    planta._atualizar_marcador()
    assert planta.previa.isVisible()
    planta.ponto_escolhido((20.0, 0.0))                    # o mesmo ponto não fecha
    assert planta.pontos_viga == [(20.0, 0.0)]
    planta.ponto_escolhido((24.0, 3.0))
    assert planta.fase_laje == "titulo"
    assert planta.vazio_escolhido == [(20.0, 0.0), (24.0, 0.0), (24.0, 3.0), (20.0, 3.0)]
    planta.ponto_escolhido((22.0, 1.5))
    assert len(tipo.lajes) == n + 1 and abs(pg.area_assinada(tipo.lajes[-1].contorno)) == pytest.approx(12.0)
    assert planta.comando is None
    assert janela._ultimo_comando == "colocar.laje.retangulo"   # Enter ou botão direito repetem no mesmo modo
    janela.registro.executar("modelagem.laje")              # o comando comum volta ao modo automático
    assert planta.modo_laje == "auto"
    planta.cancelar()


def test_laje_contorno_dentro_do_vazio_e_ponto_interno(janela_planta):  # noqa: F811
    """Contorno: o clique dentro de um vazio é vértice (não escolhe o vazio). Ponto interno: o clique fora de um vazio
    não começa contorno; dentro, escolhe o vazio."""
    from estructo.geometria import poligonos as pg
    janela, planta, _ed, tipo = janela_planta
    removida = tipo.lajes.pop(0)
    planta.redesenhar()
    c = pg.centroide(removida.contorno)
    janela.registro.executar("colocar.laje.contorno")
    planta.ponto_escolhido(c)
    assert planta.vazio_escolhido is None and planta.pontos_viga == [tuple(c)]
    planta.cancelar()
    planta.cancelar()
    janela.registro.executar("colocar.laje.ponto_interno")
    planta.ponto_escolhido((50.0, 50.0))                   # fora: nada
    assert planta.pontos_viga == [] and planta.vazio_escolhido is None
    planta.ponto_escolhido(c)
    assert planta.vazio_escolhido is not None and pg.ponto_no_poligono(c, planta.vazio_escolhido) == pg.DENTRO
    planta.cancelar()
    planta.cancelar()


def test_modos_de_pilar_e_viga_iniciam_o_lancamento(janela_planta):  # noqa: F811
    janela, planta, *_ = janela_planta
    janela.registro.executar("colocar.pilar.ponto")
    assert planta.comando == "pilar"
    planta.cancelar()
    janela.registro.executar("colocar.viga.linha")
    assert planta.comando == "viga"
    planta.cancelar()


def test_editar_abre_a_janela_do_selecionado(janela_planta):  # noqa: F811
    janela, _planta, ed, tipo = janela_planta
    abertos = []
    janela._dois_cliques_no_elemento = abertos.append
    assert not janela.editar_selecionado(("Pilar",), "Editar pilar")      # nada selecionado: só a mensagem
    assert "selecione" in janela.statusBar().currentMessage()
    viga = tipo.vigas[0]
    pilar = next(p for p in ed.pilares if any(l.pavimento_id == tipo.id for l in p.lances))
    janela._ao_clicar_no_3d(viga.id, False)
    janela._ao_clicar_no_3d(pilar.id, True)
    janela.registro.executar("pilares.editar")
    janela.registro.executar("vigas.editar")
    assert abertos == [pilar.id, viga.id]
    janela.registro.executar("fundacoes.dados")             # nenhuma fundação na seleção
    assert len(abertos) == 2


def test_dados_da_fundacao_abre_a_janela_do_bloco(qtbot):
    import tools.exemplo_3d as ex
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    p = ex.projeto_exemplo()
    j.definir_projeto(p)
    e = p.edificios[0]
    bloco = next(b for pav in e.pavimentos for b in pav.blocos)
    chamados = []
    j.editar_bloco = lambda ident, aceitar=None: chamados.append(ident) or True
    j._selecao_3d = frozenset({bloco.id})
    j._edificio_de_trabalho = lambda: e
    j.registro.executar("fundacoes.alterar")
    assert chamados == [bloco.id]


def test_distancia_e_vista3d(janela_planta):  # noqa: F811
    janela, planta, *_ = janela_planta
    janela.registro.executar("ver.distancia")
    assert planta.botao_medir.isChecked()
    planta.botao_medir.setChecked(False)
    assert janela.arranjo_modelador() == "Só planta"
    janela.registro.executar("ver.vista3d")
    assert janela.arranjo_modelador() == "Planta e 3D"


# --- P.16b ------------------------------------------------------------------------------------------------------------
def test_viga_em_cadeia_lanca_vigas_separadas(janela_planta):  # noqa: F811
    """Três cliques em (30;40), (34;40), (34;44): duas vigas retas, V(30;40)-(34;40) e V(34;40)-(34;44); o fim de uma é o
    início da próxima. Enter encerra a cadeia sem lançar o ponto solto."""
    janela, planta, _ed, tipo = janela_planta
    n = len(tipo.vigas)
    janela.registro.executar("colocar.viga.cadeia")
    assert planta.comando == "viga" and planta.modo_viga == "cadeia"
    janela.barra_opcoes.campos["b"].definir_valor(0.20)
    janela.barra_opcoes.campos["h"].definir_valor(0.50)
    for p in ((30.0, 40.0), (34.0, 40.0), (34.0, 44.0)):
        planta.ponto_escolhido(p)
    novas = tipo.vigas[n:]
    assert [v.pontos for v in novas] == [[(30.0, 40.0), (34.0, 40.0)], [(34.0, 40.0), (34.0, 44.0)]]
    assert planta.pontos_viga == [(34.0, 44.0)] and not planta.concluir_viga()
    assert len(tipo.vigas) == n + 2
    planta.cancelar()
    janela.registro.executar("colocar.viga.linha")
    assert planta.modo_viga == "linha"
    planta.cancelar()


def test_viga_alinhada_pela_face(janela_planta):  # noqa: F811
    janela, planta, *_ = janela_planta
    janela.registro.executar("vigas.inserir_face_superior")
    assert planta.comando == "viga" and janela.barra_opcoes.campos["referencia"].valor() == "superior"
    planta.cancelar()
    janela.registro.executar("vigas.inserir_face_inferior")
    assert janela.barra_opcoes.campos["referencia"].valor() == "inferior"
    planta.cancelar()


def test_ponto_e_angulo_de_insercao_do_pilar(janela_planta):  # noqa: F811
    """No lançamento: F2 passa do centro ao canto 1; F4 soma 90° (π/2 rad). Fora dele, sem seleção, só a mensagem."""
    import math
    janela, planta, *_ = janela_planta
    janela.registro.executar("modelagem.pilar")
    campos = janela.barra_opcoes.campos
    antes = campos["insercao"].valor()
    janela.registro.executar("pilares.ponto_insercao")
    assert campos["insercao"].valor() != antes
    janela.registro.executar("pilares.rotacionar")
    assert campos["angulo"].valor() == pytest.approx(math.pi / 2)
    planta.cancelar()
    janela.barra_opcoes.cancelar()
    janela._selecao_3d = frozenset()
    assert not janela.modificar_insercao_pilar("F4") and "selecione" in janela.statusBar().currentMessage()
