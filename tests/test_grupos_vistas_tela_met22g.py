"""MET.22g e MET.22e na tela: a caixa de grupos, a janela «Vistas da prancha» e a escolha no «Gerar detalhamento»."""
from __future__ import annotations

from dataclasses import replace

import pytest

pytest.importorskip("PySide6")
from PySide6.QtCore import QPoint, Qt
from PySide6.QtWidgets import QDialog, QMenu

from estructo.aplicacoes import metalica_desenho as md
from estructo.modelo import pre_moldado as pm
from estructo.modelo import vistas_desenho as vd
from estructo.modelo import vistas_trabalho as vt
from estructo_ui.janelas import caixa_grupos as cg
from tests.test_peca_pre_moldada_tela_pre4 import _janela_com
from tools.bench.capturar_met21b import galpao


@pytest.fixture
def tela(qtbot):
    p, _e = galpao()
    j = _janela_com(qtbot, p)
    return j, j.projeto.edificios[0]


def _na_vista(vista):
    return {x.peca.id for x in vista.quadro.conteudo.pecas}


# --- grupos -------------------------------------------------------------------------------------------------------------
def test_grupo_da_selecao_inclui_exclui_e_desfaz(tela):
    j, e = tela
    p1, p2, p3 = (p.id for p in e.pilares[:3])
    assert j.grupos.novo("Frente") is None                                        # nada escolhido
    j._selecionar_do_3d({p1, p2})
    g = j.grupos.novo("Frente")
    assert j.grupos.elementos(g.id) == {p1, p2} and j.grupos.novo("frente") is None    # nome repetido
    j._selecionar_do_3d({p3})
    assert j.grupos.incluir(g.id) and j.grupos.elementos(g.id) == {p1, p2, p3} and not j.grupos.incluir(g.id)
    j._selecionar_do_3d({p1})
    assert j.grupos.excluir(g.id) and j.grupos.elementos(g.id) == {p2, p3}
    j.desfazer_modelo()
    assert j.grupos.elementos(g.id) == {p1, p2, p3}
    assert j.grupos.renomear(g.id, "Pórtico 1") and e.grupos_3d[0].nome == "Pórtico 1"
    assert j.grupos.selecionar(g.id) and j._selecao_3d == {p1, p2, p3}
    assert j.grupos.apagar(g.id) and not e.grupos_3d and len(e.pilares) == 6


def test_ocultar_bloquear_e_reexibir_valem_em_todas_as_telas(tela):
    j, e = tela
    vista = j.abrir_vista_de_trabalho()
    todas = _na_vista(vista)
    p1 = e.pilares[0].id
    j._selecionar_do_3d({p1})
    g = j.grupos.novo("Canto")
    assert j.grupos.mostrar(g.id, False)
    assert _na_vista(vista) == todas - {p1} and not j._selecao_3d and "1 oculto" in j.layers.texto_do_estado()
    j.desfazer_modelo()
    assert _na_vista(vista) == todas and not j.layers.texto_do_estado()
    assert j.grupos.bloquear(g.id, True)
    j._ao_clicar_elemento(p1, False)
    assert p1 not in j._selecao_3d and "O grupo «Canto» está bloqueado" in j.statusBar().currentMessage()
    vista._peca_clicada(p1, False)
    assert not vista.selecao
    assert not j.grupos.selecionar(g.id)
    j.grupos.mostrar(g.id, False)
    assert j.grupos.mostrar_todos() and e.grupos_3d[0].visivel and _na_vista(vista) == todas


def test_caixa_de_grupos(tela, qtbot):
    j, e = tela
    j._selecionar_do_3d({e.pilares[0].id})
    g = j.grupos.novo("Canto")
    assert j.registro.executar("modelo.grupos") is not False
    caixa = j.grupos.caixa
    item = caixa.lista.topLevelItem(0)
    assert (item.text(cg.NOME), item.text(cg.QUANTOS)) == ("Canto", "1") and not caixa.botoes["incluir"].isEnabled()
    caixa._clicado(item, cg.CADEADO)
    assert e.grupos_3d[0].bloqueado
    caixa._clicado(caixa.lista.topLevelItem(0), cg.OLHO)
    assert not e.grupos_3d[0].visivel
    caixa.lista.setCurrentItem(caixa.lista.topLevelItem(0))
    caixa.botoes["vista"].click()
    assert e.vistas_desenho[0].grupo_id == g.id and e.vistas_desenho[0].tipo == vd.PERSPECTIVA
    assert not j.grupos.apagar(g.id) and e.grupos_3d                               # uma vista usa o grupo


def test_menu_do_botao_direito(tela):
    j, e = tela
    j._selecionar_do_3d({e.pilares[0].id})
    g = j.grupos.novo("Canto")
    menu = j.grupos.menu(j)
    excluir = next(a for a in menu.actions() if a.text() == "Excluir do grupo")
    assert [a.text() for a in excluir.menu().actions()] == ["Canto"] and excluir.menu().isEnabled()
    pai = QMenu(j)
    j.vistas_desenho.no_menu(pai)
    assert [a.text() for a in pai.actions()] == ["Vista para a prancha", "Detalhar a seleção…"]
    e.tipo_estrutura = pm.MOLDADA_NO_LOCAL
    vazio = QMenu(j)
    j.vistas_desenho.no_menu(vazio)
    assert not vazio.actions() and j.grupos.grupo(g.id) is not None                # o concreto tem grupos, não vistas da prancha


# --- vistas -------------------------------------------------------------------------------------------------------------
def test_vistas_da_selecao_do_eixo_da_regiao_e_da_ligacao(tela):
    j, e = tela
    c = j.vistas_desenho
    assert c.nova_da_selecao() == ""
    j._selecionar_do_3d({e.pilares[0].id})
    c.nova_da_selecao(vd.ELEVACAO)
    c.nova_do_eixo(next(x for x in vt.prontas(e) if x.vertical))
    c.janela.botoes["regiao"].click()
    assert c.janela.mapa.marcando
    c.janela.mapa.regiaoMarcada.emit((-1.0, -1.0), (7.0, 6.0))
    lugares = c.ligacoes_da_selecao()
    assert lugares and all(e.pilares[0].id in x.elementos for x in lugares)
    c.nova_da_ligacao(next(x for x in lugares if x.tipo == vd.BASE), [vd.SUPERIOR, vd.TRES_D])
    assert [v.tipo for v in e.vistas_desenho] == [vd.ELEVACAO, vd.ELEVACAO, vd.ELEVACAO, vd.LIGACAO]
    assert e.vistas_desenho[0].elementos == [e.pilares[0].id] and e.vistas_desenho[2].largura == pytest.approx(8.0)
    assert e.vistas_desenho[3].nome == "Base de P1" and e.vistas_desenho[3].vistas == [vd.SUPERIOR, vd.TRES_D]
    for v in e.vistas_desenho:
        c.janela.atualizar(v.id)
        c.janela._desenhar_previa()
        assert c.janela._documento is not None and not c.janela.previa.pixmap().isNull()
    assert c.apagar(e.vistas_desenho[0].id) and len(e.vistas_desenho) == 3
    j.desfazer_modelo()
    assert len(e.vistas_desenho) == 4


def test_campos_da_vista(tela):
    j, e = tela
    c = j.vistas_desenho
    ident = c.nova_da_regiao((-1.0, -1.0), (7.0, 6.0))
    w = c.janela
    w.medidas["profundidade"].editor.setText("2,5")
    w.medidas["profundidade"].editor.textEdited.emit("2,5")
    w.medidas["profundidade"].editor.editingFinished.emit()
    assert c.vista(ident).profundidade == 2.5 and c.vista(ident).largura == 8.0
    w.nome.setText("Corte A")
    w._ler()
    w.escala.definir_valor(50)
    w._ler()
    w._trocar_lado(vd.DIREITA)
    v = c.vista(ident)
    assert (v.nome, v.escala, v.largura, v.profundidade) == ("Corte A", 50, 2.5, 8.0) and v.normal == (1.0, 0.0, 0.0)
    w._trocar_tipo(vd.PERSPECTIVA)
    w._trocar_isometrica("Isométrica NE")
    assert (c.vista(ident).azimute, c.vista(ident).elevacao) == (45.0, 35.264)
    n = j.pilha_desfazer.count()
    w._ler()
    assert j.pilha_desfazer.count() == n                                            # sair do campo sem mudar nada não é comando
    w.lista.item(0).setCheckState(Qt.CheckState.Unchecked)
    assert not c.vista(ident).emitir


def test_arrastar_a_caixa_e_a_camera_na_planta(tela, qtbot):
    j, e = tela
    c = j.vistas_desenho
    ident = c.nova_da_regiao((-1.0, -1.0), (7.0, 6.0))
    mapa, v = c.janela.mapa, replace(c.vista(ident))
    borda = mapa.na_tela((7.0, 2.5)).toPoint()
    k = mapa._escala()[0]
    qtbot.mousePress(mapa, Qt.MouseButton.LeftButton, pos=borda)
    qtbot.mouseMove(mapa, borda + QPoint(round(2 * k), 0))
    qtbot.mouseRelease(mapa, Qt.MouseButton.LeftButton, pos=borda + QPoint(round(2 * k), 0))
    novo = c.vista(ident)
    assert novo.largura == pytest.approx(10.0, abs=0.06) and novo.centro[0] - novo.largura / 2 == pytest.approx(-1.0)
    assert mapa.arrastada(v, "camera", (0, 0), (20.0, 2.5)).normal == (1.0, 0.0, 0.0)
    assert mapa.arrastada(replace(v, tipo=vd.PERSPECTIVA), "camera", (0, 0), (3.0, 20.0)).azimute == 90.0


# --- gerar detalhamento -------------------------------------------------------------------------------------------------
def _com(monkeypatch, funcao):
    from estructo_ui.janelas import gerar_detalhamento as gd

    def executar(janela):
        funcao(janela)
        return QDialog.DialogCode.Accepted
    monkeypatch.setattr(gd.JanelaGerarDetalhamento, "exec", executar)


def test_detalhar_a_selecao_e_so_o_conjunto_dela(tela, monkeypatch):
    j, e = tela
    assert j.detalhar_selecao() is None
    j._selecionar_do_3d({e.pilares[0].id})
    _com(monkeypatch, lambda w: None)
    r = j.detalhar_selecao()
    marca = next(x.nome for x in md.inventario(j.vistas_desenho.obra()) if x.grupo == md.GRUPO_CONJUNTOS and e.pilares[0].id in x.elementos)
    # AS.2y2: a folha com pilar leva o esquema de localização num desenho à parte, pedido do Eng. Rodrigo
    assert [d.nome for d in e.documentos] == [marca, "Localização 1"] and len(r.novas) == 1 and len(e.vistas_folha) == 2


def test_vista_da_lista_e_folha_por_chapa_refeita_em_a4(tela, monkeypatch):
    j, e = tela
    j.vistas_desenho.nova_da_regiao((-1.0, -1.0), (7.0, 6.0))
    j.vistas_desenho.nova_da_regiao((5.0, -1.0), (13.0, 6.0))
    chapas = {x.nome for x in md.inventario(j.vistas_desenho.obra()) if x.grupo == md.GRUPO_CHAPAS}

    def escolher(w, formato=""):
        w.marcar({"metalicas"})
        m = w.metalica
        vista = e.vistas_desenho[1].id
        m._marcar(lambda g, c: g == md.GRUPO_CHAPAS or c == vista)
        m.formatos["met_chapas"].definir_valor(formato)
        m.refazer.setChecked(bool(formato))
    _com(monkeypatch, escolher)
    j.gerar_detalhamento()
    assert {d.nome for d in e.documentos} == chapas | {e.vistas_desenho[1].nome} and {f.formato for f in e.folhas} == {"A1"}
    _com(monkeypatch, lambda w: escolher(w, "individual A4"))
    j.gerar_detalhamento()
    assert j.projeto.criterios_pranchas.arranjo_metalicas == {"met_chapas": ["individual", "A4"]}
    assert sum(f.formato == "A4" for f in e.folhas) == len(chapas) and len(e.vistas_folha) == len(chapas) + 1


def test_nada_marcado_nao_gera(tela):
    from estructo_ui.janelas.gerar_detalhamento import JanelaGerarDetalhamento
    j, e = tela
    m = j._escolha_metalica(e)
    w = JanelaGerarDetalhamento(e, j, m)
    w.marcar({"metalicas"})
    assert w.barra.botao_aplicar.isEnabled() and m.escolha() is None
    m.desmarcar_tudo()
    assert not w.barra.botao_aplicar.isEnabled()
    w.marcar({"formas"})
    assert w.barra.botao_aplicar.isEnabled() and not m.isEnabled()


# --- o que a revisão achou ------------------------------------------------------------------------------------------------
def test_organizador_e_caixa_no_mesmo_desfazer(tela):
    j, e = tela
    j._selecionar_do_3d({e.pilares[0].id})
    g = j.grupos.novo("Canto")
    j.grupos.mostrar(g.id, False)
    j.grupos_3d_alterados(e, [replace(e.grupos_3d[0], cor=(1.0, 0.0, 0.0))])
    j.grupos_3d_alterados(e, [])
    assert not e.grupos_3d
    j.desfazer_modelo()
    assert e.grupos_3d[0].cor == (1.0, 0.0, 0.0)
    j.desfazer_modelo()
    assert e.grupos_3d[0].cor is None and not e.grupos_3d[0].visivel
    j.desfazer_modelo()
    j.desfazer_modelo()
    assert not e.grupos_3d


def test_grupo_usado_por_vista_nao_se_apaga_no_organizador(tela, tmp_path):
    from estructo.modelo import arquivo
    j, e = tela
    j._selecionar_do_3d({e.pilares[0].id})
    g = j.grupos.novo("Canto")
    ident = j.vistas_desenho.nova_do_grupo(g.id)
    j.grupos_3d_alterados(e, [])
    assert e.grupos_3d and "usado por Canto" in j.statusBar().currentMessage()
    e.grupos_3d.clear()                                                             # arquivo em que o grupo já não existe
    w = j.vistas_desenho.janela
    w.atualizar(ident)
    w.nome.setText("Outro nome")
    w._ler()
    v = j.vistas_desenho.vista(ident)
    assert (v.nome, v.grupo_id) == ("Outro nome", g.id)
    arquivo.salvar(j.projeto, tmp_path / "x.estructo")


def test_refazer_as_folhas_se_desfaz_por_inteiro(tela, monkeypatch):
    j, e = tela
    j._selecionar_do_3d({e.pilares[0].id})

    def escolher(w, formato=""):
        w.atualizar_desatualizadas.setChecked(False)
        w.metalica.formatos["met_conjuntos"].definir_valor(formato)
        w.metalica.refazer.setChecked(bool(formato))
    _com(monkeypatch, escolher)
    j.detalhar_selecao()
    antiga = e.folhas[0].id
    _com(monkeypatch, lambda w: escolher(w, "individual A3"))
    j.detalhar_selecao()
    assert [f.formato for f in e.folhas] == ["A3"]
    for _k in range(3):
        j.desfazer_modelo()
        assert {v.folha_id for v in e.vistas_folha} <= {f.id for f in e.folhas}     # nunca uma vista sem folha
    assert antiga in {f.id for f in e.folhas}


def test_criterio_do_detalhe_refaz_a_arvore(tela):
    import copy

    from estructo.modelo import Criterio
    from estructo_ui.janelas import criterios as jc
    j, e = tela
    antes = j.vistas_desenho.obra()
    novos = [*copy.deepcopy(j.projeto.criterios), Criterio("metalicas_detalhe_chapa_base", 50.0, "edifício", e.id)]
    comando = next(x for n, x in vars(jc).items() if n.startswith("Substituir") and isinstance(x, type))
    j._configurar(comando(j.projeto, novos, e.norma))
    depois = j.vistas_desenho.obra()
    assert depois is not antes and {x.texto for x in md.inventario(depois)} != {x.texto for x in md.inventario(antes)}


def test_filtro_nao_deixa_marcar_o_escondido(tela):
    j, e = tela
    m = j._escolha_metalica(e)
    m.desmarcar_tudo()
    m.filtro.setText("PM.1")
    pai = next(m.arvore.topLevelItem(k) for k in range(m.arvore.topLevelItemCount()) if not m.arvore.topLevelItem(k).isHidden())
    assert not pai.flags() & Qt.ItemFlag.ItemIsUserCheckable
    m.filtro.clear()
    assert pai.flags() & Qt.ItemFlag.ItemIsUserCheckable and not m.marcados()
