"""MET.35: as ferramentas de carga na vista 3D: lançar com o mouse, editar, filtrar por caso, tabela e desfazer."""
from __future__ import annotations

import pytest

from estructo.aplicacoes import cargas_em_3d as c3d
from estructo.modelo import cargas_3d as c3
from estructo.modelo import casos_carga as cc
from estructo.modelo import nos_metalicos as nm
from tests.test_cargas_3d_met35 import RETANGULO, _grade, _plano, _viga
from tests.test_nos_e_barras_met20g import _b, _reacao, _resolver, _vazio


PP = c3d.CASO_PP[1]


# --- o que o desenho e a tabela mostram -----------------------------------------------------------------------------
def test_figuras_seguem_o_caso_e_a_forma():
    _p, e, b = _viga([dict(valor=2.0), dict(tipo=c3.CONCENTRADA, valor=5.0, inicio=1.5), dict(tipo=c3.TRIANGULAR, valor=4.0)])
    b.cargas_3d[1].natureza = "Permanente"
    b.carga_permanente = 0.5
    caminhos = c3.caminhos(e)
    todas = {f.indice: f for f in c3d.figuras(e, caminhos, {PP})}
    assert {k: f.forma for k, f in todas.items()} == {-1: c3d.BLOCO, 0: c3d.BLOCO, 1: c3d.SETA, 2: c3d.BLOCO}
    assert todas[1].linha == (((1.5, 0.0, 3.0), 5.0),)
    assert [(q[0], w) for q, w in todas[2].linha] == [(0.0, 0.0), (3.0, 4.0), (6.0, 0.0)]
    assert {f.indice for f in c3d.figuras(e, caminhos, {PP, "Variável|"})} == {-1, 1}
    assert c3d.figuras(e, []) == []                               # peça em layer oculto some com a carga


def test_o_que_cada_peca_recebe_do_plano():
    """3 kN/m² em barras a cada 2 m: 3, 6 e 3 kN/m (as mesmas do pórtico)."""
    _p, e = _vazio()
    barras = _grade(e, (0.0, 6.0), (0.0, 2.0, 4.0))
    figuras = c3d.do_plano_nas_pecas(_plano(e, RETANGULO, valor=3.0), c3.caminhos(e))
    assert {f.linha[0][0][1]: f.linha[0][1] for f in figuras} == pytest.approx({0.0: 3.0, 2.0: 6.0, 4.0: 3.0})
    assert len(figuras) == len(barras)


def test_tabela_soma_na_vertical():
    """2 kN/m em 6 m = 12 kN; 5 kN no nó; 3 kN/m² em 24 m² = 72 kN; a horizontal não soma."""
    _p, e, b = _viga([dict(valor=2.0), dict(valor=9.0, direcao=c3.X)])
    e.nos_metalicos[0].cargas = [nm.CargaNoNo("Variável", fz=5.0, fx=3.0)]
    _plano(e, RETANGULO, valor=3.0)
    linhas = [x for x in c3d.linhas(e) if x.chave != PP]
    assert [(x.de, round(x.vertical, 6)) for x in linhas] == [(c3d.NO, 5.0), (c3d.BARRA, 12.0), (c3d.BARRA, 0.0), (c3d.PLANO, 72.0)]
    from estructo.modelo import comandos as cm
    dif = c3d.tirar(e, [(x.de, x.id, x.indice) for x in linhas if x.vertical])
    cm.aplicar(e, dif)
    assert [(x.direcao, x.de) for x in c3d.linhas(e) if x.chave != PP] == [(c3.X, c3d.BARRA)]
    cm.reverter(e, dif)
    assert len(c3d.linhas(e)) == 4 + 1                            # com o peso próprio da barra
    del b


def test_peso_proprio_do_perfil_no_desenho_na_tabela_e_no_portico():
    """W 200 × 26,6: 34,2 cm² × 77 kN/m³ (NBR 6120:2019, tabela 1) = 0,26334 kN/m; em 6 m, 1,58004 kN, o mesmo que o pórtico soma no caso PP."""
    from estructo.modelo import comandos as cm
    p, e, b = _viga([])
    b.perfil = "W 200 × 26,6"
    f, = c3d.figuras(e, c3.caminhos(e))
    assert (f.forma, f.indice, f.caso) == (c3d.BLOCO, c3d.PESO_PROPRIO, PP)
    assert f.direcao == pytest.approx((0.0, 0.0, -1.0)) and [w for _q, w in f.linha] == pytest.approx([34.2e-4 * 77.0] * 2, rel=1e-3)
    linha, = c3d.linhas(e)
    assert linha.vertical == pytest.approx(34.2e-4 * 77.0 * 6.0, rel=1e-3) and linha.trecho == "W 200 × 26,6"
    snap, casos = _resolver(p, e)
    assert sum(_reacao(snap, casos, "PP", (x, 0.0, 3.0))[2] for x in (0.0, 6.0)) == pytest.approx(linha.vertical, rel=1e-6)
    b.sem_peso_proprio = True
    snap, casos = _resolver(p, e)
    assert c3d.linhas(e) == [] == c3d.figuras(e, c3.caminhos(e))
    assert "PP" not in casos or _reacao(snap, casos, "PP", (0.0, 0.0, 3.0))[2] == pytest.approx(0.0, abs=1e-9)
    b.sem_peso_proprio = False
    with pytest.raises(cm.ComandoRecusado, match="troque o perfil"):
        c3d.tirar(e, [(c3d.BARRA, b.id, c3d.PESO_PROPRIO)])
    b.cargas_3d.append(c3.CargaNaBarra(valor=2.0))                # junto com outra, só a outra sai
    cm.aplicar(e, c3d.tirar(e, [(c3d.BARRA, b.id, c3d.PESO_PROPRIO), (c3d.BARRA, b.id, 0)]))
    assert not b.cargas_3d and len(c3d.linhas(e)) == 1


def test_blocos_da_mesma_peca_se_empilham():
    """Mesma reta e mesmo sentido: o segundo sobe a altura do primeiro, onde os trechos se cruzam; o contrário fica do outro lado."""
    from types import SimpleNamespace

    from estructo_ui.vista_trabalho.cargas_desenho import Pintor
    pintor = SimpleNamespace(pilha={})

    def degrau(x0, x1, altura, sentido=1.0, y=0.0):
        f = SimpleNamespace(linha=(((x0, y, 3.0), 1.0), ((x1, y, 3.0), 1.0)), direcao=(0.0, 0.0, -1.0))
        return Pintor._degrau(pintor, f, sentido, altura)
    assert degrau(0.0, 6.0, 9.0) == 0.0
    assert degrau(4.0, 2.0, 20.0) == 9.0                          # no meio, ao contrário
    assert degrau(0.0, 1.0, 5.0) == 9.0                           # fora do segundo
    assert degrau(0.0, 6.0, 5.0) == 29.0
    assert degrau(0.0, 6.0, 5.0, -1.0) == 0.0 == degrau(0.0, 6.0, 5.0, y=2.0)


def test_carga_no_no_soma_e_nao_repete():
    from estructo.modelo import comandos as cm
    _p, e, _barra = _viga([])
    carga = nm.CargaNoNo("Variável", fz=4.0)
    cm.aplicar(e, c3.nos_nos(e, [(0.0, 0.0, 3.0), (6.0, 0.0, 3.0)], carga))
    assert [(n.vinculo, n.cargas) for n in e.nos_metalicos] == [(nm.ENGASTADO, [carga])] * 2
    with pytest.raises(cm.ComandoRecusado, match="já tem"):
        c3.nos_nos(e, [(0.0, 0.0, 3.0)], carga)
    with pytest.raises(cm.ComandoRecusado, match="valor"):
        c3.nos_nos(e, [(0.0, 0.0, 3.0)], nm.CargaNoNo())


# --- a janela -------------------------------------------------------------------------------------------------------
@pytest.fixture
def tela(qtbot):
    """(janela, edifício, clicar): três barras paralelas de 6 m a cada 2 m, com um caso do usuário."""
    from PySide6.QtCore import QPoint, Qt

    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.show()
    p, e = _vazio()
    _grade(e, (0.0, 6.0), (0.0, 2.0, 4.0))
    _b(e, (0.0, 0.0, 0.0), (0.0, 0.0, 5.0), funcao="Pilar")
    e.casos_carga.append(cc.CasoCarga("Neve", "Variável"))
    j.definir_projeto(p)
    j.trocar_etapa(2)
    j.registro.executar("metalica.carga_barra")
    w, = j.vistas_de_trabalho
    w.resize(1300, 850)
    qtbot.waitExposed(w)
    qtbot.wait(50)
    w.quadro_3d.grab()

    def clicar(ponto, dy=0):
        q = w.quadro_3d._camera().na_tela(ponto)
        q = QPoint(round(q[0]), round(q[1]) + dy)
        qtbot.mouseMove(w.quadro_3d, q)
        qtbot.mouseClick(w.quadro_3d, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, q)
        qtbot.wait(20)
        w.quadro_3d.grab()
    return w, e, clicar


def _digitar(campo, texto):
    campo.editor.setText(texto)
    campo.editor.textEdited.emit(texto)


def test_barra_pelo_mouse_editar_e_desfazer(tela, qtbot):
    from estructo_ui.vista_trabalho.quadro3d import CARGA_BARRA, EDITAR_CARGA
    w, e, clicar = tela
    assert w.em_3d and w.quadro_3d.ferramenta == CARGA_BARRA and not w.painel_cargas.isHidden() and w.painel_nos.isHidden()
    clicar((2.0, 2.0, 5.0))
    assert not e.barras_metalicas[1].cargas_3d and "valor" in w.statusBar().currentMessage()
    cartao = w.painel_cargas.cartoes[0]
    cartao.tipo.definir_valor(c3.FAIXA)
    cartao._mudar()
    assert cartao.fim.isVisibleTo(cartao) and not cartao.forca.isVisibleTo(cartao)
    for campo, texto in ((cartao.valor, "1"), (cartao.inicio, "1"), (cartao.fim, "4")):
        _digitar(campo, texto)
    clicar((2.0, 2.0, 5.0))
    carga, = e.barras_metalicas[1].cargas_3d
    assert (carga.tipo, carga.inicio, carga.fim) == (c3.FAIXA, 1.0, 4.0) and carga.valor == pytest.approx(9.80665, abs=1e-3)      # 1 tf/m
    clicar((2.0, 2.0, 5.0))
    assert len(e.barras_metalicas[1].cargas_3d) == 1 and "já tem" in w.statusBar().currentMessage()

    w.usar(EDITAR_CARGA)
    clicar((2.0, 2.0, 5.0), -14)                                   # no bloco, por cima da barra
    assert w.carga_escolhida == (c3d.BARRA, e.barras_metalicas[1].id, 0) and w.selecao == {e.barras_metalicas[1].id}
    _digitar(w.painel_cargas.cartoes[0].valor, "2")
    assert w.painel_cargas.botao.isEnabled() and w.aplicar_carga()
    qtbot.wait(20)
    assert e.barras_metalicas[1].cargas_3d[0].valor == pytest.approx(2 * 9.80665, abs=1e-2)
    assert w.painel_cargas.titulo.text() == f"Cargas em {e.barras_metalicas[1].nome}"
    assert w.apagar_escolhidos() and not e.barras_metalicas[1].cargas_3d and len(e.barras_metalicas) == 4       # Delete apaga a carga, não a barra
    for _ in range(3):
        w.desfazer()
    qtbot.wait(20)
    assert not e.barras_metalicas[1].cargas_3d


def test_no_e_janela_de_selecao(tela, qtbot):
    from estructo_ui.vista_trabalho.quadro3d import CARGA_BARRA, CARGA_NO
    w, e, clicar = tela
    w.usar(CARGA_NO)
    _digitar(w.painel_cargas.cartoes[0].campos["fz"], "1")
    clicar((6.0, 2.0, 5.0))
    no, = e.nos_metalicos
    assert no.ponto == (6.0, 2.0, 5.0) and no.cargas[0].fz == pytest.approx(9.80665, abs=1e-3)
    w._janela_escolheu([], [(6.0, 0.0, 5.0), (6.0, 4.0, 5.0)], False)
    assert len(e.nos_metalicos) == 3
    w.usar(CARGA_BARRA)
    _digitar(w.painel_cargas.cartoes[0].valor, "0,5")
    w._janela_escolheu([b.id for b in e.barras_metalicas], [], False)
    assert [len(b.cargas_3d) for b in e.barras_metalicas] == [1] * 4
    w.usar(CARGA_NO)                                               # cada ferramenta guarda os últimos valores dela
    assert w.painel_cargas.cartoes[0].carga().fz == pytest.approx(9.80665, abs=1e-3)


def test_plano_pelo_mouse_recusa_e_enter(tela, qtbot):
    from PySide6.QtCore import Qt

    from estructo_ui.vista_trabalho.quadro3d import CARGA_PLANO
    w, e, clicar = tela
    w.usar(CARGA_PLANO)
    _digitar(w.painel_cargas.cartoes[0].valor, "0,1")
    for q in RETANGULO[:3]:
        clicar(q)
    w.quadro_3d.marcar((0.0, 0.0, 0.0))                            # fora do plano dos outros
    assert len(w.quadro_3d.marcados) == 3 and "fora do plano" in w.statusBar().currentMessage()
    clicar(RETANGULO[3])
    qtbot.keyClick(w.quadro_3d, Qt.Key.Key_Return)
    qtbot.wait(20)
    c, = e.cargas_de_plano
    assert c3.area(c.pontos) == pytest.approx(24.0) and c.valor == pytest.approx(0.980665, abs=1e-3) and not w.quadro_3d.marcados
    assert "3 peças" in w.statusBar().currentMessage()
    # clicar no meio do painel, com a ferramenta de editar, abre a carga dele
    w.usar("editar_carga")
    w.quadro_3d.grab()
    clicar((2.0, 3.0, 5.0))
    assert w.carga_escolhida == (c3d.PLANO, c.id, 0) and len(w.quadro_3d.figuras_de_carga) == 4 + 4       # painel, 3 barras e o peso das 4 peças
    w.painel_cargas.cartoes[0].reparticao.definir_valor(0)
    w.painel_cargas.cartoes[0]._mudar()
    assert w.aplicar_carga() and e.cargas_de_plano[0].reparticao == 0
    assert w.apagar_carga() and not e.cargas_de_plano
    qtbot.wait(20)
    assert w.carga_escolhida is None


def test_filtro_de_caso_e_tabela(tela, qtbot):
    from PySide6.QtCore import Qt

    from estructo_ui.vista_trabalho import quadro as qd
    w, e, _clicar = tela
    neve = f"Variável|{e.casos_carga[0].id}"
    ids = [b.id for b in e.barras_metalicas]
    assert w.executor(c3.acrescentar(e, ids[:1], [c3.CargaNaBarra(valor=2.0)]))
    assert w.executor(c3.acrescentar(e, ids[:1], [c3.CargaNaBarra(valor=3.0, natureza="Variável", caso=e.casos_carga[0].id)]))
    qtbot.wait(20)
    f, q = w.filtro_de_casos, w.quadro_3d
    vistos = lambda: sorted({x.caso for x in q.figuras_de_carga})                          # noqa: E731
    assert [a.text() for a in f.menu().actions() if a.text()] == ["Todas as cargas", "Peso próprio", "Permanente", "Variável", "Neve"]
    assert vistos() == sorted([PP, "Permanente|", neve]) and f.todas.isChecked() and f.text() == "Cargas à vista: todas"
    assert sum(x.caso == PP for x in q.figuras_de_carga) == len(ids)
    f.menu().popup(w.mapToGlobal(w.rect().center()))

    def marcar(acao):
        qtbot.mouseClick(f.menu(), Qt.MouseButton.LeftButton, pos=f.menu().actionGeometry(acao).center())
    marcar(f.todas)                                                                        # desliga tudo
    assert not vistos() and f.text() == "Cargas à vista: nenhuma" and f.menu().isVisible()
    marcar(f.acoes[neve])
    assert vistos() == [neve] and f.text() == "Cargas à vista: Neve" and q.casos_ocultos == f.ocultos
    marcar(f.acoes[PP])
    assert vistos() == sorted([PP, neve]) and f.text() == "Cargas à vista: 2 de 4 casos" and not f.todas.isChecked()
    f.menu().close()
    e.casos_carga.append(cc.CasoCarga("Ponte rolante", "Variável"))                        # o caso novo nasce à vista
    w._desenhar_cargas()
    assert len(f.acoes) == 5 and f"Variável|{e.casos_carga[1].id}" not in f.ocultos and "Permanente|" in f.ocultos
    w.usar("carga_barra")                                                                  # lançar num caso desligado liga o caso
    w.painel_cargas.cartoes[0].caso.definir_valor("Permanente|")
    w.painel_cargas.cartoes[0].valor.definir_valor(1.0)
    assert w.lancar_em_pecas(ids[1:2]) and "Permanente|" not in f.ocultos
    assert w.executor(c3.definir(e, ids[1:2], []))
    w.usar("editar_carga")
    t = w.abrir_tabela_de_cargas()
    t.caso.definir_valor(PP)
    t.recarregar()
    assert t.tabela.rowCount() == len(ids) and "Peso próprio" in t.soma.text()
    t.tabela.selectRow(0)
    assert not t.botao_editar.isEnabled() and not t.botao_apagar.isEnabled()              # muda com o perfil
    t.caso.definir_valor("")
    t.recarregar()
    assert t.tabela.rowCount() == 2 + len(ids) and "Neve 1,84 tf" in t.soma.text()                    # 18 kN
    t.tabela.selectRow([x.chave for x in t.linhas].index(neve))
    t.editar()
    assert w.carga_escolhida == (c3d.BARRA, ids[0], 1)
    t.apagar()
    qtbot.wait(20)
    assert t.tabela.rowCount() == 1 + len(ids) and len(e.barras_metalicas[0].cargas_3d) == 1
    w.usar(qd.SELECIONAR)
    assert w.painel_cargas.isHidden() and not w.painel_nos.isHidden()
    t.close()
    w.usar("Pilar treliçado")                                       # no plano a ferramenta de carga larga
    assert not w.em_3d and not w.ferramenta_de_carga
    w.usar("carga_no")
    assert w.em_3d and w.ferramenta_de_carga == "carga_no"


def test_grupo_da_ribbon_so_no_metalico(qtbot):
    from estructo_ui.ferramentas_metalicas import SO_NO_METALICO, fora
    ids = {"metalica.carga_no", "metalica.carga_barra", "metalica.carga_plano", "metalica.editar_carga", "metalica.tabela_cargas"}
    assert ids <= SO_NO_METALICO and not fora(ids)


def test_escolher_no_3d_as_barras_que_nao_recebem(tela, qtbot):
    """MET.35c: o clique tira a barra da carga em plano, ela fica tracejada e volta com outro clique."""
    from PySide6.QtCore import Qt

    from estructo_ui.vista_trabalho.quadro3d import EDITAR_CARGA
    w, e, clicar = tela
    c = _plano(e, RETANGULO, valor=3.0)
    contravento = _b(e, (0.0, 0.0, 5.0), (6.0, 4.0, 5.0), funcao="Contraventamento")
    pilar, meio = e.barras_metalicas[3], e.barras_metalicas[1]
    w.usar(EDITAR_CARGA)
    q, painel = w.quadro_3d, w.painel_cargas
    w.recarregar()
    assert q.tracejadas == {contravento.id} and not painel.do_painel.isVisible()              # a que não recebe nenhum plano à vista
    w.editar_carga(c3d.PLANO, c.id)
    assert q.tracejadas == {contravento.id} and painel.do_painel.isVisible() and contravento.nome in painel.quem_recebe.text()
    assert not painel.botao_automatico.isVisible()
    qtbot.mouseClick(painel.botao_fora, Qt.MouseButton.LeftButton)
    _digitar(painel.cartoes[0].valor, "1")                                                    # o que está digitado entra junto
    clicar((1.0, 2.0, 5.0))
    qtbot.wait(20)
    c, = e.cargas_de_plano
    assert c.nao_recebem == [meio.id] and c.valor == pytest.approx(9.80665, abs=1e-3)
    assert q.tracejadas == {contravento.id, meio.id} and painel.botao_fora.isChecked() and painel.botao_automatico.isVisible()
    clicar((0.0, 0.0, 2.0))                                                                   # o pilar não está no plano
    assert pilar.id not in q.tracejadas and "não está no plano" in w.statusBar().currentMessage()
    clicar((1.0, 2.0, 5.0))
    qtbot.wait(20)
    assert not e.cargas_de_plano[0].nao_recebem and q.tracejadas == {contravento.id}
    w._janela_escolheu([b.id for b in e.barras_metalicas[:2]], [], False)
    qtbot.wait(20)
    assert len(e.cargas_de_plano[0].nao_recebem) == 2
    w.desfazer()
    qtbot.wait(20)
    assert not e.cargas_de_plano[0].nao_recebem and w.carga_escolhida == (c3d.PLANO, c.id, 0)
    w._janela_escolheu([contravento.id], [], False)
    qtbot.wait(20)
    assert e.cargas_de_plano[0].recebem_tambem == [contravento.id] and not q.tracejadas
    qtbot.mouseClick(painel.botao_automatico, Qt.MouseButton.LeftButton)
    qtbot.wait(20)
    assert not e.cargas_de_plano[0].recebem_tambem and q.tracejadas == {contravento.id}
    w._esc()                                                                                  # Esc termina a escolha e fica na ferramenta
    assert not painel.botao_fora.isChecked() and w.ferramenta_de_carga == EDITAR_CARGA and w.carga_escolhida
    w._esc()
    assert not w.ferramenta_de_carga and not q.tracejadas and not q.so_pecas
