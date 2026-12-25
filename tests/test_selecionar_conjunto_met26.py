"""MET.26: a peça escolhida leva o conjunto de fábrica, em vermelho, que se oculta e se isola (pedido do Eng. Rodrigo de 25/12/2026)."""
from __future__ import annotations

import pytest
from test_lancamento import janela_planta  # noqa: F401  (fixture)
from test_layers_modelador import _galpao as _vazio
from test_pecas_soldadas_met25 import _chapa, obra  # noqa: F401  (fixture)

from estructo.aco import fabricacao as fb
from estructo.aplicacoes import estrutura_3d as e3
from estructo.aplicacoes import lancar_pecas as lp
from estructo.modelo import comandos as cm
from estructo.modelo import conjunto_de_pecas as cp
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import layers_modelo as lm
from estructo.modelo import pecas_soldadas as ps
from estructo_ui.tema import CORES


@pytest.fixture
def pilar_com_chapas(obra):  # noqa: F811
    """P1 com duas chapas soldadas e um grupo de parafusos na primeira; P2 com uma chapa; uma chapa solta."""
    _p, e, h, v = obra
    a = _chapa(obra, (-0.11, 1.0), (0.11, 1.4), espessura=12.5, onde=lp.FACE_DA_FRENTE)
    h.executar(lp.parafusos(e, v, (0.0, 1.2), lp.ValoresDosParafusos(onde=lp.FACE_DA_FRENTE)).diferenca)
    b = _chapa(obra, (-0.11, 2.0), (0.11, 2.3), espessura=9.5, onde=lp.FACE_DA_FRENTE)
    c = _chapa(obra, (5.89, 1.0), (6.11, 1.3), espessura=9.5, onde=lp.FACE_DA_FRENTE)
    solta = _chapa(obra, (2.0, 0.5), (2.3, 0.8))
    return obra, a, b, c, solta


# --- as peças -----------------------------------------------------------------------------------------------------------
def test_qualquer_peca_leva_o_conjunto_e_os_parafusos_dele(pilar_com_chapas):
    (_p, e, _h, _v), a, b, c, solta = pilar_com_chapas
    p1, p2 = e.pilares[:2]
    parafusos = e.parafusos_metalicos[0].id
    inteiro = {p1.id, a.id, b.id, parafusos}
    for i in inteiro:
        assert cp.anexadas(e, [i]).ids == inteiro
    assert cp.anexadas(e, [b.id]).texto == "1 conjunto: 3 peças e 1 grupo de parafusos"
    assert cp.anexadas(e, [c.id]).ids == {p2.id, c.id}
    dois = cp.anexadas(e, [a.id, p2.id, solta.id])
    assert dois.ids == inteiro | {p2.id, c.id, solta.id} and (dois.conjuntos, dois.individuais) == (2, 1)
    assert cp.anexadas(e, [solta.id]).ids == {solta.id} and "individual" in cp.anexadas(e, [solta.id]).texto
    assert not cp.anexadas(e, [e.pavimentos[0].id]).ids


def test_solda_de_obra_nao_anexa(pilar_com_chapas):
    (_p, e, h, _v), a, _b, c, _solta = pilar_com_chapas
    h.executar(ps.soldar(e, e.pilares[0].id, [e.pilares[1].id], uniao=ps.OBRA))
    assert c.id not in cp.anexadas(e, [a.id]).ids


def test_trelica_da_macro_e_uma_so_como_na_fabricacao():
    e = _vazio(cj.ConjuntoMetalico("TS1", tipo=cj.TESOURA, pontos=[(0.0, 0.0, 6.0), (12.0, 0.0, 6.0)]),
               cj.ConjuntoMetalico("PT1", tipo=cj.PILAR, pontos=[(0.0, 0.0, 0.0), (0.0, 0.0, 6.0)]))
    m = fb._Montador(e)  # noqa: SLF001
    m.montar()
    da_fabrica = {frozenset(b.id for _k, b in x.barras) for x in m.trelicas}
    assert len(da_fabrica) == 2
    assert {frozenset(g) for g in cp.trelicas(e)} == da_fabrica
    ts = next(c for c in e.conjuntos_metalicos if c.nome == "TS1")
    barra = next(iter(ts.barras.values()))
    assert cp.anexadas(e, [barra]).ids == set(ts.barras.values())


# --- ocultar e isolar -------------------------------------------------------------------------------------------------------
def test_ocultar_e_isolar_por_cima_dos_layers(pilar_com_chapas):
    (_p, e, _h, _v), a, _b, c, solta = pilar_com_chapas
    layers, ids = lm.LayersDoEdificio(e), cp.anexadas(e, [a.id]).ids
    p1, p2 = e.pilares[:2]
    assert layers.layer(a.id) == "chapas" and layers.layer(e.parafusos_metalicos[0].id) == "parafusos"
    assert layers.estado.ocultar_pecas(ids) and not layers.estado.padrao
    assert not layers.visivel(p1.id) and not layers.visivel(f"{p1.id}@{e.pavimentos[1].id}#0") and layers.visivel(p2.id)
    assert layers.estado.isolar_pecas(cp.anexadas(e, [c.id]).ids)
    assert layers.visivel(p2.id) and not layers.visivel(solta.id) and not layers.visivel(p1.id)
    assert all(layers.visivel(x.id) for x in e.eixos)                       # os eixos ficam, para se situar
    assert not layers.desenhado("cargas") and layers.desenhado("eixos")
    assert layers.estado.para_dados() == lm.EstadoLayers().para_dados()     # dura a sessão, como no AutoCAD
    assert layers.estado.anterior() and layers.visivel(solta.id) and not layers.visivel(p1.id)
    assert layers.estado.ocultar(["pilares_metalicos"]) and layers.estado.reexibir()
    assert layers.estado.padrao                                              # «Reexibir todos» traz tudo


def test_estrutura_3d_mostra_as_chapas_e_segue_o_ocultar(pilar_com_chapas):
    (_p, e, _h, _v), a, _b, _c, _solta = pilar_com_chapas
    cheia = e3.estrutura(e)
    assert {x.peca.id for x in cheia.detalhes} == {x.id for x in (*e.chapas_metalicas, *e.parafusos_metalicos)}
    assert all(x.arestas for x in cheia.detalhes)
    sem = e3.estrutura(e, mostra=lambda p: p.id != a.id)
    assert a.id not in {x.peca.id for x in sem.detalhes} and len(sem.detalhes) == len(cheia.detalhes) - 1
    camera = e3.Camera(largura=1200, alto=800)
    camera.enquadrar(cheia.pontos)
    item = next(x for x in cheia.detalhes if x.peca.id == a.id)
    assert e3.peca_na_tela(cheia, camera, camera.na_tela(item.arestas[0][0])).id in {a.id, e.parafusos_metalicos[0].id}


# --- as telas -------------------------------------------------------------------------------------------------------------
@pytest.fixture
def principal(pilar_com_chapas, qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    (p, *_), a, b, _c, _solta = pilar_com_chapas
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.definir_projeto(p)
    return j, j.projeto.edificios[0], a, b


def test_comando_marca_o_conjunto_em_vermelho_e_outra_selecao_volta_a_cor(principal):
    j, e, a, _b = principal
    vista = j.abrir_vista_de_trabalho()
    inteiro = cp.anexadas(e, [a.id]).ids
    j._selecionar_do_3d({a.id})
    assert not vista.quadro.em_conjunto
    assert j.registro.executar("metalica.selecionar_conjunto") is not False
    assert j._selecao_3d == inteiro and vista.selecao == inteiro and vista.quadro.em_conjunto
    j._selecionar_do_3d({a.id})
    assert vista.selecao == {a.id} and not vista.quadro.em_conjunto
    j._selecionar_do_3d(())
    assert j.conjuntos.selecionar() is False


def test_ocultar_isolar_e_reexibir_valem_nas_telas(principal):
    j, e, a, _b = principal
    vista = j.abrir_vista_de_trabalho()

    def na_vista():
        return {x.peca.id for x in vista.quadro.conteudo.pecas}
    todas, inteiro = na_vista(), cp.anexadas(e, [a.id]).ids
    j._selecionar_do_3d({a.id})
    assert j.conjuntos.ocultar()
    assert na_vista() == todas - inteiro and not j._selecao_3d                # o Delete não apaga o que não se vê
    assert "4 peças ocultas" in j.layers.texto_do_estado()
    assert j.conjuntos.reexibir() and na_vista() == todas
    j._selecionar_do_3d({a.id})
    assert j.conjuntos.isolar()
    assert na_vista() == inteiro and j._selecao_3d == inteiro and vista.quadro.em_conjunto
    assert j.conjuntos.reexibir() and not j.conjuntos.reexibir() and na_vista() == todas


def test_pela_vista_de_trabalho_a_janela_principal_acompanha(principal):
    j, e, a, _b = principal
    vista = j.abrir_vista_de_trabalho()
    inteiro = cp.anexadas(e, [a.id]).ids
    vista.abrir_3d()
    vista._peca_clicada(a.id, False)
    assert vista.selecao == {a.id} == j._selecao_3d
    vista.acoes["selecionar_conjunto"].trigger()
    assert vista.selecao == inteiro == j._selecao_3d and vista.quadro.em_conjunto
    vista.quadro.grab()                                                       # pinta com as chapas e os parafusos
    vista.acoes["ocultar_conjunto"].trigger()
    assert not vista.selecao and inteiro.isdisjoint(x.peca.id for x in (*vista.quadro.conteudo.pecas, *vista.quadro.conteudo.detalhes))
    vista.acoes["reexibir_pecas"].trigger()
    assert inteiro <= {x.peca.id for x in (*vista.quadro.conteudo.pecas, *vista.quadro.conteudo.detalhes)}


def test_vermelho_na_planta(janela_planta):  # noqa: F811
    j, planta, _ed, tipo = janela_planta
    v, outra = tipo.vigas[0].id, tipo.vigas[1].id

    def cor(ident):
        return planta.itens[ident][0].pen().color().name().upper()
    j._selecionar_do_3d({v, outra})
    assert cor(v) == CORES.selecao_vista.upper()
    j.conjuntos.marcado.ids = frozenset({v, outra})                           # a mesma seleção, agora como conjunto
    j._selecionar_do_3d({v, outra})
    assert cor(v) == cor(outra) == CORES.vermelho.upper()
    j._selecionar_do_3d({v})
    assert cor(v) == CORES.selecao_vista.upper() != cor(outra)


def test_layer_bloqueado_fica_fora_da_selecao(principal):
    j, e, a, b = principal
    j._selecionar_do_3d({e.pilares[0].id})
    j.layers.aplicar("bloquear", ["chapas"])
    assert j.conjuntos.selecionar()
    assert not {a.id, b.id} & j._selecao_3d and e.pilares[0].id in j._selecao_3d


def test_apagar_o_conjunto_isolado_traz_o_resto_de_volta(principal, qtbot):
    j, e, a, _b = principal
    j._selecionar_do_3d({a.id})
    j.conjuntos.isolar()
    j._executar_dominio(cm.apagar(e, list(j._selecao_3d), propagar=True))
    layers = j.layers.atual()
    qtbot.waitUntil(lambda: layers.estado.padrao, timeout=3000)
    assert all(layers.visivel(p.id) for p in e.pilares)


# --- revisão de 25/12/2026 --------------------------------------------------------------------------------------------------
def test_o_que_nao_se_ve_fica_fora_da_selecao(principal):
    j, e, a, b = principal
    vista = j.abrir_vista_de_trabalho()
    j.layers.aplicar("ocultar", ["chapas"])
    j._selecionar_do_3d({e.pilares[0].id})
    assert j.conjuntos.selecionar()
    assert j._selecao_3d == {e.pilares[0].id, e.parafusos_metalicos[0].id} and vista.quadro.em_conjunto
    vista._mostrar()
    assert vista.quadro.em_conjunto                                           # o redesenho não perde o vermelho
    j.layers.aplicar("reexibir")
    assert j.conjuntos.selecionar() and {a.id, b.id} < j._selecao_3d
    j.layers.aplicar("ocultar", ["chapas"])                                   # o layer apagado depois solta as chapas
    assert not {a.id, b.id} & j._selecao_3d and e.pilares[0].id in j._selecao_3d


def test_isolamento_sem_peca_nao_some_com_o_modelo(pilar_com_chapas):
    (_p, e, _h, _v), _a, _b, _c, solta = pilar_com_chapas
    layers = lm.LayersDoEdificio(e)
    layers.estado.isolar_pecas([solta.id])
    assert not layers.visivel(e.pilares[0].id)
    cm.aplicar(e, cm.apagar(e, [solta.id]))
    layers.esquecer()
    assert all(layers.visivel(p.id) for p in e.pilares) and layers.desenhado("cargas")


def test_de_longe_o_clique_no_3d_nao_pega_a_chapa_que_nao_se_ve(pilar_com_chapas):
    (_p, e, _h, _v), a, *_ = pilar_com_chapas
    cheia, camera = e3.estrutura(e), e3.Camera(largura=1200, alto=800)
    camera.enquadrar(cheia.pontos)
    item = next(x for x in cheia.detalhes if x.peca.id == a.id)
    q = camera.na_tela(item.arestas[0][0])
    assert e3.peca_na_tela(cheia, camera, q, 30.0, detalhes=False).tipo == "Pilar"
    assert set(e3.na_janela(cheia, camera, (0, 0), (1200, 800), False)[0]).isdisjoint(x.peca.id for x in cheia.detalhes)


def test_a_marca_cai_com_a_selecao(principal):
    j, e, a, _b = principal
    vista = j.abrir_vista_de_trabalho()
    j._selecionar_do_3d({a.id})
    j.conjuntos.selecionar()
    inteiro = j._selecao_3d
    j._selecionar_do_3d(())
    j._selecionar_do_3d(inteiro)
    assert vista.selecao == inteiro and not vista.quadro.em_conjunto
    solta = e.chapas_metalicas[-1].id
    j._selecionar_do_3d({solta})
    assert j.conjuntos.selecionar() and not vista.quadro.em_conjunto          # peça individual não é conjunto
