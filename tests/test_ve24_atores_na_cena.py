"""VE.24 (22/12/2026): na troca de combinação, os atores dos diagramas ficam na cena e recebem os pontos e as cores
novos (o VTK não refaz os índices das células nem os buffers da placa), e os pontos vão à placa sem o VTK varrer a faixa
deles. Oráculo: uma janela que nunca aproveita nada (cada troca com atores novos, o código de antes): mesmos pontos,
células, cores, opacidade e ordem na cena."""
import numpy as np
import pytest

from estructo_ui.janelas import visualizador_esforcos as vz
from test_ve18_troca_combinacao import _arr
from test_ve_visualizador_rapido import grelha  # noqa: F401  (fixture)


@pytest.fixture
def abrir(grelha):  # noqa: F811
    from estructo.analitico import vista as va
    from test_global_rapido_pg23 import _caso_duas_plantas
    proj, ed = _caso_duas_plantas()
    chave = next(c for _r, c in va.modelos_do_edificio(ed) if c and not va.chave_da_grelha(c)[1])
    abertas = []

    def fazer():
        j = vz.VisualizadorEsforcos(proj, ed, chave, "My", resolver=lambda *_a: grelha, em_segundo_plano=False)
        abertas.append(j)
        return j
    yield fazer
    for j in abertas:
        j.close()


def _na_cena(j):
    props = j.vista.renderer.ren.GetViewProps()
    return [props.GetItemAsObject(i) for i in range(props.GetNumberOfItems())]


def _retrato(j):
    """As camadas dos diagramas na ordem da cena, com tudo o que vai à placa."""
    de = {id(a): c for c, lista in j._atores.items() for a in lista}
    saida = []
    for a in _na_cena(j):
        camada = de.get(id(a))
        dados = {}
        if camada in vz.CAMADAS_REAPROVEITADAS:
            p = a.GetMapper().GetInput()
            dados = {"pontos": _arr(p.GetPoints().GetData()).tolist(), "cores": _arr(p.GetPointData().GetScalars()).tolist(),
                     "linhas": _arr(p.GetLines().GetConnectivityArray()).tolist(),
                     "polis": _arr(p.GetPolys().GetConnectivityArray()).tolist(),
                     "opacidade": a.GetProperty().GetOpacity(), "largura": a.GetProperty().GetLineWidth(),
                     "metodo": a.GetMapper().GetVBOShiftScaleMethod()}
        saida.append((camada, dados))
    return saida


def _camadas(j):
    return {c: j._atores[c][0] for c in vz.CAMADAS_REAPROVEITADAS if c in j._atores}


def test_troca_de_combinacao_mantem_os_atores_e_o_desenho(abrir, monkeypatch):
    j = abrir()
    antes = _camadas(j)
    assert {"cheio", "linha", "hachura"} <= set(antes)
    rotulos = j._atores["valores"][0]
    j.escolher(next(iter(j.cena.diagramas.values())).elemento_id)     # a seleção entra e sai sem atrapalhar
    retratos = []
    for i in (1, 0, j.combinacao.count() - 1):
        j.combinacao.setCurrentIndex(i)
        assert all(_camadas(j)[c] is a for c, a in antes.items())
        assert not any(a is rotulos for a in _na_cena(j))
        retratos.append(_retrato(j))
    # as mesmas trocas sem aproveitar nada
    monkeypatch.setattr(vz, "reaproveitar_atores", lambda *_a: ())
    k = abrir()
    novos = _camadas(k)
    k.escolher(j.selecionado)
    for i, r in zip((1, 0, k.combinacao.count() - 1), retratos):
        k.combinacao.setCurrentIndex(i)
        assert not any(_camadas(k)[c] is a for c, a in novos.items())
        assert _retrato(k) == r


def test_mudar_de_grandeza_e_de_camadas_nao_deixa_ator_velho(abrir):
    j = abrir()
    n = len(_na_cena(j)) - sum(len(x) for x in j._atores.values())
    for grandeza in ("D", "Vz", "D", "My"):
        j.resultado.setCurrentIndex(j.resultado.findData(grandeza))
        assert len(_na_cena(j)) == n + sum(len(x) for x in j._atores.values())
        assert [c for c, _d in _retrato(j) if c] == [c for c in vz.ORDEM_ATORES if c in j._atores]
    j._gradiente_mudou(False)                                    # sem cores: saem os eixos
    assert "eixo" not in j._atores
    assert len(_na_cena(j)) == n + sum(len(x) for x in j._atores.values())


def test_outro_ator_depois_dos_diagramas_refaz_tudo(abrir):
    """Um ator que entrou na cena depois dos diagramas ficaria desenhado por cima deles: aí nada é aproveitado."""
    from vtkmodules.vtkRenderingCore import vtkActor
    j = abrir()
    antes = _camadas(j)
    intruso = vtkActor()
    j.vista.renderer.ren.AddViewProp(intruso)
    j.combinacao.setCurrentIndex(1)
    assert not any(_camadas(j)[c] is a for c, a in antes.items())
    cena = _na_cena(j)
    assert cena.index(intruso) < cena.index(_camadas(j)["cheio"])
    j.vista.renderer.ren.RemoveViewProp(intruso)


def test_deslocamento_dos_pontos_so_perto_da_origem():
    p = np.array([[0.0, 0.0, 0.0], [20.0, 10.0, 3.0]])
    assert vz._perto_da_origem(p)
    assert not vz._perto_da_origem(p + [600_000.0, 8_000_000.0, 0.0])       # coordenadas UTM: o VTK decide
    assert not vz._perto_da_origem(p[:0])
    assert not vz._perto_da_origem(np.array([[np.nan, 0.0, 0.0], [1.0, 1.0, 1.0]]))
