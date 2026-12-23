"""VE.28 (22/12/2026): os pontos e as cores da combinação nova regravados nos vetores que já estão na placa, com os
mesmos atores. Oráculo: os atores feitos do zero (`atores_diagramas` sem `na_placa`, o caminho de antes)."""
import numpy as np
import pytest
from vtkmodules.util.numpy_support import vtk_to_numpy

from estructo.analitico import visualizador_esforcos as ve
from estructo_ui.janelas import visualizador_esforcos as vz
from test_ve24_limites_da_cena import janela  # noqa: F401  (fixture)
from test_ve_visualizador_rapido import grelha  # noqa: F401  (fixture)

CAMADAS = vz.DadosNaPlaca.CAMADAS


def _do_zero(j):
    return vz.atores_diagramas(j.cena, j.escala(), j.colorido, j.modo_valores, j.texto.value(), frozenset(),
                               opacidade=1.0 - j.transparencia_diagrama.value() / 100.0, escala_cor=j.escala_cores)


def _triangulos(malha):
    """As faixas em triângulos (o leque do VTK a partir do 1º ponto de cada uma)."""
    polis = malha.GetPolys()
    con = vtk_to_numpy(polis.GetConnectivityArray()).astype(np.int64)
    if len(con) == 4 * polis.GetNumberOfCells():
        con = np.concatenate([con.reshape(-1, 4)[:, [0, 1, 2]], con.reshape(-1, 4)[:, [0, 2, 3]]], axis=1)
    return con.tobytes()


def _dados(ator):
    malha = ator.GetMapper().GetInput()
    cor = vtk_to_numpy(malha.GetPointData().GetScalars())
    valor = malha.GetPointData().GetArray("valor")
    return (vtk_to_numpy(malha.GetPoints().GetData()).tobytes(), cor[:, :3].tobytes(),
            None if valor is None else vtk_to_numpy(valor).tobytes(),
            vtk_to_numpy(malha.GetLines().GetConnectivityArray()).tobytes(), _triangulos(malha),
            ator.GetProperty().GetOpacity(), ator.GetProperty().GetLineWidth())


@pytest.mark.parametrize("grandeza", ["My", "Vz"])
def test_mesmos_dados_com_os_mesmos_atores(janela, grandeza):  # noqa: F811
    j = janela
    j.resultado.setCurrentIndex(j.resultado.findData(grandeza))
    antes = {c: j._atores[c][0] for c in CAMADAS if c in j._atores}
    assert "linha" in antes and "hachura" in antes
    for i in (*range(1, j.combinacao.count()), 0):
        j.combinacao.setCurrentIndex(i)
        zero = _do_zero(j)
        for c in CAMADAS:
            assert (c in zero) == (c in j._atores)
            if c in zero:
                assert j._atores[c][0] is antes[c]
                assert _dados(j._atores[c][0]) == _dados(zero[c][0])
                cor = vtk_to_numpy(antes[c].GetMapper().GetInput().GetPointData().GetScalars())
                assert cor.shape[1] == 4 and (cor[:, 3] == 255).all()


def test_ordem_na_cena_e_atores_uma_vez(janela):  # noqa: F811
    """As camadas ficam na frente dos valores e da legenda (a ordem de desenho de antes), sem repetir nem sobrar."""
    j = janela
    ren = j.vista.renderer.ren

    def na_cena():
        props = ren.GetViewProps()
        todos = [props.GetItemAsObject(i) for i in range(props.GetNumberOfItems())]
        nossos = {a: c for c, lista in j._atores.items() for a in lista}
        return len(todos), [nossos[a] for a in todos if a in nossos]
    n, ordem = na_cena()
    for i in (1, 2, 0):
        j.combinacao.setCurrentIndex(i)
        assert na_cena() == (n, ordem)
    assert ordem == [c for c in vz.ORDEM_ATORES if c in j._atores]


def test_barras_analiticas_redesenhadas_ficam_antes(janela):  # noqa: F811
    """`redesenhar_analitico` põe as barras do modelo no fim da cena; na combinação seguinte os diagramas voltam para
    depois delas, como quando eram refeitos (a ordem decide os empates de profundidade)."""
    j = janela
    ren = j.vista.renderer.ren
    j.vista.redesenhar_analitico()
    linha = j._atores["linha"][0]
    j.combinacao.setCurrentIndex(1)
    assert j._atores["linha"][0] is linha
    props = ren.GetViewProps()
    todos = [props.GetItemAsObject(i) for i in range(props.GetNumberOfItems())]
    analiticos = [todos.index(a) for lista in j.vista._atores_analiticos.values() for a in lista]
    assert analiticos and max(analiticos) < todos.index(j._atores["cheio"][0])


def test_deformada_e_escala_de_cores_saem_do_caminho_da_placa(janela):  # noqa: F811
    j = janela
    n = j.vista.renderer.ren.GetViewProps().GetNumberOfItems()
    linha = j._atores["linha"][0]
    j.resultado.setCurrentIndex(j.resultado.findData("D"))
    assert j._na_placa.geo is None and not j.vista.renderer.ren.HasViewProp(linha) and "limites" not in j._atores
    j.resultado.setCurrentIndex(j.resultado.findData("My"))
    assert "limites" in j._atores and j.vista.renderer.ren.GetViewProps().GetNumberOfItems() == n
    linha = j._atores["linha"][0]
    j._gradiente_mudou(False)
    assert "limites" not in j._atores and not j.vista.renderer.ren.HasViewProp(linha)
    j._gradiente_mudou(True)
    assert "limites" in j._atores and j.vista.renderer.ren.GetViewProps().GetNumberOfItems() == n


def test_selecao_no_meio_das_trocas(janela):  # noqa: F811
    """O clique (VE.2) tira e devolve todos os atores à cena; a combinação seguinte continua certa."""
    j = janela
    j.escolher(next(d.elemento_id for d in j.cena.diagramas.values()))
    j.combinacao.setCurrentIndex(1)
    assert "selecao" in j._atores
    assert _dados(j._atores["linha"][0]) == _dados(_do_zero(j)["linha"][0])


def test_faixas_com_valor_zero_nao_ficam_de_fora(janela):  # noqa: F811
    """Guardados os índices, nenhum triângulo pode ter saído por ter dois pontos iguais naquela combinação: a lista tem
    só triângulos e 32 bits, a forma que o VTK manda à placa sem olhar os pontos."""
    polis = janela._atores["cheio"][0].GetMapper().GetInput().GetPolys()
    assert not polis.IsStorage64Bit() and polis.GetNumberOfConnectivityIds() == 3 * polis.GetNumberOfCells() > 0


def test_cores_rgba_iguais_as_rgb():
    """`cores_tqs(saida_rgba=...)` (núcleo e numpy) × os bytes RGB do VE.21 (oráculo) e a opacidade cheia."""
    v = np.concatenate([np.linspace(-60, 70, 40_000), [0.0, np.nan]])
    laje = np.arange(len(v)) % 3 == 0
    for lo, hi in ((-60.0, 70.0), (5.0, 5.0)):
        for fator, rep in ((None, 1), (0.6, 2)):
            rgb = ve.cores_tqs(v, lo, hi, laje=laje, fator=fator, repetir=rep, em_bytes=True)
            for nucleo in (ve._nucleo_cores(), None):
                saida = np.zeros((len(v) * rep, 4), dtype=np.uint8)
                with pytest.MonkeyPatch.context() as m:
                    m.setattr(ve, "_nucleo_cores", lambda n=nucleo: n)
                    assert ve.cores_tqs(v, lo, hi, laje=laje, fator=fator, repetir=rep, saida_rgba=saida) is saida
                assert np.array_equal(saida[:, :3], rgb) and (saida[:, 3] == 255).all()


def test_limites_dos_pontos(monkeypatch):
    """O núcleo e a conta por coluna × `min`/`max` do numpy (oráculo)."""
    from estructo.geometria import nucleo
    p = np.random.default_rng(28).normal(size=(5001, 3)).astype(np.float32)
    certo = (p.min(axis=0).tolist(), p.max(axis=0).tolist())
    assert tuple(map(list, vz._limites_dos_pontos(p))) == certo
    monkeypatch.setattr(nucleo, "modulo", lambda: None)
    assert tuple(map(list, vz._limites_dos_pontos(p))) == certo


@pytest.mark.parametrize("primeira", (False, True))
def test_erro_no_meio_do_desenho_nao_deixa_diagrama_velho(janela, monkeypatch, primeira):  # noqa: F811
    """Um erro depois de os vetores serem regravados: a troca seguinte manda os dados à placa e deixa tudo na cena."""
    j = janela
    j.combinacao.blockSignals(True)
    if primeira:                             # o erro na 1ª montagem, antes de os atores entrarem na cena
        j.resultado.setCurrentIndex(j.resultado.findData("D"))
    with monkeypatch.context() as m:
        def ruim(*_a, **_k):
            raise RuntimeError("injetado")
        m.setattr(vz, "barra_de_legenda", ruim)
        if primeira:
            j.resultado.blockSignals(True)
            j.resultado.setCurrentIndex(j.resultado.findData("My"))
        j.combinacao.setCurrentIndex(1)
        with pytest.raises(RuntimeError, match="injetado"):
            j.redesenhar()
    enviados = []
    monkeypatch.setattr(j._na_placa, "enviar", lambda _w: enviados.append(1))
    j.combinacao.setCurrentIndex(2)
    j.redesenhar()
    assert enviados == [1]
    ren = j.vista.renderer.ren
    assert all(ren.HasViewProp(a) for a in j._atores["linha"] + j._atores["cheio"] + j._atores["limites"])
    assert _dados(j._atores["linha"][0]) == _dados(_do_zero(j)["linha"][0])
