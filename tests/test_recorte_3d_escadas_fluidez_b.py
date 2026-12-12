"""Item (b) da fila de fluidez (11/12/2026, abrir a OBRA-7: 17,5 s no recorte 3D das escadas): o recorte da escada na
laje com cubetas olha só as faces, as peças e os furos perto do lance. Nada muda nos números: o oráculo de cada teste
é a conta de antes (todas as faces, todas as peças, todos os furos), feita aqui, e o resultado novo tem de sair
idêntico (igualdade exata)."""
from __future__ import annotations

import math
import random

import numpy as np

from estructo.geometria import recorte_malha, triangulacao
from estructo.geometria.solidos import Prisma


def _laje_com_cubetas(nx: int, ny: int):
    lx, ly = 0.8 * nx, 0.8 * ny
    contorno = [(0.0, 0.0), (lx, 0.0), (lx, ly * 0.6), (lx * 0.6, ly * 0.6), (lx * 0.6, ly), (0.0, ly)]
    furos = []
    for i in range(nx):
        for j in range(ny):
            x0, y0 = 0.1 + 0.8 * i, 0.1 + 0.8 * j
            if x0 + 0.6 > lx * 0.6 and y0 + 0.6 > ly * 0.6 - 0.05:
                continue
            furos.append([(x0, y0), (x0 + 0.6, y0), (x0 + 0.6, y0 + 0.6), (x0, y0 + 0.6)])
    return contorno, furos


def _prisma(nome, tipo, contorno, furos, z0, z1):
    return Prisma(nome, nome, tipo, "pav", 1, tuple(map(tuple, contorno)), tuple(tuple(map(tuple, f)) for f in furos),
                  z0, z1)


def _caixa_infinita(_f):
    return (-math.inf, -math.inf, -math.inf, math.inf, math.inf, math.inf)


def _recortes(lance, cortadores):
    recorte_malha._CORTADORES.clear()
    return recorte_malha.recortar_solido(lance, cortadores)


def test_recorte_so_com_o_que_esta_perto_igual_ao_de_tudo(monkeypatch):
    """Lance que atravessa a laje com cubetas e a viga: faces, peças no plano e peças no segmento filtradas dão a
    mesma malha (pontos, triângulos, arestas e volume) que a conta com todas."""
    contorno, furos = _laje_com_cubetas(10, 8)
    laje = _prisma("l", "Laje", contorno, furos, 2.88, 3.0)
    viga = _prisma("v", "Viga", [(0.0, 3.9), (8.0, 3.9), (8.0, 4.1), (0.0, 4.1)], [], 2.5, 3.0)
    lance = _prisma("e", "Escada", [(1.05, 1.0), (3.33, 1.0), (3.33, 4.7), (1.05, 4.7)], [], 2.5, 3.3)
    novo = _recortes(lance, [viga, laje])
    monkeypatch.setattr(recorte_malha, "_pecas_perto", lambda c, caixa: c.pecas)
    monkeypatch.setattr(recorte_malha, "_pecas_no_plano", lambda c, o, n: c.pecas)
    monkeypatch.setattr(recorte_malha, "_caixa_da_face", _caixa_infinita)
    antes = _recortes(lance, [viga, laje])
    assert novo is not lance and novo.vertices == antes.vertices and novo.triangulos == antes.triangulos
    assert novo.arestas == antes.arestas and novo.volume_exato == antes.volume_exato


def test_caixas_das_pecas_em_vetor_iguais_as_de_uma_em_uma():
    contorno, furos = _laje_com_cubetas(6, 5)
    c = recorte_malha._cortador_do_prisma(_prisma("l", "Laje", contorno, furos, 2.88, 3.0))
    for tol in (recorte_malha.TOL, 2 * recorte_malha.TOL):
        vetor = recorte_malha._caixas_das_pecas(c, tol)
        for j, planos in enumerate(c.pecas):
            uma = recorte_malha._caixa_da_peca(planos, tol)
            assert uma is not None
            assert tuple(float(x).hex() for x in vetor[j]) == tuple(float(x).hex() for x in uma)


def test_peca_fora_do_plano_nao_corta_o_plano():
    """Toda peça que `_pecas_no_plano` deixa de fora dá polígono vazio em `_em_plano` (com 0 e com 2·TOL)."""
    contorno, furos = _laje_com_cubetas(6, 5)
    c = recorte_malha._cortador_do_prisma(_prisma("l", "Laje", contorno, furos, 2.88, 3.0))
    sorteio = random.Random(11)
    for _ in range(40):
        ang = sorteio.uniform(0, 2 * math.pi)
        n = np.array((math.cos(ang), math.sin(ang), sorteio.choice((0.0, 0.3))))
        n /= np.linalg.norm(n)
        o = np.array((sorteio.uniform(0, 4.8), sorteio.uniform(0, 4.0), sorteio.uniform(2.8, 3.1)))
        u, w, _n = recorte_malha.base_do_plano(n)
        perto = {id(p) for p in recorte_malha._pecas_no_plano(c, o, n)}
        assert len(perto) < len(c.pecas)
        for planos in c.pecas:
            if id(planos) not in perto:
                for tol in (0.0, 2 * recorte_malha.TOL):
                    assert recorte_malha._em_plano(planos, o, u, w, tol) == []


def test_pecas_do_cortador_so_quando_lidas(monkeypatch):
    """O cortador do prisma só triangula a planta quando alguém lê as peças, e elas saem as mesmas."""
    contorno, furos = _laje_com_cubetas(4, 4)
    laje = _prisma("l", "Laje", contorno, furos, 2.88, 3.0)
    chamadas = []
    original = recorte_malha.triangular_tela
    # só a planta da laje (a única com furos); IU.F46: a planta do cortador sai por `triangular_tela`
    monkeypatch.setattr(recorte_malha, "triangular_tela",
                        lambda *a: (chamadas.append(1) if a[1] else None) or original(*a))
    c = recorte_malha._cortador_do_prisma(laje)
    assert not chamadas and len(c.faces) > 2
    pecas = c.pecas
    assert len(chamadas) == 1 and c.pecas is pecas
    a = recorte_malha._anel(laje.contorno, True)
    fs = [recorte_malha._anel(f, False) for f in laje.furos]
    planta, tris = triangulacao.triangular_tela(a, fs)
    assert len(pecas) == len(tris)
    # lance longe da laje (em planta, na mesma cota): o recorte não lê as peças dela
    chamadas.clear()
    recorte_malha._CORTADORES.clear()
    longe = _prisma("e", "Escada", [(20.0, 1.0), (21.0, 1.0), (21.0, 4.0), (20.0, 4.0)], [], 2.5, 3.3)
    assert recorte_malha.recortar_solido(longe, [laje]) is longe
    assert not chamadas
