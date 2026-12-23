"""EM.29 (23/12/2026): a polilinha levada ao papel e virada em caminho com as contas do numpy.

Oráculo: o ezdxf (`LWPolyline.transform` e `make_path` originais), com os números iguais bit a bit."""
import math
import random

import ezdxf
import pytest
from ezdxf.entities.lwpolyline import LWPolyline
from ezdxf.math import Matrix44
from ezdxf.math.transformtools import NonUniformScalingError
from ezdxf.path.converter import make_path

from estructo.desenho import copias_ezdxf as ce


@pytest.fixture
def do_ezdxf():
    """(transform, make_path da polilinha, has_arc) do ezdxf, mesmo se outro teste já ligou os rápidos."""
    def original(f):
        while f.__module__ == ce.__name__:
            f = next(c.cell_contents for c in f.__closure__ if callable(c.cell_contents))
        return f
    return original(LWPolyline.transform), original(make_path.dispatch(LWPolyline))


def _polilinha(r, msp):
    arcos, larguras = r.random() < 0.3, r.random() < 0.4
    q = lambda: r.choice([0.0, -0.0, 1e-9, r.uniform(-1e5, 1e5), r.uniform(-1, 1), float(r.randint(-90, 90))])  # noqa: E731
    pontos = [(q(), q(), r.choice([0, 0.5, 2.0]) if larguras else 0, r.choice([0, 1.5]) if larguras else 0,
               r.choice([0, 0, 1e-8, 0.4, -1.0]) if arcos else 0) for _ in range(r.randint(0, 12))]
    if pontos and r.random() < 0.2:
        pontos.append(pontos[0])
    atributos = {}
    if r.random() < 0.3:
        atributos["elevation"] = r.uniform(-5, 5)
    if r.random() < 0.2:
        atributos["const_width"] = r.uniform(0, 3)
    if r.random() < 0.2:
        atributos["thickness"] = r.uniform(-3, 3)
    if r.random() < 0.15:
        atributos["extrusion"] = r.choice([(0, 0, -1), (1, 0, 0), (0.3, 0.2, 0.9)])
    return msp.add_lwpolyline(pontos, close=r.random() < 0.5, dxfattribs=atributos)


def _matriz(r):
    e = r.choice([1.0, 50.0, 0.02, r.uniform(0.01, 100)])
    sx, sy = r.choice([(e, e), (e, e), (-e, e), (e, 2 * e)])
    m = Matrix44.scale(sx, sy, e) @ Matrix44.z_rotate(r.choice([0, math.pi / 2, r.uniform(-4, 4)]))
    if r.random() < 0.1:
        m = m @ Matrix44.x_rotate(0.5)
    return m @ Matrix44.translate(r.uniform(-1e4, 1e4), r.uniform(-1e4, 1e4), r.choice([0, 0, 3.0]))


def _estado(p):
    return (p.lwpoints.values.tobytes(), p.lwpoints.values.shape,
            sorted((k, tuple(v) if hasattr(v, "xyz") else v) for k, v in p.dxfattribs().items() if k not in ("handle", "owner")))


def _tentar(f, *a):
    try:
        return f(*a)
    except NonUniformScalingError:
        return "escala"


def _do_caminho(f, polilinha):
    try:
        p = f(polilinha)
    except ValueError as erro:                  # o ezdxf recusa o arco de raio quase zero
        return str(erro)
    return [tuple(v) for v in p._vertices], list(p._commands), list(p._start_index)


def test_iguais_as_do_ezdxf_bit_a_bit(do_ezdxf):
    transform, caminho = do_ezdxf
    rapida, do_caminho = ce._transformar_polilinha(transform), ce._caminho_da_polilinha(caminho)
    r, msp = random.Random(29), ezdxf.new().modelspace()
    comuns = 0
    for _ in range(4000):
        a = _polilinha(r, msp)
        b, m = a.copy(), _matriz(r)
        comuns += len(a) > 1 and not a.dxf.hasattr("extrusion")
        assert (_tentar(transform, a, m) == "escala") == (_tentar(rapida, b, m) == "escala")
        assert _estado(a) == _estado(b)
        assert _do_caminho(caminho, a) == _do_caminho(do_caminho, b)
        assert a.has_width == ce._tem_largura(b)
    assert comuns > 2000


def test_ligar_duas_vezes_nao_empilha():
    ce.acelerar()
    t, c = LWPolyline.transform, make_path.dispatch(LWPolyline)
    ce.acelerar()
    assert LWPolyline.transform is t and make_path.dispatch(LWPolyline) is c
    p = ezdxf.new().modelspace().add_lwpolyline([(0, 0), (1, 0, 0, 0, 0.5), (1, 1)])
    assert p.has_arc and not p.has_width and len(list(make_path(p))) > 2
