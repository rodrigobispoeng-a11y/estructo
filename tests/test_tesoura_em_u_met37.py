"""MET.37: a tesoura como a do projeto de exemplo: banzos em U com a alma para fora e as mesas para dentro, e a alma da tesoura em duas cantoneiras
em U, soldadas por dentro das mesas. Oráculos: contas à mão no próprio teste e interferência medida por amostragem."""
import math

import numpy as np
import pytest

from estructo.aco import fabricacao as fb
from estructo.aco import secoes as se
from estructo.aco import troca_perfis as tp
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import perfis_metalicos as pf
from tests.test_macros_metalicas_met20d import _completo, _galpao, _tesoura

PAR = '2L 2" × 1/4" em U (144 mm)'


@pytest.fixture(scope="module")
def obra():
    p, e, *_ = _completo(alma=cj.AUTOMATICA)
    return p, e, fb.fabricacao(e, p.criterios)


def test_par_em_u_pelo_nome():
    """U 150 × 60 × 3,00: 150 − 2·3 = 144 mm entre as mesas; duas abas de 50,8 deixam 42,4 mm entre elas."""
    um, p = pf.perfil('L 2" × 1/4"'), pf.perfil(PAR)
    assert pf.largura_interna(pf.perfil("U 150 × 60 × 3,00")) == 144.0 and pf.em_u(um.nome, 144.0) == PAR
    assert (p.b, p.h, p.massa, p.area) == (144.0, um.h, 2 * um.massa, 2 * um.area) and p.folga == pytest.approx(42.4)
    assert pf.separado(PAR) == (um.nome, 2) and pf.escrito(PAR) == '2 L 2" × 1/4"' and pf.componente(p) is um
    # outra largura se acha pelo nome; a que não cabe, e o nome solto, não
    assert pf.catalogo().get('2L 2" × 1/4" em U (190 mm)').b == 190.0
    assert pf.em_u(um.nome, 90.0) == "" and '2L 2" × 1/4" em U (90 mm)' not in pf.catalogo() and '2L 9" em U (144 mm)' not in pf.catalogo()


def test_corpos_do_par():
    """Uma aba de cada uma encosta em x = ±72 mm e as outras ficam na mesma borda, embaixo, até x = ±21,2."""
    esquerda, direita = (np.array(c.contorno) * 1000 for c in pf.contornos(pf.perfil(PAR)))
    assert esquerda[:, 0].min() == pytest.approx(-72) and esquerda[:, 0].max() == pytest.approx(-21.2)
    assert direita[:, 0].max() == pytest.approx(72) and direita[:, 0].min() == pytest.approx(21.2)
    for q in (esquerda, direita):
        x, y = q[:, 0], q[:, 1]
        assert (np.diff(np.append(x, x[0])) * (y + np.roll(y, -1)) / 2).sum() < 0        # anti-horário
        assert np.abs(x[y < -25.3]).min() < 30 and np.abs(x[y > 20]).min() > 60          # as abas para dentro embaixo; em cima, só a que encosta


def test_secao_e_a_soma_das_duas_soltas():
    um, dois = se.secao('L 2" × 1/4"'), se.secao(PAR)
    assert (dois.area, dois.ix, dois.iy, dois.j) == pytest.approx((2 * um.area, 2 * um.ix, 2 * um.iy, 2 * um.j))
    assert dois.rmin == pytest.approx(um.rmin) and dois.ixy == 0.0


def test_banzos_com_as_mesas_para_dentro(obra):
    """A largura da seção do U vai da alma para a ponta das mesas: para baixo no banzo de cima, para cima no de baixo."""
    _p, e, _f = obra
    vistos = 0
    for b in e.barras_metalicas:
        if b.funcao in ("Banzo", "Banzo inferior"):
            _x, abre, _alto = bm.eixos_locais(b.inicio, b.fim, b.angulo)
            assert abre[2] * (-1 if b.funcao == "Banzo" else 1) > 0.99
            vistos += 1
        if b.funcao == "Diagonal" and b.nome.startswith("TS"):
            assert b.perfil == PAR
    assert vistos == 4 * 3


def _dentro(corpo_a, corpo_b) -> bool:
    """Um ponto de `a`, de 2 em 2 mm na seção e de 1 em 1 mm nos 80 mm de cada ponta, fica dentro de `b`, a mais de 0,2 mm da superfície."""
    from shapely import contains_xy
    from shapely.geometry import Polygon

    from estructo.aco.conjuntos_soldados import no_corte
    pontos = []
    cortes = corpo_a.eixos_dos_cortes([(u * 1000, v * 1000) for u, v in pf.contorno(pf.perfil(corpo_a.perfil))])
    for q in pf.contornos(pf.perfil(corpo_a.perfil)):
        g = Polygon([(u * 1000, v * 1000) for u, v in q.contorno]).buffer(-0.2)
        x0, y0, x1, y1 = g.bounds
        uv = np.array([(u, v) for u in np.arange(x0, x1, 2.0) for v in np.arange(y0, y1, 2.0)])
        uv = uv[contains_xy(g, uv[:, 0], uv[:, 1])]
        for u, v in uv:
            a, b = (no_corte(corpo_a, cortes, s, u, v) for s in (corpo_a.s0, corpo_a.s1))
            pontos += [(s, u, v) for s in (*np.arange(a + 0.2, a + 80, 1.0), *np.arange(b - 80, b - 0.2, 1.0))]
    mundo = np.array([corpo_a.ponto(*q) for q in pontos])
    o, *eixos = (np.array(q, float) for q in corpo_b.origem)
    s, u, v = ((mundo - o) @ k for k in eixos)
    dela = (s > corpo_b.s0 + 0.2) & (s < corpo_b.s1 - 0.2)
    return any((dela & contains_xy(Polygon([(x * 1000, y * 1000) for x, y in q.contorno]).buffer(-0.2), u, v)).any() for q in pf.contornos(pf.perfil(corpo_b.perfil)))


def test_barras_por_dentro_sem_bater(obra):
    """Nenhuma cantoneira entra no banzo nem na barra vizinha, e todas entram nas mesas."""
    _p, _e, f = obra
    (m,) = f.trelicas
    c = dict(m.peca.perfis)
    for i in range(1, 5):
        d = c[f"D{i}"]
        for outra in ("BS1", "BI1", f"M{i}", f"M{i + 1}"):
            assert not _dentro(d, c[outra]), (d.nome, outra)
    for i in range(2, 6):
        for outra in ("BS1", "BS2", "BI1"):
            assert not _dentro(c[f"M{i}"], c[outra]), (i, outra)


def test_comprimentos_a_mao(obra):
    """Banzos com o eixo no meio do U, a 30 mm da face de fora da alma; a dobra acaba a 2t = 6 mm dela: o montante passa 24 mm do nó em cada ponta. Em cima
    ele se corta na inclinação de 10 %, e a ponta comprida tem mais 25,4·0,1. A diagonal D4 acaba a 25,4 + 5 mm do eixo de cada montante."""
    _p, _e, f = obra
    (m,) = f.trelicas
    c = {k: x.comprimento for k, x in m.peca.perfis}
    cos = 1 / math.sqrt(1.01)
    for i, h in ((2, 650), (3, 800), (4, 950)):
        assert c[f"M{i}"] == pytest.approx(h + 24 + 24 / cos + 2.54, abs=0.2)
    n = math.hypot(1500, 950)
    assert c["D4"] == pytest.approx((1500 - 2 * 30.4) * n / 1500 + 2 * 25.4 * 950 / 1500, abs=0.2)
    pares = sum(9.48 * c[f"D{i}"] / 1000 for i in range(1, 9))
    assert pares == pytest.approx(sum(x.peso for k, x in m.peca.perfis if k.startswith("D")), rel=1e-6)


def test_quando_fica_uma_so():
    """De pé, no X e no K, com banzos de larguras diferentes ou com cantoneiras que não cabem, vale o perfil escolhido."""
    for mudar in ({"alma": "De pé"}, {"cantoneiras": cj.UMA}, {"contorno": cj.PARALELOS, "trelicado": "X"}, {"contorno": cj.PARALELOS, "trelicado": "K"}, {"banzo_inferior": "U 200 × 75 × 3,00"},
                  {"banzo_superior": "U 100 × 50 × 3,00", "banzo_inferior": "U 100 × 50 × 3,00"}):
        _p, e = _galpao()
        _tesoura(e, **{"alma": cj.AUTOMATICA, **mudar})
        assert {b.perfil for b in e.barras_metalicas if b.funcao == "Diagonal"} == {'L 2" × 1/4"'}, mudar


def test_a_que_fica_sozinha_vai_ate_a_alma_do_banzo():
    """Uma cantoneira só, no meio dos 144 mm entre as mesas, não encosta nelas: vai até junto da alma do U, 24 mm além do nó, como o par."""
    p, e = _galpao()
    _tesoura(e, alma=cj.AUTOMATICA, cantoneiras=cj.UMA)
    (m,) = fb.fabricacao(e, p.criterios).trelicas
    assert dict(m.peca.perfis)["M2"].comprimento == pytest.approx(650 + 24 + 24 * math.sqrt(1.01) + 2.54, abs=1.5) and not m.peca.chapas


def test_na_verificacao_cada_uma_leva_metade():
    """A cantoneira solta com metade da força dá o mesmo aproveitamento do par, na tração e na compressão."""
    from types import SimpleNamespace

    from estructo.aco import verificacao_edificio as ve
    from estructo.aco.materiais import aco
    x = np.array([0.0, 0.5, 1.0])
    barra = SimpleNamespace(articulada_inicio=True, articulada_fim=True, carga_permanente=0.0, carga_variavel=0.0)
    for n in (40.0, -20.0):
        esf = np.zeros((1, 3, 6))
        esf[..., 0] = n
        peca = ve._Peca(barra, "Barra", PAR, [], [0.0, 1.0], lx=1.0, ly=1.0, trechos=[(0.0, 1.0)])  # noqa: SLF001
        par, avisos = ve._verificar_peca(peca, aco("ASTM A36"), ["ELU"], x, esf)  # noqa: SLF001
        so, _ = ve._verificar_peca(ve.replace(peca, perfil='L 2" × 1/4"'), aco("ASTM A36"), ["ELU"], x, esf / 2)  # noqa: SLF001
        assert {k: v.aproveitamento for k, v in par.items()} == {k: v.aproveitamento for k, v in so.items()} and par
        assert any("soltas" in a for a in avisos)


def test_trocar_o_perfil_mantem_a_largura():
    nomes = [p.nome for p in tp._candidatos('2L 2" × 1/4" em U (190 mm)', None)]  # noqa: SLF001
    assert len(nomes) > 5 and all(n.endswith("em U (190 mm)") for n in nomes)


def test_folha_e_listas(obra):
    """Na lista a cantoneira é uma a uma: 4 da mesma diagonal, duas de cada lado do meio; o desenho escreve o par."""
    from estructo.aplicacoes import metalica_desenho as md
    p, e, _f = obra
    textos = {o.anotacao.texto for d in md.documentos(e, p.criterios)[0] for o in d.objetos if o.anotacao is not None}
    assert {'2 L 2" × 1/4"', 'L 2" × 1/4"', "CORTE B-B"} <= textos and not any("em U (" in t for t in textos)


def test_no_3d_a_barra_tem_o_comprimento_de_corte(obra):
    from estructo.aplicacoes.metalica_cena import _da_trelica
    _p, _e, f = obra
    t = f.trelicas[0].peca
    for (k, b), corpo in zip(t.barras, _da_trelica("TS1", t).corpos):
        if b.funcao == "Diagonal":
            v, eixo = np.vstack(corpo.faces), np.subtract(b.fim, b.inicio) / b.comprimento
            assert np.ptp(v @ eixo) == pytest.approx(1000 * t.comprimento_da(b), abs=0.5), k


def test_a_chapa_de_no_no_plano_da_tesoura_recusa_o_par():
    """No meio dos 144 mm entre as mesas, a chapa não encosta em nenhuma das duas cantoneiras."""
    from estructo.geometria import ligacoes_metalicas as gl
    from estructo.geometria.ligacoes_metalicas import lm as lgm
    _p, e = _galpao()
    _tesoura(e, alma=cj.AUTOMATICA)
    b = {x.nome: x.id for x in e.barras_metalicas}
    d, banzo = (next(i for n, i in b.items() if n.startswith("TS") and n.endswith(k)) for k in ("-D2", "-BI1"))
    with pytest.raises(lgm.LigacaoInvalida, match="cantoneira só"):
        gl.gerar(e, lgm.LigacaoMetalica("N1", lgm.NO, [banzo, d], lgm.padroes(lgm.NO)))
