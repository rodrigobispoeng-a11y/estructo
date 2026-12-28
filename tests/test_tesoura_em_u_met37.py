"""MET.37: a tesoura como a do projeto de exemplo: banzos em U com a alma para fora e as mesas para dentro, e a alma da tesoura em duas cantoneiras
em U, soldadas por dentro das mesas. Oráculos: contas à mão no próprio teste e interferência medida por amostragem."""
import math

import numpy as np
import pytest

from estructo.aco import fabricacao as fb
from estructo.aco import secoes as se
from estructo.aco import troca_perfis as tp
from estructo.modelo import barras_de_aco as ba
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm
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
    for mudar in ({"alma": "De pé"}, {"cantoneiras": cj.UMA_CANTONEIRA}, {"contorno": cj.PARALELOS, "trelicado": "X"}, {"contorno": cj.PARALELOS, "trelicado": "K"}, {"banzo_inferior": "U 200 × 75 × 3,00"},
                  {"banzo_superior": "U 100 × 50 × 3,00", "banzo_inferior": "U 100 × 50 × 3,00"}):
        _p, e = _galpao()
        _tesoura(e, **{"alma": cj.AUTOMATICA, **mudar})
        assert {b.perfil for b in e.barras_metalicas if b.funcao == "Diagonal"} == {'L 2" × 1/4"'}, mudar


def test_a_que_fica_sozinha_vai_ate_a_alma_do_banzo():
    """Uma cantoneira só, no meio dos 144 mm entre as mesas, não encosta nelas: vai até junto da alma do U, 24 mm além do nó, como o par."""
    p, e = _galpao()
    _tesoura(e, alma=cj.AUTOMATICA, cantoneiras=cj.UMA_CANTONEIRA)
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


def test_compressao_de_uma_cantoneira_a_mao():
    """L 2" × 1/4" em A36, 1,776 m, com 20 kN (metade de 40), ligada por uma aba (NBR 8800, 5.3.5.4). r = 15,5 mm no eixo paralelo à aba: L/r = 114,6 > 80;
    Leq = 32·15,5 + 1,25·1776 = 2716 mm; Ne = π²·E·I/Leq²; λ0 > 1,5; Rd = 0,877·Ne/1,10."""
    from types import SimpleNamespace

    from estructo.aco import verificacao_edificio as ve
    from estructo.aco.materiais import aco
    um = pf.perfil('L 2" × 1/4"')
    # a seção em duas faixas, sem os raios: 50,8 × 6,35 e 44,45 × 6,35
    b, t = 50.8, um.tf
    a1, a2 = b * t, (b - t) * t
    y = (a1 * t / 2 + a2 * (t + (b - t) / 2)) / (a1 + a2)
    inercia = b * t ** 3 / 12 + a1 * (y - t / 2) ** 2 + t * (b - t) ** 3 / 12 + a2 * (t + (b - t) / 2 - y) ** 2
    r = math.sqrt(inercia / (a1 + a2))
    leq = 32 * r + 1.25 * 1776
    ne = math.pi ** 2 * 200000 * inercia / leq ** 2
    assert 1776 / r > 80 and math.sqrt((a1 + a2) * 250 / ne) > 1.5
    rd = 0.877 * ne / 1.10 / 1000
    barra = SimpleNamespace(articulada_inicio=True, articulada_fim=True, carga_permanente=0.0, carga_variavel=0.0)
    esf = np.zeros((1, 2, 6))
    esf[..., 0] = -40.0
    par, _ = ve._verificar_peca(ve._Peca(barra, "Barra", PAR, [], [0.0, 1.776], lx=1.776, ly=1.776, trechos=[(0.0, 1.776)]), aco("ASTM A36"), ["ELU"], np.array([0.0, 1.776]), esf)  # noqa: SLF001
    assert next(v for v in par.values() if v.nome == "Compressão").aproveitamento == pytest.approx(20 / rd, rel=0.03)


def test_o_par_nao_conta_como_barra_composta():
    """D-3830: sem presilhas, os raios do par não valem; o banzo de pilar treliçado com ele fica sem verificação, e não com a resistência da composta."""
    from estructo.aco import barras
    from estructo.aco.materiais import aco
    with pytest.raises(barras.NaoPrevisto, match="sem presilhas"):
        barras.compressao(se.secao(PAR), aco("ASTM A36"), 2.0, 2.0)
    from tests.test_pilar_trelicado_met20f import _mastro, _resultado
    p, e = _mastro(altura=3.0, carga=200.0, banzo='2L 3" × 5/16" em U (190 mm)')
    [inteiro] = [q for q in _resultado(p, e)[1].perfis if q.banzos]
    assert not inteiro.verificado and "sem presilhas" in inteiro.motivo


def _da_tesoura(e, *funcoes):
    return [b for b in e.barras_metalicas if b.nome.startswith("TS") and b.funcao in funcoes]


def test_trocar_o_banzo_leva_o_par():
    """U 150 × 60 × 4,75: 150 − 2·4,75 = 140,5 mm entre as mesas. O par vai junto, e a barra continua por dentro delas."""
    p, e, *_ = _completo(alma=cj.AUTOMATICA)
    novo = "U 150 × 60 × 4,75"
    banzos, alma = _da_tesoura(e, "Banzo", "Banzo inferior"), _da_tesoura(e, "Diagonal", "Montante")
    pares = [b for b in alma if b.perfil == PAR]
    with pytest.raises(cm.ComandoRecusado, match="os dois banzos juntos"):
        ba.trocar_perfis(e, [{"id": b.id, "perfil": novo} for b in banzos if b.funcao == "Banzo"])
    with pytest.raises(cm.ComandoRecusado, match="não cabem"):
        ba.trocar_perfis(e, [{"id": b.id, "perfil": "U 100 × 50 × 3,00"} for b in banzos])
    # a mesma troca que tira os pares não é recusada
    assert ba.trocar_perfis(e, [*({"id": b.id, "perfil": "W 150 × 13,0"} for b in banzos), *({"id": b.id, "perfil": 'L 2" × 1/4"'} for b in alma if "em U" in b.perfil)])
    cm.aplicar(e, ba.trocar_perfis(e, [{"id": b.id, "perfil": novo} for b in banzos]))
    assert pares and {b.perfil for b in _da_tesoura(e, "Diagonal", "Montante") if b.id in {x.id for x in pares}} == {'2L 2" × 1/4" em U (140,5 mm)'}
    f = fb.fabricacao(e, p.criterios)
    assert not f.fora_das_mesas
    c = {k: x.comprimento for k, x in f.trelicas[0].peca.perfis}
    dentro = 30 - 2 * 4.75                                                   # do nó até onde acaba a dobra da alma
    assert c["M2"] == pytest.approx(650 + dentro + dentro * math.sqrt(1.01) + 2.54, abs=0.2)


def test_par_que_nao_encosta_nas_mesas_da_aviso():
    from estructo.aplicacoes import metalica_desenho as md
    p, e, *_ = _completo(alma=cj.AUTOMATICA)
    for b in _da_tesoura(e, "Banzo", "Banzo inferior"):
        b.perfil = "U 150 × 60 × 4,75"
    assert any("não encostam nas mesas" in a for a in fb.fabricacao(e, p.criterios).avisos)
    textos = " ".join(o.anotacao.texto or "" for d in md.documentos(e, p.criterios)[0] for o in d.objetos if o.anotacao is not None)
    assert "POSIÇÕES DE UMA" in textos and "por dentro das mesas" not in textos


def test_o_otimizador_nao_solta_o_par_do_banzo():
    nomes = [x.nome for x in tp._candidatos("U 150 × 60 × 3,00", None, True)]  # noqa: SLF001
    assert "U 150 × 60 × 3,00" in nomes and all(pf.largura_interna(pf.perfil(n)) == pytest.approx(144.0) for n in nomes)
    _p, e, *_ = _completo(alma=cj.AUTOMATICA)
    assert {b.id for _x, bs in ba.pares_e_banzos(e) for b in bs} == {b.id for b in _da_tesoura(e, "Banzo", "Banzo inferior")}
    from estructo.aco import lista_de_perfis as lp
    [g] = lp.grupos_da_peca(e, _da_tesoura(e, "Banzo inferior")[0].id)
    lista = lp.listar(lp.verificador(_p, e), g)
    assert lista and all(pf.largura_interna(pf.perfil(x.perfil)) == pytest.approx(144.0) for x in lista)


def test_conferir_modelo_sem_choque_falso(obra):
    """As pontas que se encontram no nó da tesoura não são choque, com o par como com a cantoneira só."""
    from estructo.aco import conferencia_modelo as cmo
    ruins = [c.nomes for c in cmo.conferir(obra[1]) if c.tipo == cmo.CHOQUE and all(n.startswith("TS") for n in c.nomes)]
    assert ruins == []


def test_barra_solta_em_par_na_lista_de_pecas():
    from estructo.aplicacoes import listas_aco as la
    p, e = _galpao()
    e.barras_metalicas.append(bm.BarraMetalica("X1", inicio=(0.0, 0.0, 9.0), fim=(3.0, 0.0, 9.0), perfil=PAR))
    [x] = [x for x in la.pecas(e, p.criterios) if x.nome == "X1"]
    assert [q.nome for q in x.perfis] == ['L 2" × 1/4"'] * 2 and x.perfil == '2 L 2" × 1/4"' and sum(q.peso for q in x.perfis) == pytest.approx(x.peso)


def test_lista_de_pecas_com_as_cantoneiras_soltas(obra):
    from estructo.aplicacoes import listas_aco as la
    p, e, f = obra
    pecas = [x for x in la.pecas(e, p.criterios) if x.nome.startswith("TS")]
    assert pecas and all("em U (" not in q.nome for x in pecas for q in x.perfis)
    assert sum(q.peso for q in (*pecas[0].perfis, *pecas[0].chapas)) == pytest.approx(f.trelicas[0].peca.peso, rel=1e-6)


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
