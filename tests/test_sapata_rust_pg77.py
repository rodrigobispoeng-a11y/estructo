"""PG.77: as contas da sapata trapezoidal no núcleo compilado são, bit a bit, as da referência em numpy (que continua no
módulo): peso próprio no polígono e no retângulo, área da seção e a bissecção do momento resistente da seção real."""
import math
import os
import random

import numpy as np
import pytest

from estructo.fundacoes.sapatas.sapatacalc import design as dz, forma as fm
from estructo.geometria import nucleo

if nucleo.modulo() is None and os.environ.get("ESTRUCTO_EXIGIR_NUCLEO") == "1":
    raise RuntimeError("ESTRUCTO_EXIGIR_NUCLEO=1 e a biblioteca estructo_nucleo não foi encontrada")
precisa = pytest.mark.skipif(fm._AREA_RS is None, reason="estructo_nucleo (Rust) não compilado neste ambiente")


def _forma(rnd):
    B, L = rnd.choice((2.0, 3.5, rnd.uniform(1, 6))), rnd.choice((2.0, 1.25, rnd.uniform(1, 6)))
    h = rnd.uniform(0.3, 1.2)
    px0, px1 = sorted(rnd.uniform(-B / 2, B / 2) for _ in range(2))
    py0, py1 = sorted(rnd.uniform(-L / 2, L / 2) for _ in range(2))
    if rnd.random() < 0.2:               # pilar na divisa: a plataforma encosta na borda
        px0 = -B / 2
    return fm.Forma(B, L, h, h * rnd.uniform(0.3, 1.0), px0, px1, py0, py1)


def _hex(v):
    return [float(x).hex() for x in v]


@precisa
def test_area_da_secao(monkeypatch):
    rnd = random.Random(1)
    casos = []
    for _ in range(400):
        f, eixo = _forma(rnd), rnd.randrange(2)
        s = rnd.choice((0.0, f.px0, f.py1, np.float64(rnd.uniform(-3, 3)), rnd.uniform(-3, 3)))
        a, b = sorted(rnd.uniform(-3, 3) for _ in range(2))
        casos.append((f, eixo, s, rnd.choice((4001, 4001, 200, 2)), rnd.choice((None, None, (a, b)))))
    rust = [f._area_secao(*c) for f, *c in casos]
    assert all(type(v) is float for v in rust)
    monkeypatch.setattr(fm, "_AREA_RS", None)
    assert _hex(rust) == _hex(f._area_secao(*c) for f, *c in casos)


@precisa
def test_peso_no_retangulo_e_no_poligono(monkeypatch):
    rnd = random.Random(2)
    casos = []
    for _ in range(60):
        p = fm.PesoVariavel(_forma(rnd), rnd.uniform(20, 35))
        B, L = p.forma.B, p.forma.L
        for _ in range(6):
            x0, x1 = sorted(rnd.choice((rnd.uniform(-B / 2, B / 2), -B / 2, B / 2, 0.0)) for _ in range(2))
            y0, y1 = sorted(rnd.choice((rnd.uniform(-L / 2, L / 2), -L / 2, L / 2)) for _ in range(2))
            # contorno de punção: retângulo com cantos arredondados, também passando da base
            a, b, r = rnd.uniform(0.05, 0.5), rnd.uniform(0.05, 0.5), rnd.choice((0.0, rnd.uniform(0, 1.5)))
            cx, cy = rnd.uniform(-B / 2, B / 2), rnd.uniform(-L / 2, L / 2)
            quinas = [(cx + a, cy + b, 0), (cx - a, cy + b, 1), (cx - a, cy - b, 2), (cx + a, cy - b, 3)]
            n = 16 if r else 0
            pol = [(x + r * math.cos((k + (i / n if n else 0)) * math.pi / 2),
                    y + r * math.sin((k + (i / n if n else 0)) * math.pi / 2)) for x, y, k in quinas for i in range(n + 1)]
            casos.append((p, (x0, x1, y0, y1), pol))
    contar = [(p._retangulo(*r), p._poligono(c)) for p, r, c in casos]
    assert all(fm._PESO_POLIGONO_RS(p.xs, p.ys, p.cx, p.cy, p.q, c) is not None for p, _r, c in casos)
    monkeypatch.setattr(fm, "_PESO_RETANGULO_RS", None)
    monkeypatch.setattr(fm, "_PESO_POLIGONO_RS", None)
    for (p, r, c), (ret, pol) in zip(casos, contar):
        assert _hex(ret) == _hex(p._retangulo(*r))
        assert pol.hex() == p._poligono(c).hex()
    assert sum(pol > 0 for _r, pol in contar) > 250


@precisa
def test_armadura_da_secao_real(monkeypatch):
    assert nucleo.ddot_conferido() is not None
    chamadas = []
    original = dz._rs.sapata_bloco_do_momento
    rnd = random.Random(3)
    casos = []
    for _ in range(150):
        f, eixo = _forma(rnd), rnd.randrange(2)
        u, t = f.perfil(eixo, rnd.uniform(f.px0, f.px1) if eixo == 0 else rnd.uniform(f.py0, f.py1))
        mat = dz.Materiais(rnd.choice((20.0, 25.0, 40.0, 60.0)), 500.0, 1.4, 1.15, 12.5, 8.0)
        casos.append((rnd.choice((0.0, rnd.uniform(1, 400), rnd.uniform(400, 6000))), u, t, float(t.max()) - 0.06, mat))

    class Contado:
        def __getattr__(self, nome):
            chamadas.append(nome)
            return original if nome == "sapata_bloco_do_momento" else getattr(nucleo.modulo(), nome)
    monkeypatch.setattr(dz, "_rs", Contado())
    rust = [repr(dz._armadura_flexao_secao(*c)) for c in casos]
    assert chamadas.count("sapata_bloco_do_momento") > 80
    monkeypatch.setattr(dz, "_rs", None)
    assert rust == [repr(dz._armadura_flexao_secao(*c)) for c in casos]


@precisa
def test_contorno_em_listas_ou_com_numero_do_numpy():
    p = fm.PesoVariavel(fm.Forma(2.0, 2.0, 0.6, 0.3, -0.3, 0.3, -0.3, 0.3), 25.0)
    pol = [(-0.3, -0.3), (0.3, -0.3), (0.3, 0.3), (-0.3, 0.3)]
    assert p._poligono([list(q) for q in pol]) == p._poligono(pol) == p._poligono([tuple(map(np.float64, q)) for q in pol]) > 0
    assert fm._PESO_POLIGONO_RS(p.xs, p.ys, p.cx, p.cy, p.q, [("a", 1.0)]) is None
