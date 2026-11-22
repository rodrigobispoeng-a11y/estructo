"""D-480 (hipótese): blocos com as estacas numa grade retangular completa de mais de 4 estacas (2 × 3, 3 × 3, 3 × 4) têm
os tirantes da treliça (`bielas._arestas_estacas`, modo «contorno») entre estacas vizinhas na mesma linha em x e em y,
sem diagonais, como os blocos em grade do escritório (B10 3-3 da prancha 006; B6 6 × 4); as diagonais dos painéis são
escoras horizontais de concreto (biela, só compressão), para a grade não ser um mecanismo no plano.

Oráculos à mão:
- topologia: numa grade nx × ny há ny·(nx − 1) tirantes em x e nx·(ny − 1) em y: 2 × 3 → 2·2 + 3·1 = 7; 3 × 3 →
  3·2 + 3·2 = 12; 3 × 4 → 3·3 + 4·2 = 17; e 2·(nx − 1)·(ny − 1) escoras: 4, 8 e 12;
- simetria: pilar quadrado centrado e só N, os tirantes simétricos em relação aos eixos têm a mesma força;
- equilíbrio: a solução sai com resíduo nulo também com cortante e momento (antes, sem as escoras, Mx no 2 × 3 dava
  «mecanismo»).
"""
import math

import pytest

from estructo.fundacoes.blocos import armacao as ar
from estructo.fundacoes.blocos import bielas as bi
from estructo.fundacoes.blocos.contrato import Bloco, Carregamento, Esforcos, Estaca, PilarNoBloco, retangulo


def _bloco(nx, ny, s=1.5, d=0.6, h=1.8):
    xs = [(i - (nx - 1) / 2) * s for i in range(nx)]
    ys = [(j - (ny - 1) / 2) * s for j in range(ny)]
    est = tuple(Estaca(f"E{k}", x, y, d) for k, (x, y) in enumerate([(x, y) for y in ys for x in xs], 1))
    a, b = max(xs) + d / 2 + 0.15, max(ys) + d / 2 + 0.15
    return Bloco("B", ((-a, -b), (a, -b), (a, b), (-a, b)), h, est,
                 (PilarNoBloco("P1", 0.0, 0.0, retangulo(0.6, 0.6)),), embutimento=0.05, cobrimento=0.03)


def _calc(b, **esf):
    return bi.calcular(b, Carregamento("c", {"P1": Esforcos(**esf)}, com_peso_proprio=False))


def _entre_estacas(r, tipo):
    m = r.modelo
    return [x for x in r.barras if x.barra.tipo == tipo
            and m.nos[x.barra.i].tipo == m.nos[x.barra.j].tipo == "estaca"]


@pytest.mark.parametrize("nx, ny, tirantes, escoras", [(3, 2, 7, 4), (3, 3, 12, 8), (4, 3, 17, 12)])
def test_tirantes_na_grade_sem_diagonais(nx, ny, tirantes, escoras):
    r = _calc(_bloco(nx, ny), N=1000.0 * nx * ny)
    m = r.modelo
    tir = _entre_estacas(r, "tirante")
    assert len(tir) == tirantes
    for t in tir:
        (xi, yi, _), (xj, yj, _) = m.nos[t.barra.i].xyz, m.nos[t.barra.j].xyz
        assert abs(xi - xj) < 1e-9 or abs(yi - yj) < 1e-9                    # paralelo a x ou a y
        assert math.isclose(math.hypot(xi - xj, yi - yj), 1.5)               # só vizinhas
    esc = _entre_estacas(r, "biela")
    assert len(esc) == escoras and all(e.forca <= 1e-3 for e in esc)          # escoras só comprimem
    assert all(k[0] in ("x", "y") for k in ar.linhas_tirantes(r))


def test_simetria_3x3():
    r = _calc(_bloco(3, 3), N=9000.0)
    m = r.modelo
    f = {frozenset((m.nos[t.barra.i].id, m.nos[t.barra.j].id)): t.forca for t in _entre_estacas(r, "tirante")}
    borda = [f[frozenset(p)] for p in (("E1", "E2"), ("E2", "E3"), ("E7", "E8"), ("E8", "E9"),
                                        ("E1", "E4"), ("E4", "E7"), ("E3", "E6"), ("E6", "E9"))]
    meio = [f[frozenset(p)] for p in (("E4", "E5"), ("E5", "E6"), ("E2", "E5"), ("E5", "E8"))]
    assert max(borda) - min(borda) < 1e-3 * max(borda)
    assert max(meio) - min(meio) < 1e-3 * max(meio)
    assert min(borda + meio) > 0


@pytest.mark.parametrize("esf", [dict(Vx=100.0), dict(Vy=100.0), dict(Mx=300.0), dict(My=300.0), dict(T=10.0)])
@pytest.mark.parametrize("nx, ny", [(3, 2), (3, 3), (4, 3)])
def test_equilibrio_com_cortante_e_momento(nx, ny, esf):
    r = _calc(_bloco(nx, ny), N=1000.0 * nx * ny, **esf)
    assert r.residuo < 1e-6 * 1000.0 * nx * ny


def test_dois_por_dois_sem_escoras():
    """2 × 2: o casco já fecha; sem escoras, para não mexer nos resultados aprovados do bloco de 4 estacas."""
    r = _calc(_bloco(2, 2), N=4000.0, Mx=200.0)
    assert len(_entre_estacas(r, "tirante")) == 4 and _entre_estacas(r, "biela") == []


def test_fora_de_grade_segue_o_contorno():
    """5 estacas (quadrado com central) não é grade completa: tirantes pelo casco e Delaunay, como antes."""
    pts = [(-0.9, -0.9), (0.9, -0.9), (0.0, 0.0), (-0.9, 0.9), (0.9, 0.9)]
    est = tuple(Estaca(f"E{k}", x, y, 0.4) for k, (x, y) in enumerate(pts, 1))
    b = Bloco("B", ((-1.25, -1.25), (1.25, -1.25), (1.25, 1.25), (-1.25, 1.25)), 1.2, est,
              (PilarNoBloco("P1", 0.0, 0.0, retangulo(0.4, 0.4)),), embutimento=0.05, cobrimento=0.03)
    r = _calc(b, N=3000.0)
    assert len(_entre_estacas(r, "tirante")) == 8 and _entre_estacas(r, "biela") == []


@pytest.mark.parametrize("as_t, esperado", [
    # ø10 (bitola da gaiola) daria ⌈1,2/0,785⌉ = 2 barras; ø8: ⌈1,2/0,503⌉ = 3 ≥ 3 → 3 ø8
    (1.2, (8.0, 3)),
    # ø10 daria 1 barra; nem ø8 chega a 3 (⌈0,5/0,503⌉ = 1): 3 ø8, o mínimo na bitola mínima
    (0.5, (8.0, 3)),
    # ø10 já dá ⌈4,0/0,785⌉ = 6 ≥ 3: fica como estava
    (4.0, (10.0, 6)),
])
def test_minimo_de_tres_barras_no_tirante(as_t, esperado):
    """D-480 (Eng. Rodrigo, 22/11/2026): pelo menos 3 barras por faixa, a bitola descendo até 8 mm. Geometria do B10
    (`tests.test_blocos_maior`, faixa 1,2 × 60 = 72 cm, gaiola ø10 C/25), oráculo pelas áreas das barras."""
    import tests.test_blocos_maior as tm
    nec = ar.Necessidades(as_dist_x=5.0, as_dist_y=5.0, as_face=1.5,
                          faixas=(ar.Faixa("x", -0.75, as_t), ar.Faixa("x", 0.75, as_t), ar.Faixa("y", -1.5, as_t),
                                  ar.Faixa("y", 0.0, as_t), ar.Faixa("y", 1.5, as_t)))
    arm = ar.armar_bloco(tm._b10(), nec)
    faixas = {(p.bitola, p.quantidade) for p in arm.pecas if p.familia.startswith("faixa")}
    assert faixas == {esperado}


def test_malha_superior_com_passo_regular():
    """Eng. Rodrigo, 22/11/2026: «a malha superior do bloco deve ter espaçamento regular». O ∩ da gaiola fica no passo
    regular (bordas da gaiola, n barras por igual); só o que cairia sobre uma barra de tirante (as pernas descem no
    mesmo plano junto das faces) sai de lado, para fora do livre (øg + øt)/2 + a_h de todas elas."""
    import tests.test_blocos_maior as tm
    from estructo.aplicacoes import bloco_maior_desenho as bm
    b = tm._b10()
    g = bm.GeometriaB10(b, list(ar.armar_bloco(b, tm.NEC).pecas))
    for d in ("x", "y"):
        peca = g.gx if d == "x" else g.gy
        x0, y0, x1, y1 = g.caixa
        lo, hi = (y0, y1) if d == "x" else (x0, x1)
        a, bb = lo + g._borda(d), hi - g._borda(d)
        n = peca.quantidade
        regular = [a + (bb - a) * i / (n - 1) for i in range(n)]
        fg = peca.bitola / 1000.0
        barras = [(w, p.bitola / 1000.0) for p in g.tirantes[d] for w in g.posicoes_tirante(p)]
        movidas = 0
        for r_, u in zip(regular, g.posicoes_gaiola_cima(d)):
            if abs(r_ - u) < 1e-9:
                continue
            movidas += 1
            folgas = [abs(u - w) - (fg + fm) / 2.0 - max(ar.LIVRE_MIN / 100.0, max(fg, fm), 1.2 * ar.DMAX_AGREGADO / 100.0)
                      for w, fm in barras]
            assert min(folgas) > -1e-9                               # fora do livre de todas as barras de tirante
        assert movidas <= len(barras)
