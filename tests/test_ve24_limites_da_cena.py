"""VE.24 (22/12/2026): os limites da cena do visualizador de esforços (planos de corte da câmera) saem só da linha do
diagrama e dos eixos; o cheio e as hachuras ficam de fora da conta. Oráculo: a conta do próprio VTK com todas as
camadas (a de antes), que tem de dar os mesmos limites."""
import pytest
from vtkmodules.vtkRenderingCore import vtkActor

from estructo_ui.janelas import visualizador_esforcos as vz
from test_ve_visualizador_rapido import grelha  # noqa: F401  (fixture)


@pytest.fixture
def janela(grelha):  # noqa: F811
    from estructo.analitico import vista as va
    from test_global_rapido_pg23 import _caso_duas_plantas
    proj, ed = _caso_duas_plantas()
    chave = next(c for _r, c in va.modelos_do_edificio(ed) if c and not va.chave_da_grelha(c)[1])
    j = vz.VisualizadorEsforcos(proj, ed, chave, "My", resolver=lambda *_a: grelha, em_segundo_plano=False)
    yield j
    j.close()


def _fora(j):
    return {c for c, lista in j._atores.items() for a in lista if not a.GetUseBounds()}


@pytest.mark.parametrize("grandeza", ["My", "Vz", "D"])
def test_limites_da_cena_iguais_aos_de_todas_as_camadas(janela, grandeza):
    j = janela
    j.zoom.setValue(j.zoom.maximum())                  # diagramas grandes: eles é que mandam nos limites
    j.resultado.setCurrentIndex(j.resultado.findData(grandeza))
    ren = j.vista.renderer.ren
    for i in range(j.combinacao.count()):
        j.combinacao.setCurrentIndex(i)
        # VE.28: nos esforços, as camadas guardadas saem da conta e entra o ator «limites»
        assert _fora(j) == (set() if grandeza == "D" else set(j._atores) & set(vz.DadosNaPlaca.CAMADAS))
        fora = _fora(j)
        calc = ren.ComputeVisiblePropBounds()
        for lista in j._atores.values():
            for a in lista:
                a.SetUseBounds(True)
                if isinstance(a, vtkActor):            # os pontos regravados: o VTK só os mede de novo se avisado
                    a.GetMapper().GetInput().GetPoints().Modified()
        assert calc == ren.ComputeVisiblePropBounds()
        for c in fora:                                 # as camadas guardadas são os mesmos atores na seguinte
            for a in j._atores[c]:
                a.SetUseBounds(False)
        # e os diagramas estão mesmo dentro da conta
        cheio = j._atores.get("cheio")
        if cheio:
            b = cheio[0].GetBounds()
            assert all(calc[k] <= b[k] and b[k + 1] <= calc[k + 1] for k in (0, 2, 4))


def test_sem_cores_o_cheio_continua_na_conta(janela):
    """Sem o gradiente não há atores dos eixos: o cheio (que tem a base) fica nos limites."""
    janela._gradiente_mudou(False)
    assert "eixo" not in janela._atores and "cheio" in janela._atores
    assert _fora(janela) == set()


def test_sem_descarte_por_ator(janela):
    """O descarte do VTK pediria os limites de todas as camadas a cada quadro."""
    assert janela.vista.renderer.ren.GetCullers().GetNumberOfItems() == 0
