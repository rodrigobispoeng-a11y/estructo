"""K.9d3 (D-2726): armaduras das escadas especiais. Oráculos: contas à mão no próprio teste, com o bloco retangular da
NBR 6118 (17.2.2: 0,8·x e 0,85·fcd até C40), e a análise das partes da acidental somadas."""
from __future__ import annotations

import math

import numpy as np
import pytest

from estructo.escadas_especiais import analise as an
from estructo.escadas_especiais import dimensionamento as di

P = dict(largura=1.2, piso=0.28, espelho=0.17)
FYD = 50 / 1.15                  # kN/cm²


def _em_u(espessura=0.15):
    return an.EscadaEspecial("Em U", espessura=espessura, degraus=9, degraus_2=9, patamar=1.2, vao_central=0.2, **P)


@pytest.fixture(scope="module")
def em_u():
    e = _em_u()
    return e, di.dimensionar(e)


@pytest.fixture(scope="module")
def balanco():
    e = an.EscadaEspecial("Balanço", espessura=0.12, degraus=16, viga_b=0.2, viga_h=0.4, **P)
    return e, di.dimensionar(e)


def _as_bloco(m, b, d, fck=25.0):
    """cm²: M (kN·m) na seção b × d (m), à mão: z = d·(1 + √(1 − 2·M/(b·d²·0,85·fcd)))/2."""
    k = m / (b * d * d * 0.85 * fck * 1000 / 1.4)
    return m / (d * (1 + math.sqrt(1 - 2 * k)) / 2 * FYD)


# ------------------------------------------------------------------------------------------------ ações e combinações
@pytest.mark.parametrize("e", [_em_u(), an.EscadaEspecial("Helicoidal", espessura=0.18, degraus=18, raio=2.0, **P)])
def test_partes_somam_a_acidental_inteira(e):
    m = an.gerar_malha(e, 0.25)
    partes = an.partes_da_acidental(e, m)
    casos = an.analisar(e, m, casos=("Q", *partes))[1]
    soma = an.combinar(casos, dict.fromkeys(partes, 1.0))
    assert soma.elementos == pytest.approx(casos["Q"].elementos, abs=1e-8)
    assert soma.carga == pytest.approx(casos["Q"].carga)
    if e.tipo == "Helicoidal":       # setor de fora: 3·(R + b/4)·(b/2)·arco/R
        fora = casos["Q fora, em baixo"].carga + casos["Q fora, em cima"].carga
        assert fora == pytest.approx(3 * 2.3 * 0.6 * 18 * 0.28 / 2.0, rel=5e-3)
    else:
        assert casos["Q Patamar"].carga == pytest.approx(3 * 1.2 * 2.6)


def test_combinacoes():
    c = di.combinacoes(["a", "b"])
    assert len(c) == 8 and {"G": 1.0, "a": 0.0, "b": 1.4} in c and {"G": 1.4, "a": 1.4, "b": 1.4} in c
    assert {tuple(x.values()) for x in di.combinacoes(["a"], "ELS", 0.4)} == {(1.0, 0.0), (1.0, 0.4)}


def test_acidental_parcial_no_u():
    """D-2724: com os lances carregados e o patamar não, o momento positivo do U sobe de 2,5 para 4,1 kN·m."""
    e = _em_u()
    m = an.gerar_malha(e)
    casos = an.analisar(e, m, casos=("G", *an.partes_da_acidental(e, m)))[1]
    nomes = list(casos)
    tot = di._totais(m, casos, nomes, "Lance 1")[..., 1]
    pos = np.tensordot(di._matriz(di.combinacoes(nomes[1:]), nomes), tot, axes=1)
    assert pos.max() == pytest.approx(4.1, abs=0.1)
    assert (1.4 * tot.sum(axis=0)).max() == pytest.approx(2.5, abs=0.1)


# ----------------------------------------------------------------------------------------------------- faixas e seção
def test_media_na_faixa_a_mao():
    lados = np.array([0.1, 0.2, 0.1, 0.1])
    v = np.array([[8.0, 2.0, 4.0, 6.0]])
    # faixas de 0,3 m: (0,1 + 0,2), (0,2 + 0,1) e a da borda do fim, (0,2 + 0,1 + 0,1), que é a menor que chega a 0,3
    assert di.media_na_faixa(v, lados, 0.3)[0] == pytest.approx([1.2 / 0.3, 0.8 / 0.3, 1.4 / 0.4])
    assert di.media_na_faixa(v, lados, 2.0)[0] == pytest.approx([2.2 / 0.5])


def test_faixa_estabiliza_com_a_malha():
    """No canto do patamar do U, de h/2 para h/3: o pico do elemento segue crescendo; a faixa de 2·h muda menos que ele."""
    e, pico, faixa = _em_u(), [], []
    for t in (0.075, 0.05):
        m, r = an.analisar(e, tamanho=t, casos=("G",))
        el = r["G"].elementos
        pico.append(np.max(np.abs(el[np.array(m.faixas[1]), 3])))
        faixa.append(di._faixas(m, m.faixas[1], el[None], 1, 0.30).m["superior"].max())
    assert pico[1] / pico[0] > 1.10
    assert faixa[1] / faixa[0] < 1.08


def test_wood_e_armer_na_faixa():
    """Elemento único: inferior m + |m12|, superior −m + |m12|, normal n + |n12|."""
    m = an.gerar_malha(_em_u(), 0.6)
    el = np.tile([10.0, 20.0, -5.0, 7.0, -3.0, -2.0, 11.0, -12.0], (1, len(m.cascas), 1))
    f1, f2 = (di._faixas(m, m.faixas[0], el, d, 0.3) for d in (1, 2))
    assert (f1.m["inferior"][0, 0, 0], f1.m["superior"][0, 0, 0], f1.n[0, 0, 0]) == pytest.approx((9, -5, 15))
    assert (f2.m["inferior"][0, 0, 0], f2.m["superior"][0, 0, 0], f2.v[0, 0, 0]) == pytest.approx((-1, 5, 12))
    assert f1.n_media[0, 0, 0] == pytest.approx(10)


def test_secao_do_lance_com_o_sinal_certo():
    """Aço só embaixo (7 ø10) resiste a M > 0 (traciona embaixo): MRd à mão, bloco 0,8x; a M < 0 o aço fica na face comprimida."""
    from estructo.concreto.secao.geometria import Barra, SecaoConcreto
    from estructo.concreto.secao.materiais import Concreto
    e, d = _em_u(), 0.15 - 0.025 - 0.0063 - 0.005
    sec = SecaoConcreto.retangular(Concreto(25.0), 1.2, 0.15, [Barra(-0.55 + 1.1 * i / 6, 0.075 - d, 10.0) for i in range(7)])
    a = 7 * math.pi / 4
    mrd = a * FYD * (d - a * FYD / (0.85 * 25000 / 1.4 * 1.2) / 2)
    assert di.aproveitamento_da_secao(sec, [(0.0, mrd, 0.0)]) == pytest.approx(1.0, abs=0.02)
    assert di.aproveitamento_da_secao(sec, [(0.0, -mrd, 0.0)]) > 1.5
    assert di.aproveitamento_da_secao(sec, [(60.0, mrd, 0.0)]) > 1.0       # a tração gasta o aço
    inf = di.Malha("Lance 1", 1, "inferior", 10.0, 0.2, 0, (0, 0), 0, (1, 1), 12.5)
    barras = di.secao_do_lance(e, di.Parametros(), inf, inf, 6.3).barras
    assert len(barras) == 2 * (7 + 2) and sum(b.x for b in barras) == pytest.approx(0, abs=1e-9)


# -------------------------------------------------------------------------------------------------------- escadas em laje
def test_malhas_cobrem_a_necessaria(em_u):
    e, r = em_u
    assert r.ok, r.recusas
    assert r.faixa == pytest.approx(0.30)
    assert all(0 < u <= 1 for u in r.aproveitamento.values()) and set(r.aproveitamento) == {"Lance 1", "Lance 2"}
    for x in r.malhas:
        assert x.area >= max(x.as_miolo, x.as_minima) - 1e-9
        assert all(x.area_na_borda(k, r.faixa) >= x.as_bordas[k] - 1e-9 for k in (0, 1))
        assert x.espacamento <= 0.20 + 1e-9 and x.bitola <= 150 / 8 and x.wk <= 0.3
        assert max(x.extras) == 0 or x.bitola_extra >= x.bitola
    for lance in ("Lance 1", "Lance 2"):
        a, b = (r.malha(lance, 2, f) for f in ("inferior", "superior"))
        assert (a.bitola, a.espacamento, a.extras) == (b.bitola, b.espacamento, b.extras)       # estribo fechado
        assert a.area >= 0.2 * max(r.malha(lance, 1, f).area for f in ("inferior", "superior")) - 1e-9


def test_necessaria_do_canto_a_mao(em_u):
    """A armadura da borda do patamar junto dos lances: o pior (m*, n*) das combinações pela conta à mão da flexo-tração,
    As = (m − n·ys)/(z·fyd) + n/fyd, com d = 15 − 2,5 − ø1 − ø2/2."""
    e, r = em_u
    x = r.malha("Patamar", 2, "superior")
    fora = max(r.malha("Patamar", 1, f).bitola for f in ("inferior", "superior"))
    d = 0.15 - 0.025 - fora / 1000 - x.bitola / 2000
    m = an.gerar_malha(e, 0.075)
    casos = an.analisar(e, m, casos=("G", *an.partes_da_acidental(e, m)))[1]
    filas = m.faixas[1]
    pior = 0.0
    for g in (1.4, 1.0):
        for a in (0, 1.4):
            for b in (0, 1.4):
                for c in (0, 1.4):
                    el = an.combinar(casos, {"G": g, "Q Lance 1": a, "Q Patamar": b, "Q Lance 2": c}).elementos
                    for j in range(len(filas[0])):         # quatro filas de 7,5 cm = a faixa de 30 cm
                        ks = [filas[i][j] for i in range(4)]
                        ms = np.mean([-el[k, 4] + abs(el[k, 5]) for k in ks])
                        ns = max(0.0, np.mean([el[k, 1] + abs(el[k, 2]) for k in ks]))
                        me = ms - ns * (d - 0.075)
                        if me > 0:
                            pior = max(pior, _as_bloco(me, 1.0, d) + ns / FYD)
    assert x.as_bordas[0] == pytest.approx(pior, rel=0.01)


def test_cortante_a_mao(em_u):
    """VRd1 = 0,25·fctd·k·(1,2 + 40·ρ1)·d no lance comprimido (sem desconto), com a menor das duas faces."""
    e, r = em_u
    c = next(c for c in r.cortantes if (c.trecho, c.direcao) == ("Lance 1", 1))
    fi = [r.malha("Lance 1", 1, f) for f in ("inferior", "superior")]
    d = 0.15 - 0.025 - (r.malha("Lance 1", 2, "inferior").bitola + max(x.bitola for x in fi) / 2) / 1000
    fctd = 0.7 * 0.3 * 25 ** (2 / 3) / 1.4 * 1000
    assert c.vrd1 == pytest.approx(0.25 * fctd * (1.6 - d) * (1.2 + 40 * min(x.area for x in fi) / 1e4 / d) * d, rel=1e-3)
    assert c.vsd < c.vrd1


def test_fator_de_rigidez_a_mao():
    """1 m × 15 cm, C25, d = 12 cm, As = 5 cm²/m: Mr = 1,5·fctm·h²/6; estádio II com αe = Es/Ecs; Branson."""
    fctm = 0.3 * 25 ** (2 / 3) * 1000
    mr = 1.5 * fctm * 0.15 ** 2 / 6
    assert di.fator_de_rigidez(0.99 * mr, 0.0, 1.0, 0.15, 0.12, 5.0, 25.0) == 1.0
    ecs = (0.8 + 0.2 * 25 / 80) * 5600 * 5
    a = 210000 / ecs * 5e-4
    x = -a + math.sqrt(a * a + 2 * a * 0.12)
    i2, ic, m = x ** 3 / 3 + a * (0.12 - x) ** 2, 0.15 ** 3 / 12, 1.5 * mr
    k = (1 / 1.5) ** 3
    assert di.fator_de_rigidez(m, 0.0, 1.0, 0.15, 0.12, 5.0, 25.0) == pytest.approx(ic / (k * ic + (1 - k) * i2), rel=1e-3)
    # a tração de 100 kN/m tira N/A·W do momento de fissuração
    assert di.fator_de_rigidez(0.99 * mr, 100.0, 1.0, 0.15, 0.12, 5.0, 25.0) > 1.0


def test_espessura_pequena_e_recusada():
    r = di.dimensionar(_em_u(espessura=0.08))
    assert not r.ok and r.recusas
    with pytest.raises(an.ErroEscada, match="5 vezes"):
        di.dimensionar(_em_u(espessura=0.25))
    with pytest.raises(an.ErroEscada, match="ψ2"):
        di.dimensionar(_em_u(), di.Parametros(psi1=0.3, psi2=0.4))


def test_apoiada_avisa_o_que_nao_foi_confirmado():
    e = an.EscadaEspecial("Em L", espessura=0.15, degraus=6, degraus_2=6, apoio_pe="Apoiado", apoio_topo="Apoiado",
                          patamar_apoiado=True, **P)
    assert any("D-2725" in a for a in di.dimensionar(e).avisos)


# ------------------------------------------------------------------------------------------------------ escadas com viga
def test_degrau_em_balanco_a_mao(balanco):
    """g = 0,12·25 + 1 = 4 kN/m²; γn = 1,95 − 0,05·12 = 1,35. Governa a carga de 2,5 kN na ponta (3,0 kN·m contra
    3·0,28·1,2²/2 = 0,60): Md = 1,35·1,4·(4·0,28·1,2²/2 + 2,5·1,2) = 7,19 kN·m; Vd = 1,89·(1,344 + 2,5) = 7,27 kN;
    Td = 1,89·2,5·0,14 = 0,66 kN·m. Torção (17.5.1): A/u = 336/80 = 4,2 cm < 2·c1, Ae entre os eixos das barras."""
    d_ = balanco[1].degrau
    assert (d_.gama_n, d_.md, d_.vd, d_.td) == pytest.approx((1.35, 7.194, 7.265, 0.6615), abs=2e-3)
    c1 = 2.5 + 0.5 + 0.4
    lb, lh = 28 - 2 * c1, 12 - 2 * c1
    asl = max(66.15 / (2 * lb * lh * FYD), 0.2 * 0.3 * 25 ** (2 / 3) / 500 * 28 * 12 / 80)
    assert d_.as_nec == pytest.approx(_as_bloco(7.194, 0.28, 0.12 - c1 / 100) + asl * lb, rel=5e-3)
    assert d_.n * math.pi * (d_.bitola / 20) ** 2 >= d_.as_nec
    ramo = math.pi * (d_.bitola_estribo / 20) ** 2 / (100 * d_.espacamento_estribo)
    assert ramo >= 66.15 / (2 * lb * lh * FYD)
    assert 2 * ramo >= 0.2 * 0.3 * 25 ** (2 / 3) / 500 * 28          # taxa mínima, 17.4.1.1.1: p < 5·d


def test_carga_no_degrau_do_meio_da_viga_a_mao():
    """Viga central biapoiada com 15 degraus: P = 2,5 kN no degrau do meio. M = P·L/4 e, no apoio, momento P·(b/2)/2 em torno de x,
    que na viga inclinada dá T = P·b/4·cos α; no pé, com o degrau à direita, T > 0 (como em `test_esforcos_laterais_da_viga_a_mao`)."""
    e = an.EscadaEspecial("Viga central", espessura=0.12, degraus=15, viga_b=0.2, viga_h=0.4, apoio_pe="Apoiado",
                          apoio_topo="Apoiado", **P)
    m = an.gerar_malha(e)
    v = di.casos_da_carga_no_degrau(e, m)
    assert len(v) == 15
    cos = 0.28 / math.hypot(0.28, 0.17)
    assert max(x["m"] for x in v[7]) == pytest.approx(2.5 * 15 * 0.28 / 4, rel=1e-6)
    assert v[7][0]["t"] == pytest.approx(2.5 * 0.6 / 2 * cos, rel=1e-6)


def test_viga_do_balanco(balanco):
    """Biengastada, Td no apoio = 1,4·7·1,2·0,7·4,48/2·cos α = 15,8 kN·m. Área das barras ≥ a de torção mais a de flexão
    (M = 25,2 kN·m, z ≤ 0,9·d)."""
    e, r = balanco
    v = r.viga
    assert r.ok, r.recusas
    cos = 0.28 / math.hypot(0.28, 0.17)
    assert v.extremos["t"] == pytest.approx(1.4 * 7 * 1.2 * 0.7 * 4.48 / 2 * cos, rel=0.01)
    c1 = 3.0 + v.estribos.phi / 10 + 0.8
    he, a_u = (0, 0), 800 / 120
    he = a_u if a_u >= 2 * c1 else None
    lb, lh = (20 - he, 40 - he) if he else (20 - 2 * c1, 40 - 2 * c1)
    asl = 100 * v.extremos["t"] / (2 * lb * lh * FYD)
    assert v.asl_torcao == pytest.approx(asl * 2 * (lb + lh), rel=0.01)
    ramo = math.pi * (v.estribos.phi / 20) ** 2 / v.estribos.s
    assert ramo >= asl - 1e-9                              # θ = 45°: A90/s = Asl/ue
    def a(n, fi):
        return n * math.pi * (fi / 20) ** 2
    total = a(v.n_inf, v.bitola_inf) + a(v.n_sup, v.bitola_sup) + 2 * a(v.n_lat, v.bitola_lat)
    assert a(v.n_sup, v.bitola_sup) >= asl * lb + 0.8 * 2520 / (0.9 * (40 - c1) * FYD)
    assert total >= v.asl_torcao and v.interacao <= 1 and v.aproveitamento <= 1


def test_fissuras_da_viga_a_mao():
    """2 ø16 em 20 × 60, C25, M = 60 kN·m, sem torção nem N: estádio II com αe = 15 e o wk de 17.3.3.2 (a menor das duas
    expressões), Acri = largura × (c + øt + ø/2 + 7,5·ø) por barra limitada a 15·ø."""
    e = an.EscadaEspecial("Viga central", espessura=0.12, degraus=16, viga_b=0.2, viga_h=0.6, **P)
    wk = di._wk_da_viga(e, di.Parametros(), (2, 16.0, 2, 16.0), 6.3, 0.0, [{"m": 60.0, "n": 0.0}])
    d, a = 60 - 3 - 0.63 - 0.8, 2 * math.pi * 0.64
    k = 15 * a / 20
    x = -k + math.sqrt(k * k + 2 * k * d)
    sigma = 6000 / (a * (d - x / 3)) * 10                  # MPa
    fctm = 0.3 * 25 ** (2 / 3)
    base = 16 / (12.5 * 2.25) * sigma / 210000
    w2 = base * 3 * sigma / fctm
    acri_barra = 10 * (3 + 0.63 + 0.8 + 7.5 * 1.6)         # 10 cm por barra: metade da largura
    w1 = base * (4 / (math.pi * 0.64 / acri_barra) + 45)
    assert wk == pytest.approx(min(w1, w2), rel=0.02)
    assert di._wk_da_viga(e, di.Parametros(), (2, 16.0, 2, 16.0), 6.3, 0.0, [{"m": -60.0, "n": 0.0}]) == pytest.approx(wk)
    # o exemplo da revisão: viga 20 × 60 biapoiada, 24 degraus, que passava de 0,3 mm com a armadura do ELU
    e = an.EscadaEspecial("Viga central", espessura=0.12, degraus=24, viga_b=0.2, viga_h=0.6, revestimento=2.0, acidental=2.0,
                          apoio_pe="Apoiado", apoio_topo="Apoiado", **P)
    v = di.dimensionar(e).viga
    assert 0 < v.wk <= 0.3


def test_barras_a_mais_ficam_na_faixa_da_borda():
    e, par = _em_u(), di.Parametros()
    for n in (1, 2, 3, 4):
        x = di.Malha("Lance 1", 1, "superior", 10.0, 0.2, 0, (0, 0), 0, (n, n), 10.0)
        v = di._abscissas_extras(e, par, x, 6.3)
        assert len(set(v)) == 2 * n and v == pytest.approx([-a for a in reversed(v)])
        assert all(0.6 - abs(a) <= 0.30 for a in v)


def test_vao_livre_das_barras_a_mais():
    """h = 15, malha c/10: um vão de 9,x cm e outro cabem nos 30 cm; 4 ø16 em dois vãos deixam 1/3 de ~9,3 cm menos 1,6 = 1,5 cm < 2,28.
    Uma barra ø10 no meio do vão: 9,3/2 − 1,0 = 3,7 cm, cabe."""
    x = di.Malha("Lance 1", 1, "superior", 10.0, 0.10, 0, (0, 0), 0, (4, 4), 16.0)
    assert not di.cabem(1.2, x, 0.30)
    x.extras, x.bitola_extra = (1, 1), 10.0
    assert di.cabem(1.2, x, 0.30)


def test_flechas_com_viga(balanco):
    """Ponta do degrau, parcela do degrau: M·l²/(4·E·I) com g e 0,4·2,5 kN na ponta; a do giro soma. αf = 2 − ξ(1 mês) = 2 − 0,677."""
    e, r = balanco
    viga, ponta = r.flechas
    assert viga.alfa_f == pytest.approx(2 - 0.68 * 0.996, rel=1e-6) and viga.total == pytest.approx(viga.imediata * (1 + viga.alfa_f))
    ei = an.modulo(e) * 0.28 * 0.12 ** 3 / 12
    assert ponta.imediata > (4 * 0.28 * 1.2 ** 4 / 8 + 0.4 * 2.5 * 1.2 ** 3 / 3) / ei
    assert ponta.limite == pytest.approx(2 * 1.2 / 250) and viga.limite == pytest.approx(16 * 0.28 / 250)
