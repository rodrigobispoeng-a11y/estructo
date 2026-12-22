"""I.3b: widget da vista 3D (sem OpenGL na tela: o VTK desenha fora da tela) e zoom no cursor.

Oráculos manuais:
- Zoom no ponto p com fator 2: posição e alvo vão para p + (x − p)/2. Câmera em (10; 0; 0) olhando (0; 0; 0),
  p = (0; 2; 0): posição (5; 1; 0), alvo (0; 1; 0).
- Na ortogonal a escala divide por 2 (8 → 4) e a distância câmera–alvo não muda (10).
- Desfazer pelo Historico: a cena volta ao número de prismas de antes (refeita pelo estado do edifício).
"""
import pytest

pytest.importorskip("vtkmodules")
from estructo.modelo import comandos as cm  # noqa: E402
from estructo.modelo.elementos import Viga  # noqa: E402
from estructo_ui.vista3d.renderer_vtk import RendererVTK  # noqa: E402,F401  (fábrica do OpenGL)
from estructo_ui.vista3d.widget import Vista3D, zoom_no_ponto  # noqa: E402
from vtkmodules.vtkRenderingCore import vtkCamera  # noqa: E402

from tests.test_cena3d import _edificio  # noqa: E402


def test_zoom_no_ponto_perspectiva_e_ortogonal():
    c = vtkCamera()
    c.SetPosition(10.0, 0.0, 0.0)
    c.SetFocalPoint(0.0, 0.0, 0.0)
    zoom_no_ponto(c, (0.0, 2.0, 0.0), 2.0)
    assert c.GetPosition() == pytest.approx((5.0, 1.0, 0.0)) and c.GetFocalPoint() == pytest.approx((0.0, 1.0, 0.0))
    o = vtkCamera()
    o.SetPosition(10.0, 0.0, 0.0)
    o.SetFocalPoint(0.0, 0.0, 0.0)
    o.SetParallelProjection(True)
    o.SetParallelScale(8.0)
    zoom_no_ponto(o, (0.0, 2.0, 0.0), 2.0)
    assert o.GetParallelScale() == pytest.approx(4.0)
    assert o.GetFocalPoint() == pytest.approx((0.0, 1.0, 0.0))
    assert o.GetDistance() == pytest.approx(10.0)


@pytest.fixture
def vista(qtbot):
    v = Vista3D()
    qtbot.addWidget(v)
    yield v
    v.fechar()


def test_modos_vistas_e_enquadrar(vista):
    e = _edificio()
    terreo = sorted(e.pavimentos, key=lambda p: p.cota)[0]
    vista.carregar(e, terreo.id, modo="vizinhos")
    assert vista.modo.currentData() == "vizinhos" and vista.cena.pavimento_ativo == terreo.id
    assert len(vista.renderer.lotes) == 4
    vista.modo.setCurrentIndex(0)                                          # "isolado"
    assert vista.cena.modo == "isolado"
    vista.vista_padrao("topo")                     # PLA-44: pelo eixo de orientação (sem botão)
    cam = vista.renderer.camera()
    assert cam.ortogonal and vista.ortogonal.isChecked()
    assert cam.posicao[2] > cam.alvo[2]
    assert vista.ortogonal.text() == "Ortogonal"          # PLA-40: um botão só mostra a projeção atual
    vista.ortogonal.setChecked(False)
    assert not vista.renderer.camera().ortogonal and vista.ortogonal.text() == "Perspectiva"
    vista.vista_padrao("iso")
    assert not vista.renderer.camera().ortogonal


def test_barra_agrupada(vista):
    """PLA-40: a barra do 3D agrupa visibilidade (Ocultar, Isolar, Mostrar tudo, Transparência, Cor) e corte (plano,
    caixa) em botões com lista; projeção num botão só. Nenhum botão solto para o que foi agrupado."""
    from PySide6.QtWidgets import QToolButton
    textos = [b.text() for b in vista.barra.findChildren(QToolButton)]
    for solto in ("Ocultar", "Isolar", "Mostrar tudo", "Transparência", "Cor", "Plano de corte", "Caixa de corte"):
        assert solto not in textos
    assert {"Enquadrar", "Perspectiva", "Visibilidade", "Estilos", "Corte"} <= set(textos)     # sem Isométrica (10/11/2026)
    vis = [a.text() for a in vista.visibilidade.menu().actions()]
    # 11/11/2026: Estilos entrou no grupo Visibilidade (a barra de cima saiu, tudo na barra flutuante)
    assert vis == ["Ocultar", "Isolar", "Mostrar tudo", "Transparência", "Cor", "", "Estilos de visualização…"]
    assert [a.text() for a in vista.corte.menu().actions()] == [       # planos pré-definidos desde 10/11/2026
        "Plano de corte pela face",                                    # 22/12/2026: o plano nasce na face clicada
        "Plano de corte em Z", "Plano de corte em X", "Plano de corte em Y", "Plano de corte livre",
        "Concluir plano (Enter)", "Inverter plano", "Apagar plano (Delete)", "Caixa de corte",
        "Caixa de corte livre (2 cliques)", "Corte da planta"]                  # caixa livre: 28/11/2026


def test_diferenca_desfazer_e_refazer_atualizam_so_o_lote(vista):
    e = _edificio()
    vista.carregar(e)
    tipo = sorted(e.pavimentos, key=lambda p: p.cota)[1]
    antes = len(vista.cena.prismas())
    dif = cm.criar(e, Viga("V2", b=0.14, h=0.4, pontos=[(0.0, 1.0), (4.0, 1.0)]), pavimento_id=tipo.id)
    cm.aplicar(e, dif)
    assert vista.aplicar(dif) and len(vista.cena.prismas()) == antes + 2    # tipo com 2 ocorrências
    cm.reverter(e, dif)
    vista.aplicar(dif)                                                     # desfazer: mesma diferença
    assert len(vista.cena.prismas()) == antes
    assert vista.aplicar(cm.Diferenca("outro", edificio_id="x")) == set()  # outro edifício: ignora


def test_shell_mostra_o_edificio_e_segue_comando_desfazer_e_refazer(qtbot):
    from estructo.modelo import Obra, Projeto
    from estructo_ui.janela_principal import JanelaPrincipal
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    e = _edificio()
    janela.definir_projeto(Projeto(obra=Obra("X", autores=["A"]), edificios=[e]))
    janela.selecionar_na_arvore(janela.nos["Edifícios"].child(0).data())
    vista = janela.vista_principal.vista3d
    assert vista is not None and vista.isVisibleTo(janela.vista_principal) and vista.cena.edificio is e
    antes = len(vista.cena.prismas())
    tipo = sorted(e.pavimentos, key=lambda p: p.cota)[1]
    assert janela._executar_dominio(cm.criar(e, Viga("V9", b=0.14, h=0.4, pontos=[(0.0, 1.0), (4.0, 1.0)]),
                                             pavimento_id=tipo.id))
    assert len(vista.cena.prismas()) == antes + 2
    janela.pilha_desfazer.undo()
    assert len(vista.cena.prismas()) == antes
    janela.pilha_desfazer.redo()
    assert len(vista.cena.prismas()) == antes + 2
    # janela 3D do modelador: modo vizinhos e a mesma diferença
    janela.definir_arranjo("Planta e 3D")
    janela.abrir_editor(janela.vista_principal.alvo)
    editor = janela.abas_centrais.currentWidget()
    v3 = editor.vistas3d["3D"]
    assert v3.cena.modo == "vizinhos" and len(v3.cena.prismas()) == antes + 2
    janela.pilha_desfazer.undo()
    assert len(v3.cena.prismas()) == antes and len(vista.cena.prismas()) == antes
    for v in (vista, v3):
        v.fechar()


def test_pavimento_de_trabalho_vira_o_ativo_da_vista(qtbot):
    from estructo.modelo import Obra, Projeto
    from estructo_ui.janela_principal import JanelaPrincipal
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    e = _edificio()
    janela.definir_projeto(Projeto(obra=Obra("X", autores=["A"]), edificios=[e]))
    janela.selecionar_na_arvore(janela.nos["Edifícios"].child(0).data())
    vista = janela.vista_principal.vista3d
    combo = janela.barra_topo.pavimento
    for k in range(combo.count()):
        combo.setCurrentIndex(k)
        assert vista.cena.pavimento_ativo == combo.currentData()
    vista.fechar()


def _janela_com_edificio(qtbot):
    from estructo.modelo import Obra, Projeto
    from estructo_ui.janela_principal import JanelaPrincipal
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    e = _edificio()
    janela.definir_projeto(Projeto(obra=Obra("X", autores=["A"]), edificios=[e]))
    janela.selecionar_na_arvore(janela.nos["Edifícios"].child(0).data())
    return janela, e


def _area_viga(vista, viga):
    return sum(p.area_base for p in vista.cena.por_elemento[viga.id])


def test_edicao_no_painel_propriedades_chega_ao_3d_com_desfazer_e_refazer(qtbot):
    """Oráculo: viga reta, área da base = b × comprimento; b de 0,14 para 0,28 dobra a área."""
    from estructo_ui.janelas import elementos as jel
    janela, e = _janela_com_edificio(qtbot)
    vista = janela.vista_principal.vista3d
    tipo = sorted(e.pavimentos, key=lambda p: p.cota)[1]
    viga = tipo.vigas[0]
    b0 = viga.b
    a0 = _area_viga(vista, viga)
    janela.inspector.objetos = [jel.AtributosViga(viga, tipo)]
    remontagens = []
    original = vista.cena.carregar
    vista.cena.carregar = lambda *a: (remontagens.append(a), original(*a))     # I.5: por diferença, sem remontar
    janela._aplicar_propriedades({"b": 2 * b0})
    assert viga.b == pytest.approx(2 * b0)
    assert _area_viga(vista, viga) == pytest.approx(2 * a0)
    janela.pilha_desfazer.undo()
    assert _area_viga(vista, viga) == pytest.approx(a0)
    janela.pilha_desfazer.redo()
    assert _area_viga(vista, viga) == pytest.approx(2 * a0)
    assert remontagens == []
    vista.fechar()


def test_configuracao_que_muda_cota_remonta_o_3d_sem_mexer_na_camera(qtbot):
    """Oráculo: subir a cota de uma planta em 1 m sobe o topo da viga dela em 1 m."""
    from estructo_ui.desfazer import AlterarValor
    janela, e = _janela_com_edificio(qtbot)
    vista = janela.vista_principal.vista3d
    tipo = sorted(e.pavimentos, key=lambda p: p.cota)[1]
    viga = tipo.vigas[0]
    z1 = max(p.z1 for p in vista.cena.por_elemento[viga.id])
    cam = vista.renderer.camera()
    janela._configurar(AlterarValor("cota", "cota", lambda: tipo.cota,
                                    lambda v: setattr(tipo, "cota", v), tipo.cota + 1.0))
    assert max(p.z1 for p in vista.cena.por_elemento[viga.id]) == pytest.approx(z1 + 1.0)
    assert vista.renderer.camera() == cam
    janela.pilha_configuracoes.undo()
    assert max(p.z1 for p in vista.cena.por_elemento[viga.id]) == pytest.approx(z1)
    vista.fechar()


def test_fechar_projeto_tira_o_3d_antigo_e_fecha_a_janela_3d_do_modelador(qtbot):
    janela, e = _janela_com_edificio(qtbot)
    vista = janela.vista_principal.vista3d
    janela.definir_arranjo("Planta e 3D")
    janela.abrir_editor(janela.vista_principal.alvo)
    editor = janela.abas_centrais.currentWidget()
    v3 = editor.vistas3d["3D"]
    janela.definir_projeto(None)
    assert not vista.isVisibleTo(janela.vista_principal) and janela.vista_principal.edificio is None
    assert v3.fechada and "3D" not in editor.vistas3d          # a janela 3D do modelador volta ao aviso
    vista.fechar()


def test_trocar_arranjo_modelo_e_fechar_aba_finalizam_a_vista_vtk(qtbot):
    janela, e = _janela_com_edificio(qtbot)
    janela.definir_arranjo("Planta e 3D")
    janela.abrir_editor(janela.vista_principal.alvo)
    editor = janela.abas_centrais.currentWidget()
    v1 = editor.vistas3d["3D"]
    combo = editor.janelas["3D"].findChild(type(janela.barra_topo.pavimento), "modeloVista_3D")
    outro = next(combo.itemText(i) for i in range(combo.count()) if combo.itemText(i) != combo.currentText())
    combo.setCurrentText(outro)                                    # troca o modelo de vista: janela refeita
    v2 = editor.vistas3d["3D"]
    assert v1.fechada and v2 is not v1 and not v2.fechada
    editor.definir_arranjo(editor.arranjo)                         # troca de arranjo: janelas refeitas
    v3 = editor.vistas3d["3D"]
    assert v2.fechada and not v3.fechada
    janela.fechar_editor(janela.abas_centrais.currentIndex())
    assert v3.fechada
    principal = janela.vista_principal.vista3d
    janela.close()
    assert principal.fechada


# --- I.4b: clique, seleção cruzada, ocultar, isolar, transparência, corte ---------------------------
def _tela(vista, ponto):
    ren = vista.renderer.ren
    ren.SetWorldPoint(*ponto, 1.0)
    ren.WorldToDisplay()
    x, y, _ = ren.GetDisplayPoint()
    return int(round(x)), int(round(y))


def _topo(vista):
    """Vista de topo ortogonal com 6 m na altura da janela (ver tests/test_vista3d_vtk.py, _cena_topo)."""
    from estructo.cena3d import Camera
    c = vista.cena.vista_padrao("topo")
    vista.cena.camera = Camera(c.alvo, c.posicao, c.cima, True, c.campo_visao, 6.0)
    vista.renderer.definir_camera(vista.cena.camera)
    vista.desenhar()


def _selecionados_na_arvore(janela):
    return sorted(janela.modelo_arvore.itemFromIndex(i).data()[0]
                  for i in janela.arvore.selectionModel().selectedIndexes())


def test_clique_no_3d_seleciona_na_arvore_e_no_inspector_e_ctrl_soma(qtbot):
    janela, e = _janela_com_edificio(qtbot)
    vista = janela.vista_principal.vista3d
    _topo(vista)
    pilar = e.pilares[0]
    tipo = sorted(e.pavimentos, key=lambda p: p.cota)[1]
    viga = tipo.vigas[0]
    from estructo.cena3d import elemento_da_chave
    with qtbot.waitSignal(vista.elementoClicado) as sinal:
        vista.clicar(*_tela(vista, (1.0, 2.0, 0.0)))
    # 28/11/2026 (Eng. Rodrigo, «uma repetição, como o Trimble»): o pilar tem um lance por pavimento e o clique escolhe
    # o lance visto (a peça); a árvore e o inspector recebem o pilar
    lance = sinal.args[0]
    assert elemento_da_chave(lance) == pilar.id and lance != pilar.id and sinal.args[1] is False
    assert _selecionados_na_arvore(janela) == ["pilar"]
    assert vista.cena.selecao == {lance}
    assert janela.inspector.objetos and janela.inspector.objetos[0].pilar is pilar
    assert vista.cena.edificio is e and vista.isVisibleTo(janela.vista_principal)     # a vista não troca
    vista.clicar(*_tela(vista, (4.03, 1.5, 0.0)), True)                                 # Ctrl + clique na viga
    assert _selecionados_na_arvore(janela) == ["pilar", "viga"]
    assert {elemento_da_chave(k) for k in vista.cena.selecao} == {pilar.id, viga.id} and lance in vista.cena.selecao
    vista.clicar(*_tela(vista, (1.0, 2.0, 0.0)), True)                                  # Ctrl de novo tira
    assert _selecionados_na_arvore(janela) == ["viga"]
    assert {elemento_da_chave(k) for k in vista.cena.selecao} == {viga.id}
    # laje não tem nó na árvore: fica selecionada no 3D e o inspector mostra as propriedades dela (J.3)
    laje = e.pavimentos[0].lajes[0]
    vista.clicar(*_tela(vista, (4.6, 3.6, 0.0)))
    assert _selecionados_na_arvore(janela) == [] and vista.cena.selecao == {laje.id}
    assert [o.laje for o in janela.inspector.objetos] == [laje] and janela.inspector.titulo.text() == "L1"
    assert vista.isVisibleTo(janela.vista_principal) and vista.cena.edificio is e
    vista.clicar(*_tela(vista, (1.5, 1.5, 0.0)))                                       # furo: nada
    assert vista.cena.selecao == frozenset() and _selecionados_na_arvore(janela) == []
    vista.fechar()


def test_selecao_na_arvore_chega_ao_3d_e_ocultar_e_so_desta_vista(qtbot):
    janela, e = _janela_com_edificio(qtbot)
    vista = janela.vista_principal.vista3d
    pilar = e.pilares[0]
    janela.selecionar_na_arvore(("pilar", e.id, pilar.id))
    assert vista.cena.selecao == {pilar.id}
    vista.comandos["ocultar"].trigger()
    assert pilar.id in vista.cena.ocultos and vista.cena.selecao == frozenset()
    assert _selecionados_na_arvore(janela) == ["pilar"]              # a seleção do projeto não muda (D-27)
    assert janela.inspector.objetos[0].pilar is pilar
    vista.comandos["mostrar_tudo"].trigger()
    assert vista.cena.selecao == {pilar.id}                          # volta a destacar
    vista.comandos["isolar"].trigger()
    assert {p.elemento_id for p in vista.cena.mostrados()} == {pilar.id}
    assert vista.cena.selecao == {pilar.id}                          # o isolado continua selecionado
    vista.comandos["transparencia"].trigger()
    assert vista.cena.transparentes == {pilar.id}
    vista.comandos["transparencia"].trigger()
    assert vista.cena.transparentes == frozenset()
    vista.comandos["mostrar_tudo"].trigger()
    assert len(vista.cena.mostrados()) == len(vista.cena.prismas())
    vista.fechar()


def test_janela_3d_do_modelador_recebe_a_selecao_e_o_clique_dela_volta(qtbot):
    janela, e = _janela_com_edificio(qtbot)
    pilar = e.pilares[0]
    janela.selecionar_na_arvore(("pilar", e.id, pilar.id))
    janela.definir_arranjo("Planta e 3D")
    janela.selecionar_na_arvore(janela.nos["Edifícios"].child(0).data())
    janela.abrir_editor(janela.vista_principal.alvo)
    editor = janela.abas_centrais.currentWidget()
    v3 = editor.vistas3d["3D"]
    viga = sorted(e.pavimentos, key=lambda p: p.cota)[1].vigas[0]
    v3.elementoClicado.emit(viga.id, False)                           # como o clique na tela
    assert v3.cena.selecao == {viga.id} and janela.vista_principal.vista3d.cena.selecao == {viga.id}
    assert _selecionados_na_arvore(janela) == ["viga"]
    for v in (janela.vista_principal.vista3d, v3):
        v.fechar()


def test_plano_e_caixa_de_corte_da_barra(qtbot):
    from estructo.cena3d import CaixaCorte, PlanoCorte
    janela, e = _janela_com_edificio(qtbot)
    vista = janela.vista_principal.vista3d
    terreo, tipo, _cob = sorted(e.pavimentos, key=lambda p: p.cota)
    vista.definir_pavimento(tipo.id)
    vista.plano_corte.setChecked(True)
    # forma do tipo (cota 3,00): vigas com topo em 3,00 − dfs 0,10 = 2,90 na 1ª ocorrência; corte em 2,91, normal para
    # baixo: fica a viga (2,40 a 2,90) e o 1º lance do pilar (0 a 3,00) cortado; o lance do tipo (3,00 a 5,88) sai
    assert isinstance(vista.cena.corte, PlanoCorte)
    assert vista.cena.corte.ponto[2] == pytest.approx(2.91) and vista.cena.corte.normal == (0.0, 0.0, -1.0)
    # térreo (cota 0): só a laje, topo em 0 − rebaixo 0,05 = −0,05; o plano acompanha a troca de pavimento
    vista.definir_pavimento(terreo.id)
    assert vista.cena.corte.ponto[2] == pytest.approx(-0.04)
    vista.caixa_corte.setChecked(True)                               # troca o plano pela caixa
    assert not vista.plano_corte.isChecked() and isinstance(vista.cena.corte, CaixaCorte)
    assert vista.corte.text() == "Corte: caixa" and vista.corte.isChecked()     # PLA-40: o grupo mostra o corte
    # caixa do edifício em x: de 0,0 (laje e trecho 1 da viga) a 5,0 (laje), largura 5,0, folga 5 % = 0,25;
    # em y: de −0,07 (face da viga) a 4,0 (laje), largura 4,07, folga 0,2035
    assert vista.cena.corte.minimo[0] == pytest.approx(-0.25) and vista.cena.corte.maximo[0] == pytest.approx(5.25)
    assert vista.cena.corte.minimo[1] == pytest.approx(-0.07 - 0.2035)
    assert vista.cena.corte.maximo[1] == pytest.approx(4.0 + 0.2035)
    vista.caixa_corte.setChecked(False)
    assert vista.cena.corte is None
    vista.caixa_corte.setChecked(True)
    vista.carregar(_edificio())                                      # outro edifício: o corte sai
    assert vista.cena.corte is None and not vista.caixa_corte.isChecked()
    vista.fechar()


def test_manipuladores_de_corte_movem_o_corte(qtbot):
    """Interator VTK fora da tela no lugar do da tela: o arraste vira um InteractionEvent do manipulador."""
    from estructo.cena3d import CaixaCorte, PlanoCorte
    from vtkmodules.vtkRenderingUI import vtkGenericRenderWindowInteractor
    vista = Vista3D()
    qtbot.addWidget(vista)
    e = _edificio()
    vista.carregar(e)
    vista.interator = vtkGenericRenderWindowInteractor()
    vista.interator.SetRenderWindow(vista.janela)
    vista.plano_corte.setChecked(True)
    assert vista._manipulador is None and vista.plano_aceso == 0      # 22/12/2026: o Z se arrasta direto (só o livre gira)
    vista.planos["Livre"].setChecked(True)
    w = vista._manipulador
    assert w is not None and w.GetEnabled()
    w.GetRepresentation().SetOrigin(1.0, 2.0, 4.5)
    w.InvokeEvent("InteractionEvent")
    assert isinstance(vista.cena.corte, PlanoCorte) and vista.cena.corte.ponto == pytest.approx((1.0, 2.0, 4.5))
    vista.caixa_corte.setChecked(True)                                 # troca: o manipulador do plano sai
    assert not w.GetEnabled()
    caixa = vista._manipulador
    rep = caixa.GetRepresentation()
    rep.PlaceWidget((0.0, 2.0, 0.0, 3.0, 0.0, 4.0))
    caixa.InvokeEvent("InteractionEvent")
    assert vista.cena.corte == CaixaCorte((0.0, 0.0, 0.0), (2.0, 3.0, 4.0))
    rep.PlaceWidget((0.0, 2.0, 0.0, 3.0, 1.0, 1.0))                   # caixa achatada: fica a última válida
    caixa.InvokeEvent("InteractionEvent")
    assert vista.cena.corte == CaixaCorte((0.0, 0.0, 0.0), (2.0, 3.0, 4.0))
    vista.interator = None                     # o genérico não tem Finalize; a janela fora da tela é finalizada
    vista.fechar()
    assert not caixa.GetEnabled() and vista._manipulador is None


def test_vista_3d_em_janela_propria_segue_selecao_diferenca_e_fecha_com_o_projeto(qtbot):
    janela, e = _janela_com_edificio(qtbot)
    vista = janela.vista_principal.vista3d
    pilar = e.pilares[0]
    janela.selecionar_na_arvore(("pilar", e.id, pilar.id))
    vista.em_janela.click()
    (propria,) = janela.janelas_3d
    assert propria.isWindow() and propria.vista.cena.edificio is e and not propria.vista.acao_em_janela.isVisible()
    assert propria.vista.cena.selecao == {pilar.id}
    viga = sorted(e.pavimentos, key=lambda p: p.cota)[1].vigas[0]
    propria.vista.elementoClicado.emit(viga.id, False)                 # clique na janela própria
    assert vista.cena.selecao == {viga.id} and _selecionados_na_arvore(janela) == ["viga"]
    antes = len(propria.vista.cena.prismas())
    tipo = sorted(e.pavimentos, key=lambda p: p.cota)[1]
    assert janela._executar_dominio(cm.criar(e, Viga("V9", b=0.14, h=0.4, pontos=[(0.0, 1.0), (4.0, 1.0)]),
                                             pavimento_id=tipo.id))
    assert len(propria.vista.cena.prismas()) == antes + 2
    # cor só nesta janela
    propria.vista.selecionar([viga.id])
    propria.vista.definir_cor_selecao((0.0, 0.5, 1.0))
    assert propria.vista.cena.cores == {viga.id: (0.0, 0.5, 1.0)} and vista.cena.cores == {}
    propria.vista.limpar_cores()
    assert propria.vista.cena.cores == {}
    janela.definir_projeto(None)                                       # o edifício saiu: a janela fecha
    assert janela.janelas_3d == [] and propria.vista.fechada
    vista.fechar()


def test_estilos_de_visualizacao_tipo_todos_selecionados_e_corte(qtbot, monkeypatch):
    """VIS-06/VIS-07: a caixa Estilos põe o estilo por tipo e o da seção no projeto (pilha das configurações, sem
    Ctrl+Z do modelo e sem mudar a revisão) e em todas as vistas; a cor e a transparência dos selecionados ficam só
    na vista que abriu a caixa. Transparência de 50 % = opacidade 0,5; 30 % em todos = 0,7."""
    from estructo_ui.janelas.estilos_3d import JanelaEstilos3D
    janela, e = _janela_com_edificio(qtbot)
    vista = janela.vista_principal.vista3d
    pilar = e.pilares[0].id
    janela.selecionar_na_arvore(("pilar", e.id, pilar))
    assert vista.cena.selecao == {pilar}
    revisao = janela.projeto.revisao

    caixa = JanelaEstilos3D(janela.projeto.estilo_3d, vista, janela)
    qtbot.addWidget(caixa)
    assert caixa.caixa_selecao.isEnabled()
    caixa.transp_selecao.setValue(50)
    caixa.aplicar_transparencia_selecao()
    assert vista.cena.transparentes == {pilar} and vista.cena.opacidade(pilar) == pytest.approx(0.5)
    caixa.cor_selecao.definir((0.0, 1.0, 0.0))
    caixa.aplicar_cor_selecao()
    assert vista.cena.cores == {pilar: (0.0, 1.0, 0.0)}
    caixa.cor_todos.definir((0.0, 0.0, 1.0))
    caixa.transp_todos.setValue(30)
    caixa.aplicar_a_todos()
    assert all(caixa.estilo.cor(t) == (0.0, 0.0, 1.0) for t in ("Pilar", "Viga", "Laje"))
    assert all(caixa.estilo.opacidade(t) == pytest.approx(0.7) for t in ("Pilar", "Viga", "Laje"))
    caixa.hachura.setCurrentText("Concreto")
    caixa.espacamento.setValue(10.0)
    assert caixa.estilo.corte.hachura == "Concreto" and caixa.estilo.corte.espacamento == pytest.approx(0.10)
    assert not caixa.previa.pixmap().isNull()
    caixa._ok()
    assert caixa.result() == 1
    estilo = caixa.estilo

    # pela janela principal: a caixa devolve o estilo e ele entra no projeto e nas vistas
    monkeypatch.setattr(JanelaEstilos3D, "exec", lambda self: (setattr(self, "estilo", estilo), 1)[1])
    desfazer_antes = janela.pilha_desfazer.count()
    janela.editar_estilos_3d(vista)
    assert janela.projeto.estilo_3d == estilo and janela.projeto.estilo_3d is not estilo
    assert janela.pilha_configuracoes.count() == 1 and janela.pilha_desfazer.count() == desfazer_antes
    assert janela.projeto.revisao == revisao
    assert vista.renderer.estilo.cor("Laje") == (0.0, 0.0, 1.0)
    assert vista.cena.cores == {pilar: (0.0, 1.0, 0.0)}           # o da seleção continua, só nesta vista
    propria = janela.abrir_vista3d_em_janela()
    qtbot.addWidget(propria)
    assert propria.vista.renderer.estilo.corte.hachura == "Concreto" and propria.vista.cena.cores == {}
    janela.pilha_configuracoes.undo()
    assert janela.projeto.estilo_3d == type(estilo)()
    assert vista.renderer.estilo.corte.hachura == "Diagonal"
    # quem fecha a janela é o qtbot: ela se apaga ao fechar (WA_DeleteOnClose) e, fechada aqui, o qtbot às vezes a
    # encontrava já apagada («already deleted» no pré-teste do #1959)


# --- VIS-08: órbita com Z sempre vertical (pedido de 09/11/2026) ---------------------------------------------------
def _camera(pos, alvo=(0.0, 0.0, 0.0), cima=(0.0, 0.0, 1.0)):
    from vtkmodules.vtkRenderingCore import vtkCamera
    c = vtkCamera()
    c.SetFocalPoint(*alvo)
    c.SetPosition(*pos)
    c.SetViewUp(*cima)
    return c


def test_orbita_gira_em_torno_do_z_sem_rolar():
    from estructo_ui.vista3d.widget import orbitar_turntable
    # cálculo manual: câmera em (10;0;0) olhando a origem; 90° de azimute anti-horário a leva para (0;10;0)
    c = _camera((10.0, 0.0, 0.0))
    orbitar_turntable(c, 90.0, 0.0)
    assert c.GetPosition() == pytest.approx((0.0, 10.0, 0.0), abs=1e-9)
    assert c.GetViewUp() == pytest.approx((0.0, 0.0, 1.0), abs=1e-9)
    # elevação de 30°: sobe no plano vertical, raio 10 → (0; 10·cos30; 10·sen30) = (0; 8,660; 5); "para cima" sem
    # componente lateral (x = 0): o prédio não inclina
    orbitar_turntable(c, 0.0, 30.0)
    assert c.GetPosition() == pytest.approx((0.0, 8.660254037844, 5.0), abs=1e-9)
    assert c.GetViewUp()[0] == pytest.approx(0.0, abs=1e-12)
    # muitas órbitas misturadas não acumulam rolagem: o "para cima" fica sempre no plano vertical da câmera
    for da, de in ((37.0, 12.0), (-81.0, -25.0), (140.0, 7.0), (-13.0, 3.0)):
        orbitar_turntable(c, da, de)
        p, u = c.GetPosition(), c.GetViewUp()
        assert p[0] * u[1] - p[1] * u[0] == pytest.approx(0.0, abs=1e-9)   # up ∥ plano vertical por p e o alvo
        assert u[2] > 0


def test_orbita_limita_a_elevacao_e_sai_do_topo_sem_pulo():
    import math
    from estructo_ui.vista3d.widget import ELEVACAO_MAXIMA, orbitar_turntable
    c = _camera((10.0, 0.0, 0.0))
    orbitar_turntable(c, 0.0, 200.0)                       # passaria do zênite: para em 89°
    assert math.degrees(math.asin(c.GetPosition()[2] / 10.0)) == pytest.approx(ELEVACAO_MAXIMA)
    # vista de Topo com o Y para cima na tela: o rumo sai do "para cima" (câmera atrás dele, no −Y)
    c = _camera((0.0, 0.0, 10.0), cima=(0.0, 1.0, 0.0))
    orbitar_turntable(c, 0.0, -10.0)                       # de 90° desce para 80°: fica no −Y, o norte segue para cima
    p = c.GetPosition()
    assert p[0] == pytest.approx(0.0, abs=1e-9) and p[1] < 0
    assert p[2] == pytest.approx(10.0 * math.sin(math.radians(80.0)))


def test_barra_3d_sem_botoes_das_vistas_do_eixo(qtbot):
    """PLA-44: as vistas vêm do eixo de orientação no canto; desde 10/11/2026 nem a Isométrica fica na barra (pedido do
    Eng. Rodrigo: sobra ao lado do botão Perspectiva/Ortogonal)."""
    from estructo_ui.vista3d.widget import ROTULOS_VISTAS
    assert ROTULOS_VISTAS == ()


def test_sem_botao_isometrica_na_barra(vista):
    from PySide6.QtWidgets import QToolButton
    assert "Isométrica" not in [b.text() for b in vista.barra.findChildren(QToolButton)]


def test_planos_de_corte_pre_definidos(vista):
    """Pedido de 10/11/2026: planos em X, Y, Z e livre. Oráculo: o meio da caixa do que aparece; X e Y verticais com a
    normal no eixo; livre com a normal (1; 1; −1)/√3; um plano exclui o outro e a caixa; desligar tira o corte."""
    import math

    from estructo.cena3d import PlanoCorte
    vista.carregar(_edificio())
    caixa = vista._caixa_mostrada()
    meio = ((caixa[0] + caixa[3]) / 2, (caixa[1] + caixa[4]) / 2, (caixa[2] + caixa[5]) / 2)
    vista.planos["X"].setChecked(True)
    assert isinstance(vista.cena.corte, PlanoCorte) and vista.cena.corte.normal == (-1.0, 0.0, 0.0)   # a isométrica (1; −1; 1) vê o corte
    assert vista.cena.corte.ponto == pytest.approx(meio) and vista.corte.text() == "Corte: plano X"
    vista.planos["Y"].setChecked(True)
    assert not vista.planos["X"].isChecked() and vista.cena.corte.normal == (0.0, 1.0, 0.0)
    vista.planos["Livre"].setChecked(True)
    r = 1 / math.sqrt(3)
    assert vista.cena.corte.normal == pytest.approx((r, r, -r)) and vista.plano_ligado() == "Livre"
    vista.caixa_corte.setChecked(True)
    assert vista.plano_ligado() is None
    vista.planos["Z"].setChecked(True)
    assert vista.cena.corte.normal == (0.0, 0.0, -1.0) and not vista.caixa_corte.isChecked()
    vista.planos["Z"].setChecked(False)
    assert vista.cena.corte is None and vista.corte.text() == "Corte"


def test_plano_concluido_fica_so_a_tesoura_e_acende_de_novo(vista):
    """Pedido de 22/12/2026 (no lugar do contorno de 10/11/2026): concluído, só a tesoura na face; o clique nela
    acende o plano; Apagar com o plano aceso devolve o modelo inteiro."""
    from estructo.cena3d import PlanoCorte
    vista.carregar(_edificio())
    assert not vista.concluir_plano()                        # sem plano, nada a concluir
    vista.planos["X"].setChecked(True)
    assert vista.plano_aceso == 0 and len(vista._camada_planos._cena) == 2          # face âmbar e borda
    assert vista.concluir_plano() and vista.plano_concluido
    assert vista._camada_planos._cena == [] and len(vista._camada_planos.pontos) == 1
    assert isinstance(vista.cena.corte, PlanoCorte)          # o corte continua
    x, y = vista.pixel_do_ponto(vista.centro_do_icone_plano())
    vista.clicar(round(x), round(y))
    assert vista.icone_plano_escolhido and not vista.plano_concluido
    assert vista.excluir_plano()
    assert vista.cena.corte is None and not vista.plano_concluido and vista.plano_ligado() is None


def test_medicao_3d_distancia_perpendicular_ponto_angulo_inclinacao(vista):
    """Pedidos de 10/11/2026 (01h42–01h44). Oráculos à mão: face z = 3,24 (normal +z) sob o 2º clique de (1; 2; 0) →
    pé (1; 2; 3,24), 324 cm; num vértice, a distância inclinada; ponto único em cm; ângulo de 90°; rampa −23 %."""
    vista.carregar(_edificio())
    vista.modos_medicao["Distância"].setChecked(True)
    assert vista.modo_medicao == "Distância"
    assert vista.registrar_ponto_medicao((1.0, 2.0, 0.0)) is None
    m = vista.registrar_ponto_medicao((7.0, 9.0, 3.24), (0.0, 0.0, 1.0))
    assert m.perpendicular and m.pontos[1] == pytest.approx((1.0, 2.0, 3.24)) and m.texto() == "324,0 cm (perp.)"
    vista.registrar_ponto_medicao((0.0, 0.0, 0.0))
    m = vista.registrar_ponto_medicao((3.0, 4.0, 0.0), (0.0, 0.0, 1.0), vertice=True)
    assert not m.perpendicular and m.texto() == "500,0 cm"
    vista.modos_medicao["Ponto único"].setChecked(True)
    assert not vista.modos_medicao["Distância"].isChecked()
    assert vista.registrar_ponto_medicao((1.0, 2.0, 3.0)).texto() == "X 100,0 cm | Y 200,0 cm | Z 300,0 cm"
    vista.modos_medicao["Ângulo"].setChecked(True)
    for p in ((0.0, 0.0, 0.0), (1.0, 0.0, 0.0)):
        vista.registrar_ponto_medicao(p)
    assert vista.registrar_ponto_medicao((0.0, 1.0, 0.0)).texto() == "90,00°"
    vista.modos_medicao["Inclinação"].setChecked(True)
    vista.registrar_ponto_medicao((0.0, 0.0, 1.15))
    assert vista.registrar_ponto_medicao((3.0, 4.0, 0.0), vertice=True).texto().startswith("-23,0 %")
    assert len(vista.medicoes) == 5
    assert vista.atalho_esc_medicao.isEnabled()
    vista.atalho_esc_medicao.activated.emit()                          # Esc conclui
    assert vista.modo_medicao is None and len(vista.medicoes) == 5     # concluir não apaga
    assert not vista.atalho_esc_medicao.isEnabled()
    vista.limpar_medicoes()
    assert vista.medicoes == []


def test_medicao_3d_captura_j21(vista, monkeypatch):
    """J.21 (pedido de 11/11/2026 22h28). O pixel (x; y) cai na face cujo triângulo tem os vértices dados; a tela é a
    projeção (x; y; z) → (100·x; 100·y). Oráculos à mão:
    - vértice (0; 0; 0) até a face z = 3 (normal −Z, clicada longe do vértice): pé da perpendicular (0; 0; 3), 300 cm (perp.);
    - face de cima (1; 1; 0, normal +Z) até a face z = 2,5 levemente inclinada (normal (0; 0,1; −1)) clicada em
      (2; 2; 2,5): ao longo do Z, t = (0·1 + 0,1·1 − 1·2,5)/(−1) = 2,4 → (1; 1; 2,4), 240 cm (eixo Z);
    - com Shift: o próprio ponto clicado."""
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication
    vista.carregar(_edificio())
    # sem Shift na primeira parte: o estado do teclado do Qt é o do último evento de entrada, e um teste anterior no
    # mesmo processo que mandou uma tecla com Shift o deixava «apertado» (falha que dependia da ordem dos testes)
    monkeypatch.setattr(QApplication, "keyboardModifiers", staticmethod(lambda: Qt.KeyboardModifier.NoModifier))
    faces = {}
    monkeypatch.setattr(vista.renderer, "ponto_na_superficie", lambda x, y: faces.get((x, y)))
    monkeypatch.setattr(vista.renderer, "ponto_na_tela", lambda p: (100 * p[0], 100 * p[1]))
    tri_baixo = [(0.0, 0.0, 0.0), (5.0, 0.0, 0.0), (0.0, 5.0, 0.0)]
    faces[(3, 2)] = ((0.03, 0.02, 0.0), (0.0, 0.0, 1.0), tri_baixo)         # a 3,6 px do vértice (0; 0; 0)
    faces[(100, 100)] = ((1.0, 1.0, 0.0), (0.0, 0.0, 1.0), tri_baixo)       # meio da face de baixo
    faces[(300, 300)] = ((3.0, 3.0, 3.0), (0.0, 0.0, -1.0), [(0.0, 0.0, 3.0), (9.0, 0.0, 3.0), (0.0, 9.0, 3.0)])
    faces[(200, 200)] = ((2.0, 2.0, 2.5), (0.0, 0.1, -1.0), [(0.0, 0.0, 2.3), (9.0, 0.0, 2.3), (0.0, 9.0, 3.2)])
    vista.modos_medicao["Distância"].setChecked(True)
    vista.clicar(3, 2)                                                    # captura o vértice
    assert vista._pontos_medicao == [(0.0, 0.0, 0.0)] and vista._tipo_primeiro_ponto == "vertice"
    assert vista.previa_de_medicao(300, 300) == ((0.0, 0.0, 3.0), "perpendicular")
    vista.clicar(300, 300)
    m = vista.medicoes[-1]
    assert m.pontos[1] == pytest.approx((0.0, 0.0, 3.0)) and m.texto() == "300,0 cm (perp.)"
    vista.clicar(100, 100)                                                # face de baixo
    assert vista._tipo_primeiro_ponto == "face"
    ponto, como = vista.previa_de_medicao(200, 200)
    assert ponto == pytest.approx((1.0, 1.0, 2.4)) and como == "ortogonal Z"
    vista.clicar(200, 200)
    assert vista.medicoes[-1].texto() == "240,0 cm (eixo Z)"
    vista.clicar(100, 100)
    monkeypatch.setattr(QApplication, "keyboardModifiers", staticmethod(lambda: Qt.KeyboardModifier.ShiftModifier))
    assert vista.previa_de_medicao(200, 200) == ((2.0, 2.0, 2.5), "livre")
    vista.clicar(200, 200)
    assert vista.medicoes[-1].pontos[1] == pytest.approx((2.0, 2.0, 2.5)) and not vista.medicoes[-1].perpendicular
    vista.clicar(3, 2)                                                    # com Shift, sem o ímã do vértice
    assert vista._pontos_medicao == [(0.03, 0.02, 0.0)]
    vista.limpar_medicoes()
    assert vista.previa_de_medicao(7, 7) is None                          # vazio: sem prévia
    vista.definir_modo_medicao(None)
    assert vista.previa_de_medicao(100, 100) is None and vista._previa_medicao is None


def test_vista_escondida_nao_refaz_lotes_e_desenha_ao_aparecer(qtbot):
    """J.7 (latência do G05A): vista na tela atrás de outra aba (a Estrutura 3D com o modelador aberto) não refaz lotes
    nem desenha; ao aparecer, sai tudo em dia. MS.1 (11/12/2026): a diferença também fica guardada (nem o recorte da
    cena é refeito escondida) e é aplicada ao aparecer, ou antes, por quem pede a cena (`em_dia`)."""
    v = Vista3D()
    qtbot.addWidget(v)
    e = _edificio()
    v.carregar(e)
    v.desenhar_agora()                  # o quadro da carga sai antes
    v.na_tela = True                    # simula a vista com OpenGL na tela (o teste roda sem)
    assert v.escondida()                # nunca mostrada
    tipo = sorted(e.pavimentos, key=lambda p: p.cota)[1]
    dif = cm.criar(e, Viga("V2", b=0.14, h=0.4, pontos=[(0.0, 1.0), (4.0, 1.0)]), pavimento_id=tipo.id)
    cm.aplicar(e, dif)
    v.aplicar(dif)
    assert v._difs_escondida == [dif]                                              # guardada, nada refeito
    assert not v._quadro_pendente
    v.show()
    qtbot.waitExposed(v)
    assert not v.escondida()
    assert v._difs_escondida == []
    assert any(p.elemento_id == dif.criados[0].id for p in v.cena.prismas())        # a cena está em dia
    assert not any(lote.sujo for lote in v.renderer.lotes.values())
    v.na_tela = False
    v.fechar()
