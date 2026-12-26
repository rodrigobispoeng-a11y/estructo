"""AS.4r: o nó do apoio da tesoura de banzo curvo e a chapa do contraventamento da cobertura nesse banzo (D-4060, D-4061).

A tesoura é a da AS.4o: 12 m de vão, 1,50 m de flecha, R = (6² + 1,5²)/(2·1,5) = 12,75 m. No apoio, a tangente do banzo sobe asen(6/12,75) = 28,07°. As contas
são feitas aqui, sem passar pelo programa; as distâncias ao centro do arco dizem onde está cada ponto."""
from __future__ import annotations

import math
from types import SimpleNamespace

import numpy as np
import pytest
from test_chapa_de_no_no_banzo_curvo_as4q import L2, MEIA, PERFIL_I, TUBO, VAO, R, ao_longo, contorno3d
from test_macros_de_ligacao_met28 import chapa, fazer
from test_macros_metalicas_met20d import H, PASSO, _das, _galpao, _por, _tesoura

from estructo.aco import conferencia_modelo as cf
from estructo.aco import conjuntos_soldados as cs
from estructo.aco import fabricacao as fb
from estructo.aplicacoes import ligacoes_do_portico as lp
from estructo.geometria import ligacoes_metalicas as gl
from estructo.geometria.solidos import solidos_do_elemento
from estructo.modelo import comandos as cm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import ligacoes_modelo as lgm

FINO, FOLGA = "TC 60,30 × 3,00", 0.015
NO_PILAR = {"montante_apoio": cj.SEM_MONTANTE, "apoio": "Banzo superior"}          # o pilar sobe até o eixo do banzo superior


def tesoura(alto: float = 0.5, **valores):
    """`alto`: a altura no apoio. O centro do arco fica 12,75 m abaixo do meio do banzo superior."""
    p, e = _galpao()
    c = _tesoura(e, **{"contorno": cj.ARCO_CURVO, "quantidade": 1, "altura": alto, "montante": L2, "diagonal": L2, **valores})
    g = SimpleNamespace(projeto=p, e=e, h=cm.Historico(p), c=c, z=H + (0.0 if valores.get("apoio") else alto))
    g.b, g.pilar = _das(e, c), e.pilares[0]
    return g


def raio_de(g, p) -> float:
    return math.hypot(p[0] - VAO / 2, p[2] - (g.z + 1.5 - R))


def topo(g, ident: str) -> float:
    qs = solidos_do_elemento(g.e, ident)
    return max(v[2] for s in qs for v in s.vertices) if getattr(qs[0], "vertices", ()) else max(s.z1 for s in qs)


def ponta(g, ident: str, x: float = 0.0) -> np.ndarray:
    """Os vértices do perfil a menos de 40 cm do nó, do anel cortado."""
    s, = solidos_do_elemento(g.e, ident)
    v = np.array(s.vertices)
    d = np.abs(v[:, 0] - x)
    return v[d < d.min() + 0.10]


def sem_choque(g) -> None:
    ids = {i for x in g.e.ligacoes_metalicas for i in x.criadas.values()}
    assert not cs.sem_contato(g.e)
    assert not [c for c in cf.conferir(g.e, ids) if c.tipo in (cf.CHOQUE, cf.SEM_CONTATO)]


# --- o tubo curvo na chapa ----------------------------------------------------------------------------------------------
@pytest.mark.parametrize("no_pilar", (False, True))
def test_o_tubo_curvo_entra_na_chapa_do_apoio(no_pilar):
    """A chapa vai da alma do apoio (tw/2 do eixo) até cobrir a ponta do tubo, e os dois eixos se cruzam no nó."""
    g = tesoura(**(NO_PILAR if no_pilar else {}))
    apoio = g.pilar if no_pilar else g.b["M1"]
    m, = fazer(g, lgm.NO, g.b["BS1"], g.b["D1"], *([g.pilar] if no_pilar else [g.b["M1"], g.pilar]))
    assert m.pecas[0] == apoio.id and set(m.pecas) == {apoio.id, g.b["BS1"].id, g.b["D1"].id} and not m.problema
    c = chapa(g, m, "CH")
    p = contorno3d(c)
    alma = (0.0105 if no_pilar else 0.0058) / 2                  # HP 250 × 62,0 e W 150 × 22,5
    assert p[:, 0].min() == pytest.approx(alma, abs=1e-5) and np.all(np.abs(p[:, 1]) < 1e-9)
    # a borda dos dois lados do tubo fica além dele no trecho coberto, para o filete: 1,5 × 114,3 = 171,45, arredondado para 175 mm
    corte = next(x for x in m.cortes if x[0] == g.b["BS1"].id)
    comeco = np.array(corte[1])
    assert raio_de(g, comeco) == pytest.approx(R, abs=1e-3)
    a = math.atan2(comeco[0] - VAO / 2, comeco[2] - (g.z + 1.5 - R)) + 0.175 / R
    from shapely.geometry import Point, Polygon
    placa = Polygon([(x, z) for x, _y, z in p])
    for raio in (R - MEIA[TUBO], R + MEIA[TUBO]):
        for t in np.linspace(0.02, 0.98, 9):
            b = a - 0.175 / R * t
            q = VAO / 2 + raio * math.sin(b), g.z + 1.5 - R + raio * math.cos(b)
            assert placa.contains(Point(*q))
    sem_choque(g)


def test_a_direcao_do_tubo_e_a_do_meio_do_trecho_coberto():
    """O corte sai no esquadro da tangente no meio do trecho coberto: 28,07° menos o ângulo de arco até lá."""
    g = tesoura()
    m, = fazer(g, lgm.NO, g.b["BS1"], g.b["D1"], g.b["M1"])
    _i, a, _b, n = next(x for x in m.cortes if x[0] == g.b["BS1"].id)
    ate = math.dist(a, g.b["BS1"].inicio) + 0.175 / 2
    sobe = math.degrees(math.asin(abs(n[2])))
    assert sobe == pytest.approx(math.degrees(math.asin(6 / R) - ate / R), abs=0.02)


def test_o_nome_e_o_lado_direito():
    """O nó do outro apoio é o espelho: a mesma peça na lista."""
    g = tesoura()
    e, = fazer(g, lgm.NO, g.b["BS1"], g.b["D1"], g.b["M1"])
    d, = fazer(g, lgm.NO, g.b["BS1"], g.b["D8"], g.b["M9"])
    f = fb.fabricacao(g.e)
    assert f.formas_do_modelo[e.criadas["CH"]] == f.formas_do_modelo[d.criadas["CH"]]
    a, b = contorno3d(chapa(g, e, "CH")), contorno3d(chapa(g, d, "CH"))
    assert sorted(np.round(a[:, 0], 5)) == pytest.approx(sorted(np.round(VAO - b[:, 0], 5)), abs=2e-5)


def test_o_tubo_pede_solda():
    g = tesoura()
    with pytest.raises(gl.LigacaoInvalida, match="é tubo: solde"):
        gl.gerar(g.e, lgm.LigacaoMetalica(tipo=lgm.NO, pecas=[g.b["M1"].id, g.b["BS1"].id]))


# --- o apoio que cresce ---------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("no_pilar", (False, True))
def test_o_apoio_sobe_ate_cobrir_a_chapa(no_pilar):
    """O montante ou o pilar foi lançado até o eixo do banzo; com a chapa, passa dela 10 mm, arredondados de 5 em 5."""
    g = tesoura(**(NO_PILAR if no_pilar else {}))
    apoio = g.pilar if no_pilar else g.b["M1"]
    assert topo(g, apoio.id) == pytest.approx(g.z)
    m, = fazer(g, lgm.NO, g.b["BS1"], g.b["D1"], apoio)
    alto = contorno3d(chapa(g, m, "CH"))[:, 2].max()
    assert alto + 0.010 - 1e-6 <= topo(g, apoio.id) < alto + 0.015
    g.h.desfazer()
    assert topo(g, apoio.id) == pytest.approx(g.z)


def test_de_dois_que_crescem_vale_o_maior():
    """A chapa de topo do banzo em I pede mais do que a chapa de nó do canto; a ordem não muda nada."""
    alturas = []
    for vezes in (1, -1):
        g = tesoura(superior_curvo=PERFIL_I)
        for tipo, pecas in ((lgm.TOPO, ("BS1", "M1")), (lgm.NO, ("BS1", "D1", "M1")))[::vezes]:
            fazer(g, tipo, *(g.b[k] for k in pecas))
        alturas.append(topo(g, g.b["M1"].id))
        pedidos = [c[1][2] for m in g.e.ligacoes_metalicas for c in m.cortes if c[0] == g.b["M1"].id]
        assert len(pedidos) == 2 and pedidos[0] != pedidos[1] and alturas[-1] == pytest.approx(max(pedidos))
    assert alturas[0] == pytest.approx(alturas[1])


def test_o_pilar_com_montante_em_cima_nao_cresce():
    """No banzo inferior paralelo, quem recebe é o montante que nasce no pilar; a chapa fica 15 mm acima do topo do pilar, e o tubo também."""
    g = tesoura(0.8, inferior=cj.PARALELO)
    with pytest.raises(gl.LigacaoInvalida, match="TS1-M1 segue para cima: escolha TS1-M1"):
        gl.gerar(g.e, lgm.LigacaoMetalica(tipo=lgm.NO, pecas=[g.pilar.id, g.b["BI1"].id], parametros={"prender": lgm.SOLDADA}))
    m, = fazer(g, lgm.NO, g.pilar, g.b["BI1"], g.b["M1"])
    assert m.pecas == [g.b["M1"].id, g.b["BI1"].id]
    assert contorno3d(chapa(g, m, "CH"))[:, 2].min() == pytest.approx(H + FOLGA, abs=1e-5)
    assert ponta(g, g.b["BI1"].id)[:, 2].min() >= H + FOLGA - 1e-4
    assert topo(g, g.b["M1"].id) == pytest.approx(H + 0.8)
    sem_choque(g)


# --- o perfil I curvo ------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("no_pilar", (False, True))
def test_o_banzo_em_i_fecha_o_canto_com_o_apoio(no_pilar):
    """A chapa encosta na mesa de baixo, que é um arco de raio R − 76 mm: nunca entra nela e deixa no máximo 1 mm."""
    g = tesoura(superior_curvo=PERFIL_I, **(NO_PILAR if no_pilar else {}))
    apoio = g.pilar if no_pilar else g.b["M1"]
    t, = fazer(g, lgm.TOPO, g.b["BS1"], apoio)
    m, = fazer(g, lgm.NO, g.b["BS1"], g.b["D1"], apoio)
    p = contorno3d(chapa(g, m, "CH"))
    d = np.array([raio_de(g, q) for q in ao_longo(p)])
    face = R - MEIA[PERFIL_I]
    assert d.max() <= face + 1e-5
    encosta = ao_longo(p)[d > face - 0.001 - 1e-5]
    assert np.ptp(encosta[:, 0]) > 0.080
    # 2 mm entre a chapa de topo do banzo e o recorte do canto
    from shapely.geometry import MultiPoint, Polygon
    c = chapa(g, t, "CH")
    placa = MultiPoint([(q[0], q[2]) for x, y in c.contorno for q in (c.ponto(x, y, -c.espessura / 2000), c.ponto(x, y, c.espessura / 2000))]).convex_hull
    assert Polygon([(x, z) for x, _y, z in p]).distance(placa) == pytest.approx(0.002, abs=2e-5)
    assert topo(g, apoio.id) >= max(c.ponto(x, y, 0.0)[2] for x, y in c.contorno) + 0.010 - 1e-6
    sem_choque(g)


@pytest.mark.parametrize("primeiro", (lgm.TOPO, lgm.NO))
def test_a_ordem_das_ligacoes_do_canto_nao_importa(primeiro):
    """A chapa de topo vai de z = 6,409 a 6,611 e cobre toda a altura da chapa de nó no montante: ela segue 60 mm abaixo dos 2 mm de folga."""
    g = tesoura(superior_curvo=PERFIL_I)
    pecas = {lgm.TOPO: ("BS1", "M1"), lgm.NO: ("BS1", "D1", "M1")}
    for tipo in sorted(pecas, key=lambda t: t != primeiro):
        fazer(g, tipo, *(g.b[k] for k in pecas[tipo]))
    t, m = (next(x for x in g.e.ligacoes_metalicas if x.tipo == tipo) for tipo in pecas)
    p, topo_ = contorno3d(chapa(g, m, "CH")), contorno3d(chapa(g, t, "CH"))
    assert topo_[:, 2].min() == pytest.approx(6.409, abs=5e-4) and topo_[:, 2].max() == pytest.approx(6.611, abs=5e-4)
    no_montante = p[np.abs(p[:, 0] - 0.0058 / 2) < 1e-5][:, 2]
    assert no_montante.max() == pytest.approx(topo_[:, 2].min() - 0.002, abs=1e-4)
    assert np.ptp(no_montante) == pytest.approx(0.060, abs=1e-4)
    sem_choque(g)


def test_so_o_banzo_em_i_nao_e_no():
    g = tesoura(superior_curvo=PERFIL_I)
    with pytest.raises(gl.LigacaoInvalida, match="chapa de topo"):
        gl.gerar(g.e, lgm.LigacaoMetalica(tipo=lgm.NO, pecas=[g.b["M1"].id, g.b["BS1"].id]))


# --- a chapa do contraventamento -----------------------------------------------------------------------------------------------
def coberta(banzo: str, **valores):
    """Dois pórticos a 5 m, com o contraventamento entre eles. As terças ficam de fora: elas se lançam no eixo do banzo, dentro das chapas."""
    g = tesoura(superior_curvo=banzo, quantidade=2, afastamento=PASSO)
    base = [i for k, i in g.c.barras.items() if k.split("|")[1][:2] == "BS"]
    g.x = _das(g.e, _por(g.e, cj.COBERTURA, base=base, **{"paineis": 8, **valores}))
    return g


def no_banzo(g, x: float) -> list:
    return [b for b in g.x.values() if any(abs(p[0] - x) < 0.01 and abs(p[1]) < 1e-6 for p in (b.inicio, b.fim))]


def girada(x0: float, x1: float) -> float:
    """rad, da aba, que está no plano do painel de x0 a x1, para a chapa, que está na tangente. No painel a corda L = 2R·sen β e a tangente sai β
    para fora; a barra vai de um pórtico ao outro, a 5 m, e faz com a corda o ângulo de seno 5/√(L² + 5²): tan φ = tan β / esse seno."""
    def z(x):
        return math.sqrt(R * R - (x - 6) ** 2)
    corda = math.hypot(x1 - x0, z(x1) - z(x0))
    return math.atan(math.tan(math.asin(corda / 2 / R)) / (PASSO / math.hypot(corda, PASSO)))


@pytest.mark.parametrize("perfil", (TUBO, PERFIL_I))
def test_a_chapa_do_contraventamento_no_plano_tangente(perfil):
    """A chapa é plana, no plano da tangente e das barras. O banzo desce d²/2R a d do nó: com até 3 mm, d vai até √(2·12,75·0,003) = 277 mm."""
    g = coberta(perfil)
    banzo, x = g.b["1|BS1"], 3.0
    barras = no_banzo(g, x)
    assert len(barras) == 2
    da_alma = [b for k, b in g.b.items() if k[:3] in ("1|M", "1|D") and any(math.dist(p, barras[0].inicio) < 0.01 or math.dist(p, barras[0].fim) < 0.01 for p in (b.inicio, b.fim))]
    fazer(g, lgm.NO, banzo, *da_alma)                          # o montante, que se lança até o eixo, para na chapa do plano da tesoura
    m, = fazer(g, lgm.NO, banzo, *barras)
    assert m.pecas[0] == banzo.id and not m.problema
    c = chapa(g, m, "CH")
    p = contorno3d(c)
    no = np.array([x, 0.0, g.z + 1.5 - R + math.sqrt(R * R - (x - VAO / 2) ** 2)])
    tangente = np.array([no[2] - (g.z + 1.5 - R), 0.0, VAO / 2 - x]) / R
    assert abs(float(np.array(c.normal) @ tangente)) < 1e-6
    assert np.abs((p - no) @ np.array(c.normal)).max() < 1e-6
    assert max(abs(float((q - no) @ tangente)) for q in p) < 0.277
    # encosta na alma do I ou na parede do tubo, e não passa dela
    assert p[:, 1].min() == pytest.approx({TUBO: 0.05715, PERFIL_I: 0.0029}[perfil], abs=1e-4)
    sem_choque(g)


def test_a_aba_fica_no_plano_do_painel():
    """A cantoneira se lança com uma aba no plano dos quatro cantos do painel, no banzo curvo; no reto, como era."""
    from estructo.modelo import barras_metalicas as bm
    g = coberta(TUBO)
    b = no_banzo(g, 3.0)[0]
    _x, _larg, alt = bm.eixos_locais(b.inicio, b.fim, b.angulo)
    s = sorted((b.inicio[0], b.fim[0]))
    corda = np.array([s[1] - s[0], 0.0, math.sqrt(R * R - (s[1] - 6) ** 2) - math.sqrt(R * R - (s[0] - 6) ** 2)])
    assert abs(float(np.array(alt) @ corda)) < 1e-6 and abs(alt[1]) < 1e-6 and alt[2] > 0.9


def test_a_aba_assenta_na_chapa_com_paineis_curtos():
    """No painel de 1,50 m a aba de 50,8 mm gira 3,5° a 3,9°, e a borda dela sai 1,5 a 1,7 mm, menos que 2 mm. No de 3,00 m gira 8,6°: 3,8 mm."""
    assert 25.4 * math.sin(girada(3.0, 4.5)) < 2.0 < 25.4 * math.sin(girada(0.0, 3.0))
    assert math.degrees(girada(0.0, 3.0)) == pytest.approx(8.57, abs=0.01)
    g = coberta(TUBO, paineis=4)
    with pytest.raises(gl.LigacaoInvalida, match="fica girada 8,6° para a chapa deste nó: use mais painéis"):
        gl.gerar(g.e, lgm.LigacaoMetalica(tipo=lgm.NO, pecas=[g.b["1|BS1"].id, no_banzo(g, 0.0)[0].id]))


def test_o_tubo_do_contraventamento_se_rasga_no_plano_da_chapa():
    g = coberta(TUBO, paineis=4, perfil=FINO)
    m, = fazer(g, lgm.NO, g.b["1|BS1"], *no_banzo(g, 3.0), prender=lgm.SOLDADA)
    assert not m.problema and not cs.sem_contato(g.e)
    ids = {m.criadas["CH"], *m.pecas}
    assert not [c for c in cf.conferir(g.e, ids) if c.tipo == cf.CHOQUE and set(c.pecas) <= ids]


@pytest.mark.parametrize("ordem", (1, -1))
@pytest.mark.parametrize(("perfil", "flecha"), ((L2, 1.5), (FINO, 3.0)))
def test_a_chapa_fica_no_plano_medio_em_qualquer_ordem(perfil, flecha, ordem):
    """Perto do apoio os dois painéis vizinhos não têm o mesmo comprimento, e as barras não ficam no mesmo plano com a tangente: o desvio se reparte."""
    g = coberta(TUBO, perfil=perfil, flecha=flecha)
    prender = {"prender": lgm.SOLDADA} if perfil == FINO else {}
    for x in (1.5, 10.5):
        barras = no_banzo(g, x)[::ordem]
        m, = fazer(g, lgm.NO, g.b["1|BS1"], *barras, **prender)
        n = np.array(chapa(g, m, "CH").normal)
        fora = [abs(float(np.subtract(b.fim, b.inicio) @ n)) / math.dist(b.inicio, b.fim) for b in barras]
        assert fora[0] == pytest.approx(fora[1], rel=0.05, abs=1e-5)
        ids = {m.criadas["CH"], *m.pecas}
        assert not [c for c in cf.conferir(g.e, ids) if c.tipo == cf.CHOQUE and set(c.pecas) <= ids]


def test_a_chapa_dentro_do_tubo_que_a_recebe_ainda_e_choque():
    """Só o tubo que entra na chapa é rasgado. A chapa que desce 60 mm para dentro do banzo reto continua a aparecer."""
    g = tesoura(contorno=cj.DUAS_AGUAS, banzo_inferior=TUBO, montante=FINO, diagonal=FINO)
    banzo = g.b["BI1"]
    barras = [b for k, b in g.b.items() if k[0] in "MD" and any(math.dist(p, (3.0, 0.0, H)) < 1e-3 for p in (b.inicio, b.fim))]
    m, = fazer(g, lgm.NO, banzo, *barras, prender=lgm.SOLDADA)
    c = chapa(g, m, "CH")

    def choques():
        return [x for x in cf.conferir(g.e, {c.id, banzo.id}) if x.tipo == cf.CHOQUE and set(x.pecas) == {c.id, banzo.id}]
    assert barras and not choques()
    c.origem = tuple(np.subtract(c.origem, (0.0, 0.0, 0.060)))
    assert choques()


def test_o_montante_torto_para_a_chapa_se_recusa():
    g = tesoura()
    g.b["M1"].angulo = math.radians(33)
    with pytest.raises(gl.LigacaoInvalida, match="TS1-M1 está girado em relação ao plano da chapa"):
        gl.gerar(g.e, lgm.LigacaoMetalica(tipo=lgm.NO, pecas=[g.b[k].id for k in ("M1", "BS1", "D1")], parametros={"prender": lgm.SOLDADA}))


def test_a_chapa_comprida_demais_para_a_curva():
    """600 mm num arco de 12,75 m: 300²/2R = 3,5 mm."""
    g = coberta(PERFIL_I)
    with pytest.raises(gl.LigacaoInvalida, match="se afasta mais de 3 mm"):
        gl.gerar(g.e, lgm.LigacaoMetalica(tipo=lgm.NO, pecas=[g.b["1|BS1"].id, *(b.id for b in no_banzo(g, 3.0))],
                                          parametros={"forma": lgm.RETANGULAR, "largura": 600.0}))


# --- as ligações do projeto --------------------------------------------------------------------------------------------------
def test_o_no_do_apoio_nas_ligacoes_do_projeto():
    """Com a alma em tubo, o nó do apoio é calculável. O banzo entra a 28,07° menos os 0,25 m de arco até onde ele cobre a chapa: 26,95°."""
    g = tesoura(montante=FINO, diagonal=FINO)
    x, = (q for q in lp.lugares(g.e) if q.barras and q.pecas[0] == g.b["M1"].id and q.ponto[2] == pytest.approx(g.z))
    assert x.calculavel and set(x.pecas) == {g.b[k].id for k in ("M1", "BS1", "D1")}
    d = g.b["D1"]
    desce = math.degrees(math.atan2(abs(d.fim[2] - d.inicio[2]), abs(d.fim[0] - d.inicio[0])))
    angulos = {k: abs(b.angulo) for k, b in zip(x.pecas[1:], x.barras)}
    assert angulos[g.b["BS1"].id] == pytest.approx(math.degrees(math.asin(6 / R) - 0.25 / R), abs=0.01)
    assert angulos[d.id] == pytest.approx(desce, abs=0.01)


def test_o_canto_do_perfil_i_na_alma_do_pilar_nao_tem_calculo():
    """Na mesa, desde a AS.4t, tem (`test_canto_nas_ligacoes_do_projeto_as4t`)."""
    g = tesoura(superior_curvo=PERFIL_I, montante=FINO, diagonal=FINO, **NO_PILAR)
    xs = [x for x in lp.lugares(g.e) if x.barras and g.b["D1"].id in x.pecas and x.ponto[2] == pytest.approx(g.z, abs=0.05) and x.ponto[0] < 0.5]
    assert xs and all(not x.calculavel and "gire o apoio" in x.motivo for x in xs)


def test_o_detalhe_calculado_do_apoio_vai_ao_3d():
    """O contorno da análise e o do 3D diferem só pela tangente, lida a 0,25 m na conta e no meio do trecho coberto no 3D."""
    from shapely.geometry import Polygon
    from test_ligacoes_do_projeto_met29 import importar, leitura, macro
    from test_no_de_trelica_no_3d_met29h import aprovada

    from estructo.aco import ligacao_guardada as gd
    from estructo.aco import ligacao_tipos as lt
    from estructo.aplicacoes import importar_ligacoes as il
    from estructo.aplicacoes import ligacoes_do_projeto as lj
    g = tesoura(montante=FINO, diagonal=FINO)
    x, = (q for q in lp.lugares(g.e) if q.barras and q.pecas[0] == g.b["M1"].id and q.ponto[2] == pytest.approx(g.z))
    ligacao = aprovada(g, lj.nova(leitura(g), [x]))
    r = importar(g)
    assert not r.fora and r.lugares == 1 and il.situacao(g.e, ligacao).nome == il.NO_3D
    m = macro(g, ligacao)
    vista = [(1000 * q[0], 1000 * (q[2] - g.z)) for q in contorno3d(chapa(g, m, "CH"))]
    calculada = [(1000 * q[0], 1000 * q[2]) for q in lt.montar(gd.ler(ligacao.entrada)).peca(lt.CHAPA_DE_NO).poligonos[0]]
    assert min(Polygon(vista).hausdorff_distance(Polygon([(a, s * b) for a, b in calculada])) for s in (1, -1)) < 4.0


# --- os avisos do canto em perfil I ------------------------------------------------------------------------------------------
@pytest.mark.parametrize("curvo", (True, False))
def test_o_banzo_que_nao_cabe_entre_as_mesas_do_apoio_e_choque(curvo):
    """W 150 × 22,5 preso na alma de outro: entre as mesas cabem 152 − 2·6,6 = 138,8 mm, e a mesa do banzo tem 152. Cada ponta entra 6,6 mm na mesa do
    montante. Com o montante girado, o banzo chega na mesa dele e não há choque. Vale no banzo reto."""
    for giro, bate in ((0.0, True), (math.pi / 2, False)):
        g = tesoura(superior_curvo=PERFIL_I) if curvo else tesoura(contorno=cj.DUAS_AGUAS, banzo_superior=PERFIL_I)
        g.b["M1"].angulo = giro
        if not curvo:                                          # o banzo reto só se prende no montante que passa dele
            x, y, z = max((g.b["M1"].inicio, g.b["M1"].fim), key=lambda q: q[2])
            g.b["M1"].inicio, g.b["M1"].fim = min((g.b["M1"].inicio, g.b["M1"].fim), key=lambda q: q[2]), (x, y, z + 0.4)
        par = {g.b["BS1"].id, g.b["M1"].id}

        def choques():
            return [c for c in cf.conferir(g.e, par) if c.tipo == cf.CHOQUE and set(c.pecas) == par]
        assert not choques()                                   # sem a ligação, é o encontro no nó
        fazer(g, lgm.TOPO, g.b["BS1"], g.b["M1"])
        assert bool(choques()) is bate
        if bate:
            assert choques()[0].texto.startswith("parte em comum de ") and "6,6 mm" in choques()[0].texto


def test_o_canto_em_perfil_i_sai_como_ligacao_sem_verificacao():
    from estructo.aco import relatorio as ra
    from estructo.aplicacoes import importar_ligacoes as il
    from estructo.aplicacoes import metalica_desenho as md
    from estructo.modelo import ligacoes_iguais as lgi
    g = tesoura(superior_curvo=PERFIL_I)

    def da_folha():
        docs, avisos = md.documentos(g.e)
        return " ".join(o.anotacao.texto for d in docs for o in d.objetos if o.anotacao is not None), " ".join(avisos)

    def do_relatorio():
        perfis = SimpleNamespace(perfis=[], avisos=[], sem_verificacao=[], reprovados=[])
        return ra.pagina(SimpleNamespace(resultado=SimpleNamespace(metalicas=perfis), edificio=g.e, projeto=None))
    assert not lgi.cantos_sem_calculo(g.e) and "SEM VERIFICAÇÃO:" not in da_folha()[0]
    fazer(g, lgm.TOPO, g.b["BS1"], g.b["M1"])
    fazer(g, lgm.NO, g.b["M1"], g.b["BS1"], g.b["D1"])
    canto, = lgi.cantos_sem_calculo(g.e)
    assert (canto.banzo, canto.apoio, [x.tipo for x in canto.macros]) == (g.b["BS1"].id, g.b["M1"].id, [lgm.TOPO, lgm.NO])
    quais = "CT1 e CN1 (TS1-BS1 com TS1-M1)"
    folha, avisos = da_folha()
    assert "LIGAÇÃO SEM VERIFICAÇÃO: posição 1 com a 3." in folha and quais in avisos
    assert quais in do_relatorio()
    assert [quais in a.mensagem for a in il.avisos_da_central(g.projeto, g.e) if a.codigo == "ACO-08"] == [True]


def test_o_apoio_em_tubo_nao_leva_o_aviso_do_perfil_i():
    from estructo.modelo import ligacoes_iguais as lgi
    g = tesoura()
    fazer(g, lgm.NO, g.b["M1"], g.b["BS1"], g.b["D1"])
    assert not lgi.cantos_sem_calculo(g.e) and lgi.texto_sem_calculo(g.e) == ""
