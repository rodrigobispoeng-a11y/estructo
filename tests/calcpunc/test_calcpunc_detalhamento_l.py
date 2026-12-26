"""Detalhamento em planta do pilar em L (etapa 5b, decisão D38): pente, studs e estribos
fechados no L interno, de borda e de canto, nas 4 orientações; contagens por linha, ≤ 2d na
última linha, pernas fora do pilar e das aberturas, porta-estribos sem cruzamentos e com
cobrimento, simetria por espelhamento, L degenerado = retângulo, desenho e DXF."""

import io
import itertools
import math
from dataclasses import replace

import ezdxf
import pytest

from estructo.puncao.calcpunc import calculo as calc
from estructo.puncao.calcpunc import detalhamento as dt
from estructo.puncao.calcpunc import exportar_dxf
from estructo.puncao.calcpunc import geometria as geo
from estructo.puncao.calcpunc import parametros as pm
from test_calcpunc_pilar_l import entrada_l

NBR = pm.CRITERIOS_NBR
ESTILOS = {"fechado": (NBR, pm.ESTRIBO, 8.0), "pente": (NBR.com(detalhe_estribo=pm.PENTE),
                                                        pm.ESTRIBO, 8.0),
           "studs": (NBR, pm.STUD, 10.0)}
ESPELHO = {"NE": (1, 1), "NO": (-1, 1), "SO": (-1, -1), "SE": (1, -1)}
TOL = 1e-6


def _lado_espelhado(lado: str, orientacao: str) -> str:
    sx, sy = ESPELHO[orientacao]
    troca = {pm.ESQUERDA: pm.DIREITA, pm.DIREITA: pm.ESQUERDA, pm.INFERIOR: pm.SUPERIOR,
             pm.SUPERIOR: pm.INFERIOR}
    if lado in (pm.ESQUERDA, pm.DIREITA):
        return lado if sx > 0 else troca[lado]
    return lado if sy > 0 else troca[lado]


# posições do L de reentrância NE (bordas livres nas faces externas, D34), espelhadas com ela
POSICOES_NE = {"interno": frozenset(), "borda": frozenset({pm.INFERIOR}),
               "canto": frozenset({pm.ESQUERDA, pm.INFERIOR})}


def posicao(nome: str, orientacao: str) -> str:
    livres = frozenset(_lado_espelhado(l, orientacao) for l in POSICOES_NE[nome])
    return next(k for k, v in pm.POSICOES.items() if v == livres)


def resultado(estilo="fechado", c=2.5, **kw) -> calc.Resultado:
    crit, tipo, phi = ESTILOS[estilo]
    e = entrada_l(crit=crit, **kw)
    e.armadura = calc.ArmaduraPuncao(tipo, phi)
    e.laje.cobrimento = c
    return calc.calcular(e)


def detalhe(estilo="fechado", **kw) -> tuple[calc.Resultado, dt.Detalhamento]:
    r = resultado(estilo, **kw)
    det = dt.detalhar(r)
    assert det is not None, dt.motivo_sem_detalhamento(r)
    return r, det


def _cruzam(p, q, a, b) -> bool:
    """Os segmentos p→q e a→b se cruzam por dentro (tocar nas pontas não conta)?"""
    def lado(o, u, w):
        return (u[0] - o[0]) * (w[1] - o[1]) - (u[1] - o[1]) * (w[0] - o[0])
    d1, d2, d3, d4 = lado(a, b, p), lado(a, b, q), lado(p, q, a), lado(p, q, b)
    return d1 * d2 < -1e-6 and d3 * d4 < -1e-6


# ---------------------------------------------------------------- verificações comuns


@pytest.mark.parametrize("orientacao", geo.ORIENTACOES)
@pytest.mark.parametrize("nome_pos", list(POSICOES_NE))
@pytest.mark.parametrize("estilo", list(ESTILOS))
def test_verificacoes_comuns(estilo, nome_pos, orientacao):
    r, det = detalhe(estilo, orientacao=orientacao, posicao=posicao(nome_pos, orientacao))
    p = r.entrada.pilar
    v = list(p.secao_l.vertices)
    x0, x1, y0, y1 = p.caixa
    livres = p.livres
    assert det.n_calculo == r.armadura.n and det.n_linhas == r.armadura.n_linhas
    # cada linha com ao menos as barras do cálculo (τRd3); a mais pobre é o n_detalhado
    assert len(det.pernas_por_linha) == det.n_linhas
    assert min(det.pernas_por_linha) >= det.n_calculo
    assert det.n_detalhado == min(det.pernas_por_linha)
    # ≤ 2d na última linha, ou o aviso
    if det.espacamento_ultima > det.se + TOL:
        assert any("2d" in a for a in det.avisos)
    elif estilo != "fechado":
        assert not any("> 2d" in a for a in det.avisos)
    folga_borda = det.delta - TOL
    for al in det.alinhamentos:
        for q in al.pernas:
            # nenhuma perna dentro do pilar; na laje, com cobrimento junto às bordas livres
            assert not dt.dentro_da_secao(q.x, q.y, v)
            assert dt._dist_l(q.x, q.y, v) > 1.0
            if pm.ESQUERDA in livres:
                assert q.x >= x0 + folga_borda
            if pm.DIREITA in livres:
                assert q.x <= x1 - folga_borda
            if pm.INFERIOR in livres:
                assert q.y >= y0 + folga_borda
            if pm.SUPERIOR in livres:
                assert q.y <= y1 - folga_borda
        if estilo != "fechado" or al.origem == dt.FACE:
            # pente e studs (e as faixas das faces): a perna da linha k a sk da face real
            for q in al.pernas:
                assert dt._dist_l(q.x, q.y, v) == pytest.approx(
                    det.distancias[q.linha - 1], abs=1e-6)
    if estilo == "fechado":
        retas = [q for q in det.pecas if q.forma == dt.F_RETA]
        # porta-estribos: nenhum cruza outro (dentro ou fora do pilar)
        for a, b in itertools.combinations(retas, 2):
            assert not _cruzam(*a.pontos, *b.pontos), (a, b)
        c = det.cobrimento
        for q in retas:
            (xa, ya), (xb, yb) = q.pontos
            ux, uy = (xb - xa) / math.dist(*q.pontos), (yb - ya) / math.dist(*q.pontos)
            # faces que a barra atravessa (normal paralela a ela)
            frente = [(v[k], v[(k + 1) % len(v)]) for k in range(len(v))
                      if abs((v[(k + 1) % len(v)][0] - v[k][0]) * ux
                             + (v[(k + 1) % len(v)][1] - v[k][1]) * uy) < 1e-9]
            for x, y in q.pontos:
                # a ponta dentro do pilar fica a ≥ c da face à frente dela (ou na face)
                if dt.dentro_da_secao(x, y, v):
                    assert min(geo._dist_segmento(x, y, a, b) for a, b in frente) >= c - TOL
                # e o porta-estribo fica a c (mais Øp/2) das bordas livres
                if pm.ESQUERDA in livres:
                    assert x >= x0 + c - TOL
                if pm.DIREITA in livres:
                    assert x <= x1 - c + TOL
                if pm.INFERIOR in livres:
                    assert y >= y0 + c - TOL
                if pm.SUPERIOR in livres:
                    assert y <= y1 - c + TOL
        # cada estribo com as duas pernas sobre porta-estribos e fora do pilar
        for q in det.pecas:
            if q.forma != dt.F_FECHADO:
                continue
            (xa, ya), (xb, yb) = q.pontos
            for t in (0.0, 0.25, 0.5, 0.75, 1.0):
                assert not dt.dentro_da_secao(xa + t * (xb - xa), ya + t * (yb - ya), v)
            for perna in q.pernas:
                assert any(dt._sobre(perna, *b.pontos, math.dist(*b.pontos), 0.0, 1.0)
                           and abs((b.pontos[1][0] - b.pontos[0][0]) * (perna.y - b.pontos[0][1])
                                   - (b.pontos[1][1] - b.pontos[0][1]) * (perna.x - b.pontos[0][0]))
                           / math.dist(*b.pontos) < 1e-6 for b in retas)
        # uma faixa na bissetriz da quina reentrante
        assert sum(fc.reentrante and bool(fc.eixos) for fc in det.faixas_canto) == 1
    else:
        # pentes e trilhos não se cruzam (as faces da reentrância param na bissetriz)
        pecas = [q for q in det.pecas if len(q.pernas) > 1]
        for a, b in itertools.combinations(pecas, 2):
            assert not _cruzam(*a.pontos, *b.pontos), (a.pontos, b.pontos)
        # um alinhamento na bissetriz, com todas as linhas
        bis = [al for al in det.alinhamentos if al.origem == dt.CANTO
               and abs(abs(al.ux) - abs(al.uy)) < 1e-9
               and dt._dist_l(al.x0, al.y0, v) < 1e-9
               and not any(math.isclose(al.x0, vx) and math.isclose(al.y0, vy)
                           for vx, vy in p.secao_l.poligono)]
        assert len(bis) == 1 and len(bis[0].pernas) == det.n_linhas
    # quantitativo coerente
    for pos in det.posicoes:
        pecas = [q for q in det.pecas if q.posicao == pos.nome]
        assert pos.quantidade == (2 * len(pecas) if pos.forma == dt.F_RETA else len(pecas))
        assert pos.massa == pytest.approx(pos.comprimento_total * pm.massa_linear(pos.phi))
    assert sum(v[1] for v in det.por_bitola.values()) == pytest.approx(det.massa)


# ---------------------------------------------------------------- casos conferidos


def test_e1_pente_bissetriz_e_truncamento():
    r, det = detalhe("pente")
    assert (det.n_calculo, det.n_linhas) == (9, 3)
    q = r.entrada.pilar.secao_l.vertices[3]            # quina reentrante (-2, -2) no NE
    assert q == pytest.approx((-2.0, -2.0))
    (bis,) = [al for al in det.alinhamentos if al.origem == dt.CANTO
              and math.isclose(al.x0, q[0]) and math.isclose(al.y0, q[1])]
    # pernas na quina de cada linha: a √2·sk da quina reentrante
    for perna, s in zip(bis.pernas, det.distancias):
        assert math.hypot(perna.x - q[0], perna.y - q[1]) == pytest.approx(math.sqrt(2) * s)
    # o pente da bissetriz tem horizontal √2·sr + Ø → 17
    pos = next(p for p in det.posicoes if any(pc.pernas == bis.pernas for pc in det.pecas
                                               if pc.posicao == p.nome))
    assert pos.segmentos[2] == 17.0
    # nas faces da reentrância, a perna da linha k só existe a Ø + 2 cm além da da bissetriz
    folga = 0.8 + 2.0
    for al in det.alinhamentos:
        if al.face and dt.REENTRANCIA in al.face:
            a = abs((al.x0 - q[0]) + (al.y0 - q[1]))          # distância à quina, ao longo
            assert all(a - det.distancias[p.linha - 1] >= folga - TOL for p in al.pernas)
    assert det.espacamento_ultima <= det.se
    assert not det.avisos


def test_e1_fechado():
    r, det = detalhe("fechado")
    assert min(det.pernas_por_linha) >= 9
    assert det.espacamento_ultima <= det.se
    assert not det.avisos
    (bis,) = [fc for fc in det.faixas_canto if fc.reentrante]
    v = list(r.entrada.pilar.secao_l.vertices)
    # estribos da bissetriz: as pernas sobre a linha (a sk da face real); na última linha,
    # além da ponta da face da reentrância (40 cm), um pouco fora dela
    for al in bis.eixos:
        for perna in al.pernas:
            s = det.distancias[perna.linha - 1]
            assert s - 1e-6 <= dt._dist_l(perna.x, perna.y, v) <= s + 0.5
    # e a 2√2·(W/2 − e) ≤ 2d uma da outra ao longo da linha
    assert bis.vao * math.sqrt(2) <= det.se + TOL
    # quinas convexas ligadas às faces da reentrância também têm a faixa a 45° (D28)
    assert sum(bool(fc.eixos) for fc in det.faixas_canto if not fc.reentrante) == 5
    # porta-estribos ao longo das abas terminam na face; os que atravessam, só a espessura
    faces = {nm: f for nm, f in ((f.nome, f) for f in dt._geometria_l(v, frozenset(), 0)[0])}
    for q in det.pecas:
        if q.forma == dt.F_RETA and q.face is not None:
            comp = math.dist(*q.pontos)
            assert comp <= 2 * (det.distancias[-1] + det.prolongamento) + 20.0 + TOL
    assert faces


def test_l_desigual_80x40():
    for estilo in ESTILOS:
        r, det = detalhe(estilo, bx=80.0, hy=40.0, tx=20.0, ty=15.0)
        assert min(det.pernas_por_linha) >= det.n_calculo
        if det.espacamento_ultima > det.se + TOL:
            assert any("2d" in a for a in det.avisos)


def test_abertura_tira_pernas_e_corta_porta_estribos():
    furo = geo.Furo(10.0, -40.0, 12.0, 12.0)
    for estilo in ESTILOS:
        r, det = detalhe(estilo, furos=[furo])
        caixa = dt._furos_expandidos([furo], det.delta)
        for al in det.alinhamentos:
            for q in al.pernas:
                assert not dt._no_furo(q.x, q.y, caixa)
        for q in det.pecas:
            if q.forma == dt.F_RETA:
                assert not dt._cruza_furo(*q.pontos, caixa)
        assert det.retiradas or any("Aberturas" in a for a in det.avisos)


@pytest.mark.parametrize("estilo", list(ESTILOS))
def test_simetria_por_espelhamento(estilo):
    """Com os mesmos números do cálculo, as 4 orientações dão o mesmo detalhamento espelhado."""
    crit, tipo, phi = ESTILOS[estilo]
    base = dt.DadosDetalhe(pilar="PL", b=60.0, h=60.0, livres=frozenset(), tipo=tipo, phi=phi,
                           n=11, n_linhas=4, so=7.0, sr=11.0, se=30.0, d=15.0, h_laje=18.0,
                           cobrimento=2.5, crit=crit)
    saidas = {}
    for o in geo.ORIENTACOES:
        s = geo.SecaoL(80.0, 60.0, 25.0, 20.0, o)
        sx, sy = ESPELHO[o]
        livres = frozenset(_lado_espelhado(l, o) for l in (pm.INFERIOR,))
        det = dt.detalhar_dados(replace(base, livres=livres, vertices=list(s.vertices)))
        pernas = sorted((round(sx * q.x, 6), round(sy * q.y, 6), q.linha)
                        for al in det.alinhamentos for q in al.pernas)
        retas = sorted(tuple(sorted((round(sx * x, 6), round(sy * y, 6)) for x, y in q.pontos))
                       for q in det.pecas if q.forma == dt.F_RETA)
        saidas[o] = (pernas, retas, [(p.rotulo, p.segmentos) for p in det.posicoes],
                     round(det.espacamento_ultima, 6), det.pernas_por_linha)
    assert saidas["NO"] == saidas["NE"] == saidas["SO"] == saidas["SE"]


@pytest.mark.parametrize("estilo", list(ESTILOS))
@pytest.mark.parametrize("pos", ["interno", "borda_esquerda", "borda_superior", "canto_inf_dir"])
def test_l_degenerado_e_o_retangulo(estilo, pos):
    crit, tipo, phi = ESTILOS[estilo]
    for tx, ty in ((60.0, 20.0), (20.0, 40.0)):
        el = entrada_l(bx=60.0, hy=40.0, tx=tx, ty=ty, posicao=pos, crit=crit,
                       furos=[geo.Furo(0.0, 50.0, 10.0, 10.0)])
        er = entrada_l(bx=60.0, hy=40.0, posicao=pos, crit=crit,
                       furos=[geo.Furo(0.0, 50.0, 10.0, 10.0)])
        er.pilar.tx = er.pilar.ty = None
        for e in (el, er):
            e.armadura = calc.ArmaduraPuncao(tipo, phi)
            e.laje.cobrimento = 2.5
        rl, rr = calc.calcular(el), calc.calcular(er)
        dl, dr = dt.detalhar(rl), dt.detalhar(rr)
        assert repr(dl) == repr(dr)
        assert repr(dt.desenho(rl, dl, 25, True).itens) == repr(dt.desenho(rr, dr, 25, True).itens)


def test_cadeias_da_ultima_linha():
    """vao_ultima_linha mede ao longo da linha: no retângulo 50 × 20 a r = 10, com uma perna
    no meio de cada face, o vão é o quarto do perímetro."""
    v = [(-25.0, -10.0), (25.0, -10.0), (25.0, 10.0), (-25.0, 10.0)]
    pontos = [(0.0, -20.0), (35.0, 0.0), (0.0, 20.0), (-35.0, 0.0)]
    total = 2 * (50 + 20) + 2 * math.pi * 10
    assert dt.vao_ultima_linha(v, frozenset(), 10.0, pontos) == pytest.approx(total / 4)
    # aberta na borda livre: as pontas não contam
    assert dt.vao_ultima_linha(v, frozenset({pm.INFERIOR}), 10.0, pontos[1:]) == pytest.approx(
        total / 4)


# ---------------------------------------------------------------- desenho e DXF


@pytest.mark.parametrize("estilo", list(ESTILOS))
@pytest.mark.parametrize("nome_pos", list(POSICOES_NE))
def test_desenho_e_dxf(estilo, nome_pos):
    r, det = detalhe(estilo, orientacao="SO", posicao=posicao(nome_pos, "SO"),
                     furos=[geo.Furo(-60.0, -10.0, 10.0, 10.0)] if nome_pos == "interno" else ())
    for escala in (25, 50):
        des = dt.desenho(r, det, escala, contornos=True)
        assert "ARMADURA DE PUNÇÃO – PL" in des.textos
        # o L real, hachurado no DXF
        assert any(isinstance(i, dt.Polilinha) and i.camada == dt.PILAR and len(i.pontos) == 6
                   for i in des.itens)
        x0, y0, x1, y1 = des.caixa
        for item in des.itens:
            a = dt.extensao(item, des.altura_texto)
            assert x0 - TOL <= a[0] and a[2] <= x1 + TOL and y0 - TOL <= a[1] and a[3] <= y1 + TOL
        # os textos não se sobrepõem
        caixas = [(i.texto, dt.caixa_texto(i)) for i in des.itens if isinstance(i, dt.Texto)]
        for (ta, a), (tb, b) in itertools.combinations(caixas, 2):
            assert not (a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]), (ta, tb)
        if det.estilo == dt.FECHADO:
            for pos in det.posicoes:
                if pos.forma == dt.F_RETA:
                    assert pos.rotulo.replace(" (porta-estribo)", "") in des.textos
        else:
            assert all(pos.rotulo in des.textos for pos in det.posicoes)
        doc = ezdxf.read(io.StringIO(exportar_dxf.dxf_bytes([des]).decode("utf-8")))
        assert not doc.audit().has_errors
        assert doc.modelspace().query("HATCH")

