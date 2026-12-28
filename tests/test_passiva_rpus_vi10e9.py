"""VI.10e9 (D-3100): a armadura passiva das lajes protendidas na planta, calculada pelas RPUs. Oráculos à mão."""
from __future__ import annotations

import math

import numpy as np
import pytest

from estructo.aplicacoes import laje_desenho as ld
from estructo.lajes import dimensionamento as dm
from estructo.lajes import passiva_rpus as pr
from tests.test_lajes_sem_armadura_motivo_d2919 import EM_L, _com_rpus

TUDO = [([(0.0, 2.5), (6.0, 2.5)], 5.0)]


@pytest.fixture(scope="module")
def retangular():
    return _com_rpus(None, TUDO)


@pytest.fixture(scope="module")
def em_l():
    return _com_rpus(EM_L, TUDO)


def _area(phi, n=1):
    return n * math.pi * (phi / 10) ** 2 / 4


# --- contas soltas

@pytest.mark.parametrize("comprimento, lap, dobras, esperado", [
    (12.0, 0.6, (0, 0), [(0, 12)]),
    # 20 m: 12 m e o resto, de 12 − 0,6 = 11,4 até 20
    (20.0, 0.6, (0, 0), [(0, 12), (11.4, 20)]),
    # 24 m: sobraria 24 − 22,8 = 1,2 m < 2 m: o segundo pedaço acaba em 24 − 2 + 0,6 = 22,6
    (24.0, 0.6, (0, 0), [(0, 12), (11.4, 22.6), (22.0, 24)]),
    # 20 m com dobras de 17 cm: o primeiro tem 12 − 0,17 = 11,83 de reta; o último, 20 − 11,23 = 8,77 (+ 0,17)
    (20.0, 0.6, (0.17, 0.17), [(0, 11.83), (11.23, 20)]),
    # 11,9 m de reta com as duas dobras passa de 12 m: 11,9 − 2 + 0,6 = 10,5
    (11.9, 0.6, (0.17, 0.17), [(0, 10.5), (9.9, 11.9)]),
])
def test_pedacos(comprimento, lap, dobras, esperado):
    partes = pr.pedacos(comprimento, lap, *dobras)
    assert [tuple(p) for p in partes] == [pytest.approx(e) for e in esperado]


def test_traspasse():
    """C30, φ 8, boa aderência: fctd = 0,7·0,3·30^(2/3)/1,4 = 1,448 MPa; fbd = 2,25·fctd = 3,258; ℓb = 8/4·434,8/3,258 = 267 mm;
    1,8·267 = 480 → 50 cm; todas na mesma seção, 2,0·267 = 534 → 55 cm."""
    assert pr.traspasse(30.0, 8.0) == pytest.approx(0.50)
    assert pr.traspasse(30.0, 8.0, todas=True) == pytest.approx(0.55)


def test_barras_no_pilar():
    """Faixa de 0,96 m, 5 cm de cada lado: 0,86 m entre a primeira e a última. A até 30 cm: 0,86/0,30 = 2,9 → 4 barras (mínimo 4).
    A não menos de 15 cm cabem 6; de 10 cm, 9.
    20 cm²: 7 φ 20 (21,99), que só cabem a menos de 15 cm. 12 cm²: 4 φ 20 = 12,57 e 6 φ 16 = 12,06, a menor área.
    32 cm²: 11 φ 20, não cabem: 9 e o aviso."""
    b = (10.0, 12.5, 16.0, 20.0)
    assert pr.barras_no_pilar(20.0, 0.96, b, 27.5) == (20.0, 7, True)
    assert pr.barras_no_pilar(12.0, 0.96, b, 27.5) == (16.0, 6, True)
    assert pr.barras_no_pilar(0.0, 0.96, b, 27.5) == (10.0, 4, True)
    assert pr.barras_no_pilar(32.0, 0.96, b, 27.5) == (20.0, 9, False)


def test_quantidade_por_nervura():
    """0,90 cm²: 2 φ 8 (1,01) contra 1 φ 12,5 (1,23) e 2 φ 6,3 (0,62, não chega). 3,00 cm² não cabe em 2 φ 12,5 (2,45)."""
    b = (6.3, 8.0, 10.0, 12.5)
    assert pr.quantidade_por_nervura(0.90, b, 2) == (8.0, 2, True)
    assert pr.quantidade_por_nervura(3.00, b, 2) == (12.5, 2, False)


def test_trechos_curtos_adotam_a_barra_maior():
    """Nervuras com 1 φ 8 (5), 1 φ 10 (2) e 1 φ 8 (6), mínimo de 4 iguais: as 2 do meio não podem baixar, então o trecho vizinho mais
    perto em aço sobe para φ 10: 5 + 2 = 7 com φ 10 e 6 com φ 8."""
    linhas = [(None, 0.0, 5.0, phi, 1, 0.0) for phi in [8.0] * 5 + [10.0] * 2 + [8.0] * 6]
    trechos = pr._uniformizar(linhas, 4)
    assert [(g[0][3], len(g)) for g in trechos] == [(10.0, 7), (8.0, 6)]
    assert all(depois[3] >= antes[3] for antes, depois in zip(linhas, [q for g in trechos for q in g]))


# --- a laje inteira, no caso de 6 × 5 m

def _no_ponto(lp, face, d, t, u):
    """cm² das barras da `face` na direção `d` que passam na linha `t` (a nervura) no ponto `u`."""
    k = 1 if d == "x" else 0
    soma = 0.0
    for p in lp.armacao.posicoes:
        if p.face != face or p.direcao != d or not p.por_nervura:
            continue
        for f in p.faixas:
            t0, t1 = sorted((f.inicio[k], f.fim[k]))
            u0, u1 = sorted((f.eixo[0][1 - k], f.eixo[-1][1 - k]))
            if t0 - 1e-6 <= t <= t1 + 1e-6 and u0 <= u <= u1:
                soma += _area(p.bitola, p.por_nervura)
    return soma


@pytest.mark.parametrize("d, vao", [("x", 6.0), ("y", 5.0)])
def test_cada_nervura_tem_o_aco_da_regiao(retangular, d, vao):
    _cob, _laje, lp = retangular
    la = lp.passiva_rpus
    nervuras, _macicas = la.faixas_transversais(d)
    assert len(nervuras) >= 6
    (r,) = la.regioes[d]
    for t in nervuras:
        for i in range(1, 12):
            u = vao * i / 12
            pede = r.em(r.inf, u) / r.em(r.largura, u) * la.intereixo(d)
            assert _no_ponto(lp, dm.INFERIOR, d, t, u) >= max(pede, r.em(r.rho_inf, u) * la.area_t(d)) - 1e-6


def test_negativo_de_borda_chega_a_0_15_do_vao(retangular):
    """19.3.3.2: 0,15 do vão além da face da viga (0,10 m do eixo): em x, 0,10 + 0,15·6 = 1,00 m; em y, 0,10 + 0,15·5 = 0,85 m."""
    _cob, _laje, lp = retangular
    for k, d, vao in ((0, "x", 6.0), (1, "y", 5.0)):
        fxs = [f for p in lp.armacao.posicoes if p.papel == pr.PAPEL_BORDA and p.direcao == d for f in p.faixas]
        pontas = sorted(q for f in fxs for q in (f.eixo[0][k], f.eixo[-1][k]))
        assert len(fxs) == 2
        assert pontas[1] >= 0.10 + 0.15 * vao - 0.005 and pontas[2] <= vao - 0.10 - 0.15 * vao + 0.005


def test_nada_passa_de_12_m_nem_do_contorno(retangular, em_l):
    for _cob, laje, lp in (retangular, em_l):
        fora = pr._poligono(laje.contorno).buffer(0.101)          # as barras entram nas vigas de 20 cm
        from shapely.geometry import LineString
        for p in lp.armacao.posicoes:
            assert 0 < p.comprimento_cm <= 1200
            for f in p.faixas:
                assert fora.covers(LineString(f.eixo)), (p.nome, p.papel, f.eixo)


def test_furo_pequeno_nao_corta_a_barra():
    """Laje de 6 × 5: o furo de 0,40 m de través fica entre as barras; o de 0,60 m corta a linha em duas."""
    _cob, _laje, lp = _com_rpus(None, TUDO)
    la = lp.passiva_rpus

    def linhas(lado):
        furo = [(3 - lado / 2, 2.5 - lado / 2), (3 + lado / 2, 2.5 - lado / 2), (3 + lado / 2, 2.5 + lado / 2), (3 - lado / 2, 2.5 + lado / 2)]
        outra = pr.Laje(la.lida, la.c, [r for rs in la.regioes.values() for r in rs], [], la.par, la.op, [furo])
        return len(outra.linhas("x", 2.5)), len(outra.linhas("y", 3.0))
    assert linhas(0.40) == (1, 1)
    assert linhas(0.60) == (2, 2)


def test_plantas_da_protendida(retangular):
    """As três plantas (D-3102: a complementar na folha dela) saem com as cubetas e as barras, sem a tarja; a conferência lê as barras de
    baixo das duas."""
    from estructo.conferencia import lajes as cl
    cob, _laje, lp = retangular
    ed = _edificio_de(cob)
    da_folha = {}
    for face in (dm.INFERIOR, ld.COMPLEMENTAR, dm.SUPERIOR):
        doc = ld.documento(ed, cob, [lp], face)
        doc.pavimento_id = cob.id
        ed.documentos.append(doc)
        ferros = [o.ferro for o in doc.objetos if o.ferro is not None]
        papeis = {p.papel for p in ld.da_planta(lp, face)}
        assert (pr.PAPEL_COMPLEMENTAR in papeis) == (face == ld.COMPLEMENTAR) and papeis
        da_folha[face] = len(ferros)
        assert len(ferros) == sum(len(p.faixas) for p in ld.da_planta(lp, face))
        assert sum(1 for o in doc.objetos if o.nivel == ld.N_ENCHIMENTO) == len(lp.cubetas) > 0
    assert da_folha[dm.INFERIOR] + da_folha[ld.COMPLEMENTAR] == sum(len(p.faixas) for p in lp.armacao.da_face(dm.INFERIOR))
    plantas = cl.plantas_de_lajes(ed)[cob.id]
    assert set(plantas) == {dm.INFERIOR, dm.SUPERIOR}
    assert sum(1 for o in plantas[dm.INFERIOR].objetos if o.ferro is not None) == da_folha[dm.INFERIOR] + da_folha[ld.COMPLEMENTAR]


def _edificio_de(cob):
    from estructo.modelo import Edificio
    return Edificio("E", "Residencial", pavimentos=[cob])


def test_barra_estreita_com_dobra_guarda_a_dobra():
    """A barra sobre o pilar de borda tem a perna na viga: a escolha da chamada move a barra inteira, sem achatar a perna."""
    from estructo.desenho import documento as dd
    from estructo.desenho.ferro_desenho import Ferro
    f = Ferro(pontos=[(0.0, 0.0), (2.0, 0.0), (2.0, -0.17)], bitola=10.0, aco="50A", marca=1, faixa=[(0.3, -0.4), (0.3, 0.4), 0.2, 5],
              tipo="generico", comprimento_cm=217)
    f.faixa_estreita = True
    ld._posicionar_chamadas_das_faixas_estreitas([dd.ObjetoDesenho(nivel=ld.N_FERRO, ferro=f)], 0.05)
    (_x0, y0), (_x1, y1), (_x2, y2) = f.pontos
    assert y0 == pytest.approx(y1) and y2 == pytest.approx(y1 - 0.17)


def test_memoria_resumo_e_incendio_leem_a_protendida(retangular):
    """Uma linha por barra em cada saída; sem momentos por metro, que são da elevação da RPU, e sem faixas de concreto armado comum."""
    from estructo.incendio import verificacao as iv
    from estructo.lajes import faixas as fx
    from estructo.lajes import memoria as ml
    from estructo.lajes import memoria_memorial as mm
    from estructo.resumos_lajes_contencoes import TIPO_PROTENDIDA, resumo_da_laje
    _cob, laje, lp = retangular
    camadas = lp.dimensionamento.camadas
    assert len({(c.papel, c.direcao, c.lado, c.bitola, round(c.espacamento, 2)) for c in camadas}) == len(camadas)
    itens = ml.memoria_laje(lp)
    assert len(itens) == 1 + len(camadas) and itens[1].titulo.startswith("Positiva")
    memoria = mm.memoria_da_laje(lp)
    assert len(memoria.secoes[1].blocos[1].linhas) == len(camadas)
    r = resumo_da_laje(lp)
    assert (r.tipo, r.ok, len(r.armaduras)) == (TIPO_PROTENDIDA, all(c.ok for c in camadas), len(camadas))
    assert fx.desenho_da_laje(lp) == []
    e = iv._laje(lp, laje, "p", 90, iv.Criterios())
    assert e.tipo == "Protendida" and "protendida" in e.pendencia


@pytest.mark.parametrize("n, passo, comprimento, series", [
    (4, 0.61, 25.0, 2),                                     # 4 nervuras a 61 cm: 2,44 m
    (3, 0.61, 25.0, 1),                                     # menos de 4 linhas
    (6, 0.12, 25.0, 1),                                     # 6 barras a 12 cm junto da viga: 0,72 m
    (4, 0.61, 12.0, 1),                                     # cabe numa barra de usina
])
def test_so_a_faixa_larga_desencontra_as_emendas(n, passo, comprimento, series):
    s = pr._series(list(range(n)), passo, comprimento)
    assert len(s) == series and sorted(v for g in s for v in g) == list(range(n))


# --- negativas, com faixas sintéticas na laje de 6 × 5 m (cm² totais na faixa)
def _faixa(nome, y0, y1, sup, x1=6.0, d="x"):
    """RPU de x = 0 a `x1` com as estações a cada 25 cm; `sup`: {u: cm² total}; zero no resto; sem mínima."""
    from shapely.geometry import box
    u = np.arange(0.0, x1 + 1e-9, 0.25)
    v = np.array([sup.get(round(float(q), 2), 0.0) for q in u])
    z = np.zeros(len(u))
    return pr.Regiao(nome, d, [box(0, y0, x1, y1) if d == "x" else box(y0, 0, y1, x1)], u, np.where(np.isfinite(v), v, 0.0), z, z, z,
                     np.full(len(u), y1 - y0), [(q, q, "sup") for q, w in zip(u, v) if not np.isfinite(w)])


def _armada(lp, faixas, pilares=()):
    la = lp.passiva_rpus
    return pr.armar(la.lida, la.c, [*faixas, _faixa("RY", 0, 6, {}, 5.0, "y")], list(pilares), la.par, la.op, lp.painel)


P1 = pr.Pilar("P1", (3.0, 2.5), (2.8, 2.3, 3.2, 2.7), False)


def _camada(la, papel, d="x"):
    return next(c for c in la.camadas if c.papel == papel and c.direcao == d)


def _faixa_do_pilar(la):
    return 0.40 + 3 * la.h                                                    # pilar de 40 cm mais 1,5h de cada lado (20.3.2.6)


def test_pilar_na_divisa_recebe_as_duas_faixas(retangular):
    la = _armada(retangular[2], [_faixa("R1", 0.0, 2.5, {3.0: 5.0}), _faixa("R2", 2.5, 5.0, {3.0: 5.0})], [P1])
    c = _camada(la, dm.NEGATIVA_PILAR)
    assert c.as_calc * _faixa_do_pilar(la) == pytest.approx(10.0)              # 5 + 5 cm²
    assert c.ok


def test_dois_pilares_na_mesma_faixa_dividem_o_total(retangular):
    par = [pr.Pilar(n, (3.0, y), (2.8, y - 0.2, 3.2, y + 0.2), False) for n, y in (("P1", 1.5), ("P2", 3.5))]
    c = _camada(_armada(retangular[2], [_faixa("R1", 0.0, 5.0, {3.0: 10.0})], par), dm.NEGATIVA_PILAR)
    assert c.as_calc * _faixa_do_pilar(retangular[2].passiva_rpus) == pytest.approx(5.0)


def test_minima_sobre_o_pilar(retangular):
    """19.3.3.2: 0,00075·h·ℓ. Em x o vão livre médio é o de cada lado até a viga: (2,8 + 2,8)/2 = 2,8 m."""
    la = _armada(retangular[2], [_faixa("R1", 0.0, 5.0, {})], [P1])
    c = _camada(la, dm.NEGATIVA_PILAR)
    assert (c.as_calc, c.as_min * _faixa_do_pilar(la)) == (0.0, pytest.approx(0.00075 * la.h * 2.8 * 1e4))
    barra = next(p for p in la.posicoes if p.papel == dm.NEGATIVA_PILAR and p.direcao == "x")
    (x0, _y0), (x1, _y1) = barra.faixas[0].eixo
    alem = max(2.8 / 6, pr.lb_reta(la.par.fck, barra.bitola))
    assert x0 <= 2.8 - alem + 1e-6 and x1 >= 3.2 + alem - 1e-6


def test_o_pico_da_zona_vale_mesmo_fora_da_face(retangular):
    sup = {2.0: 4.0, 2.25: 8.0, 2.5: 6.0, 2.75: 5.0, 3.0: 5.0}
    la = _armada(retangular[2], [_faixa("R1", 0.0, 5.0, sup)], [P1])
    assert _camada(la, dm.NEGATIVA_PILAR).as_calc * _faixa_do_pilar(la) == pytest.approx(8.0)


def test_estacao_que_nao_cabe_nao_atende(retangular):
    la = _armada(retangular[2], [_faixa("R1", 0.0, 5.0, {3.0: math.inf})], [P1])
    c = _camada(la, dm.NEGATIVA_PILAR)
    assert not c.ok and any("não cabe" in a for a in la.avisos)


def test_zona_negativa_encostada_na_viga_de_borda(retangular):
    """O pico está a 1,50 m da viga: 5 cm² em 5 m = 1 cm²/m, e a barra passa a zona de h + ℓb."""
    sup = {round(0.25 * i, 2): 3.0 for i in range(13)} | {1.5: 5.0}
    la = _armada(retangular[2], [_faixa("R1", 0.0, 5.0, sup)])
    c = next(c for c in la.camadas if c.papel == pr.PAPEL_BORDA and c.direcao == "x" and c.as_calc > 0)
    assert c.as_calc == pytest.approx(1.0)
    fim = max(f.eixo[1][0] for p in la.posicoes if p.papel == pr.PAPEL_BORDA and p.direcao == "x" for f in p.faixas if f.eixo[0][0] < 1.0)
    assert fim >= 3.0 + la.h + pr.lb_reta(la.par.fck, c.bitola) - 1e-6


@pytest.mark.parametrize("comprimento", [12.5, 14.0, 17.0, 22.8, 23.0, 23.4, 23.8, 24.0, 29.0, 34.8, 36.0, 47.0])
def test_emendas_de_nervuras_vizinhas_em_secoes_diferentes(comprimento):
    """9.5.2.1: as emendas das duas séries não se sobrepõem, com mais de 0,2 do traspasse entre elas."""
    lap = 0.70
    uma, outra = pr.pedacos(comprimento, lap, 0.17, 0.17), pr.pedacos_da_outra_serie(comprimento, lap, 0.17, 0.17)
    assert outra is not None
    for serie in (uma, outra):
        assert serie[0][0] == pytest.approx(0.0) and serie[-1][1] == pytest.approx(comprimento)
        assert all(a[1] - b[0] >= lap - 1e-9 for a, b in zip(serie, serie[1:]))
        assert all(f - i + 0.17 * ((k == 0) + (k == len(serie) - 1)) <= 12.0 + 1e-9 for k, (i, f) in enumerate(serie))
    emendas = [[(b[0], a[1]) for a, b in zip(v, v[1:])] for v in (uma, outra)]
    assert all(a1 + 0.2 * lap <= b0 + 1e-9 or b1 + 0.2 * lap <= a0 + 1e-9 for a0, a1 in emendas[0] for b0, b1 in emendas[1])


def test_barra_de_cima_da_laje_alta_ancora_em_ma_aderencia(retangular):
    """9.3.1: fbd cai a 0,7 a mais de 30 cm do fundo, e ℓb cresce 1/0,7."""
    assert pr.lb_reta(40.0, 16.0, boa=False) == pytest.approx(pr.lb_reta(40.0, 16.0) / 0.7, rel=1e-6)


def test_3d_da_protendida_no_contorno_dela(em_l):
    cob, _laje, lp = em_l
    d = ld._laje_3d(lp, _edificio_de(cob))
    assert len(d["contorno"]) == len(lp.contorno_recortado) > 4
    assert len(d["trechos_vigas"]) == sum(1 for q in lp.passiva_rpus.c.lados if q.apoio.b > 0) > 0


# --- reforço dos furos (VI.10e12)

FURO = [(2.6, 2.2), (3.4, 2.2), (3.4, 2.8), (2.6, 2.8)]


def _com_furo(lp, furo=FURO, pilares=(), cubetas=()):
    """A laje com o furo e só 5 ø10 de baixo em x (a cada 10 cm, y = 2,3 a 2,7), cortadas por ele."""
    from estructo.lajes import armacao as am
    base = lp.passiva_rpus
    la = pr.Laje(base.lida, base.c, [r for rs in base.regioes.values() for r in rs], list(pilares), base.par, base.op, [furo],
                 recebem=pr.apoios_no_furo(pilares, ()))
    la.caixas = list(cubetas)
    for a, b in ((0.0, 2.6 - la.par.cobrimento), (3.4 + la.par.cobrimento, 6.0)):
        fx = am.Faixa([(a, 2.5), (b, 2.5)], (a + 0.5, 2.3), (a + 0.5, 2.7), 5, "", "x", "x", parcial=True)
        la.posicoes.append(am.PosicaoLaje(0, dm.INFERIOR, dm.INFERIOR, "x", 10.0, 0.10, [0, am._cm(b - a), 0], [fx]))
    la.reforcos_dos_furos()
    return la


def _reforcos(la):
    from estructo.lajes import furos as fu
    return [(p, f) for p in la.posicoes if p.papel == fu.PAPEL_REFORCO for f in p.faixas]


def test_reforco_do_furo_repoe_as_barras_cortadas(retangular):
    """5 ø10 cortadas = 3,93 cm²; metade de cada lado = 1,96 cm² → 3 ø10 (2,36 cm²). Passam ℓb (≥ 50 cm) das faces x = 2,6 e 3,4."""
    la = _com_furo(retangular[2])
    feitos = _reforcos(la)
    assert [(p.direcao, p.face, p.bitola, f.quantidade) for p, f in feitos] == [("x", dm.INFERIOR, 10.0, 3)] * 2
    alem = max(pr.lb_reta(la.par.fck, 10.0), 0.50)
    lados = []
    for _p, f in feitos:
        assert f.eixo[0][0] == pytest.approx(2.6 - alem) and f.eixo[1][0] == pytest.approx(3.4 + alem)
        ys = sorted((f.inicio[1], f.fim[1]))
        assert ys[1] - ys[0] == pytest.approx(0.10)                             # 3 barras a cada 5 cm
        lados.append(ys)
    lados.sort()
    recuo = la.par.cobrimento + 0.005
    assert lados[0][1] == pytest.approx(2.2 - recuo) and lados[1][0] == pytest.approx(2.8 + recuo)


def test_reforco_do_furo_fora_das_cubetas(retangular):
    """Cubeta de y = 2,85 a 3,20 ao lado do furo: as barras de cima do furo vão para além dela."""
    la = _com_furo(retangular[2], cubetas=[(2.8, 2.85, 3.2, 3.20)])
    acima = [y for _p, f in _reforcos(la) for y in (f.inicio[1], f.fim[1]) if y > 2.5]
    assert min(acima) >= 3.20 and not any("não há lugar" in a for a in la.avisos)


def test_poco_dentro_do_nucleo_nao_leva_reforco(retangular):
    """As barras acabam nas paredes do núcleo; no pilar em L (só a parede de x < 2,6), as do outro lado são repostas."""
    nucleo = pr.Pilar("P1", (3.0, 2.5), (2.4, 2.0, 3.6, 3.0), False)
    la = _com_furo(retangular[2], pilares=[nucleo])
    assert _reforcos(la) == [] and len(la.posicoes) == 2
    em_l = pr.Pilar("P1", (2.7, 2.2), (2.4, 2.0, 3.6, 3.0), False, ((2.4, 2.0), (3.6, 2.0), (3.6, 2.2), (2.6, 2.2), (2.6, 3.0), (2.4, 3.0)))
    assert [f.quantidade for _p, f in _reforcos(_com_furo(retangular[2], pilares=[em_l]))] == [3, 3]


def _calculada(lp, furo, cubetas=False):
    """A laje com o furo armada de verdade: (cm² cortados por direção em cada lado do furo, cm² de reforço por direção), da face de baixo.
    As barras cortadas são contadas aqui: as que, sem o furo, passariam pela linha e nela acabam."""
    from shapely.geometry import LineString, Polygon

    from estructo.lajes import furos as fu
    base = lp.passiva_rpus
    la = pr.Laje(base.lida, base.c, [r for rs in base.regioes.values() for r in rs], [], base.par, base.op, [furo], recebem=pr.apoios_no_furo([], ()))
    la.caixas = la.caixas if cubetas else []
    la.positivas()
    pol, lados, posto = Polygon(furo), {"x": [0.0, 0.0], "y": [0.0, 0.0]}, {"x": 0.0, "y": 0.0}
    for p in la.posicoes:
        k = 0 if p.direcao == "x" else 1
        for f in p.faixas:
            a, b = sorted((f.eixo[0][k], f.eixo[1][k]))
            for t, i, j in f.barras or [(t, a, b) for t in fu.posicoes_na_faixa(f)]:
                pts = [(i, t), (j, t)] if k == 0 else [(t, i), (t, j)]
                esticada = [(i - 0.05, t), (j + 0.05, t)] if k == 0 else [(t, i - 0.05), (t, j + 0.05)]
                if pol.intersects(LineString(esticada)):
                    assert not pol.buffer(-0.001).intersects(LineString(pts))
                    centro = pol.centroid.coords[0][k]
                    lados[p.direcao][0 if j < centro else 1] += _area(p.bitola, max(p.por_nervura, 1))
    la.reforcos_dos_furos()
    for p, f in _reforcos(la):
        posto[p.direcao] += _area(p.bitola, f.quantidade)
    return la, {d: max(v) for d, v in lados.items()}, posto


def test_furo_redondo_conta_todas_as_barras_cortadas(retangular):
    """Furo de 1 m de diâmetro: as barras acabam na circunferência, não na caixa dela."""
    redondo = [(3 + 0.5 * math.cos(v), 2.5 + 0.5 * math.sin(v)) for v in np.linspace(0, 2 * math.pi, 48, endpoint=False)]
    _la, cortado, posto = _calculada(retangular[2], redondo)
    for d in ("x", "y"):
        assert cortado[d] > 2.0 and posto[d] >= cortado[d] - 1e-6


def test_furo_encostado_na_viga(retangular):
    """Furo de x = 2,5 a 3,5 na face da viga (y = 0,10): tudo do lado da laje nas barras em x, fora da viga, e as barras em y repostas."""
    la, cortado, posto = _calculada(retangular[2], [(2.5, 0.10), (3.5, 0.10), (3.5, 1.10), (2.5, 1.10)])
    for d in ("x", "y"):
        assert cortado[d] > 2.0 and posto[d] >= cortado[d] - 1e-6
    assert min(v for p, f in _reforcos(la) if p.direcao == "x" for v in (f.inicio[1], f.fim[1])) > 1.10
    assert all(p.trechos[0] > 0 for p, _f in _reforcos(la) if p.direcao == "y")          # dobra na viga


def test_negativo_sobre_a_viga_para_no_furo(retangular):
    """A barra que passa sobre a viga para a outra protendida (x = 1,5 a 5) acaba no furo de x = 2,6 a 3,4, e as cortadas são repostas."""
    la = _com_furo(retangular[2])
    la.posicoes = []
    la._barras_de_cima(pr.PAPEL_APOIO, "x", [2.3, 2.5, 2.7], lambda _t: (1.5, 5.0), lambda _t: (2.0, 2.0), 10.0, 0.20, "R1", livre=True)
    pontas = {round(f.eixo[1][0], 3) for p in la.posicoes for f in p.faixas}
    assert pontas == {round(2.6 - la.par.cobrimento, 3)}
    la.reforcos_dos_furos()
    assert sum(f.quantidade for p, f in _reforcos(la) if p.face == dm.SUPERIOR) == 4          # 3 ø10 cortadas: 2 de cada lado


def test_faces_do_furo_como_borda_livre(retangular):
    """As 4 faces com U ø8 c/20: 0,6 m → 3 U; 0,8 m → 4 U; mais 2 barras em cada face."""
    from estructo.lajes import armacao as am
    la = _com_furo(retangular[2])
    us = sorted((f.lado, f.quantidade) for p in la.posicoes if p.papel == am.PAPEL_U_BORDA_LIVRE for f in p.faixas)
    assert us == [("x0", 3), ("x1", 3), ("y0", 4), ("y1", 4)]
    assert sum(f.quantidade for p in la.posicoes if p.papel == am.PAPEL_BORDA_LIVRE for f in p.faixas) == 8


# --- D-3102: as regras da laje PavPlus

def test_minima_da_secao_t_e_da_retangular():
    """C40 (fctm = 0,3·40^(2/3) = 3,509; fctk,sup = 4,561 MPa), d = 19 cm, σcd = 0,85·40/1,4 = 24,29 MPa.
    Retangular de 1,00 × 0,22: W0 = 0,22²/6 = 8,0667e-3 m³; Md,mín = 0,8·W0·fctk,sup = 29,44 kN·m; y = 0,19 − √(0,19² − 2·29,44/24286) =
    6,49 mm; z = 18,675 cm; As = 29,44/(0,18675·434,8e3) = 3,625 cm²; ρ = 3,625/2200 = 0,1648 %.
    T de 60 × 7 com alma de 10 × 15: A = 570 cm², cg a 15,605 cm da base, I = 1,7901e-4 m⁴, W0 = 1,1471e-3 m³; Md,mín = 4,186 kN·m;
    As = 0,509 cm², 0,089 %: vale o piso de 0,15 %."""
    from estructo.lajes import elevacao_rpu as el
    assert pr.rho_min_da_nervura(el.secao_retangular(0.22), 40.0, 0.19) == pytest.approx(0.001648, rel=2e-3)
    assert pr.rho_min_da_nervura(el.Secao([(0.60, 0.0, 0.07), (0.10, -0.07, 0.15)]), 40.0, 0.19) == pytest.approx(0.0015)


@pytest.mark.parametrize("as_, esperado", [
    (0.0, (10.0, 3, True)), (2.0, (10.0, 3, True)),          # 3 ø10 = 2,36
    (3.0, (12.5, 3, True)),                                  # 3 ø12,5 = 3,68
    (9.0, (20.0, 3, True)),                                  # 3 ø20 = 9,42
    (10.0, (20.0, 4, True)),                                 # 4 ø16 = 8,04 não chega; 4 ø20 = 12,57
    (20.0, (20.0, 6, False)),                                # 6 ø20 = 18,85
])
def test_barras_por_vao(as_, esperado):
    assert pr.barras_por_vao(as_) == esperado


def test_delta_sigma_p_com_a_largura_da_face_comprimida(monkeypatch):
    """Nervura T de 60 × 7 com alma de 10 × 15 e um cabo de Ap: no positivo comprime a mesa (bc = 0,60) com dp = 0,22 − 0,04 = 0,18; no negativo,
    a alma (bc = 0,10) com o cabo a 4 cm do topo, dp = 0,18. ρp = Ap/(bc·dp), seis vezes maior no negativo. Vão de 7,2 m: L/dp = 40 > 35,
    Δσp = 70 + fck/(300·ρp). C40, Ap = 1,0 cm²: ρp = 1e-4/0,108 = 9,26e-4 → 70 + 144 = 214 → 210; negativo ρp = 5,56e-3 → 70 + 24 = 94 MPa."""
    from types import SimpleNamespace as NS

    from estructo.lajes import elevacao_rpu as el
    monkeypatch.setattr(el, "cordoalha_da_bitola", lambda _b: (1.0, 1900.0))
    monkeypatch.setattr(el, "vao_maximo", lambda _ev: 7.2)
    usados = []
    monkeypatch.setattr(el, "armadura_elu", lambda _sc, _b, md, _z, np_, *_a: usados.append((md, np_)) or el.ArmaduraElu(0.0, 0.0, True))
    sc = el.Secao([(0.60, 0.0, 0.07), (0.10, -0.07, 0.15)])
    ev = NS(n_adotado=1, largura=0.60, pinf=100.0, referencia=0.0, estacoes=[0.0, 3.6], secoes=[sc, sc],
            cabo=NS(z=lambda x: -4.0 if x == 0.0 else -18.0))
    ar = el.armaduras_da_rpu(ev, NS(bitola=12.7, cordoalhas_por_cabo=1), [0.0, 30.0], [-20.0, 0.0], 40.0)
    # σp∞ = 100 kN/1 cm² = 1000 MPa; Np por metro = (1/0,60)·σpd/10
    assert dict(usados) == {-20.0: pytest.approx(1094.0 / 6.0), 30.0: pytest.approx(1210.0 / 6.0)}
    assert (ar.delta_sigma_p, ar.sigma_pd) == (pytest.approx(94.0), pytest.approx(1094.0))


def _outra(lp, regioes, pilares, caixas):
    la = lp.passiva_rpus
    outra = pr.Laje(la.lida, la.c, regioes, pilares, la.par, la.op)
    outra.caixas = caixas
    return outra


def _com_inf(nome, b0, b1, total, vao, d):
    r = _faixa(nome, b0, b1, {}, vao, d)
    r.inf = np.full(len(r.u), total)
    return r


def _sem_fileira(la):
    """As cubetas sem a fileira de y = 1,93 a 2,46 m: maciço de y = 1,845 a 2,545 m."""
    return [c for c in la.caixas if not 1.9 < c[1] < 2.0]


def test_emendas_na_linha_de_pilares(retangular):
    """C30, ø10: ℓb = 10/4·434,8/3,258 = 334 mm; todas na mesma seção 2,0·ℓb = 667 → 70 cm. Barras de 0 a 24 m com pilares em 5, 13 e 20 m: o
    primeiro pedaço acaba 35 cm depois do pilar de 5 m (o de 13 m está a mais de 12 m), o segundo em 13,35 m, e o resto tem 11,35 m.
    O pilar de 9 m, fora da faixa das barras, não conta enquanto houver pilar nela."""
    def pilar(x, y=2.2):
        return pr.Pilar(f"P{x}", (x, y), (x - 0.2, y - 0.2, x + 0.2, y + 0.2), False)
    lp = retangular[2]
    nela, fora = [pilar(5.0), pilar(13.0), pilar(20.0)], pilar(9.0, 4.0)
    partes = _outra(lp, [], [*nela, fora], [])._pedacos_nos_apoios("x", 0.0, 24.0, 10.0, (0, 0), 1.9, 2.5)
    assert partes == [pytest.approx(q) for q in [(0, 5.35), (4.65, 13.35), (12.65, 24)]]


def test_o_excedente_vai_para_a_linha_de_pilares(retangular):
    """RPU em x com 14 cm² na laje de 5 m e uma fileira de cubetas cheia na linha do pilar: as nervuras ficam com 2 barras da mínima e a faixa
    maciça leva o resto; o total em cada seção cobre os 14 cm²."""
    lp = retangular[2]
    la = _outra(lp, [_com_inf("R", 0.0, 5.0, 14.0, 6.0, "x"), _com_inf("RY", 0.0, 6.0, 0.0, 5.0, "y")],
                [pr.Pilar("P1", (3.0, 2.2), (2.8, 2.0, 3.2, 2.4), False)], _sem_fileira(lp.passiva_rpus))
    la.positivas()
    assert la.faixas_dos_pilares("x") == [pytest.approx((1.845, 2.545))]
    nervuras = [p for p in la.posicoes if p.por_nervura and p.direcao == "x"]
    minimo = min(b for b in la.op.bitolas_nervura if 2 * _area(b) >= la._minima_da_nervura("x", 0.67))
    assert {(p.bitola, p.por_nervura) for p in nervuras} == {(minimo, 2)}
    nas = sum(f.quantidade * _area(p.bitola, 2) for p in nervuras for f in p.faixas)
    na_faixa = sum(f.quantidade * _area(p.bitola) for p in la.posicoes if p.papel == pr.PAPEL_COMPLEMENTAR and p.direcao == "x"
                   for f in p.faixas if 1.8 < f.inicio[1] < 2.6)
    assert nas < 14.0 <= nas + na_faixa


def test_complementares_3_por_vao_no_macico(retangular):
    """Na fileira cheia (0,70 m entre cubetas), as barras em y vão 3 em cada um dos 8 vãos de cubetas, com 0,70 − 2·c de reta; uma cubeta cheia
    sozinha (passagem de tubo) não leva nenhuma."""
    lp = retangular[2]
    regioes = [_com_inf("R", 0.0, 5.0, 0.0, 6.0, "x"), _com_inf("RY", 0.0, 6.0, 0.0, 5.0, "y")]
    todas = lp.passiva_rpus.caixas

    def curtas(caixas):
        la = _outra(lp, regioes, [], caixas)
        la.positivas()
        return la, [(p, f) for p in la.posicoes if p.papel == pr.PAPEL_COMPLEMENTAR for f in p.faixas
                    if math.dist(*f.eixo) < 1.5]
    la, faixas = curtas(_sem_fileira(lp.passiva_rpus))
    colunas = len({round(c[0], 3) for c in todas})
    ((p, f),) = faixas
    assert (p.direcao, p.bitola, f.quantidade) == ("y", 10.0, 3 * colunas)
    assert math.dist(*f.eixo) == pytest.approx(0.70 - 2 * la.par.cobrimento)
    uma = next(c for c in todas if 1.9 < c[1] < 2.0 and 2.5 < c[0] < 3.5)
    assert curtas([c for c in todas if c is not uma])[1] == []
    assert curtas(todas)[1] == []


def _baixo_em(la, x):
    """cm² das barras de baixo em x na seção `x`."""
    return sum(f.quantidade * _area(p.bitola, max(p.por_nervura, 1)) for p in la.posicoes if p.face == dm.INFERIOR and p.direcao == "x"
               for f in p.faixas if f.eixo[0][0] <= x <= f.eixo[1][0])


@pytest.mark.parametrize("divisa, aco", [(2.2, (1.0, 20.0)), (2.15, (20.0, 1.0)), (2.4, (12.0, 12.0)), (3.5, (15.0, 15.0))])
def test_divisa_de_rpus_na_linha_de_pilares(retangular, divisa, aco):
    """Duas RPUs lado a lado com a divisa dentro (ou fora) da faixa maciça do pilar: a seção leva a soma dos dois totais. Com a divisa em 3,50 m a
    RPU de cima não tem linha de pilares, e o aço dela fica por igual nas nervuras."""
    lp = retangular[2]
    la = _outra(lp, [_com_inf("R1", 0.0, divisa, aco[0], 6.0, "x"), _com_inf("R2", divisa, 5.0, aco[1], 6.0, "x"),
                     _com_inf("RY", 0.0, 6.0, 0.0, 5.0, "y")],
                [pr.Pilar("P1", (3.0, 2.2), (2.8, 2.0, 3.2, 2.4), False)], _sem_fileira(lp.passiva_rpus))
    la.positivas()
    assert _baixo_em(la, 3.0) >= sum(aco)


def test_rpu_que_passa_do_contorno():
    """Laje de 6 × 5 com a RPU desenhada de y = −1 a 5 (6 m de largura) e 12 cm²: só existem 5 m de laje, e o aço por metro é 12/5 = 2,4, não
    12/6 = 2,0."""
    from shapely.geometry import box
    r = _faixa("R", -1.0, 5.0, {3.0: 12.0})
    assert r.por_metro(r.sup, 3.0) == pytest.approx(2.0)
    pr._so_nas_lajes(r, box(0, 0, 6, 5))
    assert r.por_metro(r.sup, 3.0) == pytest.approx(2.4)


@pytest.mark.parametrize("y_pilar", [2.2, 4.1])
def test_concentracao_na_laje_em_l(em_l, y_pilar):
    """L de 6 × 5 sem o canto x > 4 e y > 3, com a RPU de y = 0 a 5 e 12 cm² só em x ≥ 4,5 m: as nervuras e a faixa maciça que não existem ali não
    contam. Com a linha de pilares em y = 4,1 m, que acaba em x = 4 m, o aço vai por igual na largura de 3 m:
    12/3·0,61 = 2,44 cm² em cada nervura (o que cabe às tiras de menos de meio passo junto das vigas fica nelas, como na D-3100)."""
    lp = em_l[2]
    caixas = [c for c in lp.passiva_rpus.caixas if not c[1] - 0.1 < y_pilar < c[3] + 0.1]
    r = _com_inf("R", 0.0, 5.0, 0.0, 6.0, "x")
    r.inf = np.where(r.u >= 4.5, 12.0, 0.0)
    pr._so_nas_lajes(r, pr._poligono(EM_L))
    la = _outra(lp, [r, _com_inf("RY", 0.0, 6.0, 0.0, 5.0, "y")],
                [pr.Pilar("P1", (3.0, y_pilar), (2.8, y_pilar - 0.2, 3.2, y_pilar + 0.2), False)], caixas)
    la.positivas()
    assert la.faixas_dos_pilares("x")
    if y_pilar == 2.2:
        assert _baixo_em(la, 5.0) >= 12.0
    else:
        nas_nervuras = [p for p in la.posicoes if p.por_nervura and p.direcao == "x" for f in p.faixas if f.eixo[0][0] <= 5.0 <= f.eixo[1][0]]
        assert nas_nervuras and all(_area(p.bitola, p.por_nervura) >= 2.44 for p in nas_nervuras)


def test_momento_de_arredondamento_na_ponta_nao_recusa(monkeypatch):
    """Na ponta da faixa o momento é zero a menos do arredondamento; na alma de 6 cm só a força do cabo já não se equilibraria embaixo."""
    from types import SimpleNamespace as NS

    from estructo.lajes import elevacao_rpu as el
    monkeypatch.setattr(el, "vao_maximo", lambda _ev: 7.2)
    sc = el.Secao([(0.60, 0.0, 0.07), (0.06, -0.07, 0.15)])
    ev = NS(n_adotado=3, largura=0.60, pinf=400.0, referencia=0.0, estacoes=[0.0], secoes=[sc], cabo=NS(z=lambda _x: -11.0))
    assert el.armaduras_da_rpu(ev, NS(bitola=12.7, cordoalhas_por_cabo=4), [0.0], [-0.04], 40.0).as_sup == [0.0]
    assert el.armaduras_da_rpu(ev, NS(bitola=12.7, cordoalhas_por_cabo=4), [0.0], [-5.0], 40.0).as_sup == [math.inf]


# --- D-3103: a mínima de cima onde a laje passa sobre vigas e nos pilares com viga num sentido só

def _viga(pontos, b=0.20, nome="V9"):
    from types import SimpleNamespace as NS
    return NS(nome=nome, b=b, h=0.60, pontos=pontos)


def _com_borda_livre(la, nome, d="x"):
    """O contorno com o lado `nome` («x1») sem viga."""
    from dataclasses import replace

    from estructo.lajes import macica_recortada as mr
    lados = [replace(q, apoio=replace(q.apoio, viga_id="", viga="", b=0.0)) if q.sen(d) > 0.9 and q.nome(d) == nome else q for q in la.c.lados]
    assert any(q.apoio.livre for q in lados)
    return mr.Contorno(la.c.pts, lados, la.c.tiras)


def test_em_quantos_sentidos_chegam_vigas():
    """Pilar de 40 × 40. A viga que acaba nele: 1 sentido. A que o atravessa: 2. Duas em L: 2. A que passa a 1 m: 0."""
    poli = [(0, 0), (0.4, 0), (0.4, 0.4), (0, 0.4)]
    uma, passa = _viga([(0.2, 0.2), (3, 0.2)]), _viga([(-3, 0.2), (3, 0.2)])
    em_y, longe = _viga([(0.2, 0.2), (0.2, 3)]), _viga([(-3, 1.4), (3, 1.4)])
    assert [pr.sentidos_das_vigas(v, poli) for v in ([uma], [passa], [uma, em_y], [longe])] == [1, 2, 2, 0]


@pytest.mark.parametrize("sentidos, leva", [(1, True), (2, False)])
def test_minima_no_pilar_com_viga_num_sentido(retangular, sentidos, leva):
    """0,00075·h·ℓ com ℓ = 2,8 m, como no pilar sem viga; com vigas em dois sentidos a laje se apoia nelas, e sem cálculo não há barra."""
    la = _armada(retangular[2], [_faixa("R1", 0.0, 5.0, {})], [pr.Pilar("P1", (3.0, 2.5), (2.8, 2.3, 3.2, 2.7), True, (), sentidos)])
    camadas = [c for c in la.camadas if c.papel == dm.NEGATIVA_PILAR and c.direcao == "x"]
    assert bool(camadas) == leva
    if leva:
        assert camadas[0].as_min * _faixa_do_pilar(la) == pytest.approx(0.00075 * la.h * 2.8 * 1e4)


def test_vao_da_minima_sem_o_balanco(retangular):
    """Borda livre em x = 6; pilar com o centro em x = 4,5: ℓ = 4,3 m até a viga em x = 0; o balanço de 1,3 m não entra na média, que daria
    2,8 m. A barra vai até a borda livre."""
    base = retangular[2].passiva_rpus
    c = _com_borda_livre(base, "x1")
    p = pr.Pilar("P1", (4.5, 2.5), (4.3, 2.3, 4.7, 2.7), False)
    la = pr.armar(base.lida, c, [_faixa("R1", 0.0, 5.0, {}), _faixa("RY", 0, 6, {}, 5.0, "y")], [p], base.par, base.op, retangular[2].painel)
    camada = _camada(la, dm.NEGATIVA_PILAR)
    assert camada.as_min * _faixa_do_pilar(la) == pytest.approx(0.00075 * la.h * 4.3 * 1e4)
    barra = next(q for q in la.posicoes if q.papel == dm.NEGATIVA_PILAR and q.direcao == "x")
    assert barra.faixas[0].eixo[1][0] >= 6.0 - 0.05 and barra.retornos[1] > 0


def test_minima_sobre_a_viga_por_baixo_da_laje(retangular):
    """Viga de 20 cm em x = 3, de borda a borda: a mínima da estação, 2,0 cm²/m, sem cálculo. ø 8 c/17,5 dá 2,87 cm²/m. A barra passa
    max(2,9/6; ℓb) de cada face. Sem a viga, nada."""
    base = retangular[2].passiva_rpus
    r = _faixa("R1", 0.0, 5.0, {})
    r.minima_sup, r.rho_sup = np.full(len(r.u), 2.0), np.full(len(r.u), 0.01)
    regs = [r, _faixa("RY", 0, 6, {}, 5.0, "y")]

    def feita(vigas):
        return pr.armar(base.lida, base.c, regs, [], base.par, base.op, retangular[2].painel, vigas=vigas)
    assert not [c for c in feita(()).camadas if c.papel == pr.PAPEL_APOIO]
    la = feita([_viga([(3.0, 0.0), (3.0, 5.0)])])
    c = _camada(la, pr.PAPEL_APOIO)
    assert (c.as_calc, c.as_min) == (0.0, pytest.approx(2.0))
    p = next(q for q in la.posicoes if q.papel == pr.PAPEL_APOIO and q.direcao == "x")
    assert _area(p.bitola) / p.espacamento >= 2.0
    alem = max(2.9 / 6, pr.lb_reta(la.par.fck, p.bitola))
    (x0, _y0), (x1, _y1) = p.faixas[0].eixo
    assert x0 <= 2.9 - alem + 1e-6 and x1 >= 3.1 + alem - 1e-6


def test_u_da_borda_livre_nao_repete_a_barra_que_ja_o_faz(retangular):
    """Balanço de 1 m entre a viga em x = 5 e a borda livre em x = 6: a barra de cima, c/ ≤ 17,5, dobra na borda, e o U ø 8 c/20 não entra.
    Sem a viga ele entra na borda toda."""
    from estructo.lajes import armacao as am
    base = retangular[2].passiva_rpus
    c = _com_borda_livre(base, "x1")
    r = _faixa("R1", 0.0, 5.0, {})
    r.minima_sup, r.rho_sup = np.full(len(r.u), 2.0), np.full(len(r.u), 0.01)
    regs = [r, _faixa("RY", 0, 6, {}, 5.0, "y")]

    def us(vigas):
        la = pr.armar(base.lida, c, regs, [], base.par, base.op, retangular[2].painel, vigas=vigas)
        return la, sum(f.quantidade for p in la.posicoes if p.papel == am.PAPEL_U_BORDA_LIVRE for f in p.faixas)
    _la, sem = us(())
    la, com = us([_viga([(5.0, 0.0), (5.0, 5.0)])])
    assert sem >= 20 and com <= 2
    barra = next(p for p in la.posicoes if p.papel == pr.PAPEL_APOIO and p.direcao == "x")
    assert barra.retornos[1] > 0 and barra.faixas[0].eixo[1][0] >= 6.0 - 0.05


def test_barra_sozinha_entra_na_faixa_vizinha(retangular):
    """Doze barras de 1,0 a 3,0 m, c/15, e uma a mais, 20 cm mais curta: a 13.ª sai igual às outras. Se a faixa tem 3 barras e a que sobra
    passa 1 m além delas, ou faz o U que elas não fazem, cada uma fica como está."""
    la, pernas = retangular[2].passiva_rpus, ((0, 0), (0, 0))
    faixa = [(1.0 + 0.15 * i, 1.0, 3.0, *pernas) for i in range(12)]
    (g,) = la._sem_isoladas("x", [list(faixa), [(2.80, 1.0, 2.8, *pernas)]], lambda _t: (1.0, 3.0), 0.15)
    assert len(g) == 13 and all(q[1:3] == (1.0, 3.0) for q in g) and g[-1][0] == pytest.approx(2.80)
    for outra, fim in (((1.45, 1.0, 4.0, *pernas), 4.0), ((1.45, 1.0, 3.0, (0, 17), (0, 52)), 3.0)):
        soltas = la._sem_isoladas("x", [faixa[:3], [outra]], lambda _t, fim=fim: (1.0, fim), 0.15)
        assert [len(q) for q in soltas] == [3, 1]


def test_faixa_coberta_por_outra_sai(retangular):
    """ø 8 c/17,5 (2,87 cm²/m) inteiro dentro de ø 10 c/12 (6,54 cm²/m), nas mesmas pontas ou além: sai. Com a ponta 50 cm além da outra, fica."""
    import copy

    from estructo.lajes import armacao as am

    def pos(papel, phi, s, n, a, b):
        t1 = 1.0 + (n - 1) * s
        f = am.Faixa([(a, 1.0), (b, 1.0)], (a + 0.2, 1.0), (a + 0.2, t1), n, "", "x", "", parcial=True)
        return am.PosicaoLaje(0, papel, dm.SUPERIOR, "x", phi, s, [0, am._cm(b - a), 0], [f])
    for fim, ficam in ((3.0, 1), (3.5, 2)):
        la = copy.copy(retangular[2].passiva_rpus)
        la.posicoes = [pos(dm.NEGATIVA_PILAR, 10.0, 0.12, 12, 1.0, 3.0), pos(pr.PAPEL_BORDA, 8.0, 0.175, 7, 1.0, fim)]
        la.minimas = {id(la.posicoes[1].faixas[0])}
        la.dispensar_repetidas()
        assert len(la.posicoes) == ficam
    la.posicoes[1:], la.minimas = [pos(pr.PAPEL_BORDA, 8.0, 0.175, 7, 1.0, 3.0)], set()          # com aço de cálculo, fica
    la.dispensar_repetidas()
    assert len(la.posicoes) == 2
    # uma faixa só de mínima cobre duas com cálculo: leva o de uma, e a outra fica
    la.posicoes = [pos(dm.NEGATIVA_PILAR, 10.0, 0.12, 12, 1.0, 3.0), *(pos(pr.PAPEL_BORDA, 8.0, 0.175, 7, 1.0, v) for v in (3.0, 2.9))]
    la.minimas = {id(la.posicoes[0].faixas[0])}
    la.dispensar_repetidas()
    assert len(la.posicoes) == 2 and not la.minimas


def _de_cima_em(la, u, t0=-9.0, t1=9.0, d="x"):
    """cm² das barras de cima na direção `d` que passam em `u`, com a linha entre `t0` e `t1`."""
    k, soma = 0 if d == "x" else 1, 0.0
    for p in la.posicoes:
        for f in p.faixas if p.face == dm.SUPERIOR and p.direcao == d and p.espacamento else ():
            a, b = sorted(q[k] for q in f.eixo)
            linhas = f.barras or [(t, a, b) for t in np.linspace(f.inicio[1 - k], f.fim[1 - k], f.quantidade)]
            soma += _area(p.bitola, sum(1 for t, i, j in linhas if t0 <= t <= t1 and i <= u <= j))
    return soma


def test_dois_pilares_juntos_na_linha_da_barra_somam_o_total(retangular):
    """16 cm² de x = 2,5 a 3,5, com dois pilares a 0,8 m um do outro na direção da barra: 8 cm² de cada um, e os dois juntos dão os 16."""
    par = [pr.Pilar(n, (x, 2.5), (x - 0.15, 2.35, x + 0.15, 2.65), False) for n, x in (("P1", 2.6), ("P2", 3.4))]
    la = _armada(retangular[2], [_faixa("R1", 0.0, 5.0, {2.5: 16.0, 2.75: 16.0, 3.0: 16.0, 3.25: 16.0, 3.5: 16.0})], par)
    assert _de_cima_em(la, 3.0) >= 16.0


def test_barra_do_pilar_nao_dispensa_o_calculo_da_faixa_vizinha(retangular):
    """Pilar de ponta de viga em (0; 2,5), na RPU A, sem cálculo. A RPU B, de y = 2,7 a 5, tem 3 cm²/m (6,9 cm²) de x = 0 a 1,75. Em
    x = 1,5, no meio metro de B junto do pilar, continuam 3 × 0,5 = 1,5 cm² (menos uma barra na conta do espaçamento)."""
    p = pr.Pilar("P1", (0.0, 2.5), (-0.2, 2.3, 0.2, 2.7), True, (), 1)
    sup = {round(0.25 * i, 2): 6.9 for i in range(8)}
    la = _armada(retangular[2], [_faixa("A", 0.0, 2.7, {}), _faixa("B", 2.7, 5.0, sup)], [p])
    assert _de_cima_em(la, 1.5, 2.7, 3.2) >= 1.5 - 0.51


def test_balanco_com_calculo_sobre_a_viga_chega_a_borda(retangular):
    """Viga em x = 4 e borda livre em x = 6: com 12 cm² sobre a viga o balanço não pode ter menos barra de cima que sem cálculo."""
    base = retangular[2].passiva_rpus
    c = _com_borda_livre(base, "x1")
    for sup in ({}, {4.0: 12.0}):
        r = _faixa("R1", 0.0, 5.0, sup)
        r.minima_sup, r.rho_sup = np.full(len(r.u), 2.0), np.full(len(r.u), 0.01)
        la = pr.armar(base.lida, c, [r, _faixa("RY", 0, 6, {}, 5.0, "y")], [], base.par, base.op, retangular[2].painel,
                      vigas=[_viga([(4.0, 0.0), (4.0, 5.0)])])
        assert _de_cima_em(la, 5.0) >= 2.0 * 5.0 - 1.0


def test_o_proximo_pilar_esta_na_mesma_linha_de_laje(em_l):
    """Laje em L sem x de 4 a 6 e y de 3 a 5. De P1 (1,5; 4), o P2 em (5,5; 4), fora da laje, não é o apoio seguinte: o vão acaba no contorno."""
    la = em_l[2].passiva_rpus
    p1, p2 = (pr.Pilar(n, (x, 4.0), (x - 0.2, 3.8, x + 0.2, 4.2), False) for n, x in (("P1", 1.5), ("P2", 5.5)))
    feita = pr.armar(la.lida, la.c, [_faixa("R1", 0.0, 5.0, {}), _faixa("RY", 0, 6, {}, 5.0, "y")], [p1, p2], la.par, la.op, em_l[2].painel)
    linha = max(feita.linhas("x", 4.0), key=lambda q: q.b.u - q.a.u)
    assert feita._vaos("x", p1, linha)[1][0] == pytest.approx(linha.b.u - 1.7) and linha.b.u < 4.3


def test_minima_sobre_a_viga_entre_rpus_que_nao_se_tocam(retangular):
    """Duas RPUs que acabam a 1 cm do eixo da viga em x = 3: a mínima de 4,5 cm²/m vale do mesmo jeito."""
    from shapely.geometry import box
    base, regs = retangular[2].passiva_rpus, []
    for nome, a, b in (("R1", 0.0, 2.99), ("R2", 3.01, 6.0)):
        r = _faixa(nome, 0.0, 5.0, {})
        r.poligonos, r.minima_sup, r.rho_sup = [box(a, 0.0, b, 5.0)], np.full(len(r.u), 4.5), np.full(len(r.u), 0.03)
        regs.append(r)
    la = pr.armar(base.lida, base.c, [*regs, _faixa("RY", 0, 6, {}, 5.0, "y")], [], base.par, base.op, retangular[2].painel,
                  vigas=[_viga([(3.0, 0.0), (3.0, 5.0)])])
    assert _camada(la, pr.PAPEL_APOIO).as_min == pytest.approx(4.5)
