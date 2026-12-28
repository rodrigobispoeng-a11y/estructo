"""AS.3c: o detalhe diferente de cada lado do apoio na biblioteca de ligações (D-3547 e D-3548).

Oráculo: as medidas que se deram ao guardar. A W 310 × 38,7 leva chapa de 25 mm e a W 250 × 32,7, do outro lado do HP 250 × 62,0, de 19 mm; na obra nova cada viga
tem de receber a chapa dela, seja qual for o lado em que está ou a ordem em que entrou na ligação, com os esforços da obra nova.
"""
from __future__ import annotations

import copy
import json

import pytest
from test_biblioteca_ligacoes_as3 import abrir, com_vista, nomes  # noqa: F401
from test_ligacoes_do_projeto_met29 import HP, W, chapa, do_projeto, importar, lados, leitura
from test_ligacoes_do_projeto_met29d import W20, W25, aprovada, com_opostas, com_viga_em_viga, na_v1, no_meio

from estructo.aco import ligacao_tipos as lt
from estructo.aco.ligacao_mef import LigacaoInvalida
from estructo.aplicacoes import importar_ligacoes as il
from estructo.aplicacoes import ligacoes_da_biblioteca as lb
from estructo.aplicacoes import ligacoes_do_portico as lp
from estructo.aplicacoes import ligacoes_do_projeto as lj
from estructo.modelo import biblioteca_ligacoes as bl
from estructo.modelo import comandos as cm
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import ligacoes_projeto as lgp


def par(g, no=lgp.MESA, tipo=lt.TOPO, chapas=(25.0, 19.0)):
    x = lj.nova(leitura(g), no_meio(g, no), tipo)
    x.entrada["t_chapa"], x.entrada["outra"]["t_chapa"] = chapas
    return aprovada(g, x)


def guardado(**k) -> bl.DetalheGuardado:
    g = com_opostas(k.get("no", lgp.MESA) == lgp.MESA)
    return lb.da_ligacao(g.e, par(g, **k), "Obra antiga")


def trocada(g, no=lgp.MESA):
    """A ligação em que a W 250 entrou primeiro: é ela o lado 0."""
    a, b = no_meio(g, no)
    lida = leitura(g)
    x = lj.com_lugares(lida, lj.nova(lida, [b], lt.TOPO), [b.pecas, a.pecas])
    assert x.dois_detalhes and x.entrada["viga"]["perfil"] == W25
    return x


def chapa_de_cada_viga(g) -> dict:
    """perfil da viga → (espessura, altura menos as sobras da chapa de topo no 3D)."""
    return {cm.localizar(g.e, m.pecas[0])[3].perfil: (c.espessura, lados(c)[1] - (m.parametros["sobra_cima"] or 0.0) - (m.parametros["sobra_baixo"] or 0.0))
            for m in g.e.ligacoes_metalicas for c in [chapa(g, m)]}


# --- guardar ------------------------------------------------------------------------------------------------------------
def test_os_dois_lados_vao_na_mesma_linha_sem_esforcos():
    d = guardado()
    assert (d.tipo, d.no, d.perfis, d.obra) == (lgm.TOPO, "mesa", [W, HP, W25], "Obra antiga")
    assert (d.entrada["t_chapa"], d.entrada["outra"]["t_chapa"]) == (25.0, 19.0)
    assert (d.parametros["espessura"], d.parametros_outra["espessura"]) == (25.0, 19.0) and d.vista["contorno"] and d.vista_outra["contorno"]
    da_obra = {"casos", "viga", "pilar", "vao", "limite", "desnivel"}
    assert not set(d.entrada) & da_obra and not set(d.entrada["outra"]) & {*da_obra, "outra"} and "ELU" not in json.dumps([d.entrada, d.parametros_outra])
    assert bl.texto_dos_perfis(d) == f"{W} e {W25} em {HP}" and d.nome == f"{lgm.TOPO}, {W} e {W25} em {HP}"


def test_vai_e_volta_no_arquivo(tmp_path):
    d, caminho = guardado(), tmp_path / bl.NOME_ARQUIVO
    bl.mudar(caminho, lambda b: bl.guardar(b, d))
    assert bl.abrir(caminho).detalhes == [d]


# --- usar numa ligação do projeto ---------------------------------------------------------------------------------------
@pytest.mark.parametrize("no", [lgp.MESA, lgp.ALMA])
def test_cada_viga_da_obra_nova_com_a_chapa_dela(no):
    d, g = guardado(no=no), com_opostas(no == lgp.MESA)
    x = aprovada(g, lj.nova(leitura(g), no_meio(g, no), lt.TOPO))
    y = lb.com_detalhe(x, d)
    assert (y.entrada["t_chapa"], y.entrada["outra"]["t_chapa"]) == (25.0, 19.0) and y.dois_detalhes
    assert y.entrada["casos"] == x.entrada["casos"] and y.entrada["outra"]["casos"] == x.entrada["outra"]["casos"]
    assert il.situacao(g.e, y).nome == il.A_DIMENSIONAR and lb.com_detalhe(y, d).entrada == y.entrada and lb.ja_tem(y, d) and not lb.ja_tem(x, d)
    aprovada(g, y)
    assert not importar(g).fora and il.situacao(g.e, do_projeto(g, x.id)).nome == il.NO_3D
    assert chapa_de_cada_viga(g) == {W: (25.0, pytest.approx(310.0)), W25: (19.0, pytest.approx(258.0))}


@pytest.mark.parametrize("no", [lgp.MESA, lgp.ALMA])
def test_a_ordem_das_vigas_na_ligacao_nao_importa(no):
    d, g = guardado(no=no), com_opostas(no == lgp.MESA)
    x = trocada(g, no)
    y = lb.com_detalhe(x, d)
    assert (y.entrada["viga"]["perfil"], y.entrada["t_chapa"], y.entrada["outra"]["viga"]["perfil"], y.entrada["outra"]["t_chapa"]) == (W25, 19.0, W, 25.0)
    assert (y.entrada["desnivel"], y.entrada["outra"]["desnivel"]) == (x.entrada["desnivel"], x.entrada["outra"]["desnivel"])
    aprovada(g, y)
    assert not importar(g).fora
    assert chapa_de_cada_viga(g) == {W: (25.0, pytest.approx(310.0)), W25: (19.0, pytest.approx(258.0))}
    assert lb.da_ligacao(g.e, y).perfis == [W25, HP, W]


def test_o_detalhe_de_um_lado_so_nao_serve_a_dois_nem_o_contrario():
    d, g = guardado(), com_opostas(True)
    x = lj.nova(leitura(g), no_meio(g, lgp.MESA), lt.TOPO)
    so = lj.nova(leitura(g), no_meio(g, lgp.MESA)[:1], lt.TOPO)
    um = lb.da_ligacao(g.e, so)
    for ligacao, detalhe in ((so, d), (x, um)):
        with pytest.raises(LigacaoInvalida, match="não é para os perfis"):
            lb.com_detalhe(ligacao, detalhe)
    assert lb.pela_biblioteca(bl.Biblioteca([um, d]), x)[1] == d.nome and lb.pela_biblioteca(bl.Biblioteca([d]), so) == (so, "")


def test_so_no_mesmo_desnivel_entre_as_vigas():
    """Topos no mesmo nível ao guardar. Com a W 250 rebaixada 100 mm na obra nova, a chapa dela encontra outros parafusos."""
    d, g = guardado(), com_opostas(True)
    cm.localizar(g.e, no_meio(g, lgp.MESA)[1].pecas[0])[3].dfs = 0.10
    x = lj.nova(leitura(g), no_meio(g, lgp.MESA), lt.TOPO)
    assert x.entrada["outra"]["desnivel"] == 100.0 and lb.pela_biblioteca(bl.Biblioteca([d]), x) == (x, "")
    proprio = lb.da_ligacao(g.e, x)
    assert proprio.desnivel_outra == 100.0
    for y in (x, trocada(g)):
        assert lb.pela_biblioteca(bl.Biblioteca([d, proprio]), y)[1] == proprio.nome


def test_com_o_mesmo_perfil_o_nivel_diz_qual_e_qual():
    """Duas W 310, uma 100 mm mais baixa: a chapa de 25 é a da mais alta, também quando a mais baixa entrou primeiro."""
    def nova():
        g = com_opostas(True, W)
        cm.localizar(g.e, no_meio(g, lgp.MESA)[1].pecas[0])[3].dfs = 0.10
        return g
    g = nova()
    d = lb.da_ligacao(g.e, par(g))
    n = nova()
    alta = max(no_meio(n, lgp.MESA), key=lambda q: q.ponto[2]).pecas[0]
    lida = leitura(n)
    a, b = sorted(no_meio(n, lgp.MESA), key=lambda q: q.pecas[0] != alta)
    assert d.desnivel_outra == 100.0
    for ordem in ((a, b), (b, a)):
        x = lj.com_lugares(lida, lj.nova(lida, [ordem[0]], lt.TOPO), [q.pecas for q in ordem])
        y = lb.com_detalhe(x, d)
        da_alta = next(q.lado for q in y.lugares if q.pecas[0] == alta)
        assert (y.entrada["outra"] if da_alta else y.entrada)["t_chapa"] == 25.0


def test_viga_em_viga():
    def feita(espessuras=None):
        g = com_viga_em_viga("W 150 × 13,0")
        x = lj.nova(leitura(g), sorted(na_v1(g), key=lambda q: q.perfis[0] != W20))
        if espessuras:
            x.entrada["t_chapa"], x.entrada["outra"]["t_chapa"] = espessuras
        return g, aprovada(g, x)
    g, x = feita((12.5, 8.0))
    d = lb.da_ligacao(g.e, x)
    assert d.no == "viga" and d.perfis == [W20, W, "W 150 × 13,0"]
    n, y = feita()
    y = lb.com_detalhe(y, d)
    assert (y.entrada["t_chapa"], y.entrada["outra"]["t_chapa"]) == (12.5, 8.0)
    aprovada(n, y)
    assert not importar(n).fora and il.situacao(n.e, do_projeto(n, y.id)).nome == il.NO_3D


# --- no 3D --------------------------------------------------------------------------------------------------------------
def test_a_macro_de_um_dos_lados_guarda_o_par():
    g = com_opostas(True)
    par(g)
    importar(g)
    for m in g.e.ligacoes_metalicas:
        d = lb.da_macro(g.e, m)
        assert d.perfis == [W, HP, W25] and d.entrada["outra"]["t_chapa"] == 19.0
    y = copy.deepcopy(g.e.ligacoes_metalicas[0])
    y.parametros["espessura"] = 31.5
    g.h.executar(lgm.lancar(g.e, y))                                                        # mudada à mão: só ela, sem o cálculo
    m = next(m for m in g.e.ligacoes_metalicas if m.id == y.id)
    d = lb.da_macro(g.e, m)
    assert d.entrada == {} and len(d.perfis) == 2 and d.parametros["espessura"] == 31.5 and not d.parametros_outra


def escolher_as_duas(g):
    a, b = no_meio(g, lgp.MESA)
    g.vista.definir_selecao({a.pecas[0], b.pecas[0], a.pecas[1]})
    g.vista._atualizar_ligacao()
    return a, b


@pytest.mark.parametrize("a_mao", [False, True])
def test_no_3d_cada_viga_recebe_o_lado_dela(abrir, a_mao):  # noqa: F811
    g = com_vista(abrir(com_opostas(True)))
    d = guardado()
    g.bib.mudar(lambda b: bl.guardar(b, d))
    if a_mao:                                                                               # pela janela da biblioteca
        assert g.bib.usar_no_3d(d.id)
    else:
        g.vista.usar(lgm.TOPO)
    escolher_as_duas(g)
    assert d.nome in nomes(g.painel.biblioteca) and g.painel.biblioteca.lista.currentText() == d.nome
    assert g.vista.aplicar_ligacao()
    assert chapa_de_cada_viga(g) == {W: (25.0, pytest.approx(310.0)), W25: (19.0, pytest.approx(258.0))}
    g.vista._esc()
    for m in g.e.ligacoes_metalicas:                                                        # e a lista diz qual é o detalhe que ela tem
        g.vista._mostrar_ligacao(m, escolher=True)
        assert g.painel.biblioteca.lista.currentText() == d.nome


def test_trocar_no_3d_o_detalhe_de_um_lado_que_ja_existe(abrir):  # noqa: F811
    g = com_vista(abrir(com_opostas(True)))
    g.vista.usar(lgm.TOPO)
    _a, b = escolher_as_duas(g)
    assert g.vista.aplicar_ligacao()
    g.vista._esc()
    d = guardado()
    g.bib.mudar(lambda x: bl.guardar(x, d))
    m = next(m for m in g.e.ligacoes_metalicas if m.pecas[0] == b.pecas[0])
    g.vista._mostrar_ligacao(m, escolher=True)
    faixa = g.painel.biblioteca
    faixa.escolhida.emit(d.id)
    assert g.painel.campos["espessura"].valor() == 19.0 and g.vista.aplicar_ligacao()
    assert chapa_de_cada_viga(g)[W25][0] == 19.0


def test_sem_a_viga_do_outro_lado_o_par_nao_entra(abrir):  # noqa: F811
    from test_ligacoes_do_projeto_met29 import galpao
    g = galpao()
    m = g.e.pavimentos[1]
    m.vigas[0].pontos = m.vigas[0].pontos[:2]                                               # só a W 310 chega ao pilar do meio
    g = com_vista(abrir(g))
    d = guardado()
    g.bib.mudar(lambda b: bl.guardar(b, d))
    [a] = no_meio(g, lgp.MESA)
    g.vista.usar(lgm.TOPO)
    g.vista.definir_selecao(set(a.pecas))
    g.vista._atualizar_ligacao()
    assert d.nome not in nomes(g.painel.biblioteca)


def test_o_par_vem_antes_do_detalhe_de_uma_viga_so(abrir):  # noqa: F811
    """Os dois lados do mesmo nó têm de sair do mesmo detalhe: a de uma viga só, mais acima na lista, não toma o lugar do par."""
    g = com_vista(abrir(com_opostas(True)))
    d = guardado()
    um = bl.DetalheGuardado("Um lado", lgm.TOPO, "mesa", [W, HP], parametros={"espessura": 31.5})
    for x in (um, d):
        g.bib.mudar(lambda b, x=x: bl.guardar(b, x))
    g.vista.usar(lgm.TOPO)
    escolher_as_duas(g)
    assert g.vista.aplicar_ligacao() and {k: v[0] for k, v in chapa_de_cada_viga(g).items()} == {W: 25.0, W25: 19.0}


# --- as telas -----------------------------------------------------------------------------------------------------------
def test_a_janela_mostra_os_dois_lados(abrir):  # noqa: F811
    g = abrir(com_opostas(True))
    d = guardado()
    g.bib.mudar(lambda b: bl.guardar(b, d))
    jan = g.bib.abrir()
    texto = jan.texto.text()
    assert "25 mm" in texto and "19 mm" in texto and f"Viga {W}" in texto and f"Viga {W25}" in texto
    assert jan.arvore.topLevelItem(0).text(2) == f"{W} e {W25} em {HP}" and jan.arvore.topLevelItem(0).text(3) == "3D e calculadora"
    assert not jan.desenho.isHidden() and not jan.desenho_outra.isHidden() and jan.desenho.vista != jan.desenho_outra.vista
    assert (jan.desenho.vista.titulo, jan.desenho_outra.vista.titulo) == (f"Viga {W}", f"Viga {W25}")
    g.bib.mudar(lambda b: bl.guardar(b, bl.DetalheGuardado("Um lado", lgm.TOPO, "mesa", [W, HP], parametros={"espessura": 31.5})))
    jan.arvore.setCurrentItem(jan.arvore.topLevelItem(1))
    assert jan.desenho_outra.isHidden() and f"Viga {W}" not in jan.texto.text()
    jan.close()


def test_o_dialogo_de_guardar_diz_as_duas_vigas(qtbot):
    from PySide6.QtWidgets import QCheckBox

    from estructo_ui.janelas.biblioteca_ligacoes import DialogoDetalhe
    dlg = DialogoDetalhe(bl.Biblioteca(), guardado())
    qtbot.addWidget(dlg)
    assert [c.text() for c in dlg.findChildren(QCheckBox)] == [f"Só para viga {W}", f"Só para apoio {HP}", f"Só para viga do outro lado {W25}"]
    assert dlg.resultado().perfis == [W, HP, W25]


def test_nas_ligacoes_do_projeto(abrir):  # noqa: F811
    g = com_opostas(True)
    x = par(g)
    g = abrir(g)
    lista = g.j.ligacoes.abrir_lista()

    def acoes():
        lista._montar_menu_da_biblioteca()
        return {a.text(): a for a in lista.menu_biblioteca.actions() if a.text()}
    lista.arvore.topLevelItem(0).setSelected(True)
    acoes()[f"Guardar o detalhe de {x.nome}…"].trigger()
    [d] = g.bib.ler().detalhes
    assert d.entrada["outra"]["t_chapa"] == 19.0 and acoes()[f"Usar «{d.nome}» em {x.nome}"].isChecked()
    n = abrir(com_opostas(True))
    [y], texto = n.bib.nas_novas([lj.nova(leitura(n), no_meio(n, lgp.MESA), lt.TOPO)])
    assert d.nome in texto and (y.entrada["t_chapa"], y.entrada["outra"]["t_chapa"]) == (25.0, 19.0)


def test_escolhido_a_mao_onde_nao_ha_o_par_vale_o_lado_do_perfil(abrir):  # noqa: F811
    """A W 310 e a W 250 sozinhas, em nós de uma viga só: 25 e 19 mm, seja qual for a peça clicada antes."""
    g = com_vista(abrir(com_opostas(True)))
    d = guardado()
    g.bib.mudar(lambda b: bl.guardar(b, d))
    sos = {q.perfis[0]: q.pecas for q in lp.lugares(g.e) if q.no == lgp.MESA and abs(q.ponto[0] - 6.0) > 1.0 and q.ponto[2] < 4.5}
    assert set(sos) == {W, W25}
    assert g.bib.usar_no_3d(d.id)
    for perfil, t in ((W, 25.0), (W25, 19.0), (W, 25.0)):
        g.vista.definir_selecao(set(sos[perfil]))
        g.vista._atualizar_ligacao()
        assert g.painel.campos["espessura"].valor() == t
    g.vista.definir_selecao({*sos[W], *sos[W25]})
    g.vista._atualizar_ligacao()
    assert g.vista.aplicar_ligacao()
    ts = {k: v[0] for k, v in chapa_de_cada_viga(g).items()}
    assert ts == {W: 25.0, W25: 19.0}
