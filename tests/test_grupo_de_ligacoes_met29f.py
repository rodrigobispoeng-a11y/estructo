"""MET.29f: pôr no grupo uma ligação que já existe, os comandos no botão direito e o nó da escrava dentro da ligação do projeto.

Oráculos: a contagem à mão no galpão da MET.20c (6 pilares, vigas V1 e V2 em dois vãos) e os esforços lidos direto no pórtico, lugar a lugar.
"""
from __future__ import annotations

import copy

import pytest
from test_copiar_ligacoes_met29e import copiar, da, g, mudar, nomes, p, pecas, tela, visiveis  # noqa: F401 (fixtures)
from test_ligacoes_do_projeto_met29 import dimensionada, entrada, importar, leitura, na_mesa
from test_ligacoes_do_projeto_met29 import galpao as girado
from test_ligacoes_do_projeto_met29d import aprovada, com_opostas, no_meio
from test_macros_de_ligacao_met28 import chapa, fazer

from estructo.aco import ligacao_tipos as lt
from estructo.aco.ligacao_mef import LigacaoInvalida
from estructo.aplicacoes import importar_ligacoes as il
from estructo.aplicacoes import ligacoes_do_projeto as lj
from estructo.modelo import comandos as cm
from estructo.modelo import ligacoes_iguais as lgi
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import ligacoes_projeto as lgp


# --- pôr no grupo -----------------------------------------------------------------------------------------------------
def test_por_no_grupo_da_escrava_vai_a_mestre_num_ctrl_z(g):  # noqa: F811
    [m] = fazer(g, lgm.BASE, g.p1, espessura=32.0)
    [c] = copiar(g, m, g.p2, seguir=True)
    [x] = fazer(g, lgm.BASE, g.p3, espessura=19.0)
    g.h.executar(lgi.por_no_grupo(g.e, x.id, c.id))
    assert da(g, x.id).mestre == m.id and chapa(g, da(g, x.id), "CH").espessura == 32.0 and da(g, x.id).nome == x.nome
    mudar(g, m, espessura=38.0)
    assert [chapa(g, q, "CH").espessura for q in g.e.ligacoes_metalicas] == [38.0] * 3
    g.h.desfazer()
    g.h.desfazer()
    assert not da(g, x.id).mestre and chapa(g, da(g, x.id), "CH").espessura == 19.0


def test_a_mestre_que_entra_noutro_grupo_leva_as_dela(g):  # noqa: F811
    [m] = fazer(g, lgm.BASE, g.p1, espessura=32.0)
    [outra] = fazer(g, lgm.BASE, g.p2)
    [dela] = copiar(g, outra, g.p3, seguir=True)
    g.h.executar(lgi.por_no_grupo(g.e, outra.id, m.id))
    assert [chapa(g, q, "CH").espessura for q in g.e.ligacoes_metalicas] == [32.0] * 3
    assert nomes(lgi.grupo_de(g.e, dela.id).todas) == ["PB1", "PB2", "PB3"]


def test_por_no_grupo_guarda_a_posicao(g):  # noqa: F811
    [m] = fazer(g, lgm.ENRIJECEDORES, g.v1, posicao=1000.0, espessura=12.5)
    [x] = fazer(g, lgm.ENRIJECEDORES, g.v2, posicao=2500.0)
    g.h.executar(lgi.por_no_grupo(g.e, x.id, m.id))
    v = da(g, x.id).parametros
    assert (v["posicao"], v["espessura"], da(g, x.id).mestre) == (2500.0, 12.5, m.id)


def test_por_no_grupo_recusa(g):  # noqa: F811
    [m] = fazer(g, lgm.BASE, g.p1)
    [c] = copiar(g, m, g.p2, seguir=True)
    [viga] = fazer(g, lgm.TOPO, g.v1, g.p1)
    for ident, alvo, motivo in ((c.id, m.id, "já é deste grupo"), (m.id, c.id, "já é deste grupo"), (m.id, m.id, "outra ligação"),
                                (viga.id, m.id, "não formam")):
        with pytest.raises(cm.ComandoRecusado, match=motivo):
            lgi.por_no_grupo(g.e, ident, alvo)


def test_a_calculada_nao_entra_em_grupo_e_a_solta_segue_a_calculada(p):  # noqa: F811
    [solta] = copiar(p, p.m, *pecas(p, p.lugares[2]))
    with pytest.raises(cm.ComandoRecusado, match="calculado de LG1"):
        lgi.por_no_grupo(p.e, p.m.id, solta.id)
    p.h.executar(lgi.por_no_grupo(p.e, solta.id, p.lg.lugares[1].macro))
    assert lgi.mestre_de(p.e, solta.id).id == p.m.id
    [(lg, x)] = lgi.seguem_o_projeto(p.e).values()
    assert (lg.nome, x.id) == ("LG1", solta.id) and list(lgi.seguem_o_projeto(p.e)) == [p.lugares[2]]


# --- o nó da escrava na ligação do projeto ----------------------------------------------------------------------------
def grupo_do_portico():
    """LG1 num nó, com os esforços do pórtico e o resultado dado como bom, no 3D; a mesma ligação segue em todos os outros nós iguais."""
    g = girado()  # noqa: F811
    lida = leitura(g)
    lugares = [q for q in lida.lugares if q.no == lgp.MESA and q.calculavel]
    x = lj.nova(lida, lugares[:1])
    x.resultado = {"ok": True, "aproveitamento": 0.5, "assinatura": lgp.assinatura(x.entrada)}
    g.h.executar(lgp.guardar(g.e, x))
    importar(g)
    g.lugares = [q.pecas for q in lugares]
    g.m = da(g, g.e.ligacoes_projeto[0].lugares[0].macro)
    return g


@pytest.mark.parametrize("mais_carregado", [True, False])
def test_o_no_que_entra_traz_os_esforcos_e_nunca_herda_o_resultado(mais_carregado):
    g = grupo_do_portico()  # noqa: F811
    lida = leitura(g)
    x = copy.deepcopy(g.e.ligacoes_projeto[0])

    def maior(pecas):
        return max(abs(float(v)) for v in lida.demanda(lida.por_pecas()[pecas]).valores[:, 4])
    fim = lambda pecas: lida.por_pecas()[pecas].fim_do_pilar                                    # # noqa: E731
    # o menos carregado, para a conta feita valer, tem de ser de um nó em que o pilar também segue: na cobertura o detalhe é outro (D-3265)
    este = max(g.lugares[1:], key=maior) if mais_carregado else min((q for q in g.lugares[1:] if fim(q) == fim(g.lugares[0])), key=maior)
    assert (maior(este) > maior(g.lugares[0]) + 0.3) is mais_carregado
    [c] = copiar(g, g.m, *pecas(g, este), seguir=True)
    y = lj.por_nos(lida, x, [este])
    assert [tuple(q.pecas) for q in y.lugares] == [g.lugares[0], este] and y.lugares[1].macro == c.id
    assert max(abs(v[4]) for v in y.entrada["casos"].values()) == pytest.approx(max(maior(g.lugares[0]), maior(este)), abs=0.01)
    g.h.executar(lgp.guardar(g.e, y))
    s = il.situacao(g.e, g.e.ligacoes_projeto[0])                                               # com a mesma envoltória, a conta feita já vale para os dois
    assert s.nome == (il.A_DIMENSIONAR if mais_carregado else il.NO_3D)
    assert lgi.seguem_o_projeto(g.e) == {} and len(lgi.grupo_de(g.e, c.id).todas) == 2
    g.h.desfazer()
    assert g.e.ligacoes_projeto[0] == x and list(lgi.seguem_o_projeto(g.e)) == [este]


def test_so_entram_nos_iguais():
    g = grupo_do_portico()  # noqa: F811
    lida = leitura(g)
    base = next(q.pecas for q in lida.lugares if q.no == lgp.BASE)
    for ruim in (base, ("nada", "nenhum")):
        with pytest.raises(LigacaoInvalida, match="mesmo tipo"):
            lj.por_nos(lida, g.e.ligacoes_projeto[0], [ruim])


def test_a_macro_de_outro_detalhe_nao_vira_a_do_no(p):  # noqa: F811
    fazer(p, lgm.SIMPLES, *pecas(p, p.lugares[2]))
    y = lj.por_nos(leitura(p), p.lg, [p.lugares[2]])
    assert y.lugares[2].macro == "" and y.resultado.get("assinatura") != lgp.assinatura(y.entrada)


# --- com as vigas opostas da MET.29d ----------------------------------------------------------------------------------
def test_cada_lado_de_detalhe_diferente_e_um_grupo():
    """W 310 de um lado do pilar e W 250 do outro: a chapa mudada num lado não vai para o outro, e a cópia segue o lado de que saiu."""
    g = com_opostas(True)  # noqa: F811
    x = lj.nova(leitura(g), no_meio(g, lgp.MESA), lt.TOPO)
    x.entrada["t_chapa"], x.entrada["outra"]["t_chapa"] = 25.0, 19.0
    aprovada(g, x)
    importar(g)
    x = g.e.ligacoes_projeto[0]
    por_lado = {q.lado: da(g, q.macro) for q in x.lugares}
    assert set(por_lado) == {0, 1} and lgi.grupos(g.e) == []
    livres = no_meio(g, lgp.MESA, 5.0)
    [do_outro] = [q for q in livres if q.perfis[0] == x.entrada["outra"]["viga"]["perfil"]]
    [c] = copiar(g, por_lado[1], *pecas(g, do_outro.pecas), seguir=True)
    assert chapa(g, c, "CH").espessura == 19.0
    mudar(g, por_lado[0], espessura=31.5)
    assert [chapa(g, da(g, i), "CH").espessura for i in (por_lado[0].id, por_lado[1].id, c.id)] == [31.5, 19.0, 19.0]
    mudar(g, por_lado[1], espessura=22.4)
    assert [chapa(g, da(g, i), "CH").espessura for i in (por_lado[0].id, por_lado[1].id, c.id)] == [31.5, 22.4, 22.4]


def test_mestre_e_escrava_na_mesma_alma_nao_perdem_os_parafusos_comuns():
    """As duas vigas opostas na alma do pilar têm os mesmos parafusos: 3 linhas × 2 colunas = 6, uma vez só, e 4 × 2 = 8 depois de mudar a mestre."""
    g = com_opostas(False, "W 310 × 38,7")  # noqa: F811
    a, b = no_meio(g, lgp.ALMA)
    [m] = fazer(g, lgm.TOPO, *pecas(g, a.pecas), linhas=3)
    copiar(g, m, *pecas(g, b.pecas), seguir=True)

    def quantos():
        return sum(len(q.lugares) for q in g.e.parafusos_metalicos)
    antes = quantos()
    mudar(g, m, espessura=25.0, linhas=4)
    assert (antes, quantos()) == (6, 8) and {chapa(g, x, "CH").espessura for x in g.e.ligacoes_metalicas} == {25.0}


# --- a tela -----------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("em_3d", [False, True])
def test_por_no_grupo_pela_tela(tela, em_3d):  # noqa: F811
    g, v = tela, tela.vista
    pilares = list(g.e.pilares)
    [m] = fazer(g, lgm.BASE, pilares[0], espessura=32.0)
    [x] = fazer(g, lgm.BASE, pilares[1])
    v.recarregar()
    if em_3d:
        v.abrir_3d()
    v.usar("selecionar")
    v._mostrar_ligacao(x, escolher=True)
    assert "por" in visiveis(g)
    g.painel.do_grupo["por"].click()
    v._peca_clicada(pilares[2].id, False)                                                        # um perfil: segue esperando
    assert v.vai_ao_grupo == x.id and v.ligacao.id == x.id
    v._esc()
    assert not v.vai_ao_grupo and not da(g, x.id).mestre and v.ligacao.id == x.id
    g.painel.do_grupo["por"].click()
    v._peca_clicada(m.criadas["CH"], False)
    assert da(g, x.id).mestre == m.id and v.ligacao.id == x.id and "Segue PB1" in g.painel.texto_do_grupo.text()
    assert not v.vai_ao_grupo and "PB2 segue PB1" in v.statusBar().currentMessage()


def test_botao_direito_tem_os_comandos_da_ligacao(tela):  # noqa: F811
    g, v = tela, tela.vista
    pilares = list(g.e.pilares)
    [m] = fazer(g, lgm.BASE, pilares[0])
    [c] = copiar(g, m, pilares[1], seguir=True)
    v.recarregar()

    def menu(ident):
        principal = g.j.menu_da_vista_de_trabalho(v, ident)
        sub = next((a.menu() for a in principal.actions() if a.menu() is not None and a.menu().objectName() == "menuLigacao"), None)
        return principal, {a.objectName(): a for a in sub.actions()} if sub is not None else {}
    assert menu(pilares[0].id)[1] == {}
    guarda, da_escrava = menu(c.criadas["CH"])
    assert set(da_escrava) == {"copiar_ligacao", "copiar_varias", "mestre", "escolher", "tornar", "soltar", "por"}
    da_escrava["mestre"].trigger()
    assert v.ligacao.id == m.id
    guarda, da_mestre = menu(m.criadas["CH"])
    assert set(da_mestre) == {"copiar_ligacao", "copiar_varias", "escolher", "por"}
    da_mestre["copiar_varias"].trigger()
    assert v.copia == (m.id, True)
    v._peca_clicada(pilares[2].id, False)
    assert v.aplicar_ligacao() and len(lgi.grupo_de(g.e, m.id).escravas) == 2
    guarda, da_escrava = menu(c.criadas["CH"])                                                   # com o comando ainda na mão
    da_escrava["soltar"].trigger()
    assert v.copia is None and not da(g, c.id).mestre and guarda is not None


def test_levar_a_escrava_pela_lista(qtbot, tmp_path):
    from PySide6.QtCore import QSettings

    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal(QSettings(str(tmp_path / "c.ini"), QSettings.Format.IniFormat))
    qtbot.addWidget(j)
    g = girado()  # noqa: F811
    lugares = na_mesa(g)
    dimensionada(g, entrada(lt.TOPO), lugares[:1])
    importar(g)
    [c] = copiar(g, g.e.ligacoes_metalicas[0], *pecas(g, lugares[1]), seguir=True)
    j.definir_projeto(g.projeto)
    lista, avisos = j.ligacoes.abrir_lista(), []
    j.ligacoes.avisou.connect(avisos.append)
    botao = lista.botoes["por"]

    def escolher(*chaves):
        lista.arvore.clearSelection()
        for i in lista._todos():
            if i.data(0, 0x100) in chaves:
                i.setSelected(True)
    lg = j.projeto.edificios[0].ligacoes_projeto[0]
    escolher(lugares[2])
    assert not botao.isEnabled() and botao.text() == "Pôr na ligação"                            # não segue ninguém
    escolher(lugares[2], lg.id)
    assert botao.isEnabled() and botao.text() == "Pôr em LG1"
    escolher(lugares[1])                                                                         # a escrava já diz de quem é
    assert botao.isEnabled() and botao.text() == "Pôr em LG1"
    antes = copy.deepcopy(lg.resultado)
    botao.click()
    lg = j.projeto.edificios[0].ligacoes_projeto[0]
    assert [(tuple(q.pecas), bool(q.macro)) for q in lg.lugares] == [(lugares[0], True), (lugares[1], True)] and lg.lugares[1].macro == c.id
    assert avisos[-1].startswith("1 nó a mais em LG1. ") and "calcule de novo" in avisos[-1]
    assert lg.resultado == antes and lg.resultado["assinatura"] != lgp.assinatura(lg.entrada)
    assert il.situacao(j.projeto.edificios[0], lg).nome not in (il.NO_3D, il.PRONTA)
    j.ligacoes.fechar()
