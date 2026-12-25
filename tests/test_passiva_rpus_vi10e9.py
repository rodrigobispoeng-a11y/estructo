"""VI.10e9 (D-3100): a armadura passiva das lajes protendidas na planta, calculada pelas RPUs. Oráculos à mão."""
from __future__ import annotations

import math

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
    """As duas plantas saem com as cubetas e as barras, sem a tarja."""
    cob, _laje, lp = retangular
    ed = _edificio_de(cob)
    for face in (dm.INFERIOR, dm.SUPERIOR):
        doc = ld.documento(ed, cob, [lp], face)
        ferros = [o.ferro for o in doc.objetos if o.ferro is not None]
        assert len(ferros) == sum(len(p.faixas) for p in lp.armacao.da_face(face))
        assert sum(1 for o in doc.objetos if o.nivel == ld.N_ENCHIMENTO) == len(lp.cubetas) > 0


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
