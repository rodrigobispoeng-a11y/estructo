"""MET.14g: vigas dos dois lados do pilar ou da viga de apoio, na mesma conta (D-3236). Oráculos à mão nas docstrings: método elástico do grupo de parafusos,
equilíbrio, simetria e a força cortante no painel da alma do pilar."""
from __future__ import annotations

import itertools
import math
from dataclasses import replace

import numpy as np
import pytest

from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_tipos as lt
from estructo.aco import rigidez_ligacao as rl
from estructo.aco import secoes as se

ACO = lm.Aco("ASTM A572 Gr. 50", 345.0, 450.0)


def _b(perfil: str, nome: str = "Viga") -> lt.Barra:
    return lt.Barra(nome, se.secao(perfil), ACO)


def _dois(tipo: str, apoio: str, perfil: str, este, outro, viga: str = "W 310 × 38,7", outra: str | None = None, desnivel: float | None = None) -> lt.Parametros:
    p = lt.sugerir(tipo, _b(viga), _b(perfil, "Viga de apoio" if apoio == lt.VIGA else "Pilar"), apoio=apoio)
    p.casos = {"A": este}
    p = lt.sugerir_outra(p, outra and _b(outra), desnivel)
    p.outra.casos = {"A": outro}
    return p


def _reacao(r: lm.Resultado) -> np.ndarray:
    return r.casos[0].reacoes.reshape(-1, 6)[:, :3].sum(axis=0)


def test_cada_viga_carrega_os_parafusos_dela():
    """Chapas simples nas duas mesas, com os parafusos a 45 mm da face. W 310, 60 kN, quatro parafusos (Σz² = 18.000 mm²): H = 60 · 45 · 90/18.000 = 13,5 e V = 15,0 → 20,2 kN
    nos de fora; H = 4,5 → 15,7 nos do meio. W 250, 40 kN, três parafusos (Σz² = 7.200): H = 40 · 45 · 60/7.200 = 15,0 e V = 13,3 → 20,1 nos de fora e 13,3 no do meio. Os
    100 kN chegam ao pilar."""
    p = _dois(lt.CHAPA_SIMPLES, lt.MESA, "W 250 × 73,0", (0.0, 0.0, -60.0, 0.0, 0.0, 0.0), (0.0, 0.0, -40.0, 0.0, 0.0, 0.0), outra="W 250 × 32,7")
    r = lm.calcular(lt.montar(p))
    assert r.casos[0].fator == 1.0 and r.ok
    fora, meio, outra = math.hypot(13.5, 15), math.hypot(4.5, 15), math.hypot(15, 40 / 3)
    assert [f.corte for f in r.casos[0].parafusos.values()] == pytest.approx([fora, meio, meio, fora, outra, 40 / 3, outra], rel=0.025)
    assert _reacao(r) == pytest.approx([0.0, 0.0, 100.0], abs=0.03)


def test_parafuso_que_atravessa_as_chapas_dos_dois_lados():
    """Chapas de topo dos dois lados da alma do pilar, 40 kN em cada viga e seis parafusos em comum: cada um corta 40/6 = 6,67 kN em cada face da alma, e a alma leva a soma,
    13,3 kN por furo."""
    v = (0.0, 0.0, -40.0, 0.0, 0.0, 0.0)
    p = _dois(lt.TOPO, lt.ALMA, "W 250 × 73,0", v, v)
    g = lt.montar(p)
    assert [b.pecas for b in g.parafusos] == [("Chapa de topo", "Pilar alma", "Chapa de topo (outro lado)")] * 6
    r = lm.calcular(g)
    f = list(r.casos[0].parafusos.values())
    assert np.mean([x.corte for x in f]) == pytest.approx(40 / 6, rel=0.02)
    for x in f:
        assert x.contato["Pilar alma"][0] == pytest.approx(x.contato["Chapa de topo"][0] + x.contato["Chapa de topo (outro lado)"][0], rel=1e-3)
    assert _reacao(r) == pytest.approx([0.0, 0.0, 80.0], abs=0.03)


def test_momentos_iguais_nao_cortam_o_painel_e_contrarios_somam():
    """W 310 × 38,7 soldada nas duas mesas do HP 250 × 62,0, 30 kN·m em cada uma. Iguais: o pilar não corta e a reação horizontal do topo é zero. Contrários: ΣM = 60 kN·m; no pilar
    biengastado com o momento no meio, a reação é 1,5 · ΣM/H, com H = 0,310 + 2,5 · 0,246 = 0,925 → 4 · 0,246 = 0,984 m, menor porque a ligação tem altura e a alma se deforma
    por cortante. Só a viga desta carregada: metade disso. A tensão do painel sai disso: maior com os momentos contrários, menor com os iguais."""
    m = lambda v: (0.0, 0.0, 0.0, 0.0, v, 0.0)  # noqa: E731
    reacao, painel, rigidez = {}, {}, {}
    for outro in (30.0, 0.0, -30.0):
        p = _dois(lt.SOLDADA, lt.MESA, "HP 250 × 62,0", m(30.0), m(outro))
        for x in (p, p.outra):
            x.chanfro, x.cantos_vivos = 0.0, True           # enrijecedor retangular: com o chanfro a malha dele não é simétrica (0,5 % na rigidez)
        r = lm.calcular(lt.montar(p))
        c = r.casos[0]
        assert c.fator == 1.0
        topo = r.nos[:, 2] > max(x.origem[2] for x in r.ligacao.extremos if x.preso) - 1e-6
        reacao[outro] = float(c.reacoes.reshape(-1, 6)[topo, 0].sum())
        alma = next(i for i, q in enumerate(r.ligacao.pecas) if q.nome == "Pilar alma")
        meio = r.nos[r.quads].mean(axis=1)
        painel[outro] = float(c.von_mises[(r.peca_do_elemento == alma) & (np.abs(meio[:, 2]) < 0.10)].mean())
        rigidez[outro] = [(q.barra, q.sj_ini) for q in c.rigidez]
        assert _reacao(r) == pytest.approx([0.0, 0.0, 0.0], abs=0.03)
    assert reacao[30.0] == pytest.approx(0.0, abs=0.05)
    assert reacao[-30.0] == pytest.approx(2 * reacao[0.0], rel=1e-3)
    assert 0.5 < abs(reacao[-30.0]) / (1.5 * 60 / 0.984) < 1.0
    # o cortante do painel: as mesas entregam 60/0,3003 = 199,8 kN, e o pilar acima devolve a reação; τ no aço entre as mesas dele, σvM = √3·τ
    v = 60 / 0.3003 - abs(reacao[-30.0])
    assert painel[-30.0] == pytest.approx(math.sqrt(3) * v / ((0.246 - 0.0107) * 10.5), rel=0.10)
    assert painel[30.0] < 0.5 * painel[0.0] < 0.6 * painel[-30.0]
    # os dois lados iguais têm a mesma rigidez, e o painel com os dois momentos gira mais que com um só
    (a, sa), (b, sb) = rigidez[-30.0]
    assert (a, b) == ("Viga", "Viga (outro lado)") and sa == pytest.approx(sb, rel=1e-6)
    assert sa < rigidez[0.0][0][1] < rigidez[30.0][0][1]


def test_giro_das_barras_desconta_o_que_a_outra_viga_gira_no_pilar():
    """Nó no meio de um pilar biengastado de altura H: a rigidez de rotação é 4·EI/(H/2) por trecho, 8 no total em EI/(H/2). Com M dos dois lados no mesmo sentido, o nó gira 2M/k;
    em sentidos contrários, nada, e sobra só a viga. Seção com alma muito grande, para o cortante não contar."""
    s = rl.Secao(1.0, 1e-4, 1e-4, 1e-4, 1e6, 1e6, 1e-3, 1e-3)
    e, h, vao = 2e8, 3.0, 0.4
    lado, outro = np.eye(3), np.diag([-1.0, -1.0, 1.0])
    pilar = [(s, np.array([[0, 0, k], [0, k, 0], [-1, 0, 0]], float), np.array([0, 0, k * h / 2])) for k in (1.0, -1.0)]
    m = np.array([0, 0, 0, 0, 10.0, 0])
    k = 2 * 4 * e * 1e-4 / (h / 2)
    viga = 10.0 * vao / (e * 1e-4)
    giro = lambda outras: rl.giro_das_barras(s, lado, np.zeros(3), np.array([vao, 0, 0]), m, pilar, e, outras)[1]  # noqa: E731
    la = np.array([-vao, 0, 0])
    assert giro(()) == pytest.approx(viga + 10 / k, rel=1e-4)
    assert giro([(outro, la, m)]) == pytest.approx(viga, rel=1e-4)                             # My igual nos eixos de cada uma: contrários no nó
    assert giro([(outro, la, -m)]) == pytest.approx(viga + 20 / k, rel=1e-4)


def test_a_outra_viga_vazia_nao_muda_a_ligacao_de_um_lado():
    p = lt.sugerir(lt.CHAPA_SIMPLES, _b("W 310 × 38,7"), _b("W 250 × 73,0", "Pilar"))
    p.casos = {"A": (0.0, 0.0, -60.0, 0.0, 0.0, 0.0)}
    um, dois = lt.montar(p), lt.montar(lt.sugerir_outra(p))
    assert not any(lt.OUTRO in q.nome for q in um.pecas)
    assert [q.nome for q in dois.pecas][:len(um.pecas)] == [q.nome for q in um.pecas]
    for a, b in zip(um.pecas, dois.pecas):
        assert all(np.allclose(x, y) for x, y in zip(a.poligonos, b.poligonos))


def test_enrijecedores_em_comum_ficam_uma_vez_so_com_a_maior_espessura():
    v = (0.0, 0.0, -40.0, 0.0, 10.0, 0.0)
    p = _dois(lt.SOLDADA, lt.MESA, "HP 250 × 62,0", v, v)
    p.enrijecedores, p.outra.enrijecedores = 8.0, 12.5
    enr = [q for q in lt.montar(p).pecas if q.nome.startswith("Enrijecedor")]
    assert len(enr) == 4 and {q.t for q in enr} == {0.0125}
    p.outra.desnivel = 20.0
    with pytest.raises(lm.LigacaoInvalida, match="a 20 mm um do outro"):
        lt.montar(p)


def test_o_que_nao_se_monta_diz_o_motivo():
    v = (0.0, 0.0, -40.0, 0.0, 0.0, 0.0)
    p = _dois(lt.TOPO, lt.ALMA, "W 250 × 73,0", v, v)
    with pytest.raises(lm.LigacaoInvalida, match="mesmo diâmetro"):
        lt.montar(replace(p, outra=replace(p.outra, furos=replace(p.outra.furos, d=15.9))))
    fora = [(y, z + 25) for y, z in p.outra.furos.posicoes]
    with pytest.raises(lm.LigacaoInvalida, match="sem furo para ele|bate na peça"):
        lt.montar(replace(p, outra=replace(p.outra, furos=replace(p.outra.furos, posicoes=fora))))
    with pytest.raises(lm.LigacaoInvalida, match="enrijecedores atrás dela"):
        lt.montar(replace(p, enrijecedores=8.0))
    with pytest.raises(lm.LigacaoInvalida, match="caso que a deste lado não tem"):
        lt.montar(replace(p, outra=replace(p.outra, casos={"B": v})))
    with pytest.raises(lm.LigacaoInvalida, match="não recebe viga do outro lado"):
        e = lt.sugerir(lt.EMENDA_TOPO, _b("W 310 × 38,7"))
        lt.montar(replace(e, casos={"A": v}, outra=p.outra))


@pytest.mark.parametrize("tipo, apoio", [(t, a) for t in lt.DOS_DOIS_LADOS for a in lt.APOIOS_DO_TIPO[t]])
def test_medidas_sugeridas_dos_dois_lados_montam(tipo, apoio):
    """Três vigas de cada lado e três desníveis: tudo o que se sugere monta sem furo solto nem porca batendo; com chapas de topo em comum, pode faltar lugar, e a sugestão diz."""
    perfis = ("W 200 × 26,6", "W 310 × 38,7", "W 410 × 60,0")
    montou = 0
    for viga, outra, desnivel in itertools.product(perfis, perfis, (0.0, 40.0, -60.0)):
        try:
            p = _dois(tipo, apoio, "W 530 × 66,0" if apoio == lt.VIGA else "W 360 × 91,0", (0.0,) * 6, (0.0,) * 6, viga, outra, desnivel)
        except lm.LigacaoInvalida as erro:
            assert tipo == lt.TOPO and apoio != lt.MESA and "menos de duas filas" in str(erro)
            continue
        g = lt.montar(p)
        for b in g.parafusos:
            lm.pontas_do_parafuso(g, b)
        montou += 1
    assert montou >= (20 if tipo == lt.TOPO and apoio != lt.MESA else 27)


def test_vao_e_media_da_solda_sao_de_cada_viga():
    """W 310 com 6 m e W 200 com 3 m: o limite de rígida é 25·EI/L de cada uma; a média do cordão, h/5 entre 50 e 60 mm: 60 (62) e 50 (41)."""
    m = (0.0, 0.0, 0.0, 0.0, 10.0, 0.0)
    p = _dois(lt.SOLDADA, lt.MESA, "HP 250 × 62,0", m, (0.0, 0.0, 0.0, 0.0, -10.0, 0.0), outra="W 200 × 26,6")
    p.vao, p.outra.vao = 6.0, 3.0
    g = lt.montar(p)
    assert g.media_solda == pytest.approx(0.060) and {s.media for s in g.soldas if s.nome.startswith("Outro lado")} == {0.050}
    r = {q.barra: q for q in lm.calcular(g).casos[0].rigidez}
    for barra, perfil, vao in (("Viga", "W 310 × 38,7", 6.0), (f"Viga{lt.OUTRO}", "W 200 × 26,6", 3.0)):
        assert r[barra].vao == vao
        assert r[barra].rigida == pytest.approx(25 * 2e8 * se.secao(perfil).ix / vao, rel=0.06)       # a do cálculo não tem os raios


def test_a_viga_do_outro_lado_tem_os_raios_do_perfil_dela():
    """MET.33 com a MET.29b: a curva entre a alma e a mesa sai nas duas vigas, cada uma com o raio do perfil dela, e no pilar uma vez só."""
    from estructo.aco import concordancia as cc
    v = (0.0, 0.0, -40.0, 0.0, 0.0, 0.0)
    g = lt.montar(_dois(lt.CHAPA_SIMPLES, lt.MESA, "W 250 × 73,0", v, v, outra="W 250 × 32,7"))
    barras = {x.barra for x in g.pecas if x.grupo == lm.PERFIL}
    assert {"Viga", "Viga" + lt.OUTRO, "Pilar"} == barras and barras <= set(g.raios)
    assert g.raios["Viga"] == cc.da_secao(se.secao("W 310 × 38,7")) and g.raios["Viga" + lt.OUTRO] == cc.da_secao(se.secao("W 250 × 32,7"))
    assert g.raios["Viga" + lt.OUTRO][0] > 0 and "Pilar" + lt.OUTRO not in g.raios
