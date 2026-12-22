"""Nervuras realistas das barras na vista 3D (thread «ARMADURA REALISTA NO 3D», 10/12/2026).

Oráculos à mão (geometria e projeção da câmera), escritos aqui antes da conta do código:
- raio do núcleo = 1,004 · ø/2; crista da nervura transversal = núcleo + 0,075 ø; entalhe do CA-60 = núcleo − 0,035 ø
  (valores adotados na D-1640, só aparência);
- passo das nervuras = 0,7 ø: em 10 passos, 10 cristas numa geratriz;
- as duas metades têm inclinações opostas e cristas defasadas de meio passo: em θ = +90° e θ = −90° a crista cai
  em s e s + passo/2;
- passo na tela em perspectiva = passo · altura_px / (2 · d · tan(θv/2)); ø10, θv = 30°, 1000 px, d = 1 m:
  0,007 · 1000 / (2 · tan 15°) = 7 / 0,535898 = 13,062 px; paralela com meia altura 0,5 m: 0,007 · 1000 / 1,0 = 7 px.
"""
from __future__ import annotations

import math
import time

import numpy as np
import pytest

from estructo.colisao import barra3d as b3
from estructo.colisao import nervuras as nv


def _reta(phi, comp=0.07, ident="B"):
    return nv.EixoNervurado([(0.0, 0.0, 0.0), (comp, 0.0, 0.0)], False, phi, ident)


def test_raios_do_nucleo_crista_e_entalhe():
    s = np.linspace(0.0, 0.07, 4001)
    ang = np.linspace(0.0, 2 * math.pi, 361)
    r = nv.raio_nervurado(10.0, s, ang)
    assert r.min() == pytest.approx(0.005 * 1.004, abs=1e-9)          # 5,020 mm
    assert r.max() == pytest.approx(0.005 * 1.004 + 0.00075, abs=2e-6)  # 5,770 mm
    r60 = nv.raio_nervurado(5.0, s, ang)
    assert r60.max() == pytest.approx(0.0025 * 1.004, abs=1e-9)
    assert r60.min() == pytest.approx(0.0025 * 1.004 - 0.000175, abs=1e-6)


def test_dez_cristas_em_dez_passos_e_metades_defasadas_de_meio_passo():
    phi = 10.0
    passo = 0.007
    s = np.linspace(0.0, 10 * passo, 20001)[:-1]
    topo = nv.raio_nervurado(phi, s, np.array([math.pi / 2]))[:, 0]
    alto = topo > 0.005 * 1.004 + 0.5 * 0.00075
    subidas = np.flatnonzero(alto[1:] & ~alto[:-1])
    n = len(subidas) + (1 if alto[0] and not alto[-1] else 0)
    assert n == 10
    base = nv.raio_nervurado(phi, s, np.array([-math.pi / 2]))[:, 0]
    def fase_da_crista(r):          # média circular da fase ponderada pela altura (crista de topo plano)
        w = r - r.min()
        return np.angle(np.sum(w * np.exp(2j * math.pi * s / passo))) / (2 * math.pi)
    assert abs((fase_da_crista(base) - fase_da_crista(topo)) % 1.0 - 0.5) < 0.01


def test_passo_na_tela_perspectiva_e_paralela():
    v = nv.Visada((0, 0, 1), (0, 0, 0), (0, 1, 0), 30.0, False, 1.0, 1000, 1000)
    assert nv.passo_na_tela(10.0, 1.0, v) == pytest.approx(13.062, abs=1e-3)
    p = nv.Visada((0, 0, 1), (0, 0, 0), (0, 1, 0), 30.0, True, 0.5, 1000, 1000)
    assert nv.passo_na_tela(10.0, 1.0, p) == pytest.approx(7.0)
    assert nv.passo_na_tela(10.0, 50.0, p) == pytest.approx(7.0)      # paralela: igual em qualquer distância


def test_trechos_emendam_sem_degrau_e_a_barra_fecha_nas_pontas():
    e = nv.EixoNervurado([(0, 0, 0), (0.3, 0, 0), (0.3, 0.2, 0.1)], False, 12.5, "B")
    ts = nv.trechos(e, 0.1)
    assert len(ts) == math.ceil(e.comprimento / 0.1)
    v0, _ = nv.malha_trecho(e, ts[0].s0, ts[0].s1)
    v1, _ = nv.malha_trecho(e, ts[1].s0, ts[1].s1)
    lados = nv.LADOS_NERVURA
    fim0 = v0[-lados - 1:-1]          # último anel do 1º trecho (antes do centro da tampa)
    inicio1 = v1[:lados]
    assert np.allclose(fim0, inicio1, atol=1e-12)
    # barra inteira num trecho só: casca fechada (cada aresta em dois triângulos)
    v, t = nv.malha_trecho(e, 0.0, e.comprimento)
    arestas = np.sort(np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]), axis=1)
    _u, contagem = np.unique(arestas, axis=0, return_counts=True)
    assert (contagem == 2).all()


def test_escolhe_so_perto_e_na_tela_do_mais_perto_ao_mais_longe_no_orcamento():
    # olho em z = 1 olhando para baixo; três trechos de ø10: perto (0,1 m), longe (40 m), atrás do olho
    v = nv.Visada((0, 0, 1.0), (0, 0, 0), (0, 1, 0), 30.0, False, 1.0, 1000, 1000)
    perto = nv.Trecho("A", 0, 0.0, 0.25, (0.0, 0.0, 0.9), 0.13, 10.0)
    medio = nv.Trecho("B", 0, 0.0, 0.25, (0.0, 0.0, 0.5), 0.13, 10.0)
    longe = nv.Trecho("C", 0, 0.0, 0.25, (0.0, 0.0, -39.0), 0.13, 10.0)
    atras = nv.Trecho("D", 0, 0.0, 0.25, (0.0, 0.0, 3.0), 0.13, 10.0)
    fora_da_tela = nv.Trecho("E", 0, 0.0, 0.25, (5.0, 0.0, 0.5), 0.13, 10.0)
    lista = [longe, atras, medio, fora_da_tela, perto]
    assert nv.escolher(lista, v) == [perto, medio]
    assert nv.escolher(lista, v, fora=frozenset({"A"})) == [medio]
    um = nv.triangulos_do_trecho(10.0, 0.25)
    assert nv.escolher(lista, v, orcamento=um) == [perto]


def test_obra_grande_nao_faz_nada_de_antemao():
    """20 000 barras de 3 m numa grade de 100 × 200 m: com a câmera perto de um canto, só as barras dali ganham
    eixo e trechos, e a escolha leva bem menos de um segundo."""
    barras = [b3.Barra3D(f"b{i}", (((i % 100) * 1.0, (i // 100) * 1.0, 0.0), ((i % 100) * 1.0, (i // 100) * 1.0, 3.0)),
                         10.0) for i in range(20000)]
    n = nv.Nervuras()
    n.definir(barras)
    n.definir_caixas({b.id: (b.pontos[0][0] - 0.005, b.pontos[0][1] - 0.005, 0.0,
                             b.pontos[0][0] + 0.005, b.pontos[0][1] + 0.005, 3.0) for b in barras})
    v = nv.Visada((0.3, 0.3, 1.5), (0.0, 0.0, 1.5), (0, 0, 1), 30.0, False, 1.0, 1200, 800)
    t0 = time.perf_counter()
    ts = n.trechos(v)
    esc = nv.escolher(ts, v)
    assert time.perf_counter() - t0 < 1.0
    assert {t.ident for t in esc} <= {"b0", "b1", "b100", "b101"}
    assert "b0" in {t.ident for t in esc}
    assert len(n._eixos) < 50


def test_camada_de_nervuras_no_renderer_liga_de_perto_e_some_de_longe():
    pytest.importorskip("vtkmodules")
    from vtkmodules.vtkRenderingCore import vtkRenderWindow

    from estructo.colisao import cena as cn
    from estructo_ui.vista3d.renderer_vtk import RendererVTK
    janela = vtkRenderWindow()
    janela.SetOffScreenRendering(1)
    janela.SetSize(400, 300)
    r = RendererVTK(janela, ssao=False)
    try:
        b = b3.Barra3D("N1", ((0.0, 0.0, 0.0), (1.0, 0.0, 0.0)), 16.0)
        for x in cn.solidos([b]):
            r.adicionar(x)
        r.definir_nervuras([b])
        cam = r.ren.GetActiveCamera()
        cam.SetFocalPoint(0.5, 0.0, 0.0)
        cam.SetPosition(0.5, -0.15, 0.05)
        cam.SetViewUp(0, 0, 1)
        r.desenhar()
        assert r.lote_nervuras.solido is not None
        assert set(r.lote_nervuras.elementos) == {"N1"}               # o clique na nervura escolhe a barra
        assert r.escolher(200, 150) == "N1"
        r.definir_selecao(frozenset({"N1"}))                          # selecionada: o destaque é o do tubo liso
        r.desenhar()
        assert r.lote_nervuras.solido is None
        r.definir_selecao(frozenset())
        cam.SetPosition(0.5, -60.0, 20.0)                             # de longe: tubo liso, sem a camada
        r.desenhar()
        assert r.lote_nervuras.solido is None
    finally:
        janela.Finalize()


def test_render_recebe_as_nervuras_de_perto_e_nao_de_longe():
    """P.4e3d3b: o render (ray tracing) leva as mesmas nervuras da vista; barra translúcida fica lisa; o corte recorta."""
    pytest.importorskip("PySide6")
    from dataclasses import replace

    from estructo.cena3d import PlanoCorte
    from estructo.colisao import cena as cn
    from estructo.render import raytracing as rt
    from estructo_ui.vista3d.renderizar import malhas_das_nervuras
    b = b3.Barra3D("N1", ((0.0, 0.0, 0.0), (1.0, 0.0, 0.0)), 16.0)
    prismas = cn.solidos([b])
    n = nv.Nervuras()
    n.definir([b])
    perto = rt.CameraRender(posicao=(0.5, -0.15, 0.05), alvo=(0.5, 0.0, 0.0), campo_visao=30.0)
    longe = rt.CameraRender(posicao=(0.5, -60.0, 20.0), alvo=(0.5, 0.0, 0.0), campo_visao=30.0)
    m = malhas_das_nervuras(n, prismas, perto, 1600, 1000)
    assert len(m) == 1 and len(m[0].triangulos) > 1000
    assert m[0].material.metalico > 0                             # o aço da barra, como em malhas_dos_prismas
    assert malhas_das_nervuras(n, prismas, longe, 1600, 1000) == []
    assert malhas_das_nervuras(n, [replace(prismas[0], opacidade=0.5)], perto, 1600, 1000) == []
    assert malhas_das_nervuras(None, prismas, perto, 1600, 1000) == []
    metade = PlanoCorte(ponto=(0.5, 0.0, 0.0), normal=(-1.0, 0.0, 0.0))
    cortada = malhas_das_nervuras(n, prismas, perto, 1600, 1000, corte=metade)
    assert len(cortada) == 1
    assert cortada[0].vertices[:, 0].max() <= 0.5 + 1e-9          # só sobra o lado x ≤ 0,5


def test_aneis_pelo_tamanho_na_tela_cabem_mais_trechos():
    """Eng. Rodrigo (10/12/2026): «algumas barras ainda ficam lisas mesmo com a vista próxima». Oráculo à mão:
    campo 30°, 1000 px, ø10 (passo 7 mm): a distância d o passo vale 7·1000/(2·d·tg 15°·1000) = 13,062/d px.
    Trecho a 2,2 m do olho, raio 0,13 → d = 2,07 m → 6,31 px → 5 anéis por passo; a 0,6 m → d = 0,47 → 27,8 px → 14.
    Custo de um trecho de 25 cm: 2·40·(0,25/(0,007/n) + 1): n = 14 → 40 080; n = 5 → 14 365 (2,8× mais trechos)."""
    assert [nv.aneis_por_passo(x) for x in (6.31, 13.0, 27.8)] == [5, 8, 14]
    assert nv.triangulos_do_trecho(10.0, 0.25) == 40080
    assert nv.triangulos_do_trecho(10.0, 0.25, aneis=5) == 14365
    v = nv.Visada((0, 0, 0.0), (0, 0, -1.0), (0, 1, 0), 30.0, False, 1.0, 1000, 1000)
    perto = nv.Trecho("A", 0, 0.0, 0.25, (0.0, 0.0, -0.6), 0.13, 10.0)
    longe = nv.Trecho("B", 0, 0.0, 0.25, (0.0, 0.0, -2.2), 0.13, 10.0)
    esc = nv.escolher([longe, perto], v)
    assert [(t.ident, t.aneis) for t in esc] == [("A", 14), ("B", 5)]
    # anéis do nível na malha: grade k·1,4 mm (7 mm / 5) estritamente dentro de (0,25; 0,5): k = 179..357 → 179 anéis,
    # mais as 2 pontas do trecho = 181 anéis de 40 lados
    e = nv.EixoNervurado([(0, 0, 0), (1, 0, 0)], False, 10.0, "B")
    v5, _ = nv.malha_trecho(e, 0.25, 0.5, aneis=5)
    assert len(v5) == 181 * nv.LADOS_NERVURA
