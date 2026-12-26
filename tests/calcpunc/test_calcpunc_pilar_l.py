"""Pilar em L (PLANEJAMENTO.md, seção 12, D29 a D37): montador poligonal, L degenerado igual ao
retângulo em todas as posições, fechamentos à mão de u, e* e Wp, exemplo E1, simetrias, escopo
de borda e canto, reentrância (D35), aberturas (D36), colapso progressivo e linhas (D37)."""

import math

import pytest

from estructo.puncao.calcpunc import calculo as calc
from estructo.puncao.calcpunc import geometria as geo
from estructo.puncao.calcpunc import parametros as pm
from exemplos_calcpunc import entrada_exemplo

NBR = pm.CRITERIOS_NBR
ALT = pm.CRITERIOS_ALTERNATIVO
ESPELHO = {"NE": (1, 1), "NO": (-1, 1), "SO": (-1, -1), "SE": (1, -1)}


def entrada_l(bx=60.0, hy=60.0, tx=20.0, ty=20.0, orientacao="NE", posicao="interno",
              crit=NBR, fk=20.0, mxk=7.0, myk=5.0, furos=()) -> calc.Entrada:
    """Exemplo E1 (seção 12.6): h = 18, d = 15, fck = 30, ρ = 0,3 %, Ø8; Fd = 280 kN,
    Myd = 70 kN·m e Mxd = 98 kN·m."""
    laje = calc.Laje(h=18.0, dx=15.0, fck=30.0, rho_x=0.3, rho_y=0.3,
                     pos_x=calc.Barras(10.0, 18.0), pos_y=calc.Barras(10.0, 18.0))
    return calc.Entrada(
        calc.Pilar("PL", bx, hy, None, posicao, tx, ty, orientacao), laje,
        [calc.Carregamento("C1", fk, mxk, myk)], calc.ArmaduraPuncao(pm.ESTRIBO, 8.0),
        list(furos), crit)


def numeros(r: calc.Resultado) -> dict:
    """Os resultados que a tela e o memorial mostram."""
    a = r.armadura
    saida = {"c": r.c.tau_sd, "u0": r.c.u, "c1": r.c1.tau_sd, "u1": r.c1.u,
             "u1_completo": r.c1.u_completo,
             "parcelas": [(p.eixo, p.papel, p.k, p.wp, p.m_calc, abs(p.e_estrela), p.tensao)
                          for v in r.c1.verificacoes for p in v],
             "colapso": r.colapso.as_det if r.colapso else None, "ok": r.ok,
             "erros": len(r.erros)}
    if a is not None:
        saida |= {"n": a.n, "linhas": a.n_linhas, "trd3": a.tau_rd3,
                  "c2": [(c.u, c.tau_sd) for c in a.contornos]}
    return saida


def iguais(a, b, rel=1e-9):
    if isinstance(a, dict):
        assert a.keys() == b.keys()
        for k in a:
            iguais(a[k], b[k], rel)
    elif isinstance(a, (list, tuple)):
        assert len(a) == len(b)
        for x, y in zip(a, b):
            iguais(x, y, rel)
    elif isinstance(a, float):
        assert a == pytest.approx(b, rel=rel, abs=1e-9)
    else:
        assert a == b


# ---------------------------------------------------------------- montador poligonal


@pytest.mark.parametrize("posicao", list(pm.POSICOES))
@pytest.mark.parametrize("r", [0.0, 30.0, 47.5])
def test_poligonal_reproduz_o_retangular_peca_a_peca(posicao, r):
    livres, b, h, d = pm.POSICOES[posicao], 50.0, 20.0, 15.0
    vertices = [(-25.0, -10.0), (25.0, -10.0), (25.0, 10.0), (-25.0, 10.0)]
    for reduz in (False, True):
        ret = geo.contorno_retangular(b, h, r, livres,
                                      geo.reducao_borda(b, h, livres, d) if reduz else None)
        pol = geo.contorno_poligonal(vertices, r, livres, d if reduz else None)
        assert len(ret.pecas) == len(pol.pecas)
        for p, q in zip(ret.pecas, pol.pecas):
            assert type(p) is type(q)
            assert [getattr(p, f) for f in p.__dataclass_fields__] == pytest.approx(
                [getattr(q, f) for f in q.__dataclass_fields__], abs=1e-12)


# ---------------------------------------------------------------- L degenerado = retângulo


@pytest.mark.parametrize("posicao", list(pm.POSICOES))
@pytest.mark.parametrize("abas", ["tx = bx", "ty = hy"])
@pytest.mark.parametrize("crit", [NBR, ALT], ids=["NBR", "alternativo"])
def test_l_degenerado_igual_ao_retangular_em_todas_as_posicoes(posicao, abas, crit):
    """Teste 1 da seção 12.7: com tx = bx ou ty = hy, o mesmo resultado do motor retangular
    (pilar 50 × 20 dos memoriais de referência), em todas as posições e orientações."""
    ret = calc.calcular(entrada_exemplo(posicao, crit))
    for orientacao in geo.ORIENTACOES:
        e = entrada_exemplo(posicao, crit)
        e.pilar.tx, e.pilar.ty = (50.0, 7.0) if abas == "tx = bx" else (13.0, 20.0)
        e.pilar.orientacao = orientacao
        assert e.pilar.secao_l.degenerada
        iguais(numeros(calc.calcular(e)), numeros(ret))


@pytest.mark.parametrize("posicao", ["interno", "borda_superior", "canto_inf_dir"])
def test_l_degenerado_com_abertura(posicao):
    furo = geo.Furo(-10.0, 45.0 if posicao != "borda_superior" else -45.0, 20.0, 15.0)
    e = entrada_exemplo(posicao, NBR)
    e.furos = [furo]
    ret = calc.calcular(e)
    e.pilar.tx, e.pilar.ty, e.pilar.orientacao = 50.0, 12.0, "SO"
    iguais(numeros(calc.calcular(e)), numeros(ret))


# ---------------------------------------------------------------- fechamentos à mão


def _discretizado(contorno: geo.Contorno, passo: float = 0.01):
    """u, centroide e Wp pela soma de trechos curtos (independente das fórmulas exatas)."""
    pts = []
    for p in contorno.pecas:
        k = max(1, math.ceil(p.comprimento / passo))
        pts += [(p.comprimento / k, *p.ponto((j + 0.5) / k)) for j in range(k)]
    u = sum(l for l, _, _ in pts)
    cx = sum(l * x for l, x, _ in pts) / u
    cy = sum(l * y for l, _, y in pts) / u
    return (u, cx, cy, sum(l * abs(x - cx) for l, x, _ in pts),
            sum(l * abs(y - cy) for l, _, y in pts))


@pytest.mark.parametrize("bx,hy,tx,ty", [(60, 60, 20, 20), (80, 40, 20, 20), (100, 100, 20, 20),
                                         (70, 45, 25, 15)])
def test_fechamentos_u0_u_e_cg(bx, hy, tx, ty):
    s = geo.SecaoL(bx, hy, tx, ty)
    area = bx * ty + tx * (hy - ty)
    xg = (bx * ty * bx / 2 + tx * (hy - ty) * tx / 2) / area
    yg = (bx * ty * ty / 2 + tx * (hy - ty) * (ty + hy) / 2) / area
    assert s.cg_local == pytest.approx((xg, yg))
    diagonal = math.hypot(bx - tx, hy - ty)
    u0 = bx + ty + diagonal + tx + hy
    assert geo.contorno_poligonal(s.poligono, 0.0).comprimento == pytest.approx(u0)
    for r in (30.0, 37.0, 48.0, 59.0):                    # C′ e os C″ do E1
        assert geo.contorno_poligonal(s.poligono, r).comprimento == pytest.approx(
            u0 + 2 * math.pi * r)
    assert s.profundidade_reentrancia == pytest.approx((bx - tx) * (hy - ty) / diagonal)


def test_e_estrela_peca_a_peca_no_e1():
    """Centroide de C′ do E1 a 25,12 cm da quina externa: Σ(ℓ·x)/u = 10 175,1/405,06, somando
    à mão os 5 segmentos (comprimento × ponto médio) e os 5 arcos (r·θ × centroide do arco),
    com a quina externa na origem."""
    r = 30.0
    segs = [((0, -r), (60, -r)), ((60 + r, 0), (60 + r, 20)), ((0, 60 + r), (20, 60 + r)),
            ((-r, 0), (-r, 60))]
    n = (1 / math.sqrt(2), 1 / math.sqrt(2))                # normal da diagonal
    segs.append(((60 + r * n[0], 20 + r * n[1]), (20 + r * n[0], 60 + r * n[1])))
    soma_l = sum(math.dist(a, b) for a, b in segs)
    soma_lx = sum(math.dist(a, b) * (a[0] + b[0]) / 2 for a, b in segs)

    def arco(cx, t0, t1):                                    # (ℓ, ∫x dℓ)
        return r * (t1 - t0), r * (cx * (t1 - t0) + r * (math.sin(t1) - math.sin(t0)))
    arcos = [arco(60, -math.pi / 2, 0), arco(60, 0, math.pi / 4), arco(20, math.pi / 4, math.pi / 2),
             arco(0, math.pi / 2, math.pi), arco(0, math.pi, 1.5 * math.pi)]
    soma_l += sum(a[0] for a in arcos)
    soma_lx += sum(a[1] for a in arcos)
    assert soma_l == pytest.approx(405.06, abs=0.01)
    assert soma_lx == pytest.approx(10175.1, abs=0.1)
    assert soma_lx / soma_l == pytest.approx(25.12, abs=0.005)
    c = geo.contorno_poligonal(geo.SecaoL(60, 60, 20, 20).poligono, r)
    assert c.centroide[0] == pytest.approx(soma_lx / soma_l - 22.0)


@pytest.mark.parametrize("orientacao", geo.ORIENTACOES)
@pytest.mark.parametrize("bx,hy,tx,ty,livres", [(60, 60, 20, 20, ()), (80, 40, 20, 15, ()),
                                                (80, 40, 20, 15, ("borda",)),
                                                (70, 50, 25, 20, ("canto",))])
def test_wp_e_centroide_exatos_contra_a_discretizacao(orientacao, bx, hy, tx, ty, livres):
    s = geo.SecaoL(bx, hy, tx, ty, orientacao)
    lados = sorted(s.faces_externas)[:{(): 0, ("borda",): 1, ("canto",): 2}[livres]]
    for r in (0.0, 30.0, 52.5):
        for d_red in ((None, 15.0) if lados else (None,)):
            c = geo.contorno_poligonal(s.poligono, r, frozenset(lados), d_red)
            u, cx, cy, wx, wy = _discretizado(c)
            assert c.comprimento == pytest.approx(u, rel=1e-9)
            assert c.centroide == pytest.approx((cx, cy), abs=1e-6)
            assert c.wp("x", c.centroide[0]) == pytest.approx(wx, rel=1e-6)
            assert c.wp("y", c.centroide[1]) == pytest.approx(wy, rel=1e-6)


# ---------------------------------------------------------------- exemplo E1 (seção 12.6)


def test_exemplo_e1():
    r = calc.calcular(entrada_l())
    s = r.entrada.pilar.secao_l
    assert s.cg_local == pytest.approx((22.0, 22.0))
    assert r.c.u == pytest.approx(216.57, abs=0.005)                 # u0 circunscrito (D30)
    assert r.c1.u == pytest.approx(405.06, abs=0.005)
    px, py = r.c1.parcelas
    assert px.e_estrela == pytest.approx(3.12, abs=0.005)
    assert py.e_estrela == pytest.approx(px.e_estrela)
    assert px.wp == pytest.approx(16211, abs=0.5) and py.wp == pytest.approx(px.wp)
    assert px.k == py.k == pytest.approx(0.6)
    assert px.m_calc == pytest.approx(7000 - 280 * px.e_estrela)       # D31
    assert r.c1.tensao_forca == pytest.approx(0.461, abs=5e-4)
    assert px.tensao == pytest.approx(0.151, abs=5e-4)
    assert py.tensao == pytest.approx(0.220, abs=5e-4)
    assert r.c1.tau_sd == pytest.approx(0.832, abs=5e-4)
    assert r.tau_rd1 == pytest.approx(0.541, abs=5e-4)
    assert r.tau_rd2 == pytest.approx(5.09, abs=5e-3)
    assert r.c.tau_sd == pytest.approx(1.233, abs=5e-4)                # D1, u0 circunscrito
    a = r.armadura
    assert a.fywd == pytest.approx(277.75)
    assert (a.so, a.sr) == (7.0, 11.0)
    assert a.n == 9 and a.tau_rd3 == pytest.approx(0.839, abs=5e-4)
    assert a.iteracoes[7].tau_rd3 == pytest.approx(0.792, abs=5e-4)   # 8 barras não bastam
    assert [c.tau_sd for c in a.contornos] == pytest.approx([0.7165, 0.585, 0.492], abs=6e-4)
    assert a.linhas_calculo == 3 and a.n_linhas == 3
    assert r.ok and not r.alertas                                     # 1,89d < 2d: sem alerta
    # (−,−): o e* agrava; sem e* (Md em módulo, a leitura literal no interno)
    menos = calc.calcular(entrada_l(mxk=-7.0, myk=-5.0))
    assert menos.c1.tau_sd == pytest.approx(0.9185, abs=5e-4)
    sem_e = r.c1.tensao_forca + sum(p.k * abs(p.m_entrada) * 10 / (p.wp * 15) for p in r.c1.parcelas)
    assert sem_e == pytest.approx(0.875, abs=5e-4)
    # Wp no CG do L (critério D2 desligado): 16 219 cm²
    no_cg = calc.calcular(entrada_l(crit=NBR.com(wp_no_centroide=False)))
    assert no_cg.c1.parcelas[0].wp == pytest.approx(16219, abs=0.5)


def test_l_de_abas_desiguais():
    """80 × 40/20 (seção 12.7, item 4): Wp,x = 18 566, Wp,y = 14 618 cm²; K = 0,70 e 0,45."""
    r = calc.calcular(entrada_l(80.0, 40.0, 20.0, 20.0))
    px, py = r.c1.parcelas
    assert (px.wp, py.wp) == pytest.approx((18566, 14618), abs=0.5)
    assert (px.k, py.k) == pytest.approx((0.70, 0.45))
    assert (px.c1, px.c2, py.c1, py.c2) == (80.0, 40.0, 40.0, 80.0)        # D33


# ---------------------------------------------------------------- simetrias


@pytest.mark.parametrize("posicao_ne", ["interno", "borda_esquerda", "borda_inferior",
                                        "canto_inf_esq"])
@pytest.mark.parametrize("bx,hy,tx,ty", [(60, 60, 20, 20), (80, 40, 20, 15)])
def test_as_4_orientacoes_com_os_momentos_espelhados(posicao_ne, bx, hy, tx, ty):
    """Espelhar o L espelha a posição e o sinal do momento na direção espelhada: mesmo τSd em
    todos os contornos, mesma armadura. O momento perpendicular a uma borda livre não troca de
    sinal: positivo é sempre o que leva a reação para dentro da laje."""
    trocas = {"x": {pm.ESQUERDA: pm.DIREITA, pm.DIREITA: pm.ESQUERDA},
              "y": {pm.INFERIOR: pm.SUPERIOR, pm.SUPERIOR: pm.INFERIOR}}
    base = numeros(calc.calcular(entrada_l(bx, hy, tx, ty, "NE", posicao_ne)))
    for orientacao, (sx, sy) in ESPELHO.items():
        livres = set(pm.POSICOES[posicao_ne])
        if sx < 0:
            livres = {trocas["x"].get(l, l) for l in livres}
        if sy < 0:
            livres = {trocas["y"].get(l, l) for l in livres}
        posicao = next(k for k, v in pm.POSICOES.items() if v == frozenset(livres))
        perp = {calc._EIXO_PERPENDICULAR[l] for l in livres}
        r = calc.calcular(entrada_l(bx, hy, tx, ty, orientacao, posicao,
                                    mxk=7.0 * (1 if "y" in perp else sy),
                                    myk=5.0 * (1 if "x" in perp else sx)))
        iguais(numeros(r), base, rel=1e-9)


def test_abas_iguais_wp_e_e_estrela_iguais_nas_duas_direcoes():
    for o in geo.ORIENTACOES:
        r = calc.calcular(entrada_l(orientacao=o))
        px, py = r.c1.parcelas
        sx, sy = ESPELHO[o]
        assert px.wp == pytest.approx(py.wp)
        assert sx * px.e_estrela == pytest.approx(sy * py.e_estrela) == pytest.approx(3.1198,
                                                                                       abs=1e-4)


# ---------------------------------------------------------------- borda e canto (D34)


@pytest.mark.parametrize("orientacao,permitidas", [
    ("NE", {"interno", "borda_esquerda", "borda_inferior", "canto_inf_esq"}),
    ("NO", {"interno", "borda_direita", "borda_inferior", "canto_inf_dir"}),
    ("SO", {"interno", "borda_direita", "borda_superior", "canto_sup_dir"}),
    ("SE", {"interno", "borda_esquerda", "borda_superior", "canto_sup_esq"})])
def test_bordas_livres_so_nas_faces_externas(orientacao, permitidas):
    for posicao in pm.POSICOES:
        e = entrada_l(orientacao=orientacao, posicao=posicao)
        if posicao in permitidas:
            calc.calcular(e)
        else:
            with pytest.raises(ValueError, match="faces externas"):
                calc.calcular(e)


def test_u_estrela_por_trecho_no_canto():
    """Canto (NE, bordas à esquerda e embaixo): u* = a1 + arco + diagonal + arco + a2, com
    a = mín(1,5d; 0,5·C1,local) nas pontas das abas (tx e ty)."""
    for tx, ty in ((20.0, 20.0), (50.0, 40.0)):
        s = geo.SecaoL(60, 60, tx, ty)
        d, r = 15.0, 30.0
        c = geo.contorno_poligonal(s.poligono, r, frozenset({pm.ESQUERDA, pm.INFERIOR}), d)
        a1, a2 = min(1.5 * d, 0.5 * tx), min(1.5 * d, 0.5 * ty)
        diagonal = math.hypot(60 - tx, 60 - ty)
        assert c.comprimento == pytest.approx(a1 + a2 + diagonal + math.pi * r / 2)


def test_borda_e_canto_do_e1():
    borda = calc.calcular(entrada_l(posicao="borda_esquerda"))
    perp, par = borda.c1.parcelas
    assert perp.papel == "perpendicular" and perp.eixo == "x" and perp.e_estrela > 0
    assert perp.m_calc == pytest.approx(max(0.0, 7000 - 280 * perp.e_estrela))
    assert par.e_estrela != 0.0                       # u* não é simétrico em y no L
    assert par.m_calc == pytest.approx(abs(9800 - 280 * par.e_estrela))
    assert par.k == pytest.approx(pm.coef_k(60 / 120))
    canto = calc.calcular(entrada_l(posicao="canto_inf_esq"))
    assert len(canto.c1.verificacoes) == 2 and canto.c1.u < borda.c1.u


# ---------------------------------------------------------------- reentrância (D35)


def test_desprezar_o_trecho_da_reentrancia():
    r = calc.calcular(entrada_l(crit=NBR.com(desprezar_reentrancia=True)))
    assert r.c1.u == pytest.approx(348.50, abs=0.005)
    assert r.c.u == pytest.approx(216.57, abs=0.005)           # u0 não muda
    assert all(c.u == pytest.approx(216.5685 + 2 * math.pi * c.r - 56.5685, abs=1e-3)
               for c in r.armadura.contornos)
    assert any("desprezado" in n for n in r.notas)
    assert r.c1.tau_sd > calc.calcular(entrada_l()).c1.tau_sd


def test_alerta_de_reentrancia_funda():
    assert not calc.calcular(entrada_l()).alertas                   # 1,89d
    funda = calc.calcular(entrada_l(100, 100, 20, 20))              # 3,77d
    assert any("reentrância funda" in a and "3,77·d" in a for a in funda.alertas)
    sem = calc.calcular(entrada_l(100, 100, 20, 20, crit=NBR.com(alerta_reentrancia=0.0)))
    assert not any("reentrância" in a for a in sem.alertas)


# ---------------------------------------------------------------- aberturas (D36)


def test_aberturas_no_l():
    # dentro da aba vertical: invade a seção
    with pytest.raises(ValueError, match="invade"):
        calc.calcular(entrada_l(furos=[geo.Furo(-12.0, 20.0, 10.0, 10.0)]))
    # na reentrância (dentro do polígono circunscrito, fora do L): aceita, com alerta
    r = calc.calcular(entrada_l(furos=[geo.Furo(6.0, 6.0, 10.0, 10.0)]))
    assert any("reentrância" in a and "Abertura 1" in a for a in r.alertas)
    assert r.c1.u < 405.0
    # distância de 8d medida à seção real: na direção da reentrância, a abertura está mais
    # longe do L (pontas das abas em (−2, 38) e (38, −2)) que do retângulo envolvente
    furo = geo.Furo(163.0, 163.0, 10.0, 10.0)
    s = geo.SecaoL(60, 60, 20, 20)
    real = furo.distancia_ao_pilar(60, 60, None, s.retangulos)
    assert real == pytest.approx(math.hypot(158 + 2, 158 - 38))
    assert real > furo.distancia_ao_pilar(60, 60) + 15
    # retas pelo CG (origem): o setor é visto da origem
    centro, _ = geo.Furo(50.0, 50.0, 10.0, 10.0).setor()
    assert centro == pytest.approx(math.pi / 4)


# ---------------------------------------------------------------- colapso e linhas (D37)


def test_colapso_pelas_faces_reais():
    r = calc.calcular(entrada_l())
    nomes = [f for f, _, _ in r.colapso.barras]
    assert len(nomes) == 6 and "reentrância (vertical)" in nomes
    # 60/18 = 3 barras nas faces de 60 e o mínimo de 2 nas de 20 e 40
    assert [n for _, n, _ in r.colapso.barras] == [3, 2, 2, 2, 2, 3]
    assert r.colapso.as_det == pytest.approx(14 * pm.area_barra(10.0))
    canto = calc.calcular(entrada_l(posicao="canto_inf_esq"))
    assert {f for f, _, _ in canto.colapso.barras}.isdisjoint({pm.ESQUERDA, pm.INFERIOR})
    assert len(canto.colapso.barras) == 4


@pytest.mark.parametrize("s", [7.0, 18.0, 29.0])
def test_linha_de_armadura_pela_face_real(s):
    """D37: a linha k fica a so + (k − 1)·sr da face real, com canto vivo na bissetriz:
    L = perímetro real − 2s + 5·(π/2)·s (5 quinas convexas, os trechos da reentrância
    encurtados de s)."""
    e = entrada_l()
    linha = calc.contorno_linha(e, s)
    assert linha.comprimento == pytest.approx(240.0 - 2 * s + 2.5 * math.pi * s)
    canto = [p for p in linha.pecas if isinstance(p, geo.Segmento)
             and math.isclose(p.x1, -2.0 + s) and math.isclose(p.y1, -2.0 + s)]
    assert canto                                       # quina (tx + s, ty + s) na bissetriz


def test_linha_alem_da_reentrancia():
    """Linha mais afastada que a largura da reentrância: o trecho vertical corta o arco da
    quina vizinha, e nada fica a menos de s da seção."""
    s = geo.SecaoL(60, 60, 50, 50)                     # reentrância de 10 × 10
    linha = geo.contorno_secao(s.vertices, 25.0)
    for p in linha.pecas:
        for t in (0.0, 0.3, 0.7, 1.0):
            x, y = p.ponto(t)
            dist = min(geo._dist_segmento(x, y, s.vertices[k], s.vertices[(k + 1) % 6])
                       for k in range(6))
            assert dist == pytest.approx(25.0, abs=1e-6)


def test_detalhamento_do_l_em_planta():
    """Etapa 5b (D38): o L tem detalhamento em planta, desenhado com a seção real."""
    from estructo.puncao.calcpunc import detalhamento as dt
    r = calc.calcular(entrada_l())
    r.entrada.laje.cobrimento = 2.5
    det = dt.detalhar(r)
    assert det is not None and dt.motivo_sem_detalhamento(r) == ""
    des = dt.desenho(r, det, 25, contornos=True)
    assert any(isinstance(i, dt.Polilinha) and len(i.pontos) == 6 for i in des.itens)
    from estructo.puncao.calcpunc import exportar_dxf
    dxf = exportar_dxf.dxf_bytes([des])
    assert b"SECTION" in dxf and b"LWPOLYLINE" in dxf and b"HATCH" in dxf and b"EOF" in dxf


# ---------------------------------------------------------------- desenhos

