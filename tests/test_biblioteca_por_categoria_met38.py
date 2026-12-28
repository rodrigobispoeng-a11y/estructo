"""MET.38: a biblioteca de ligações por categoria, como o cofre do Advance Steel. Escolhida a figura, os perfis se clicam na ordem pedida na linha de
comando e o último clique cria. Cada modelo se confere no mesmo exemplo que a figura dele mostra."""
from pathlib import Path

import pytest

from estructo.aco import ligacao_tipos as lt
from estructo.aplicacoes import catalogo_ligacoes as ct
from estructo.modelo import comandos as cm
from estructo.modelo import ligacoes_modelo as lgm
from estructo_ui.vista_trabalho.figura_da_ligacao import exemplo
from test_ligar_por_cliques_met36 import enter, vista  # noqa: F401 — fixture
from test_macros_de_ligacao_met28 import g, tela  # noqa: F401 — fixtures

COM_MACRO = [m for m in ct.MODELOS if m.tipo and not m.por_pontos]                    # as escadas: test_escadas_na_biblioteca_as11b.py
FORA = {lgm.CANTONEIRA, lgm.SUPORTE, lgm.SUPORTE_DA_LONGARINA, lgm.ENCONTRO, lgm.REFORCO, lgm.MONTADA}                          # têm comando próprio e ainda não têm figura


# --- sem tela ---------------------------------------------------------------------------------------------------------
def test_a_biblioteca_cobre_todas_as_ligacoes():
    assert len(ct.POR_ID) == len(ct.MODELOS) and {m.categoria for m in ct.MODELOS} == set(ct.CATEGORIAS)
    assert {m.tipo for m in COM_MACRO} == set(lgm.TIPOS) - FORA                         # nenhuma macro fica sem modelo
    for m in ct.MODELOS:
        if m.tipo:
            assert m.passos and set(m.valores) <= set(ct.fonte(m.tipo).padroes(m.tipo))
        else:
            assert m.calculadora in lt.TIPOS


def test_cada_modelo_tem_a_figura_e_nenhuma_sobra():
    pasta = Path(__file__).resolve().parents[1] / "estructo_ui" / "tema" / "ligacoes"
    assert {f.stem for f in pasta.glob("*.png")} == set(ct.POR_ID)


def test_procura_sem_acento_e_em_ingles():
    assert {m.id for m in ct.procurar("misula")} == {m.id for m in ct.MODELOS if "misula" in m.id}
    assert {m.categoria for m in ct.procurar("gusset")} == {ct.NOS}
    assert not ct.procurar("parafuso de madeira")


def test_a_peca_errada_diz_por_que(g):  # noqa: F811
    pilar, viga = ct.POR_ID["topo-pilar"].passos
    assert ct.recusa(g.e, pilar, g.p1.id) == "" and ct.recusa(g.e, viga, g.v1.id) == ""
    assert ct.recusa(g.e, pilar, g.v1.id) == "V1 é uma viga"
    assert ct.recusa(g.e, viga, g.p1.id) == "P1 é um pilar"


# --- na tela ----------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("m", COM_MACRO, ids=lambda m: m.id)
def test_os_cliques_na_ordem_criam_a_ligacao(qtbot, m):
    from estructo_ui.vista_trabalho.janela import JanelaVistaTrabalho
    projeto, e, ids = exemplo(m)
    historico = cm.Historico(projeto)
    v = JanelaVistaTrabalho(projeto, e, lambda dif: historico.executar(dif) or True)
    qtbot.addWidget(v)
    v.abrir_3d()
    v.usar(m.id)
    for k, passo in enumerate(m.passos):
        assert passo.texto in v.rotulo_instrucao.text() and not e.ligacoes_metalicas
        if len(m.passos) > 1:
            assert f"({k + 1} de {len(m.passos)})" in v.rotulo_instrucao.text()
        v._peca_clicada(ids[k], False)
    if m.mais:                                                                        # cabem mais peças: quem fecha é o Enter
        assert not e.ligacoes_metalicas and "Enter cria" in v.rotulo_instrucao.text()
        for i in ids[len(m.passos):]:
            v._peca_clicada(i, False)
        enter(v)
    [x] = e.ligacoes_metalicas
    assert x.tipo == m.tipo and not x.problema and v.ligacao.id == x.id
    assert {c: x.parametros[c] for c in m.valores} == m.valores
    assert v.modelo is None and not v.categorias.cartoes.selectedItems()


def test_a_peca_errada_nao_entra_e_o_passo_se_repete(vista):  # noqa: F811
    e, v = vista
    p1, (v1, v2, _v3) = e.pilares[0], e.pavimentos[1].vigas[:3]
    v.usar("topo-pilar")
    assert v.rotulo_instrucao.text() == "201 Chapa de topo com enrijecedores (1 de 2): Clique no pilar. Depois, clique na viga que chega. Esc sai."
    v._peca_clicada(v1.id, False)
    assert v.ordem == [] and "(1 de 2): V1 é uma viga. Clique no pilar." in v.rotulo_instrucao.text()
    v._peca_clicada(p1.id, False)
    assert "(2 de 2): P1 é a 1ª. Clique na viga que chega." in v.rotulo_instrucao.text()
    longe = next(w for w in (v1, v2) if not lgm_liga(e, p1, w))
    v._peca_clicada(longe.id, False)                                                  # é viga, mas não chega neste pilar
    assert v.ordem == [p1.id] and not e.ligacoes_metalicas
    assert "(2 de 2): Nenhuma ponta de" in v.rotulo_instrucao.text() and "Clique na viga que chega." in v.rotulo_instrucao.text()
    v._peca_clicada(v1.id, False)
    [x] = e.ligacoes_metalicas
    assert x.pecas == [v1.id, p1.id] and "Enter repete" in v.statusBar().currentMessage()
    enter(v)
    assert v.modelo.id == "topo-pilar" and v.ordem == []


def lgm_liga(e, pilar, viga) -> bool:
    from estructo.aplicacoes.ligar_pecas import candidatas
    return bool(candidatas(e, lgm.TOPO, [pilar.id, viga.id]))


def test_os_valores_da_figura_voltam_e_os_outros_ficam(vista):  # noqa: F811
    _e, v = vista
    v.usar("topo-pilar-estendida")
    v.painel_ligacao.campos["espessura"].definir_valor(25.0)
    v.usar("topo-pilar")
    assert v.painel_ligacao.titulo.text() == "201 Chapa de topo com enrijecedores"
    valores = v.painel_ligacao.valores()
    assert valores["espessura"] == 25.0 and valores["sobra_cima"] == lgm.padroes(lgm.TOPO)["sobra_cima"]
    v.usar("topo-pilar-estendida")
    assert v.painel_ligacao.valores()["sobra_cima"] == 90.0


def test_categorias_procura_e_cartao(vista):  # noqa: F811
    _e, v = vista
    b = v.categorias
    assert b.mostrados() == [m.id for m in ct.MODELOS if m.categoria == ct.BASES]
    b.abrir_categoria(ct.CANTONEIRAS)
    assert b.mostrados() == [m.id for m in ct.MODELOS if m.categoria == ct.CANTONEIRAS]
    b.procura.setText("cumeeira")
    assert b.mostrados()[:3] == ["cumeeira", "cumeeira-misula", "cumeeira-soldada"]
    assert not b.categorias.selectedItems()
    b.cartoes.itemClicked.emit(b.cartoes.item(1))
    assert v.modelo.id == "cumeeira-misula" and [i.text() for i in b.cartoes.selectedItems()] == ["Cumeeira com mísula"]
    v._esc()
    assert v.modelo is None and not v.tipo_da_ligacao


def test_trocar_de_vista_nao_larga_o_modelo(vista):  # noqa: F811
    _e, v = vista
    v.usar("simples-pilar")
    v.abrir_vista(v.vista)
    assert not v.em_3d and v.modelo.id == "simples-pilar"
    v.usar("enrijecedores")                                                           # o ponto clicado é do 3D
    assert v.em_3d and v.modelo.id == "enrijecedores"
    v.abrir_vista(v.vista)
    assert not v.em_3d and v.modelo is None


def test_o_que_nao_tem_macro_abre_a_calculadora(tela):  # noqa: F811
    j, _e, v = tela
    v.usar("cruzamento")
    assert j._calculadora_ligacao_metalica.tipo.currentData() == "cruzamento"
    assert not v.tipo_da_ligacao
    j._calculadora_ligacao_metalica.close()


def test_o_comando_da_ribbon_abre_a_biblioteca_no_3d(tela):  # noqa: F811
    from estructo_ui.ferramentas_metalicas import SO_NO_METALICO
    j, _e, v = tela
    j.registro.executar("metalica.ligacoes_categoria")
    assert v.em_3d and v.abas.currentWidget() is v.categorias
    assert "metalica.ligacoes_categoria" in SO_NO_METALICO
