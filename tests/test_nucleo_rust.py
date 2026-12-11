"""ADR-0017: o núcleo compilado (`estructo_nucleo`, Rust) dá, bit a bit, a mesma resposta que a referência em Python.

Oráculo: as próprias funções de referência em Python (que continuam no código e são a reserva quando a biblioteca
falta). Os casos são sorteados com semente fixa e incluem os de fronteira: ponto sobre o lado e sobre o vértice,
coordenadas inteiras, subnormais, infinito e NaN no `math.hypot`, polígonos degenerados, recortes vazios.

Sem a biblioteca compilada estes testes são pulados, salvo com ESTRUCTO_EXIGIR_NUCLEO=1 (o job «núcleo Rust» do CI,
que compila e exige)."""
from __future__ import annotations

import math
import os
import random
import struct
import subprocess
import sys

import numpy as np
import pytest

from estructo.geometria import encontros, nucleo, poligonos as pg, recorte_malha
from estructo.geometria.solidos import Prisma
from estructo.fundacoes.sapatas.sapatacalc import design, geometry

rs = nucleo.modulo()
if rs is None:
    if os.environ.get("ESTRUCTO_EXIGIR_NUCLEO") == "1":
        raise RuntimeError("ESTRUCTO_EXIGIR_NUCLEO=1 e a biblioteca estructo_nucleo não foi encontrada")
_precisa = pytest.mark.skipif(rs is None, reason="estructo_nucleo (Rust) não compilado neste ambiente: a reserva em "
                                                 "Python vale (o job «núcleo Rust» do CI compila e exige)")


def _bits(v):
    """Representação exata para comparar: floats pelos 64 bits (distingue −0,0 e NaN), o resto recursivo. Vértice
    inteiro que a referência devolve sem tocar vale o float de mesmo valor (o núcleo devolve float)."""
    if isinstance(v, int) and not isinstance(v, bool):
        v = float(v)
    if isinstance(v, float):
        return struct.pack("<d", v)
    if isinstance(v, (tuple, list)):
        return tuple(_bits(x) for x in v)
    return v


def _igual(a, b):
    assert _bits(a) == _bits(b), (a, b)


def _poligono(rnd: random.Random, n: int, escala: float = 5.0, inteiro: bool = False):
    """Polígono estrelado (simples) em torno de um centro qualquer, anti-horário."""
    cx, cy = rnd.uniform(-50, 50), rnd.uniform(-50, 50)
    angs = sorted(rnd.uniform(0, 2 * math.pi) for _ in range(n))
    pts = []
    for t in angs:
        r = rnd.uniform(0.2, 1.0) * escala
        x, y = cx + r * math.cos(t), cy + r * math.sin(t)
        pts.append((round(x), round(y)) if inteiro else (x, y))
    return pts


def _pontos_teste(rnd: random.Random, pol, k: int):
    """Pontos soltos na caixa, sobre os vértices, sobre os lados e a menos de 1 µm deles."""
    xs = [p[0] for p in pol]
    ys = [p[1] for p in pol]
    saida = []
    for _ in range(k):
        saida.append((rnd.uniform(min(xs) - 1, max(xs) + 1), rnd.uniform(min(ys) - 1, max(ys) + 1)))
    for i, a in enumerate(pol):
        b = pol[(i + 1) % len(pol)]
        t = rnd.random()
        saida.append(tuple(a))
        saida.append((a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])))
        for desvio in (5e-7, 1e-6, 2e-6, 3e-6):
            saida.append((a[0] + t * (b[0] - a[0]) + desvio, a[1] + t * (b[1] - a[1]) - desvio))
    return saida


# ----------------------------------------------------------------------------------------------------- math.hypot
@_precisa
def test_hypot_igual_ao_do_python():
    rnd = random.Random(17)
    especiais = [0.0, -0.0, 1e-320, 5e-324, 2.2250738585072014e-308, 1e-300, 1e300, 1.7976931348623157e308,
                 math.inf, -math.inf, math.nan, 1.0, 3.0, 4.0, 1e-6, 1e-12]
    pares = [(a, b) for a in especiais for b in especiais]
    for _ in range(100_000):
        e1, e2 = rnd.randint(-320, 300), rnd.randint(-320, 300)
        pares.append((rnd.uniform(-1, 1) * 10.0 ** e1, rnd.uniform(-1, 1) * 10.0 ** e2))
        pares.append((rnd.uniform(-1e-5, 1e-5), rnd.uniform(-1e-5, 1e-5)))
    for a, b in pares:
        _igual(rs.hypot(a, b), math.hypot(a, b))


# ------------------------------------------------------------------------------------------- ponto no polígono
@_precisa
def test_ponto_no_poligono_igual():
    rnd = random.Random(23)
    casos = 0
    for k in range(400):
        pol = _poligono(rnd, rnd.randint(3, 30), escala=rnd.choice([1e-3, 0.3, 5.0, 80.0]), inteiro=(k % 7 == 0))
        pontos = _pontos_teste(rnd, pol, 60)
        lote = rs.ponto_no_poligono_lote(pontos, pol)
        for p, r in zip(pontos, lote):
            ref = pg.ponto_no_poligono(p, pol)
            assert rs.ponto_no_poligono(p, pol) == ref == r, (p, pol)
            casos += 1
    # vazio, NaN e listas em vez de tuplas
    for p, pol in [((0.0, 0.0), []), ((math.nan, 0.0), [(0, 0), (1, 0), (1, 1)]),
                   ((0.5, 0.5), [[0, 0], [1, 0], [1, 1], [0, 1]]), ((0.0, 0.5), [(0, 0), (1, 0), (1, 1), (0, 1)])]:
        assert rs.ponto_no_poligono(p, pol) == pg.ponto_no_poligono(p, pol)
    assert casos > 50_000


@_precisa
def test_regiao_com_furos_igual_ao_dentro_de_encontros():
    rnd = random.Random(29)
    for _ in range(150):
        cx, cy = rnd.uniform(-20, 20), rnd.uniform(-20, 20)
        contorno = ((cx, cy), (cx + 8, cy), (cx + 8, cy + 6), (cx, cy + 6))
        furos = []
        for _f in range(rnd.randint(0, 6)):
            x0, y0 = cx + rnd.uniform(0.5, 6), cy + rnd.uniform(0.5, 4)
            furos.append(((x0, y0), (x0 + 1, y0), (x0 + 1, y0 + 1), (x0, y0 + 1)))
        q = Prisma("p", "e", "Laje", "pav", 0, contorno, tuple(furos), 0.0, 1.0)
        reg = rs.Regiao(q.contorno, q.furos)
        pontos = _pontos_teste(rnd, list(contorno), 100)
        for f in furos:
            pontos += _pontos_teste(rnd, list(f), 5)
        lote = reg.dentro_lote(pontos)
        memo: dict = {}
        for p, r in zip(pontos, lote):
            ref = encontros._dentro(p, q)                # sem memo: sempre a referência em Python
            assert reg.dentro(*p) == r == ref == encontros._dentro(p, q, memo), (p, q)


# ------------------------------------------------------------------------------------- recorte convexo e momentos
def _convexo(rnd: random.Random):
    cx, cy, r = rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(0.05, 2.0)
    n = rnd.randint(3, 40)
    return [(cx + r * math.cos(2 * math.pi * i / n), cy + r * math.sin(2 * math.pi * i / n)) for i in range(n)]


@_precisa
def test_recorte_convexo_e_momentos_iguais():
    rnd = random.Random(31)
    for k in range(3000):
        poly = _poligono(rnd, rnd.randint(3, 12), escala=rnd.uniform(0.1, 3.0))
        poly = [(p[0] / 25, p[1] / 25) for p in poly] if k % 2 else poly
        convexo = _convexo(rnd)
        coef = (rnd.uniform(-2, 2), rnd.uniform(-1, 1), rnd.uniform(-1, 1))
        _igual(rs.clip_positive(poly, coef), geometry.clip_positive(poly, coef))
        _igual(rs.clip_convex(poly, convexo), design._clip_convex(poly, convexo))
        _igual(rs.moments(poly), geometry.moments(poly))
        _igual(rs.momentos_recorte_convexo(poly, convexo)[0], design._momentos(design._clip_convex(poly, convexo)))
    # degenerados: convexo vazio, polígono com menos de 3 pontos, recorte que some, vértices inteiros
    sq = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
    for poly, convexo in [(sq, []), ([(0.0, 0.0), (1.0, 0.0)], sq), (sq, [(5, 5), (6, 5), (6, 6)]), (sq, sq)]:
        _igual(rs.clip_convex(poly, convexo), design._clip_convex(poly, convexo))
        _igual(rs.momentos_recorte_convexo(poly, convexo)[0], design._momentos(design._clip_convex(poly, convexo)))


@_precisa
def test_momentos_com_o_mesmo_tipo_da_referencia():
    """Coordenadas numpy.float64 misturadas a float (o contato da sapata vem assim): `_momentos_convexo` devolve o
    mesmo tipo, valor a valor, que a referência (o tipo entra no repr e na impressão digital do processamento)."""
    rnd = random.Random(43)
    tipos = (float, np.float64)
    for _ in range(3000):
        poly = [(rnd.choice(tipos)(x), rnd.choice(tipos)(y)) for x, y in _poligono(rnd, rnd.randint(3, 8), 1.5)]
        convexo = [(rnd.choice(tipos)(x), rnd.choice(tipos)(y)) for x, y in _convexo(rnd)]
        if rnd.random() < 0.5:
            convexo = [(float(x), float(y)) for x, y in convexo]
        com = design._momentos_convexo(poly, convexo)
        ref = design._momentos(design._clip_convex(poly, convexo))
        _igual(com, ref)
        assert [type(v) for v in com] == [type(v) for v in ref], (poly, convexo)


@_precisa
def test_campo_rigido_da_sapata_igual_com_e_sem_nucleo(monkeypatch):
    """O caminho ligado (`_momentos_convexo`) dá o mesmo que o de referência numa sapata de verdade."""
    from types import SimpleNamespace
    rnd = random.Random(37)
    for _ in range(200):
        B, L = rnd.uniform(1, 4), rnd.uniform(1, 4)
        contato = SimpleNamespace(a=rnd.uniform(50, 300), b=rnd.uniform(-40, 40), c=rnd.uniform(-40, 40),
                                  polygon=[(-B / 2, -L / 2), (B / 2, -L / 2), (B / 2, L / 2), (-B / 2, L / 2)])
        campo = design.CampoRigido(contato, B, L, rnd.uniform(0, 30))
        convexo = _convexo(rnd)
        monkeypatch.setattr(design, "_RECORTES", {})          # sem a memória do PG.40: as duas contas de verdade
        com = campo.poligono(convexo)
        monkeypatch.setattr(design, "_RECORTES", {})
        monkeypatch.setattr(design, "_rs", None)
        sem = campo.poligono(convexo)
        monkeypatch.setattr(design, "_rs", rs)
        _igual(com, sem)


# -------------------------------------------------------------------------------------------- recorte_malha._fora
def _peca(rnd: random.Random):
    """Peça convexa (k, 4): planos de um tetraedro/caixa qualquer, normal unitária para fora."""
    c = np.array([rnd.uniform(-2, 2) for _ in range(3)])
    linhas = []
    for _ in range(rnd.randint(4, 8)):
        n = np.array([rnd.gauss(0, 1) for _ in range(3)])
        n /= np.linalg.norm(n)
        linhas.append((*n, -float(n @ c) - rnd.uniform(0.2, 1.5)))
    return np.asarray(linhas, dtype=np.float64)


@_precisa
def test_fora_igual_a_referencia():
    rnd = random.Random(41)
    for _ in range(4000):
        pecas = [_peca(rnd) for _ in range(rnd.randint(0, 6))]
        a = np.array([rnd.uniform(-3, 3) for _ in range(3)])
        b = np.array([rnd.uniform(-3, 3) for _ in range(3)])
        _igual(rs.fora(a, b, pecas), recorte_malha._fora_referencia(a, b, pecas))
        # peças como listas de quádruplas também
        listas = [[tuple(float(v) for v in linha) for linha in p] for p in pecas]
        _igual(rs.fora(a, b, listas), recorte_malha._fora_referencia(a, b, pecas))


# ------------------------------------------------------------------------------------------------------ reserva
def test_reserva_em_python_sem_a_biblioteca():
    """ESTRUCTO_NUCLEO=python desliga a biblioteca: tudo roda na referência (o instalador sem ela faz o mesmo)."""
    codigo = ("from estructo.geometria import nucleo, recorte_malha, encontros;"
              "from estructo.fundacoes.sapatas.sapatacalc import design;"
              "assert not nucleo.DISPONIVEL and recorte_malha._rs is None and encontros._rs is None "
              "and design._rs is None; print('ok')")
    r = subprocess.run([sys.executable, "-c", codigo], capture_output=True, text=True,
                       env={**os.environ, "ESTRUCTO_NUCLEO": "python"})
    assert r.returncode == 0 and r.stdout.strip() == "ok", r.stderr
