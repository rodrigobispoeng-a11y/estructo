import numpy as np
import pytest
from estructo.fundacoes.sapatas.sapatacalc.contact import solve_contact


def test_centered_closed_form():
    c = solve_contact(2, 3, 600, 0, 0)
    assert c.qmin == pytest.approx(100)
    assert c.qmax == pytest.approx(100)
    assert c.area == pytest.approx(6)


@pytest.mark.parametrize('e', [0, .1, 1/3, .4, .5, .75, .95, -.1, -.5, -.95])
def test_uniaxial_closed_form(e):
    c = solve_contact(2, 3, 600, 0, e*600)
    if abs(e) <= 1/3:
        qmax = 100*(1+3*abs(e)); width = 2
    else:
        width = 3*(1-abs(e)); qmax = 1200/(3*width)
    assert c.qmax == pytest.approx(qmax, rel=1e-7)
    assert c.area == pytest.approx(width*3, rel=1e-7)
    assert c.residual < 1e-9


def test_biaxial_corner_tetrahedron_oracle():
    # q=2400(x+y-1) in triangle (1,1),(1,0),(0,1).
    # Load = base_area * peak / 3 = 400; pressure centroid=(.75,.75).
    c = solve_contact(2, 2, 400, -300, 300)
    assert c.qmax == pytest.approx(2400, rel=1e-8)
    assert c.area == pytest.approx(.5, rel=1e-8)
    assert c.a == pytest.approx(-2400, rel=1e-8)
    assert c.b == pytest.approx(2400, rel=1e-8)
    assert c.c == pytest.approx(2400, rel=1e-8)


@pytest.mark.parametrize('sx,sy', [(1,1),(-1,1),(1,-1),(-1,-1)])
def test_independent_midpoint_quadrature(sx, sy):
    B,L,N,ex,ey = 2,3,600,.2*sx,.3*sy
    c = solve_contact(B,L,N,-N*ey,N*ex)
    n = 800
    x = np.linspace(-B/2+B/(2*n), B/2-B/(2*n), n)
    y = np.linspace(-L/2+L/(2*n), L/2-L/(2*n), n)
    X,Y = np.meshgrid(x,y)
    # Independent rectangular quadrature, not production polygon integration.
    q = np.maximum(0,c.a+c.b*X+c.c*Y)
    dA = B*L/n**2
    assert q.sum()*dA == pytest.approx(N, rel=1e-5)
    assert (q*X).sum()*dA == pytest.approx(N*ex, rel=1e-5)
    assert (q*Y).sum()*dA == pytest.approx(N*ey, rel=1e-5)


@pytest.mark.parametrize('scale', [.001, .1, 100, 10000])
def test_force_scale_invariance(scale):
    a = solve_contact(2,3,600,-180,120)
    b = solve_contact(2,3,600*scale,-180*scale,120*scale)
    assert b.area == pytest.approx(a.area)
    assert b.qmax == pytest.approx(a.qmax*scale)


def test_axis_swap_and_moment_signs():
    a = solve_contact(2,3,600,-180,120)
    b = solve_contact(3,2,600,-120,180)
    assert a.area == pytest.approx(b.area)
    assert a.qmax == pytest.approx(b.qmax)
    assert a.b == pytest.approx(b.c)


@pytest.mark.parametrize('args', [(0,3,600,0,0),(2,3,0,0,0),(2,3,-1,0,0),
    (2,3,600,0,600),(2,3,600,900,0),(2,3,600,0,601),(2,3,float('nan'),0,0)])
def test_invalid_or_no_equilibrium(args):
    with pytest.raises(ValueError): solve_contact(*args)
