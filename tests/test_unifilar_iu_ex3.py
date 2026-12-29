"""IU.EX3: as barras de aço em unifilar, no 3D e nas vistas de trabalho (pedido do Eng. Rodrigo de 29/12/2026). Item só de tela: as linhas
esperadas são as pontas lançadas no galpão do teste, e as cores, as dos layers."""
from __future__ import annotations

import numpy as np
import pytest
from PySide6.QtCore import QSettings
from test_macros_de_ligacao_met28 import fazer, galpao
from vtkmodules.util.numpy_support import vtk_to_numpy

from estructo.aplicacoes import unifilar as un
from estructo.estilo3d import OPACO, UNIFILAR
from estructo.modelo import comandos as cm
from estructo.modelo import layers_modelo as lm
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import nos_metalicos as nm
from estructo_ui.vista3d.widget import Vista3D
from tools.exemplo_3d import edificio_exemplo


@pytest.fixture
def g():
    g = galpao()
    fazer(g, lgm.BASE, g.p1)
    return g


@pytest.fixture
def vista(g, qtbot):
    v = Vista3D()
    qtbot.addWidget(v)
    v.carregar(g.e)
    v.desenhar_agora()
    yield v
    v.fechar()


def _imagem(v):
    from vtkmodules.vtkRenderingCore import vtkWindowToImageFilter
    v.desenhar_agora()
    f = vtkWindowToImageFilter()
    f.SetInput(v.janela)
    f.ReadFrontBufferOff()
    f.Update()
    return np.array(vtk_to_numpy(f.GetOutput().GetPointData().GetScalars()))


def _cor(v, ident):
    lote = v.renderer.lote_unifilar
    k = next(i for i, dono in enumerate(lote.celulas) if lote.elementos[dono] == ident)
    return tuple(vtk_to_numpy(lote.solido.GetMapper().GetInput().GetCellData().GetScalars())[k][:3].tolist())


def _corpos(v) -> set[str]:
    return {i for lote in v.renderer.lotes.values() if lote.solido is not None and lote.solido.GetVisibility() for i in lote.elementos}


def test_a_linha_e_a_lancada_com_os_nos_e_os_apoios(g):
    from estructo.cena3d import Cena3D, RendererNulo
    cena = Cena3D(RendererNulo())
    cena.carregar(g.e)
    u = cena.unifilar()
    linhas = {s.elemento_id: linha for s, linha in u.linhas}
    assert linhas[g.d1.id] == ((0.0, 0.0, 0.3), (6.0, 0.0, 3.6)) and linhas[g.vc.id] == ((12.0, 0.0, 6.3), (12.0, 5.0, 6.8))
    assert u.ids == {i for i, layer in lm.do_aco(g.e).items() if layer not in ("chapas", "parafusos")}
    assert any(q == pytest.approx((6.0, 0.0, 3.6)) for q, _ids in u.nos)
    assert {vinculo for _q, vinculo, _ids in u.apoios} == {nm.ENGASTADO} and len(u.apoios) >= len(g.e.pilares)
    assert un.do_edificio(edificio_exemplo(), {}) == un.Unifilar()              # sem aço, nada muda


def test_so_as_barras_perdem_o_corpo_e_ficam_na_cor_do_layer(vista, g):
    antes, inteira = _corpos(vista), _imagem(vista)
    vista.definir_exibicao(UNIFILAR)
    vista.desenhar_agora()
    em_linha = vista.renderer._em_linha
    assert _corpos(vista) == antes - em_linha and {c.id for c in g.e.chapas_metalicas} <= _corpos(vista)
    for ident in (g.d1.id, g.p1.id, g.v1.id):
        assert _cor(vista, ident) == pytest.approx([255 * c for c in lm.cores_do_aco(g.e)[ident]], abs=1)
    assert vista.renderer.lote_unifilar.linhas.GetVisibility()                    # os nós e os apoios
    vista.definir_exibicao(OPACO)
    assert (_imagem(vista) == inteira).all()
    assert _corpos(vista) == antes and vista.renderer.lote_unifilar.solido is None
    vista.definir_exibicao(UNIFILAR)                                            # e liga de novo, com o modelo igual
    vista.desenhar_agora()
    assert vista.renderer.lote_unifilar.solido is not None


def test_clique_selecao_e_ocultar_valem_na_linha(vista, g):
    vista.definir_exibicao(UNIFILAR)
    vista.desenhar_agora()
    r = vista.renderer
    x, y = r.ponto_na_tela((12.0, 1.7, 6.3 + 0.1 * 1.7))
    assert r.escolher(int(x), int(y)) == g.vc.id
    vista.selecionar([g.vc.id])
    vista.desenhar_agora()
    assert r.lote_unifilar.halo is not None and r.lote_selecao.solido is None
    vista.selecionar([])
    r.definir_preselecao(g.vc.id)
    assert r.lote_unifilar.brilho is not None and r.lote_preselecao.solido is None
    r.definir_preselecao(None)
    vista.cena.ocultar([g.vc.id])
    vista.desenhar_agora()
    assert r.lote_unifilar.halo is None and g.vc.id not in r.lote_unifilar.elementos
    assert r.escolher(int(x), int(y)) != g.vc.id


def test_a_barra_que_muda_leva_a_linha(vista, g):
    vista.definir_exibicao(UNIFILAR)
    vista.desenhar_agora()
    d = cm.apagar(g.e, [g.d1.id])
    g.h.executar(d)
    vista.aplicar(d)
    vista.desenhar_agora()
    assert g.d1.id not in vista.renderer.lote_unifilar.elementos and g.d1.id not in vista.renderer._em_linha


@pytest.mark.parametrize("em_3d", [False, True])
def test_vista_de_trabalho_em_unifilar(g, qtbot, tmp_path, em_3d):
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal(QSettings(str(tmp_path / "c.ini"), QSettings.Format.IniFormat))
    qtbot.addWidget(j)
    j.definir_projeto(g.projeto)
    v = j.abrir_vista_de_trabalho()
    v.resize(1300, 800)
    if em_3d:
        v.abrir_3d()
        v.quadro_3d.grab()
        v.quadro_3d._ajustar = False
        v.quadro_3d.camera.escala, v.quadro_3d.camera.alvo = 90.0, (3.0, 0.0, 2.0)
    cheia = v.quadro.grab().toImage()
    v.acao_unifilar.trigger()
    linha = v.quadro.grab().toImage()
    assert linha != cheia
    v.acao_unifilar.trigger()
    assert v.quadro.grab().toImage() == cheia
    v.acao_unifilar.trigger()
    v.close()
    outra = j.abrir_vista_de_trabalho()                                         # a escolha vale na próxima vez
    assert outra.acao_unifilar.isChecked() and outra.quadro_plano.unifilar and outra.quadro_3d.unifilar


def _sem_perfil(g, pilar, pavimentos):
    from dataclasses import replace
    pilar.lances = [replace(lc, perfil="") if lc.pavimento_id in pavimentos else lc for lc in pilar.lances]


def test_o_corte_vale_no_realce_da_linha(vista, g):
    from estructo.cena3d import PlanoCorte
    vista.definir_exibicao(UNIFILAR)
    vista.selecionar([g.vc.id])
    vista.desenhar_agora()
    planos = (lambda ator: ator.GetMapper().GetClippingPlanes().GetNumberOfItems() if ator.GetMapper().GetClippingPlanes() else 0)
    lote = vista.renderer.lote_unifilar
    for corte, n in ((PlanoCorte((0.0, 2.0, 0.0), (0.0, -1.0, 0.0)), 1), (None, 0)):
        vista.cena.cortar(corte)
        vista.desenhar_agora()
        assert planos(lote.solido) == planos(lote.halo) == n


def test_o_lance_de_concreto_do_pilar_misto_fica_com_o_corpo(g, qtbot):
    pilar = next(p for p in g.e.pilares if p.id == g.p1.id)
    _sem_perfil(g, pilar, {pilar.lances[0].pavimento_id})
    v = Vista3D()
    qtbot.addWidget(v)
    v.carregar(g.e)
    corpos = v.cena.por_elemento[pilar.id]
    v.definir_exibicao(UNIFILAR)
    v.desenhar_agora()
    a_vista = {i for lote in v.renderer.lotes.values() for i in (p.id for p in v.renderer._desenhados(lote))}
    de_concreto = {s.id for s in corpos if not getattr(s, "perfil", "")}
    assert de_concreto and len(de_concreto) < len(corpos) and {s.id for s in corpos} & a_vista == de_concreto
    assert sum(s.elemento_id == pilar.id for s, _linha in v.cena.unifilar().linhas) == len(corpos) - len(de_concreto)
    v.fechar()


def test_mudar_so_o_vinculo_do_no_troca_o_apoio(vista, g):
    vista.definir_exibicao(UNIFILAR)
    vista.desenhar_agora()
    antes = vista.renderer._unifilar
    d = nm.definir(g.e, [antes.apoios[0][0]], vinculo=nm.ARTICULADO)
    g.h.executar(d)
    vista.aplicar(d)
    vista.desenhar_agora()
    assert nm.ARTICULADO in {vinculo for _q, vinculo, _ids in vista.renderer._unifilar.apoios}


@pytest.mark.parametrize("em_3d", [False, True])
def test_sem_aco_a_vista_de_trabalho_nao_muda(g, qtbot, tmp_path, em_3d):
    from estructo_ui.janela_principal import JanelaPrincipal
    d = cm.apagar(g.e, [b.id for b in g.e.barras_metalicas])
    g.h.executar(d)
    for p in g.e.pilares:
        _sem_perfil(g, p, {lc.pavimento_id for lc in p.lances})
    for pav in g.e.pavimentos:
        for x in pav.vigas:
            x.perfil = ""
    j = JanelaPrincipal(QSettings(str(tmp_path / "c.ini"), QSettings.Format.IniFormat))
    qtbot.addWidget(j)
    j.definir_projeto(g.projeto)
    v = j.abrir_vista_de_trabalho()
    v.resize(1300, 800)
    if em_3d:
        v.abrir_3d()
        v.quadro_3d.mostrar_cargas = False
    cheia = v.quadro.grab().toImage()
    v.acao_unifilar.trigger()
    assert v.quadro.grab().toImage() == cheia
