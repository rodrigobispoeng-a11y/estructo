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
    vista.botoes["topo"].click()
    cam = vista.renderer.camera()
    assert cam.ortogonal and vista.ortogonal.isChecked()
    assert cam.posicao[2] > cam.alvo[2]
    vista.ortogonal.setChecked(False)
    assert not vista.renderer.camera().ortogonal
    vista.botoes["iso"].click()
    assert not vista.renderer.camera().ortogonal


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
    janela._aplicar_propriedades({"b": 2 * b0})
    assert viga.b == pytest.approx(2 * b0)
    assert _area_viga(vista, viga) == pytest.approx(2 * a0)
    janela.pilha_desfazer.undo()
    assert _area_viga(vista, viga) == pytest.approx(a0)
    janela.pilha_desfazer.redo()
    assert _area_viga(vista, viga) == pytest.approx(2 * a0)
    vista.fechar()


def test_configuracao_que_muda_cota_remonta_o_3d_sem_mexer_na_camera(qtbot):
    """Oráculo: subir a cota de uma planta em 1 m sobe o topo da viga dela em 1 m."""
    from estructo_ui.desfazer import AlterarValor
    janela, e = _janela_com_edificio(qtbot)
    vista = janela.vista_principal.vista3d
    tipo = sorted(e.pavimentos, key=lambda p: p.cota)[-1]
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
