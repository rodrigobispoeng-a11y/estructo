"""Revisão do 3D linha a linha (26/12/2026): um modo de cada vez na vista 3D, o corte que era de outro edifício, as letras
do VTK e o marcador da consistência escondido.

Oráculo: as regras escritas nas dicas da própria tela (um modo de cada vez; Esc cancela; o corte é do edifício mostrado) e,
no marcador, a posição dele em relação à câmera e ao modelo, à mão."""
from __future__ import annotations

import os

import pytest

pytest.importorskip("PySide6")
pytest.importorskip("vtkmodules")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from tests.test_cena3d import _edificio  # noqa: E402


@pytest.fixture()
def vista(qtbot):
    from estructo_ui.vista3d.widget import Vista3D
    v = Vista3D()
    qtbot.addWidget(v)
    v.carregar(_edificio())
    yield v
    v.fechar()


LIGAR = {"medicao": lambda v: v.definir_modo_medicao("Distância"),
         "volumetria": lambda v: v.iniciar_volumetria("Caixa"),
         "face": lambda v: v.definir_corte_pela_face(True),
         "caixa": lambda v: v.iniciar_caixa_livre(),
         "marcacao": lambda v: v.definir_modo_marcacao("Nuvem")}


def _ligados(v) -> set[str]:
    return {nome for nome, ligado in (("medicao", v.modo_medicao is not None), ("volumetria", v.modo_volumetria is not None),
                                      ("face", v.corte_pela_face), ("caixa", v._pontos_caixa is not None),
                                      ("marcacao", v.modo_marcacao is not None)) if ligado}


@pytest.mark.parametrize("antes", sorted(LIGAR))
@pytest.mark.parametrize("depois", sorted(LIGAR))
def test_um_modo_de_cada_vez(vista, antes, depois):
    LIGAR[antes](vista)
    LIGAR[depois](vista)
    assert _ligados(vista) == {depois}
    # dois atalhos de Esc ligados = tecla ambígua: o Qt não dispara nenhum
    assert sum(a.isEnabled() for a in (vista.atalho_esc_caixa, vista.atalho_esc_medicao, vista.atalho_esc_volumetria)) <= 1


@pytest.mark.parametrize("direcao", ["X", "Z", "face"])
def test_o_corte_nao_passa_para_outro_edificio(vista, direcao):
    from estructo.cena3d import PlanoCorte
    if direcao == "face":
        vista.definir_planos([PlanoCorte((0.0, 0.0, 1.0), (0.0, 0.0, -1.0))], 0)
    else:
        vista.planos[direcao].setChecked(True)
    assert vista.cena.corte is not None
    vista.carregar(_edificio())
    assert vista.planos_da_vista == [] and vista.cena.corte is None
    assert vista.renderer.corte is None and vista._manipulador is None


def test_o_corte_fica_no_mesmo_edificio(vista):
    vista.planos["X"].setChecked(True)
    corte = vista.cena.corte
    vista.carregar(vista.cena.edificio)
    assert vista.cena.corte == corte and vista.planos_da_vista


def test_marcador_atras_do_modelo_ou_da_camera_nao_pega_o_clique(vista):
    from estructo.modelo.consistencia_planta import Marcador
    vista.resize(600, 400)
    vista.desenhar()
    x0, y0, z0, x1, y1, z1 = vista.cena.caixa()
    cam = vista.renderer.ren.GetActiveCamera()
    olho, d = cam.GetPosition(), cam.GetDirectionOfProjection()
    laje = next(p for p in vista.cena.prismas() if p.tipo == "Laje")
    cx, cy = (laje.caixa[0] + laje.caixa[3]) / 2, (laje.caixa[1] + laje.caixa[4]) / 2
    em_cima = (cx, cy, laje.caixa[5] + 0.02)
    t = 6.0                                             # 6 m além da laje, na mesma linha de vista
    raio = [em_cima[i] - olho[i] for i in range(3)]
    n = sum(c * c for c in raio) ** 0.5
    atras = tuple(em_cima[i] + raio[i] / n * t for i in range(3))
    pelas_costas = tuple(olho[i] - d[i] * 5.0 for i in range(3))
    m = Marcador("C-01", "erro", "teste", None, (cx, cy), ("X1",))
    for ponto, acha in ((em_cima, True), (atras, False), (pelas_costas, False)):
        vista.marcadores = [(m, ponto)]
        px, py = vista.pixel_do_ponto(ponto)
        assert (vista.marcador_no_pixel(round(px), round(py)) is m) is acha, ponto
    vista.marcadores = []


def test_percurso_desmarca_a_projecao_ortogonal(vista):
    vista.ortogonal.setChecked(True)
    vista.entrar_navegacao("percurso")
    assert not vista.ortogonal.isChecked() and not vista.renderer.ren.GetActiveCamera().GetParallelProjection()


def test_fechar_para_os_relogios(vista):
    vista.definir_giro_continuo(True)
    vista._tempo_percurso().start()
    vista.fechar()
    assert not vista._tempo_giro().isActive() and not vista._tempo_percurso().isActive()


def test_letras_do_vtk_nao_mudam_o_desenho(vista):
    """w deixava tudo em arame, s em sólido e 3 ligava o estéreo; a tela não tem botão para voltar."""
    from vtkmodules.vtkRenderingCore import vtkRenderWindowInteractor
    vista.desenhar()
    interator = vtkRenderWindowInteractor()
    interator.SetRenderWindow(vista.janela)
    vista.interator = interator
    try:
        vista._configurar_interacao()
        atores = list(vista.renderer.ren.GetActors())
        antes = [a.GetProperty().GetRepresentation() for a in atores]
        for letra in "w3sfrpeq":
            interator.SetKeyEventInformation(0, 0, letra, 0, letra)
            interator.InvokeEvent("KeyPressEvent")
            interator.InvokeEvent("CharEvent")
            assert [a.GetProperty().GetRepresentation() for a in atores] == antes, letra
            assert not vista.janela.GetStereoRender(), letra
    finally:
        vista.interator = None
        vista.janela.SetInteractor(None)               # o interator do teste sai antes da janela do VTK
        interator.SetRenderWindow(None)


def test_caixa_do_menu_nao_entra_na_lista_depois_da_nova_cancelada(qtbot):
    from estructo_ui.vista3d.janela import JanelaVista3D
    e = _edificio()
    janela = JanelaVista3D(e)
    qtbot.addWidget(janela)
    janela.nova_caixa_livre()
    janela.vista.cancelar_caixa_livre()
    janela.vista.caixa_livre.trigger()
    janela.vista.registrar_canto_caixa((0.0, 0.0, 0.0))
    assert janela.vista.registrar_canto_caixa((3.0, 3.0, 0.0))
    assert janela.caixas_corte == []
    janela.nova_caixa_livre()
    janela.vista.registrar_canto_caixa((0.0, 0.0, 0.0))
    janela.vista.registrar_canto_caixa((3.0, 3.0, 0.0))
    assert len(janela.caixas_corte) == 1
    janela.close()
