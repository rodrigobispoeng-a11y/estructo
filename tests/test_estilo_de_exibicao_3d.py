"""Estilos de exibição do 3D (IU.EX1, pedidos do Eng. Rodrigo de 25/12/2026, como no Tekla). Item só de tela: os testes conferem o que
cada estilo mostra, o clique nele, as teclas e a vista salva."""
from __future__ import annotations

from dataclasses import replace
from types import SimpleNamespace

import numpy as np
import pytest
from test_macros_de_ligacao_met28 import fazer, galpao

from estructo.cena3d import Cena3D, PlanoCorte, RendererNulo
from estructo.estilo3d import EXIBICOES, OPACO, RAIO_X, SO_LIGACOES, TRANSPARENTE, WIREFRAME, pintura
from estructo.modelo import estado_vista as ev
from estructo.modelo import ligacoes_modelo as lgm
from estructo_ui.vista3d.widget import Vista3D
from tools.exemplo_3d import edificio_exemplo


@pytest.fixture
def vista(qtbot):
    v = Vista3D()
    qtbot.addWidget(v)
    v.carregar(edificio_exemplo())
    v.desenhar_agora()
    yield v
    v.fechar()


@pytest.fixture
def galpao_com_base(qtbot):
    g = galpao()
    fazer(g, lgm.BASE, g.p1)
    v = Vista3D()
    qtbot.addWidget(v)
    v.carregar(g.e)
    v.desenhar_agora()
    yield v
    v.fechar()


def _lote(v, tipo):
    return next(lote for chave, lote in v.renderer.lotes.items() if chave[1] == tipo)


def _faces(lote) -> float:
    return lote.solido.GetProperty().GetOpacity() if lote.solido.GetVisibility() else 0.0


def test_o_que_cada_estilo_mostra(vista):
    lote = _lote(vista, "Viga")
    solido = lote.solido
    for chave in (TRANSPARENTE, RAIO_X, WIREFRAME, SO_LIGACOES, OPACO):
        vista.definir_exibicao(chave)
        vista.desenhar_agora()
        assert (_faces(lote), lote.linhas.GetProperty().GetOpacity()) == pytest.approx(pintura(chave, "Viga"))
        assert lote.linhas.GetVisibility() and vista.acoes_exibicao[chave].isChecked()
    assert lote.solido is solido                            # nenhuma malha se refez


def test_no_opaco_a_imagem_volta_a_ser_a_mesma(vista):
    antes = _imagem(vista)
    vista.definir_exibicao(WIREFRAME)
    assert (_imagem(vista) != antes).any()
    vista.definir_exibicao(OPACO)
    assert (_imagem(vista) == antes).all()


def _imagem(vista):
    from vtkmodules.util.numpy_support import vtk_to_numpy
    from vtkmodules.vtkRenderingCore import vtkWindowToImageFilter
    vista.desenhar_agora()
    f = vtkWindowToImageFilter()
    f.SetInput(vista.janela)
    f.ReadFrontBufferOff()
    f.Update()
    return np.array(vtk_to_numpy(f.GetOutput().GetPointData().GetScalars()))


def test_raio_x_deixa_o_selecionado_opaco(vista):
    vista.definir_exibicao(RAIO_X)
    vista.selecionar([vista.cena.edificio.pilares[0].id])
    vista.desenhar_agora()
    assert _faces(vista.renderer.lote_selecao) == 1.0 and _faces(_lote(vista, "Pilar")) < 0.1


@pytest.mark.parametrize("estilo", list(EXIBICOES))
def test_clique_escolhe_em_todos_os_estilos(vista, estilo):
    r = vista.renderer
    alvo = vista.cena.por_elemento[vista.cena.edificio.pavimentos[-1].lajes[0].id][0]
    vista.vista_padrao("topo")
    vista.desenhar_agora()
    xs, ys = zip(*alvo.contorno)
    x, y = r.ponto_na_tela((sum(xs) / len(xs), sum(ys) / len(ys), alvo.z1))
    esperado = r.escolher(int(x), int(y))
    superficie = r.ponto_na_superficie(int(x), int(y))
    vista.definir_exibicao(estilo)
    assert esperado and r.escolher(int(x), int(y)) == esperado
    assert r.ponto_na_superficie(int(x), int(y))[0] == pytest.approx(superficie[0])
    assert _lote(vista, "Laje").solido.GetVisibility() == (estilo != WIREFRAME)


def test_so_ligacoes_opacas_e_escolhidas_atraves_do_perfil(galpao_com_base):
    v = galpao_com_base
    v.definir_exibicao(SO_LIGACOES)
    v.desenhar_agora()
    assert _faces(_lote(v, "Chapa metálica")) == _faces(_lote(v, "Parafusos")) == 1.0
    assert _faces(_lote(v, "Pilar")) == _faces(_lote(v, "Barra metálica")) == pytest.approx(0.08)
    # por cima, a alma do pilar esconde o centro da chapa de base: o clique tem de achá-la através dela
    chapa = v.cena.edificio.chapas_metalicas[0]
    v.vista_padrao("topo")
    v.cena.camera = replace(v.cena.camera, alvo=(0.0, 0.0, 0.0), posicao=(0.0, 0.0, 30.0), ortogonal=True, escala_ortogonal=0.6)
    v.renderer.definir_camera(v.cena.camera)
    v.desenhar_agora()
    x, y = v.renderer.ponto_na_tela(chapa.ponto(0.0, 0.0, 0.0))
    v.definir_exibicao(OPACO)
    assert v.renderer.escolher(int(x), int(y)) != chapa.id
    v.definir_exibicao(SO_LIGACOES)
    assert v.renderer.escolher(int(x), int(y)) == chapa.id


def test_ifc_acompanha_o_estilo_e_continua_clicavel(vista):
    from estructo.modelo.modelos_ifc import ModeloIFC
    from estructo_ui.vista3d.modelos_ifc import CamadaIFC
    z = vista.cena.caixa(vista.cena.mostrados())[5] + 1.0
    malha = SimpleNamespace(vertices=np.array([(0, 0, z), (9, 0, z), (0, 9, z)], float), triangulos=np.array([(0, 1, 2)]),
                            cor=(0.5, 0.5, 0.5))
    modelo = ModeloIFC(nome="arq", caminho="arq.ifc")
    camada = CamadaIFC(vista.renderer)
    camada.definir([(modelo, [malha])])
    vista.vista_padrao("topo")
    vista.desenhar_agora()
    x, y = map(int, vista.renderer.ponto_na_tela((2.0, 2.0, z)))
    assert camada.escolher(x, y)[:2] == (modelo.id, 0)
    camada.definir_exibicao(WIREFRAME)
    faces, arestas = camada.atores[modelo.id]
    assert not faces.GetVisibility() and arestas.GetVisibility()
    assert camada.escolher(x, y)[:2] == (modelo.id, 0) and not faces.GetVisibility()
    camada.definir_exibicao(RAIO_X)
    assert faces.GetProperty().GetOpacity() == pytest.approx(0.07 * modelo.opacidade)


def test_peca_de_aco_se_desenha_uma_vez_so(galpao_com_base):
    """Recortada em planta nos encontros, cada pedaço repetia a malha inteira: a barra inclinada saía escura no raio X."""
    v = galpao_com_base
    for tipo in ("Barra metálica", "Chapa metálica", "Parafusos"):
        todos = [p for lista in v.cena.por_elemento.values() for p in lista if p.tipo == tipo]
        assert todos and sorted(p.id for p in v.cena.exibidos.values() if p.tipo == tipo) == sorted(p.id for p in todos)
    assert _lote(v, "Barra metálica").linhas.GetProperty().GetOpacity() == 1.0
    v.definir_exibicao(RAIO_X)
    for lote in v.renderer.lotes.values():
        lote.sujo = True
    v.desenhar_agora()
    assert _lote(v, "Barra metálica").linhas.GetProperty().GetOpacity() == pytest.approx(0.30)


def test_corte_so_enche_o_que_esta_opaco(vista):
    x0, y0, z0, x1, y1, z1 = vista.cena.caixa(vista.cena.mostrados())
    vista.cena.cortar(PlanoCorte(((x0 + x1) / 2, 0.0, 0.0), (1.0, 0.0, 0.0)))
    vista.desenhar_agora()
    assert vista.renderer.lotes_corte
    vista.definir_exibicao(TRANSPARENTE)
    vista.desenhar_agora()
    assert not vista.renderer.lotes_corte
    vista.definir_exibicao(OPACO)
    vista.desenhar_agora()
    assert vista.renderer.lotes_corte


def test_elemento_lancado_depois_nasce_no_estilo(vista):
    vista.definir_exibicao(WIREFRAME)
    lote = _lote(vista, "Pilar")
    lote.sujo = True
    vista.desenhar_agora()
    assert _faces(_lote(vista, "Pilar")) == 0.0


def test_vista_salva_guarda_o_estilo(vista):
    vista.definir_exibicao(RAIO_X)
    estado = vista.estado_3d()
    assert estado["exibicao"] == RAIO_X and ev.validar_estado(estado) == []
    vista.definir_exibicao(OPACO)
    vista.aplicar_estado_3d(estado)
    assert vista.cena.exibicao == RAIO_X
    antigo = {k: v for k, v in estado.items() if k != "exibicao"}       # vista salva antes de 25/12/2026
    vista.aplicar_estado_3d(antigo)
    assert vista.cena.exibicao == OPACO
    assert ev.validar_estado({"exibicao": "neon"})
    with pytest.raises(ValueError):
        Cena3D(RendererNulo()).definir_exibicao("neon")


def test_teclas_na_janela_do_3d(qtbot):
    from PySide6.QtCore import Qt
    from estructo_ui.vista3d.janela import JanelaVista3D
    j = JanelaVista3D(edificio_exemplo())
    qtbot.addWidget(j)
    teclas = [a.key().toString() for a in j.atalhos_exibicao.values()]
    assert teclas == [f"Shift+F{n}" for n in range(1, 6)]
    j.show()
    j.activateWindow()
    qtbot.waitUntil(j.isActiveWindow)
    qtbot.keyClick(j, Qt.Key.Key_F4, Qt.KeyboardModifier.ShiftModifier)
    assert j.vista.cena.exibicao == WIREFRAME
    j.reinicializar()
    assert j.vista.cena.exibicao == OPACO
    j.definir_atalhos_da_exibicao({**{k: "" for k in EXIBICOES}, RAIO_X: "Ctrl+Shift+X"})
    assert "Ctrl+Shift+X" in j.vista.acoes_exibicao[RAIO_X].text()
