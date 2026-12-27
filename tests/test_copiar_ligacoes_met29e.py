"""MET.29e: copiar ligações com mestre e escravas, como o grupo de juntas do Advance Steel (pedido do Eng. Rodrigo de 25/12/2026).

Oráculos: a contagem à mão no galpão da MET.20c (6 pilares, vigas V1 e V2 no mezanino) e as medidas dos perfis do catálogo Gerdau, em mm:
W 310 × 38,7 (d 310, tf 9,7) e W 200 × 15,0 (d 200, tf 5,2).
"""
from __future__ import annotations

import copy

import pytest
from test_ligacoes_do_projeto_met29 import dimensionada, entrada, importar, leitura, na_mesa
from test_ligacoes_do_projeto_met29 import galpao as girado
from test_ligacoes_do_projeto_met29d import aprovada, com_opostas, no_meio
from test_macros_de_ligacao_met28 import chapa, fazer, furos, galpao, lados

from estructo.aco import ligacao_tipos as lt
from estructo.aplicacoes import importar_ligacoes as il
from estructo.aplicacoes import ligacoes_do_projeto as lj
from estructo.modelo import comandos as cm
from estructo.modelo import ligacoes_iguais as lgi
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import ligacoes_projeto as lgp
from estructo.modelo import validar


@pytest.fixture
def g():
    return galpao()


def da(g, ident):
    return next(x for x in g.e.ligacoes_metalicas if x.id == ident)


def copiar(g, modelo, *pecas, **k):
    """As que nasceram ou mudaram de vínculo."""
    antes = {x.id for x in g.e.ligacoes_metalicas}
    g.h.executar(lgi.copiar(g.e, modelo, [x.id for x in pecas], **k))
    return [x for x in g.e.ligacoes_metalicas if x.id not in antes]


def mudar(g, x, **valores):
    y = copy.deepcopy(da(g, x.id))
    y.parametros.update(valores)
    dif = lgm.lancar(g.e, y)
    g.h.executar(dif)
    return dif


def nomes(xs):
    return [x.nome for x in xs]


# --- copiar -----------------------------------------------------------------------------------------------------------
def test_copia_sem_vinculo_tem_o_mesmo_detalhe_e_vida_propria(g):
    [m] = fazer(g, lgm.TOPO, g.v1, g.p1, espessura=19.0, diametro='7/8"')
    [c] = copiar(g, m, g.v1, g.p3)
    assert (c.tipo, c.mestre, c.parametros) == (lgm.TOPO, "", m.parametros) and c.nome == "CT2" and lgi.grupos(g.e) == []
    assert chapa(g, c, "CH").espessura == 19.0 and len(furos(g, c, "PF")) == len(furos(g, m, "PF"))
    mudar(g, m, espessura=25.0)
    assert chapa(g, da(g, c.id), "CH").espessura == 19.0
    validar(g.projeto)


def test_a_mudanca_da_mestre_vale_nas_escravas_num_ctrl_z(g):
    [m] = fazer(g, lgm.BASE, g.p1)
    escravas = copiar(g, m, *g.e.pilares, seguir=True)
    assert len(escravas) == 5 and all(x.mestre == m.id for x in escravas)                       # 6 pilares, menos o da mestre
    dif = mudar(g, m, espessura=32.0, borda=60.0)
    assert dif.descricao == "Alterar PB1 e 5 escravas"
    assert [chapa(g, x, "CH").espessura for x in g.e.ligacoes_metalicas] == [32.0] * 6
    ids = [x.criadas for x in g.e.ligacoes_metalicas]
    g.h.desfazer()
    assert [chapa(g, x, "CH").espessura for x in g.e.ligacoes_metalicas] == [25.0] * 6 and ids == [x.criadas for x in g.e.ligacoes_metalicas]


def test_o_automatico_da_escrava_sai_pelo_perfil_dela(g):
    """O enrijecedor vai de mesa a mesa: d − 2 tf = 310 − 2 × 9,7 = 290,6 mm e 200 − 2 × 5,2 = 189,6 mm, cortado no milímetro inteiro
    de baixo."""
    g.v2.perfil = "W 200 × 15,0"
    [m] = fazer(g, lgm.ENRIJECEDORES, g.v1)
    [c] = copiar(g, m, g.v2, seguir=True)

    def altura(x):
        return max(lados(next(q for q in g.e.chapas_metalicas if q.id in da(g, x.id).criadas.values())))
    assert (altura(m), altura(c)) == (290.0, 189.0)
    mudar(g, m, espessura=12.5)
    assert altura(c) == 189.0 and {q.espessura for q in g.e.chapas_metalicas} == {12.5}


def test_a_escrava_que_nao_cabe_fica_sem_chapas_com_o_motivo_e_volta(g):
    """A chapa de 230 mm cabe na alma do W 310 e não na do W 200, que tem 200 − 2 × 5,2 = 189,6 mm entre as mesas."""
    g.v2.perfil = "W 200 × 15,0"
    [m] = fazer(g, lgm.SIMPLES, g.v1, g.p1)
    [c] = copiar(g, m, g.v2, g.e.pilares[3], seguir=True)
    mudar(g, m, altura=230.0)
    c = da(g, c.id)
    assert "230 mm não cabe" in c.problema and not c.criadas and chapa(g, da(g, m.id), "CH")
    validar(g.projeto)
    mudar(g, m, altura=None)
    assert not da(g, c.id).problema and chapa(g, da(g, c.id), "CH")


def test_escrava_nao_muda_sozinha(g):
    [m] = fazer(g, lgm.BASE, g.p1)
    [c] = copiar(g, m, g.p2, seguir=True)
    with pytest.raises(cm.ComandoRecusado, match="PB2 segue PB1"):
        mudar(g, c, espessura=40.0)
    g.h.executar(lgi.soltar(g.e, c.id))
    mudar(g, c, espessura=40.0)
    assert [chapa(g, x, "CH").espessura for x in g.e.ligacoes_metalicas] == [25.0, 40.0]


def test_posicao_e_de_cada_uma(g):
    [m] = fazer(g, lgm.ENRIJECEDORES, g.v1, posicao=1000.0)
    [c] = copiar(g, m, g.v2, seguir=True, parametros={"posicao": 2000.0, "espessura": 50.0})
    assert c.parametros["posicao"] == 2000.0 and c.parametros["espessura"] == m.parametros["espessura"]
    mudar(g, c, posicao=2500.0)
    mudar(g, m, posicao=500.0, espessura=12.5)
    assert da(g, c.id).parametros["posicao"] == 2500.0 and da(g, c.id).parametros["espessura"] == 12.5
    with pytest.raises(cm.ComandoRecusado, match="já têm"):
        copiar(g, da(g, m.id), g.v1)                                                             # em cima dela mesma
    assert copiar(g, da(g, m.id), g.v1, parametros={"posicao": 3000.0})


def test_copia_da_escrava_segue_a_mestre(g):
    [m] = fazer(g, lgm.BASE, g.p1)
    [c] = copiar(g, m, g.p2, seguir=True)
    [d] = copiar(g, c, g.p3, seguir=True)
    assert d.mestre == m.id and nomes(lgi.grupo_de(g.e, d.id).todas) == ["PB1", "PB2", "PB3"]


def test_trocar_a_que_ja_existe(g):
    [m] = fazer(g, lgm.TOPO, g.v1, g.p1, espessura=25.0)
    [velha] = fazer(g, lgm.SIMPLES, g.v1, g.p3)
    with pytest.raises(cm.ComandoRecusado, match="CA1 já está nestas peças"):
        copiar(g, m, g.v1, g.p3, seguir=True)
    assert copiar(g, m, g.v1, g.p3, seguir=True, trocar=True) == []
    x = da(g, velha.id)
    assert (x.tipo, x.nome, x.mestre) == (lgm.TOPO, "CT2", m.id) and chapa(g, x, "CH").espessura == 25.0
    assert len(g.e.ligacoes_metalicas) == 2 and {c.nome.split(".")[0] for c in g.e.chapas_metalicas} == {"CT1", "CT2"}
    g.h.desfazer()
    assert da(g, velha.id).tipo == lgm.SIMPLES


def test_trocar_uma_mestre_leva_as_escravas_dela(g):
    [m] = fazer(g, lgm.BASE, g.p1, espessura=32.0)
    [outra] = fazer(g, lgm.BASE, g.p2)
    [dela] = copiar(g, outra, g.p3, seguir=True)
    copiar(g, m, g.p2, seguir=True, trocar=True)
    assert [chapa(g, x, "CH").espessura for x in g.e.ligacoes_metalicas] == [32.0] * 3
    assert [x.id for x in lgi.grupo_de(g.e, dela.id).todas] == [m.id, outra.id, dela.id]


# --- o vínculo --------------------------------------------------------------------------------------------------------
def test_apagar_a_mestre_promove_a_primeira_escrava(g):
    [m] = fazer(g, lgm.BASE, g.p1)
    a, b = copiar(g, m, g.p2, g.p3, seguir=True)
    g.h.executar(cm.apagar(g.e, [m.id]))
    grupo = lgi.grupo_de(g.e, b.id)
    assert grupo.mestre.id == a.id and nomes(grupo.escravas) == [b.nome]
    mudar(g, a, espessura=38.0)
    assert chapa(g, da(g, b.id), "CH").espessura == 38.0
    [c] = copiar(g, da(g, a.id), g.e.pilares[3], seguir=True)
    assert len(lgi.grupo_de(g.e, c.id).todas) == 3
    for _ in range(3):
        g.h.desfazer()
    assert lgi.grupo_de(g.e, b.id).mestre.id == m.id


def test_tornar_mestre(g):
    [m] = fazer(g, lgm.BASE, g.p1)
    a, b = copiar(g, m, g.p2, g.p3, seguir=True)
    g.h.executar(lgi.tornar_mestre(g.e, b.id))
    assert lgi.grupo_de(g.e, m.id).mestre.id == b.id and not da(g, b.id).mestre
    mudar(g, b, espessura=38.0)
    assert [chapa(g, x, "CH").espessura for x in g.e.ligacoes_metalicas] == [38.0] * 3
    with pytest.raises(cm.ComandoRecusado, match="já é a mestre"):
        lgi.tornar_mestre(g.e, b.id)
    with pytest.raises(cm.ComandoRecusado, match="não segue"):
        lgi.soltar(g.e, b.id)


def test_vinculo_no_arquivo_na_copia_e_na_variante(g, tmp_path):
    from estructo.modelo.arquivo_provisorio import abrir, salvar
    from estructo.modelo.elementos import religar_elementos
    [m] = fazer(g, lgm.BASE, g.p1)
    [c] = copiar(g, m, g.p2, seguir=True)
    salvar(g.projeto, tmp_path / "x.estr")
    e = abrir(tmp_path / "x.estr").edificios[0]
    assert e.ligacoes_metalicas[1].mestre == m.id
    e.ligacoes_metalicas.reverse()                                                               # a escrava antes da mestre
    religar_elementos(e, {})
    [grupo] = lgi.grupos(e)
    assert grupo.mestre.id != m.id and nomes(grupo.todas) == ["PB1", "PB2"]
    g.h.executar(cm.copiar(g.e, [g.p2.id], 0.0, 30.0))                                           # o pilar da escrava, com a base dele
    assert len(lgi.grupo_de(g.e, c.id).escravas) == 2


# --- com as ligações do projeto ---------------------------------------------------------------------------------------
@pytest.fixture
def p():
    """O galpão com uma chapa de topo calculada (LG1) em dois nós, já no 3D."""
    g = girado()
    g.lugares = na_mesa(g)
    g.lg = dimensionada(g, entrada(lt.TOPO), g.lugares[:2])
    importar(g)
    g.lg = g.e.ligacoes_projeto[0]
    g.m = da(g, g.lg.lugares[0].macro)
    return g


def pecas(g, lugar):
    return [next(o for o in (*g.e.pilares, *(v for q in g.e.pavimentos for v in q.vigas)) if o.id == i) for i in lugar]


def test_os_nos_da_ligacao_do_projeto_ja_sao_um_grupo(p):
    grupo = lgi.grupo_de(p.e, p.m.id)
    assert [x.id for x in grupo.todas] == [q.macro for q in p.lg.lugares] and not any(x.mestre for x in grupo.todas)
    with pytest.raises(cm.ComandoRecusado, match="Separar"):
        lgi.soltar(p.e, grupo.escravas[0].id)
    with pytest.raises(cm.ComandoRecusado, match="LG1"):
        lgi.tornar_mestre(p.e, grupo.escravas[0].id)


def test_a_escrava_nao_entra_no_calculo_nem_herda_o_resultado(p):
    [c] = copiar(p, p.m, *pecas(p, p.lugares[2]), seguir=True)
    lg = p.e.ligacoes_projeto[0]
    assert il.situacao(p.e, lg).nome == il.NO_3D and lg == p.lg                                  # a calculada continua valendo, só nos nós dela
    assert c.id not in lgi.donas(p.e) and all(tuple(q.pecas) != p.lugares[2] for q in lg.lugares)
    assert len(lgi.grupo_de(p.e, c.id).todas) == 3


def test_a_calculada_de_novo_leva_o_detalhe_as_escravas(p):
    [c] = copiar(p, p.m, *pecas(p, p.lugares[2]), seguir=True)
    lg = copy.deepcopy(p.e.ligacoes_projeto[0])
    lg.entrada["t_chapa"] = 25.0
    lg.resultado["assinatura"] = lgp.assinatura(lg.entrada)
    p.h.executar(lgp.guardar(p.e, lg))
    importar(p)
    assert [chapa(p, x, "CH").espessura for x in p.e.ligacoes_metalicas] == [25.0] * 3
    assert il.situacao(p.e, p.e.ligacoes_projeto[0]).nome == il.NO_3D


def test_mudar_a_mestre_calculada_a_mao_tira_a_situacao_de_todas(p):
    mudar(p, p.m, espessura=31.5)
    assert [chapa(p, x, "CH").espessura for x in p.e.ligacoes_metalicas] == [31.5] * 2
    s = il.situacao(p.e, p.e.ligacoes_projeto[0])
    assert s.nome == il.PRONTA and s.no_3d == 0


def test_a_escrava_que_ganha_calculo_proprio_deixa_de_seguir(p):
    [c] = copiar(p, p.m, *pecas(p, p.lugares[2]), seguir=True)
    dimensionada(p, entrada(lt.TOPO, t_chapa=28.0), p.lugares[2:3])
    importar(p)
    assert chapa(p, da(p, c.id), "CH").espessura == 28.0 and lgi.grupo_de(p.e, c.id) is None
    mudar(p, p.m, espessura=31.5)
    assert chapa(p, da(p, c.id), "CH").espessura == 28.0


def test_copiar_nao_troca_o_detalhe_calculado(p):
    [solta] = copiar(p, p.m, *pecas(p, p.lugares[2]))
    with pytest.raises(cm.ComandoRecusado, match="LG1"):
        copiar(p, solta, *pecas(p, p.lugares[0]), trocar=True)


def test_a_prancha_nao_da_a_escrava_por_verificada(p):
    """Os nós verificados da prancha são os mesmos com a cópia e sem ela, e o detalhe que tem a escrava não sai como verificado."""
    from estructo.aplicacoes import metalica_desenho as md

    def feitos():
        return sum(v.feitos for v in md.montar(p.e, p.projeto.criterios).verificadas.values())
    antes = feitos()
    [c] = copiar(p, p.m, *pecas(p, p.lugares[2]), seguir=True)
    assert 0 < antes == feitos() <= 2
    assert lgi.sem_calculo(p.e) == {p.lugares[2]: f"{c.nome} no 3D, sem cálculo próprio (segue {p.m.nome})"}


# --- a tela -----------------------------------------------------------------------------------------------------------
@pytest.fixture
def tela(g, qtbot, tmp_path):
    from PySide6.QtCore import QSettings

    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal(QSettings(str(tmp_path / "c.ini"), QSettings.Format.IniFormat))
    qtbot.addWidget(j)
    j.definir_projeto(g.projeto)
    g.j, g.e, g.vista = j, j.projeto.edificios[0], j.abrir_vista_de_trabalho()
    g.painel = g.vista.painel_ligacao
    g.h = type("H", (), {"executar": staticmethod(g.vista.executor)})
    return g


def visiveis(g):
    return {n for n, b in g.painel.do_grupo.items() if not b.isHidden()}


@pytest.mark.parametrize("em_3d", [False, True])
def test_copiar_com_vinculo_pela_tela(tela, em_3d):
    g, v = tela, tela.vista
    pilares = list(g.e.pilares)
    [m] = fazer(g, lgm.BASE, pilares[0])
    v.recarregar()
    if em_3d:
        v.abrir_3d()
    assert not v.copiar_ligacao(True) and v.copia is None                                       # nada escolhido ainda
    v._mostrar_ligacao(m, escolher=True)
    assert visiveis(g) == {"copiar_ligacao", "copiar_varias", "por"}
    g.painel.do_grupo["copiar_varias"].click()
    assert v.copia == (m.id, True) and v.acoes["copiar_varias"].isChecked() and not g.painel.campos["espessura"].isEnabled()
    assert not g.painel.botao_aplicar.isEnabled() and g.painel.faixa.isHidden()
    for q in pilares[1:3]:
        v._peca_clicada(q.id, False)
    assert "2 ligações" in g.painel.resumo.text() and v.quadro.previa and v.aplicar_ligacao()
    assert v.copia == (m.id, True) and not v.selecao and len(g.e.ligacoes_metalicas) == 3       # segue no comando
    v._peca_clicada(pilares[3].id, False)
    assert v.aplicar_ligacao() and len(lgi.grupo_de(g.e, m.id).escravas) == 3
    v._esc()
    assert v.copia is None and g.painel.isHidden()

    v._mostrar_ligacao(da(g, m.id), escolher=True)                                               # a mestre muda todas
    assert "Mestre de PB2, PB3 e PB4" in g.painel.texto_do_grupo.text() and visiveis(g) == {"copiar_ligacao", "copiar_varias", "escolher", "por"}
    assert g.painel.campos["espessura"].isEnabled()
    g.painel.campos["espessura"].definir_valor(32.0)
    g.painel._ao_mudar()
    assert "Mudam junto PB2, PB3 e PB4" in g.painel.resumo.text() and v.aplicar_ligacao()
    assert {c.espessura for c in g.e.chapas_metalicas} == {32.0}
    g.painel.do_grupo["escolher"].click()
    assert len(v.selecao) == 4

    c = g.e.ligacoes_metalicas[1]                                                                # a escrava só mostra
    v._peca_clicada(c.criadas["CH"], False)
    assert "Segue PB1" in g.painel.texto_do_grupo.text() and not g.painel.campos["espessura"].isEnabled()
    assert visiveis(g) == {"copiar_ligacao", "copiar_varias", "mestre", "escolher", "tornar", "soltar", "por"}
    g.painel.do_grupo["mestre"].click()
    assert v.ligacao.id == m.id
    v._peca_clicada(c.criadas["CH"], False)
    g.painel.do_grupo["soltar"].click()
    assert v.ligacao.id == c.id and g.painel.campos["espessura"].isEnabled() and not da(g, c.id).mestre
    g.j.pilha_desfazer.undo()
    v.recarregar()
    assert not g.painel.campos["espessura"].isEnabled()
    g.painel.do_grupo["tornar"].click()
    assert lgi.grupo_de(g.e, m.id).mestre.id == c.id and "Mestre de" in g.painel.texto_do_grupo.text()


def test_copiar_uma_vez_pela_tela_deixa_mudar_os_valores(tela):
    g, v = tela, tela.vista
    pilares = list(g.e.pilares)
    [m] = fazer(g, lgm.BASE, pilares[0])
    guardados = dict(g.painel.guardados[lgm.BASE])
    v.recarregar()
    v._mostrar_ligacao(m, escolher=True)
    v.acoes["copiar_ligacao"].trigger()
    assert v.copia == (m.id, False) and g.painel.campos["espessura"].isEnabled()
    v._peca_clicada(pilares[1].id, False)
    g.painel.campos["espessura"].definir_valor(19.0)
    assert v.aplicar_ligacao()
    a, b = g.e.ligacoes_metalicas
    assert (a.parametros["espessura"], b.parametros["espessura"], b.mestre) == (25.0, 19.0, "")
    assert v.ligacao.id == b.id and v.copia is None and g.painel.guardados[lgm.BASE] == guardados


def test_apagar_a_copiada_encerra_o_comando(tela):
    g, v = tela, tela.vista
    [m] = fazer(g, lgm.BASE, g.e.pilares[0])
    v.recarregar()
    v._mostrar_ligacao(m, escolher=True)
    v.copiar_ligacao(True)
    g.j._executar_dominio(cm.apagar(g.e, [m.id]))
    v.recarregar()
    assert v.copia is None and g.painel.isHidden()


def test_a_lista_e_o_painel_dizem_o_que_foi_calculado(qtbot, tmp_path):
    from PySide6.QtCore import QSettings

    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal(QSettings(str(tmp_path / "c.ini"), QSettings.Format.IniFormat))
    qtbot.addWidget(j)
    g = girado()
    lugares = na_mesa(g)
    dimensionada(g, entrada(lt.TOPO), lugares[:2])
    importar(g)
    [c] = copiar(g, g.e.ligacoes_metalicas[0], *pecas(g, lugares[2]), seguir=True)
    j.definir_projeto(g.projeto)
    lista = j.ligacoes.abrir_lista()
    textos = [i.text(5) for i in lista._todos()]
    vista = j.abrir_vista_de_trabalho()
    vista._mostrar_ligacao(g.e.ligacoes_metalicas[0])
    assert "Mestre de CT2 e CT3" in vista.painel_ligacao.texto_do_grupo.text() and "calculado de LG1" in vista.painel_ligacao.texto_do_grupo.text()
    vista._mostrar_ligacao(g.e.ligacoes_metalicas[1])                                            # o outro nó calculado
    assert "separe-o" in vista.painel_ligacao.texto_do_grupo.text() and vista.painel_ligacao.do_grupo["soltar"].isHidden()
    assert f"{c.nome} no 3D, sem cálculo próprio (segue CT1)" in textos and il.NO_3D in textos
    lg = copy.deepcopy(g.e.ligacoes_projeto[0])
    lg.entrada["t_chapa"] = 25.0
    lg.resultado["assinatura"] = lgp.assinatura(lg.entrada)
    j.ligacoes.guardar(lg)
    avisos = []
    j.ligacoes.avisou.connect(avisos.append)
    assert j.ligacoes.importar() and f"sem cálculo próprio: {c.nome}." in avisos[-1]
    j.ligacoes.fechar()


# --- com as vigas opostas da MET.29d ----------------------------------------------------------------------------------
def test_cada_lado_de_detalhe_diferente_e_um_grupo():
    """W 310 de um lado do pilar e W 250 do outro: a chapa mudada num lado não vai para o outro, e a cópia segue o lado de que saiu."""
    g = com_opostas(True)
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
    g = com_opostas(False, "W 310 × 38,7")
    a, b = no_meio(g, lgp.ALMA)
    [m] = fazer(g, lgm.TOPO, *pecas(g, a.pecas), linhas=3)
    copiar(g, m, *pecas(g, b.pecas), seguir=True)

    def quantos():
        return sum(len(q.lugares) for q in g.e.parafusos_metalicos)
    antes = quantos()
    mudar(g, m, espessura=25.0, linhas=4)
    assert (antes, quantos()) == (6, 8) and {chapa(g, x, "CH").espessura for x in g.e.ligacoes_metalicas} == {25.0}
