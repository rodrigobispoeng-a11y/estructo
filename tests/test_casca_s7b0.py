"""S.7b0 (ADR-0012): elemento de casca plana MITC4 + membrana com modos incompatíveis e drilling. Oráculos
independentes, calculados à mão ou tirados de livro:

1. Testes de remendo de MacNeal e Harder (1985, *A proposed standard set of problems to test finite element
   accuracy*, Finite Elements in Analysis and Design 1): retângulo 0,24 × 0,12 com 4 nós internos em
   (0,04; 0,02), (0,18; 0,03), (0,16; 0,08), (0,08; 0,08); E = 10⁶, ν = 0,25, t = 0,001.
   - membrana: u = 10⁻³(x + y/2), v = 10⁻³(y + x/2) nos nós do contorno; nos internos, o mesmo campo; tensões
     σx = σy = 1333, τxy = 400 (E/(1 − ν²)·(εx + ν·εy) = 10⁶/0,9375·1,25·10⁻³ = 1333,3; G·γ = 400 000·10⁻³ = 400);
   - flexão: w = 10⁻³(x² + xy + y²)/2, θx = ∂w/∂y, θy = −∂w/∂x no contorno; nos internos, o mesmo campo; momentos
     por metro mx = my = 1,111·10⁻⁷ e mxy = 3,333·10⁻⁸ (D = E·t³/(12(1 − ν²)) = 8,889·10⁻⁵; κx = θy,x = −10⁻³,
     κy = −θx,y = −10⁻³, κxy = θy,y − θx,x = −10⁻³; mx = D(κx + ν·κy) = −1,111·10⁻⁷ etc., com o sinal do campo).
2. Placa quadrada de lado a, fina (a/t = 100), sob pressão uniforme q, ν = 0,3 (Timoshenko e Woinowsky-Krieger,
   *Theory of Plates and Shells*, 2.ª ed., 1959): flecha no centro w = 0,00406·q·a⁴/D apoiada (tabela 8) e
   0,00126·q·a⁴/D engastada (tabela 35).
3. Placa em balanço (faixa de largura b, ν = 0, comprimento L) sob pressão triangular de p0 no engaste a 0 na ponta,
   como o empuxo num muro: flecha da ponta p0·b·L⁴/(30·E·I) (carga triangular com o máximo no engaste) + parcela de
   cortante ∫V/(κ·G·A) = p0·b·L²/6/(κ·G·b·t), com I = b·t³/12. Viga de Timoshenko e Gere,
   *Mechanics of Materials*, tabela de vigas em balanço.
4. Viga-parede em balanço no plano (MacNeal e Harder, viga reta, cortante no plano): L = 6, altura 0,2, t = 0,1,
   E = 10⁷, ν = 0,3, P = 1 na ponta: δ = P·L³/(3·E·I) + P·L/(κ·G·A) = 0,1080 + 0,0001 = 0,1081 (o valor de
   referência do artigo).
5. Telhado de Scordelis-Lo (MacNeal e Harder): cilindro R = 25, L = 50, ângulo 40°, t = 0,25, E = 4,32·10⁸, ν = 0,
   peso 90 por área, apoiado em diafragmas nas pontas: deslocamento vertical no meio do bordo livre 0,3024
   (valor de referência; os elementos planos convergem a ele com o refino).
"""
import math

import numpy as np
import pytest

from estructo.analitico.solver import casca as cs
from estructo.analitico.solver import nucleo as nu

PRESO = (True,) * 6


def _patch():
    nos = [(0.0, 0.0, 0.0), (0.24, 0.0, 0.0), (0.24, 0.12, 0.0), (0.0, 0.12, 0.0),
           (0.04, 0.02, 0.0), (0.18, 0.03, 0.0), (0.16, 0.08, 0.0), (0.08, 0.08, 0.0)]
    quads = [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7)]
    return nos, quads


def test_remendo_de_membrana():
    nos, quads = _patch()
    cascas = [cs.Casca(q, 1e6, 0.25, 0.001) for q in quads]
    campo = lambda x, y: (1e-3 * (x + y / 2), 1e-3 * (y + x / 2))   # noqa: E731
    p = nu.Problema(nos, [], cascas=cascas)
    # contorno: u e v prescritos por molas muito rígidas com a força equivalente; w e rotações presos
    for k, (x, y, _z) in enumerate(nos):
        if k < 4:
            p.restricoes[k] = PRESO
        else:
            p.restricoes[k] = (False, False, True, True, True, False)
    # deslocamento prescrito: resolve-se com o contorno movido (carga = −K·u_prescrito) pela via de molas
    kmola = 1e12
    for k in range(4):
        u, v = campo(*nos[k][:2])
        p.restricoes[k] = (False, False, True, True, True, True)
        p.molas[k] = (kmola, kmola, 0, 0, 0, 0)
        p.cargas[k] = (kmola * u, kmola * v, 0, 0, 0, 0)
    r = nu.resolver(p)
    for k in range(4, 8):
        u, v = campo(*nos[k][:2])
        assert r.deslocamentos[k][0] == pytest.approx(u, rel=1e-6)
        assert r.deslocamentos[k][1] == pytest.approx(v, rel=1e-6)
    for e in r.cascas:          # tensor global [[1333, 400], [400, 1333]] levado aos eixos locais do elemento
        rot = np.array(e["eixos"]).reshape(3, 3)[:2, :2]
        s_loc = rot @ np.array([[1333.3333, 400.0], [400.0, 1333.3333]]) @ rot.T
        assert e["nx"] / 0.001 == pytest.approx(s_loc[0, 0], rel=1e-5)
        assert e["ny"] / 0.001 == pytest.approx(s_loc[1, 1], rel=1e-5)
        assert e["nxy"] / 0.001 == pytest.approx(s_loc[0, 1], rel=1e-5)


def test_remendo_de_flexao():
    nos, quads = _patch()
    cascas = [cs.Casca(q, 1e6, 0.25, 0.001) for q in quads]

    def campo(x, y):
        w = 1e-3 * (x * x + x * y + y * y) / 2
        return w, 1e-3 * (x / 2 + y), -1e-3 * (x + y / 2)    # w, θx = ∂w/∂y, θy = −∂w/∂x

    p = nu.Problema(nos, [], cascas=cascas)
    kmola = 1e8
    for k in range(8):
        p.restricoes[k] = (True, True, False, False, False, True)
    for k in range(4):
        w, tx, ty = campo(*nos[k][:2])
        p.molas[k] = (0, 0, kmola, kmola, kmola, 0)
        p.cargas[k] = (0, 0, kmola * w, kmola * tx, kmola * ty, 0)
    r = nu.resolver(p)
    for k in range(4, 8):
        w, tx, ty = campo(*nos[k][:2])
        assert r.deslocamentos[k][2] == pytest.approx(w, rel=1e-4, abs=1e-12)
        assert r.deslocamentos[k][3] == pytest.approx(tx, rel=1e-4)
        assert r.deslocamentos[k][4] == pytest.approx(ty, rel=1e-4)
    d = 1e6 * 0.001 ** 3 / (12 * (1 - 0.25 ** 2))
    mx = my = d * (-1e-3 - 0.25e-3)          # κx = κy = −10⁻³; κxy = θy,y − θx,x = −0,5·10⁻³ − 0,5·10⁻³ = −10⁻³
    mxy = d * (1 - 0.25) / 2 * (-1e-3)
    for e in r.cascas:          # tensor de momentos global levado aos eixos locais do elemento
        rot = np.array(e["eixos"]).reshape(3, 3)[:2, :2]
        m_loc = rot @ np.array([[mx, mxy], [mxy, my]]) @ rot.T
        assert e["mx"] == pytest.approx(m_loc[0, 0], rel=1e-4)
        assert e["my"] == pytest.approx(m_loc[1, 1], rel=1e-4)
        assert e["mxy"] == pytest.approx(m_loc[0, 1], rel=1e-4, abs=1e-12)


def _placa(n, a=1.0, t=0.01, e=1e7, nu_=0.3, q=1.0, engastada=False):
    h = a / n
    nos = [(i * h, j * h, 0.0) for j in range(n + 1) for i in range(n + 1)]
    idx = lambda i, j: j * (n + 1) + i   # noqa: E731
    cascas = [cs.Casca((idx(i, j), idx(i + 1, j), idx(i + 1, j + 1), idx(i, j + 1)), e, nu_, t, (q,) * 4)
              for j in range(n) for i in range(n)]
    p = nu.Problema(nos, [], cascas=cascas)
    for k, (x, y, _z) in enumerate(nos):
        borda_x, borda_y = x in (0.0, a) or abs(x - a) < 1e-12, y in (0.0, a) or abs(y - a) < 1e-12
        r = [True, True, False, False, False, True]           # membrana e drilling presos (placa pura)
        if borda_x or borda_y:
            r[2] = True
            if engastada:
                r[3] = r[4] = True
            else:                                              # apoio "duro": rotação tangente ao bordo presa
                if borda_x:
                    r[3] = True
                if borda_y:
                    r[4] = True
        p.restricoes[k] = tuple(r)
    d = e * t ** 3 / (12 * (1 - nu_ ** 2))
    return nu.resolver(p), idx(n // 2, n // 2), q * a ** 4 / d


@pytest.mark.parametrize("engastada, coef", [(False, 0.00406), (True, 0.00126)])
def test_placa_de_timoshenko(engastada, coef):
    r, centro, escala = _placa(16, engastada=engastada)
    assert r.deslocamentos[centro][2] / escala == pytest.approx(coef, rel=0.02)


def test_convergencia_da_placa_apoiada():
    erros = []
    for n in (4, 8, 16):
        r, centro, escala = _placa(n)
        erros.append(abs(r.deslocamentos[centro][2] / escala - 0.00406))
    assert erros[2] < erros[1] < erros[0] or erros[2] < 0.01 * 0.00406


def test_placa_em_balanco_sob_empuxo_triangular():
    """Faixa 1,0 × 5,0 (b × L), t = 0,10, ν = 0, engastada em y = 0, pressão p0 = 10 em y = 0 caindo a 0 em y = L."""
    b, L, t, e, p0, nx, ny = 1.0, 5.0, 0.10, 2.5e7, 10.0, 2, 20
    nos = [(i * b / nx, j * L / ny, 0.0) for j in range(ny + 1) for i in range(nx + 1)]
    idx = lambda i, j: j * (nx + 1) + i   # noqa: E731
    pr = lambda y: p0 * (1 - y / L)       # noqa: E731
    cascas = []
    for j in range(ny):
        for i in range(nx):
            q = (idx(i, j), idx(i + 1, j), idx(i + 1, j + 1), idx(i, j + 1))
            cascas.append(cs.Casca(q, e, 0.0, t, tuple(pr(nos[k][1]) for k in q)))
    p = nu.Problema(nos, [], cascas=cascas)
    for k, (_x, y, _z) in enumerate(nos):
        p.restricoes[k] = PRESO if y == 0.0 else (True, True, False, False, False, True)
    r = nu.resolver(p)
    ei = e * b * t ** 3 / 12
    w = p0 * b * L ** 4 / (30 * ei) + p0 * b * L ** 2 / 6 / (cs.KAPPA * e / 2 * b * t)
    for i in range(nx + 1):
        assert r.deslocamentos[idx(i, ny)][2] == pytest.approx(w, rel=0.01)
    # momento por metro no centro do primeiro elemento (y = yc): M = ∫ p(s)·(s − yc) ds de yc a L = p0·(L − yc)³/(6·L)
    yc = L / ny / 2
    m_c = p0 * (L - yc) ** 3 / (6 * L)
    assert abs(r.cascas[0]["my"]) == pytest.approx(m_c, rel=0.02)


def test_viga_parede_em_balanco_no_plano():
    L, h, t, e, nu_, P = 6.0, 0.2, 0.1, 1e7, 0.3, 1.0
    n = 6
    nos = [(i * L / n, j * h, 0.0) for j in range(2) for i in range(n + 1)]
    idx = lambda i, j: j * (n + 1) + i   # noqa: E731
    cascas = [cs.Casca((idx(i, 0), idx(i + 1, 0), idx(i + 1, 1), idx(i, 1)), e, nu_, t) for i in range(n)]
    p = nu.Problema(nos, [], cascas=cascas)
    for k, (x, _y, _z) in enumerate(nos):
        p.restricoes[k] = PRESO if x == 0.0 else (False, False, True, True, True, False)
    p.cargas[idx(n, 0)] = (0, P / 2, 0, 0, 0, 0)
    p.cargas[idx(n, 1)] = (0, P / 2, 0, 0, 0, 0)
    r = nu.resolver(p)
    i_ = t * h ** 3 / 12
    g = e / (2 * (1 + nu_))
    delta = P * L ** 3 / (3 * e * i_) + P * L / (cs.KAPPA * g * t * h)
    assert delta == pytest.approx(0.1081, rel=1e-3)
    ponta = (r.deslocamentos[idx(n, 0)][1] + r.deslocamentos[idx(n, 1)][1]) / 2
    assert ponta == pytest.approx(delta, rel=0.02)


def test_scordelis_lo():
    R, L, ang, t, e, peso = 25.0, 50.0, math.radians(40.0), 0.25, 4.32e8, 90.0
    n = 12                                                    # um quarto: n × n
    nos = [(R * math.sin(ang * j / n), L / 2 * i / n, R * math.cos(ang * j / n))
           for j in range(n + 1) for i in range(n + 1)]
    idx = lambda i, j: j * (n + 1) + i   # noqa: E731
    cascas = [cs.Casca((idx(i, j), idx(i + 1, j), idx(i + 1, j + 1), idx(i, j + 1)), e, 0.0, t)
              for j in range(n) for i in range(n)]
    p = nu.Problema(nos, [], cascas=cascas)
    # peso próprio como cargas nodais (área tributária × peso), vertical para baixo
    area = {k: 0.0 for k in range(len(nos))}
    for c in cascas:
        x = np.array([nos[k] for k in c.nos])
        a = 0.5 * np.linalg.norm(np.cross(x[2] - x[0], x[3] - x[1]))
        for k in c.nos:
            area[k] += a / 4
    for k in area:
        p.cargas[k] = (0, 0, -peso * area[k], 0, 0, 0)
    for k, (x, y, z) in enumerate(nos):
        r = [False] * 6
        i, j = k % (n + 1), k // (n + 1)
        if i == 0:                         # diafragma em y = 0: ux = uz = 0
            r[0] = r[2] = True
        if i == n:                         # simetria em y = L/2: uy = 0, rx = 0, rz = 0
            r[1] = r[3] = r[5] = True
        if j == 0:                         # simetria em x = 0: ux = 0, ry = 0, rz = 0
            r[0] = r[4] = r[5] = True
        p.restricoes[k] = tuple(r)
    res = nu.resolver(p)
    w = -res.deslocamentos[idx(n, n)][2]
    assert w == pytest.approx(0.3024, rel=0.03)


def test_recusas():
    nos = [(0, 0, 0), (1, 0, 0), (1, 1, 0.2), (0, 1, 0)]
    with pytest.raises(ValueError, match="empenada"):
        nu.resolver(nu.Problema(nos, [], cascas=[cs.Casca((0, 1, 2, 3), 1e7, 0.2, 0.1)]))
    concavo = [(0, 0, 0), (2, 0, 0), (0.3, 0.3, 0), (0, 2, 0)]
    with pytest.raises(ValueError, match="jacobiano"):
        nu.resolver(nu.Problema(concavo, [], cascas=[cs.Casca((0, 1, 2, 3), 1e7, 0.2, 0.1)]))
    nos = [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)]
    with pytest.raises(ValueError, match="inválidos"):
        nu.resolver(nu.Problema(nos, [], cascas=[cs.Casca((0, 1, 2, 3), 1e7, 0.6, 0.1)]))
