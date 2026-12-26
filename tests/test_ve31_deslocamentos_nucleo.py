"""VE.31 (22/12/2026): os deslocamentos do visualizador de esforços pelo núcleo compilado, iguais bit a bit. Oráculos: a
soma, o `math.sqrt(sum(...))` e a direção do Python estação a estação, escritos aqui, e a cena e os atores pelo caminho em
numpy (a referência, que segue no código). Sem o núcleo, pulados (com ESTRUCTO_EXIGIR_NUCLEO=1, falha)."""
import dataclasses
import math
import os

import numpy as np
import pytest
from vtkmodules.util.numpy_support import vtk_to_numpy

from estructo.analitico import visualizador_esforcos as ve
from estructo.analitico import visualizador_grelha as vg
from estructo_ui.janelas import visualizador_esforcos as vz
from test_ve26_troca_paralela import _bits
from test_ve_visualizador_rapido import grelha  # noqa: F401  (fixture)

SOMA, MODULO = ve._nucleo_deslocamentos()
DEFORMADA = vz._nucleo_deformada()
_sem = None in (SOMA, MODULO, DEFORMADA)
if _sem and os.environ.get("ESTRUCTO_EXIGIR_NUCLEO") == "1":
    raise AssertionError("núcleo compilado sem as funções de deslocamentos do VE.31")
pytestmark = pytest.mark.skipif(_sem, reason="sem o núcleo compilado")

N = 70_000                                  # reparte as contas entre linhas (paralelo::MINIMO_POR_LINHA)


def _u(rng, n=N):
    u = rng.normal(size=(n, 3)) * 10.0 ** rng.integers(-12, 3, size=(n, 1))
    u[:6] = [[0, 0, 0], [-0.0, -0.0, -0.0], [math.nan, 1, 2], [math.inf, 1, 0], [1e200, 1, 1], [1e-170, 0, 0]]
    return u


def test_soma_das_parcelas_igual_ao_python():
    rng = np.random.default_rng(3)
    us = [_u(rng) for _ in range(4)]
    combs = [[(0, 1.4), (1, 1.4), (3, 0.84)], [(2, 1.0)], [], [(1, -1.0), (0, 3.0), (1, 0.3)]]
    escolha = rng.integers(0, len(combs), N).astype(np.uint8)
    listas = [u.tolist() for u in us]
    esperado = []
    for i, e in enumerate(escolha.tolist()):
        t = [0.0, 0.0, 0.0]
        for k, f in combs[e]:
            for q in range(3):
                t[q] += f * listas[k][i][q]
        esperado.append(t)
    saida = np.empty((N, 3))
    SOMA(us, combs, escolha, saida)
    _bits(np.array(esperado), saida)
    SOMA(us, combs[:1], None, saida)
    with np.errstate(all="ignore"):
        _bits(((0.0 + 1.4 * us[0]) + 1.4 * us[1]) + 0.84 * us[3], saida)


def test_modulo_e_direcao_iguais_ao_python():
    rng = np.random.default_rng(4)
    u = _u(rng)
    simples = rng.random(N) < 0.3
    mod, dire = [], []
    for v, s in zip(u.tolist(), simples.tolist()):
        q = [x * x for x in v]
        m = math.sqrt((0.0 + q[0] + q[1]) + q[2] if s else sum(q))       # `sum`: compensada (CPython 3.12+)
        mod.append(m)
        dire.append([0.0, 0.0, 1.0] if m == 0.0 else [x / m for x in v])
    m_, d_ = np.empty(N), np.empty((N, 3))
    MODULO(u, simples.view(np.uint8), m_, d_)
    _bits(np.array(mod), m_)
    _bits(np.array(dire), d_)


@pytest.mark.parametrize("com_valor", [False, True])
def test_linha_da_deformada(com_valor):
    rng = np.random.default_rng(5)
    base, w, v, e = rng.normal(size=(N, 3)) * 30, _u(rng), rng.normal(size=N), 137.3
    with np.errstate(all="ignore"):
        esperado = base + (v * e)[:, None] * w if com_valor else base + e * w
        esperado32 = esperado.astype(np.float32)
    d, x = np.empty((N, 3)), np.empty((N, 3), dtype=np.float32)
    DEFORMADA(base, w, e, v if com_valor else None, d, x)
    _bits(esperado, d)
    _bits(esperado32, x)


def test_entradas_ruins_dao_erro_e_nao_leem_fora():
    u, s = np.zeros((4, 3)), np.empty((4, 3))
    for casos, combs, escolha, saida in (
            ([u], [[(1, 1.0)]], None, s), ([u], [[(0, 1.0)], []], None, s), ([u[:3]], [[(0, 1.0)]], None, s),
            ([u], [[(0, 1.0)]], np.array([0, 1, 0, 0], dtype=np.uint8), s), ([u], [[(0, 1.0)]], None, u)):
        with pytest.raises(ValueError):
            SOMA(casos, combs, escolha, saida)
    with pytest.raises(ValueError):
        MODULO(u, np.zeros(3, dtype=np.uint8), np.empty(4), s)
    with pytest.raises(ValueError):
        DEFORMADA(u, u, 1.0, np.zeros(3), s, np.empty((4, 3), dtype=np.float32))


def _tudo(snap, res, c, av):
    cena = ve.cena(snap, res, c, "D", divisoes=5, avaliador=av)
    atores = vz.atores_diagramas(cena, 123.4)
    malhas = [a.GetMapper().GetInput() for k in ("cheio", "linha") for a in atores.get(k, [])]
    dados = [vtk_to_numpy(x) for m in malhas if m.GetNumberOfPoints()
             for x in (m.GetPoints().GetData(), m.GetPointData().GetScalars())]
    pontos = [(k, [(p.valor, p.direcao, p.deslocado) for p in d.pontos]) for k, d in cena.diagramas.items()]
    return cena, dados, repr(pontos)


def test_cena_e_atores_iguais_aos_do_numpy(grelha, monkeypatch):  # noqa: F811
    snap, res, combs, _av = grelha
    alvos = [*combs, *vg.envoltorias(combs), vg.combinacao_do_caso(next(iter(res)))]
    assert any(isinstance(c, vg.Envoltoria) and len(c.combinacoes) > 1 for c in alvos)
    av = ve.avaliador(snap, res)
    novos = [_tudo(snap, res, c, av) for c in alvos]
    de_novo = [_tudo(snap, res, c, av) for c in alvos]                    # com a escolha da envoltória guardada
    monkeypatch.setattr(ve, "_NUCLEO_DESLOCAMENTOS", [(None, None)])
    monkeypatch.setattr(vz, "_NUCLEO_DEFORMADA", [None])
    av = ve.avaliador(snap, res)
    for c, *vistos in zip(alvos, novos, de_novo):
        cena, dados, pontos = _tudo(snap, res, c, av)
        assert dados
        for cena_n, dados_n, pontos_n in vistos:
            assert (cena_n.maximo, cena_n.minimo, cena_n.deformada_de) == (cena.maximo, cena.minimo, cena.deformada_de)
            assert pontos_n == pontos and len(dados_n) == len(dados)
            for a, b in zip(dados, dados_n):
                _bits(a, b)
            for k in ("valor", "direcao"):
                _bits(cena.vetores[k], cena_n.vetores[k])


def test_o_que_o_nucleo_nao_faz_vai_pelo_numpy(grelha, monkeypatch):  # noqa: F811
    """Fator do numpy, envoltória de envoltórias e mais de 255 combinações: os mesmos números, pelo caminho de antes."""
    snap, res, combs, _av = grelha
    nome, f = combs[0].parcelas[0]
    com_numpy = dataclasses.replace(combs[0], parcelas=((nome, np.float64(f)), *combs[0].parcelas[1:]))
    de_env = vg.Envoltoria("dupla", (vg.Envoltoria("a", tuple(combs[:2])), vg.Envoltoria("b", tuple(combs))))
    muitas = vg.Envoltoria("muitas", tuple(combs[i % len(combs)] for i in range(300)))

    def fazer():
        av = ve.avaliador(snap, res)
        nos = {n.id: n for n in snap.nos}
        chave, trechos = av.estrutura(snap, 5, ("pilar", "viga", "laje"), None, None, nos)
        for c in (com_numpy, de_env, muitas):
            assert av._translacoes_no_nucleo(c, chave, trechos) is None
        return [av.translacoes(c, chave, trechos) for c in (com_numpy, de_env, muitas)]
    novos = fazer()
    monkeypatch.setattr(ve, "_NUCLEO_DESLOCAMENTOS", [(None, None)])
    for (u, t), (u_n, t_n) in zip(fazer(), novos, strict=True):
        _bits(u, u_n)
        assert t.tolist() == t_n.tolist()
