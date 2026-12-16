"""MS.4 (11/12/2026, modelador sem travar): a vista 3D na tela monta a malha nova de um lote noutra linha.

Oráculo: o mesmo renderer montando tudo na hora (o caminho de antes, que continua o dos testes e das capturas fora da
tela). Depois de colher as malhas, cada lote tem os mesmos pontos e triângulos; enquanto a malha não chega, o lote
antigo fica na tela (o ator não some) e o lote que mudou de novo antes de chegar não monta a malha velha."""
import numpy as np
import pytest

from estructo.cena3d import Cena3D
from estructo.geometria import malha3d, triangulacao
from estructo.modelo import comandos as cm

from test_cena3d_edicao_igual_abrir_iuf36 import _edificio

pytest.importorskip("vtkmodules")


def _renderer(segundo_plano):
    from estructo_ui.vista3d.renderer_vtk import RendererVTK      # registra a fábrica do OpenGL antes da janela
    from vtkmodules.vtkRenderingCore import vtkRenderWindow
    janela = vtkRenderWindow()
    janela.SetOffScreenRendering(1)
    janela.SetSize(160, 100)
    r = RendererVTK(janela, ssao=False)
    r.malhas_em_segundo_plano = segundo_plano
    return r, janela


def _esquecer():
    with malha3d._TRAVA_MALHAS:
        malha3d._MALHAS.clear()
    triangulacao._GUARDADAS.clear()
    triangulacao._GUARDADAS_TELA.clear()


def _malhas(r):
    from vtkmodules.util.numpy_support import vtk_to_numpy
    saida = {}
    for chave, lote in r.lotes.items():
        if lote.solido is None:
            continue
        poly = lote.solido.GetMapper().GetInput()
        saida[chave] = (vtk_to_numpy(poly.GetPoints().GetData()).copy(),
                        vtk_to_numpy(poly.GetPolys().GetConnectivityArray()).copy())
    return saida


def _iguais(a, b):
    if isinstance(a, tuple):                      # (malhas, exibidos) de `_rodar`
        assert a[1] == b[1]
        a, b = a[0], b[0]
    assert len(a) == len(b)
    for (pa, ta), (pb, tb) in zip(a, b):
        assert pa == pb
        assert np.array_equal(ta[0], tb[0]) and np.array_equal(ta[1], tb[1]), pa


def _rodar(segundo_plano, passos):
    """Carrega o edifício e aplica os passos (índice do pilar, dx, dy; None = colher esperando) num renderer; devolve
    as malhas por (pavimento pela ordem, tipo)."""
    _esquecer()
    e = _edificio()
    ordem = {p.id: i for i, p in enumerate(e.pavimentos)}
    r, janela = _renderer(segundo_plano)
    cena = Cena3D(r)
    cena.recorte_em_segundo_plano = segundo_plano            # MS.4b: o recorte da edição também

    def concluir():
        if cena.concluir_recorte(esperar=True):
            r.atualizar()
    r.antes_de_colher = concluir
    cena.carregar(e)
    r.atualizar()
    r.colher_malhas(esperar=True)
    for passo in passos:
        if passo is None:
            r.colher_malhas(esperar=True)
            continue
        i, dx, dy = passo
        dif = cm.mover(e, [e.pilares[i].id], dx, dy)
        cm.aplicar(e, dif)
        cena.aplicar(dif)
        assert cena.recorte_pendente() == segundo_plano
        r.atualizar()
        cena.iniciar_recorte()                    # como a vista, depois do comando
        r.iniciar_malhas()
    r.colher_malhas(esperar=True)
    assert not r.malhas_pendentes() and not cena.recorte_pendente()
    m = _malhas(r)
    janela.Finalize()
    nomes = {p.id: p.nome for p in e.pilares}
    exibidos = sorted((nomes.get(p.elemento_id, p.tipo), p.tipo, p.contorno, p.furos, p.z0, p.z1)
                      for p in cena.exibidos.values())
    return sorted(((ordem[k[0]], k[1]), v) for k, v in m.items()), exibidos


def test_malha_noutra_linha_igual_a_montar_na_hora():
    _esquecer()
    e = _edificio()
    r, janela = _renderer(True)
    cena = Cena3D(r)                               # só as malhas noutra linha; o recorte na hora
    cena.carregar(e)
    r.atualizar()
    assert r.malhas_pendentes()                    # abrir a vista: as malhas também saem noutra linha
    r.iniciar_malhas()
    r.colher_malhas(esperar=True)
    assert not r.malhas_pendentes()
    antes = _malhas(r)
    dif = cm.mover(e, [e.pilares[2].id], 0.05, 0.02)
    cm.aplicar(e, dif)
    cena.aplicar(dif)
    atores = {k: lote.solido for k, lote in r.lotes.items()}
    r.atualizar()
    r.iniciar_malhas()
    assert r.malhas_pendentes()
    assert {k: lote.solido for k, lote in r.lotes.items()} == atores    # o lote antigo fica até a malha chegar
    r.colher_malhas(esperar=True)
    depois = _malhas(r)
    assert any(not np.array_equal(antes[k][0], depois[k][0]) for k in antes)
    janela.Finalize()
    passos = [(2, 0.05, 0.02), None, (0, -0.03, 0.04), None]
    _iguais(_rodar(True, passos), _rodar(False, passos))


def test_lote_que_mudou_de_novo_nao_monta_a_malha_velha():
    passos = [(0, 0.05, 0.0), (0, 0.07, 0.0), (3, 0.0, 0.1), None, (4, -0.1, 0.0)]   # comandos antes de a malha chegar
    _iguais(_rodar(True, passos), _rodar(False, passos))


def test_quem_le_os_exibidos_espera_o_recorte():
    _esquecer()
    e = _edificio()
    cena = Cena3D()
    cena.recorte_em_segundo_plano = True
    cena.carregar(e)
    dif = cm.mover(e, [e.pilares[1].id], 0.04, 0.0)
    cm.aplicar(e, dif)
    cena.aplicar(dif)
    assert cena.recorte_pendente()
    cena.iniciar_recorte()
    lidos = dict(cena.exibidos)                    # espera o recorte e aplica
    assert not cena.recorte_pendente()
    de_novo = Cena3D()
    de_novo.carregar(e)
    assert lidos == de_novo.exibidos


def test_recorte_que_nao_comecou_e_feito_na_hora():
    _esquecer()
    e = _edificio()
    cena = Cena3D()
    cena.recorte_em_segundo_plano = True
    cena.carregar(e)
    for i in (0, 4):
        dif = cm.mover(e, [e.pilares[i].id], 0.0, 0.06)
        cm.aplicar(e, dif)
        cena.aplicar(dif)
    assert not cena.concluir_recorte()             # sem `iniciar_recorte`, nada chega sozinho
    assert cena.concluir_recorte(esperar=True)
    de_novo = Cena3D()
    de_novo.carregar(e)
    assert cena.exibidos == de_novo.exibidos


def test_montar_a_cena_noutra_linha_e_aplicar_as_edicoes_que_chegaram():
    _esquecer()
    e = _edificio()
    cena = Cena3D()
    cena.recorte_em_segundo_plano = True
    cena.carregar(e)
    assert cena.carga_pendente() and not cena.por_elemento
    cena.iniciar_recorte()
    for i in (1, 3):                               # edições antes de a cena chegar
        dif = cm.mover(e, [e.pilares[i].id], 0.03, -0.02)
        cm.aplicar(e, dif)
        assert cena.aplicar(dif) == set()
    lidos = dict(cena.exibidos)                    # espera a montagem e as edições
    assert not cena.recorte_pendente()
    de_novo = Cena3D()
    de_novo.carregar(e)
    assert lidos == de_novo.exibidos
    assert list(cena.por_elemento) == list(de_novo.por_elemento)


def test_montagem_sob_demanda_so_comeca_quando_pedida():
    """VE.8b: com `carga_sob_demanda` a montagem noutra linha não começa sozinha (o visualizador de esforços abre com o
    modelo 3D desligado); nada fica pendente para o relógio da vista; pedida, a cena é a mesma da montagem na hora."""
    _esquecer()
    e = _edificio()
    cena = Cena3D()
    cena.recorte_em_segundo_plano = True
    cena.carga_sob_demanda = True
    cena.carregar(e)
    cena.iniciar_recorte()
    assert cena.carga_pendente() and cena._carga[0] is None
    assert not cena.recorte_pendente()             # o relógio de malhas da vista não fica girando à toa
    assert not cena.concluir_recorte()
    cena.carga_sob_demanda = False                 # «Modelo 3D» ligado
    assert cena.recorte_pendente()
    cena.iniciar_recorte()
    assert cena._carga[0] is not None
    assert cena.concluir_recorte(esperar=True)
    de_novo = Cena3D()
    de_novo.carregar(e)
    assert cena.exibidos == de_novo.exibidos


def test_montagem_com_as_malhas_das_pecas():
    """VE.10: com `malhas_na_montagem`, a montagem noutra linha deixa a malha de cada peça guardada (`malha3d._peca`)
    e a cena é a mesma da montagem sem elas."""
    from estructo.geometria import malha3d
    _esquecer()
    malha3d._peca.cache_clear()
    e = _edificio()
    cena = Cena3D()
    cena.recorte_em_segundo_plano = True
    cena.malhas_na_montagem = True
    cena.carregar(e)
    cena.iniciar_recorte()
    assert cena.concluir_recorte(esperar=True)
    feitas = malha3d._peca.cache_info().currsize
    assert feitas >= len(cena.prismas()) > 0
    de_novo = Cena3D()
    de_novo.carregar(e)
    assert cena.exibidos == de_novo.exibidos
