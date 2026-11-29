"""PS.1: análise da piscina em cascas sobre apoio elástico. Oráculos independentes, à mão ou de livro:

1. Pressões (à mão): K0 = 1 − sen 30° = 0,5 (Jaky, 1944; Das, *Fundamentos de Engenharia Geotécnica*, 7.ª ed., 2011,
   seção 12.2); σ'v com γ = 18 acima do NA e γsub = 20 − 10 = 10 abaixo dele.
2. Equilíbrio (à mão): com a base sobre molas, a soma das tensões no solo × área = peso do concreto + peso da água.
3. Parede longa em balanço (Timoshenko e Gere, *Mechanics of Materials*, tabela de vigas em balanço; o mesmo oráculo
   do test_casca_s7b0): longe dos cantos, a parede de uma piscina muito longa trabalha como faixa em balanço engastada
   no fundo (base muito rígida, kv alto): M = γw·H³/6 sob a pressão triangular γw·H no pé, com H medido da superfície
   média do fundo (D-814).
4. Viga semi-infinita sobre base elástica (Hetényi, *Beams on Elastic Foundation*, Univ. of Michigan Press, 1946,
   cap. II, art. 9): faixa de laje (ν = 0) de largura b com carga P na ponta livre: w(0) = 2·P·λ/k, M máx =
   0,3224·P/λ em x = π/(4λ), com k = kv·b e λ = (k/(4EI))^¼.
5. Flutuação (à mão): peso do concreto + solo sobre as abas contra a subpressão γw·(zNA − z_fundo)·área.
"""
import math

import numpy as np
import pytest

from estructo.piscinas import analise as an

GW = an.GAMA_AGUA


def _piscina(L=8.0, B=4.0, H=1.5, t=0.20, h=0.25, aba=0.0, kv=1e5, malha=0.25, na=None, terreno=None,
             fck=30.0, solo_kw=None):
    """Piscina retangular: face interna em ±L/2 × ±B/2, topo do fundo na cota 0, paredes até H."""
    X, Y = L / 2 + t / 2, B / 2 + t / 2
    zb = -h / 2
    paredes = (an.ParedeCalc("PA1", (-X, -Y), (X, -Y), zb, H, t), an.ParedeCalc("PA2", (X, -Y), (X, Y), zb, H, t),
               an.ParedeCalc("PA3", (X, Y), (-X, Y), zb, H, t), an.ParedeCalc("PA4", (-X, Y), (-X, -Y), zb, H, t))
    ex, ey = L / 2 + t + aba, B / 2 + t + aba
    lajes = (an.LajeCalc("LF1", ((-ex, -ey), (ex, -ey), (ex, ey), (-ex, ey)), 0.0, h),)
    interno = ((-L / 2, -B / 2), (L / 2, -B / 2), (L / 2, B / 2), (-L / 2, B / 2))
    solo = an.SoloCalc(cota_terreno=H if terreno is None else terreno, kv=kv, gama=18.0, gama_sat=20.0,
                       phi=math.radians(30.0), sobrecarga=10.0, nivel_agua=na, **(solo_kw or {}))
    return an.EntradaPiscina(paredes, lajes, interno, H, solo, fck=fck, malha=malha)


# ------------------------------------------------------------------------------------------------- 1. pressões


def test_k0_e_pressoes_a_mao():
    e = _piscina(H=2.0, terreno=2.0, na=1.0)
    assert e.solo.k0 == pytest.approx(0.5)
    # z = 0: 1 m acima do NA com γ = 18 e 1 m abaixo com γsub = 10
    assert an.tensao_efetiva(e.solo, 2.0, 0.0, True) == pytest.approx(18.0 + 10.0)
    assert an.tensao_efetiva(e.solo, 2.0, 0.0, False) == pytest.approx(36.0)
    assert an.pressao_lado(e, "SOLO_NA", "exterior", -1, 0.0, False) == pytest.approx(0.5 * 28.0)
    assert an.pressao_lado(e, "AGUA_EXT", "exterior", -1, 0.0, False) == pytest.approx(10.0)
    assert an.pressao_lado(e, "Q", "exterior", -1, 0.0, False) == pytest.approx(5.0)
    # água interna: γw·(zw − z) acima da laje; nada do lado de fora
    assert an.pressao_lado(e, "AGUA", "piscina", 0, 0.5, True) == pytest.approx(15.0)
    assert an.pressao_lado(e, "AGUA", "exterior", -1, 0.5, False) == 0.0
    assert an.pressao_lado(e, "SOLO", "exterior", -1, 2.5, False) == 0.0     # acima do terreno


# ------------------------------------------------------------------------------------------------- 2. equilíbrio


def test_equilibrio_vertical_cheia():
    e = _piscina(L=4.0, B=2.0, H=1.2, malha=0.3)
    r = an.analisar(e)
    m = r.malha
    for caso in ("PP", "AGUA"):
        rc = r.casos[caso]
        area = np.array([0.5 * np.linalg.norm(np.cross(np.subtract(m.nos[q[2]], m.nos[q[0]]),
                                                         np.subtract(m.nos[q[3]], m.nos[q[1]]))) for q in m.cascas])
        reacao = float(np.sum(rc.solo * area))
        assert reacao == pytest.approx(-rc.resultante[2], rel=2e-3)
    # oráculo à mão do peso da água: γw·H·L·B
    assert -r.casos["AGUA"].resultante[2] == pytest.approx(GW * 1.2 * 4.0 * 2.0, rel=1e-9)


def test_simetria_da_piscina_cheia():
    r = an.analisar(_piscina(L=4.0, B=2.0, H=1.2, malha=0.3))
    sig = r.tensoes_no_solo(an.Combinacao("t", "ELS-CAR", {"PP": 1.0, "AGUA": 1.0}))
    nos = r.malha.nos
    por_ponto = {(round(nos[k][0], 4), round(nos[k][1], 4)): v for k, v in sig.items()}
    for (x, y), v in por_ponto.items():
        assert por_ponto[(round(-x, 4), round(y, 4))] == pytest.approx(v, rel=1e-6, abs=1e-6)
        assert por_ponto[(round(x, 4), round(-y, 4))] == pytest.approx(v, rel=1e-6, abs=1e-6)


# ------------------------------------------------------------------------------------------------- 3. balanço


@pytest.fixture(scope="module")
def longa():
    e = _piscina(L=24.0, B=3.0, H=1.5, kv=1e8, malha=0.25)
    return e, an.analisar(e)


def _momento_pe_parede_longa(longa, caso: str):
    e, r = longa
    m = r.malha
    sup = next(s for s in m.superficies if s.nome == "PA1")
    zb = min(m.nos[q[0]][2] for q in (m.cascas[k] for k in sup.elementos))
    pe = [k for k in sup.elementos if abs(np.mean([m.nos[i][0] for i in m.cascas[k]])) < 1.0
          and abs(min(m.nos[i][2] for i in m.cascas[k]) - zb) < 1e-6]
    mb = np.mean([r.casos[caso].elementos[k][1] for k in pe])
    zc = np.mean([np.mean([m.nos[i][2] for i in m.cascas[k]]) for k in pe])
    return mb, zc, e, sup


def test_parede_longa_cheia_como_balanco(longa):
    mb, zc, e, sup = _momento_pe_parede_longa(longa, "AGUA")
    Hm = e.nivel_agua - zc                        # da cota do centro da primeira fileira ao nível d'água
    oraculo = GW * Hm ** 3 / 6                    # traciona a face interna (água)
    assert sup.face_mais == "interna"
    assert mb == pytest.approx(oraculo, rel=0.03)


def test_parede_longa_vazia_empuxo_como_balanco(longa):
    mb, zc, e, _sup = _momento_pe_parede_longa(longa, "SOLO")
    Hm = e.solo.cota_terreno - zc
    oraculo = 0.5 * 18.0 * Hm ** 3 / 6            # K0·γ·H³/6, traciona a face externa (solo)
    assert mb == pytest.approx(-oraculo, rel=0.03)


# ------------------------------------------------------------------------------------------------- 4. Hetényi


def test_faixa_sobre_base_elastica_hetenyi():
    """Laje-faixa sem paredes, carga de linha P na borda: só a laje e uma parede-fantasma não entram; uso a malha da
    laje com a carga aplicada no nó da ponta."""
    from estructo.analitico.solver import casca as cs
    from estructo.analitico.solver import nucleo as nu
    E, t, b, kv, P = 2.5e7, 0.25, 1.0, 2.0e4, 10.0
    L = 12.0
    nx = 96
    xs = np.linspace(0, L, nx + 1)
    nos = [(x, y, 0.0) for x in xs for y in (0.0, b)]
    cascas = [cs.Casca((2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1), E, 0.0, t, kv=kv, kh=kv) for i in range(nx)]
    p = nu.Problema(nos, [], cascas=cascas)
    p.cargas[0] = (0, 0, -P * b / 2, 0, 0, 0)
    p.cargas[1] = (0, 0, -P * b / 2, 0, 0, 0)
    res = nu.resolver(p)
    k = kv * b
    I = b * t ** 3 / 12
    lam = (k / (4 * E * I)) ** 0.25
    w0 = 2 * P * b * lam / k
    assert -res.deslocamentos[0][2] == pytest.approx(w0, rel=0.02)
    mmax = max(abs(c["mx"]) for c in res.cascas) * b
    assert mmax == pytest.approx(0.3224 * P * b / lam, rel=0.03)
    assert lam * L > 5                              # semi-infinita


# ------------------------------------------------------------------------------------------------- 5. flutuação


def test_flutuacao_a_mao():
    L, B, H, t, h, aba = 6.0, 3.0, 1.5, 0.20, 0.25, 0.30
    e = _piscina(L=L, B=B, H=H, t=t, h=h, aba=aba, na=1.0, terreno=H, malha=0.25)
    f = an.flutuacao(e)
    ex, ey = L + 2 * (t + aba), B + 2 * (t + aba)
    area_fundo = ex * ey
    # subpressão no fundo − água sobre as abas, só fora das faces externas das paredes (oráculo à mão)
    area_fora = area_fundo - (L + 2 * t) * (B + 2 * t)
    sub = GW * (1.0 + h) * area_fundo - GW * 1.0 * area_fora
    assert f.subpressao == pytest.approx(sub, rel=1e-9)
    # peso: fundo + 4 paredes de linha média com altura acima da face do fundo (sem sobrepor)
    perim = 2 * (L + t) + 2 * (B + t)
    peso = 25.0 * (area_fundo * h + perim * t * H)
    # pela linha média, perímetro × t é o volume exato da caixa: (L+2t)(B+2t) − LB = t·[2(L+t) + 2(B+t)]
    assert f.peso_estrutura == pytest.approx(peso, rel=1e-9)
    solo = (18.0 * (H - 1.0) + 10.0 * 1.0) * area_fora
    assert f.peso_solo_abas == pytest.approx(solo, rel=1e-9)
    assert f.fs == pytest.approx((f.peso_estrutura + solo) / sub)


def test_parede_inclinada_recusada():
    e = _piscina()
    p = e.paredes[0]
    e2 = an.EntradaPiscina((an.ParedeCalc("X", (0, 0), (1, 1), p.z_base, p.z_topo, p.espessura),) + e.paredes[1:],
                           e.lajes, e.contorno_interno, e.nivel_agua, e.solo)
    with pytest.raises(an.PiscinaInvalida, match="D-810"):
        an.montar_malha(e2)


def test_subpressao_levanta_o_fundo_vazio():
    e = _piscina(L=4.0, B=2.0, H=1.5, malha=0.3, na=1.4, terreno=1.5)
    r = an.analisar(e)
    comb = next(c for c in r.combinacoes if c.nome == "Vazia com NA, PP favorável" and c.tipo == "ELU")
    assert comb.fatores["PP"] == 1.0 and comb.fatores["AGUA_EXT"] == 1.4
    up = r.casos["AGUA_EXT"].resultante[2]
    assert up > 0                                   # para cima


def test_caminho_rapido_igual_ao_nucleo():
    """Uma fatoração para todos os casos dá o mesmo que o `nucleo.resolver` caso a caso."""
    e = _piscina(L=3.0, B=2.0, H=1.0, malha=0.4, na=0.8, terreno=1.0)
    m = an.montar_malha(e)
    rapido = an.resolver_casos(e, m, ["SOLO_NA", "AGUA_EXT"])
    for caso in ("SOLO_NA", "AGUA_EXT"):
        lento = an.resolver_caso(e, m, caso)
        assert np.allclose(rapido[caso].elementos, lento.elementos, rtol=1e-7, atol=1e-9)
        assert np.allclose(rapido[caso].w, lento.w, rtol=1e-7, atol=1e-12)


def test_enchimento_como_carga_no_fundo():
    """Banco de alvenaria 1,0 × 0,5 m com 0,45 m de altura e γ = 13 kN/m³ (PS.3): a reação do solo cresce do peso dele
    (à mão: 13·0,45·0,5 = 2,925 kN), e a regiao_agua aceita vários polígonos."""
    base = _piscina(L=4.0, B=2.0, H=1.2, malha=0.25)
    banco = ((-1.0, -1.0), (0.0, -1.0), (0.0, -0.5), (-1.0, -0.5))
    e = an.EntradaPiscina(base.paredes, base.lajes, (base.contorno_interno,), base.nivel_agua, base.solo,
                          malha=0.25, cargas_area=((banco, 13.0 * 0.45),))
    r0, r1 = an.analisar(base), an.analisar(e)
    assert -(r1.casos["PP"].resultante[2] - r0.casos["PP"].resultante[2]) == pytest.approx(13.0 * 0.45 * 0.5, rel=1e-9)
    assert an.flutuacao(e).peso_estrutura - an.flutuacao(base).peso_estrutura == pytest.approx(2.925, rel=1e-9)


def test_combinacoes_gamas_e_psi():
    """D-812: γ e ψ de cada caso; sem NA não há SOLO_NA nem AGUA_EXT."""
    sem = an.combinacoes(_piscina())
    assert all("SOLO_NA" not in c.fatores and "AGUA_EXT" not in c.fatores for c in sem)
    elu = {c.nome: c.fatores for c in sem if c.tipo == "ELU"}
    assert elu["Cheia sem reaterro"] == {"PP": 1.4, "AGUA": 1.2}
    assert elu["Vazia, solo seco"] == {"PP": 1.4, "SOLO": 1.4, "Q": 1.4}
    freq = {c.nome: c.fatores for c in sem if c.tipo == "ELS-FREQ"}
    assert freq["Cheia com solo"] == {"PP": 1, "AGUA": 1, "SOLO": 1, "Q": 0.4}
    com = {(c.nome, c.tipo): c.fatores for c in an.combinacoes(_piscina(na=0.5))}
    assert com[("Vazia com NA, PP favorável", "ELU")] == {"PP": 1.0, "SOLO_NA": 1.4, "AGUA_EXT": 1.4, "Q": 1.4}
    assert ("Vazia com NA, PP favorável", "ELS-CAR") not in com


def test_lajes_sobrepostas_recusadas():
    e = _piscina()
    lj = e.lajes[0]
    e2 = an.EntradaPiscina(e.paredes, (lj, an.LajeCalc("LF2", lj.contorno, -0.5, 0.2)), e.contorno_interno,
                           e.nivel_agua, e.solo)
    with pytest.raises(an.PiscinaInvalida, match="sobrepostas"):
        an.montar_malha(e2)


def test_tracao_no_solo_apontada():
    """Subpressão maior que o peso, com a mola bilateral (D-816): os nós tracionados aparecem."""
    e = _piscina(L=4.0, B=2.0, H=1.5, malha=0.3, na=3.0, terreno=1.5, h=0.15, t=0.15)
    r = an.analisar(e)
    r.combinacoes.append(an.Combinacao("só subpressão", "ELS-CAR", {"AGUA_EXT": 1.0}))
    tr = r.tracoes_no_solo()
    assert {"só subpressão", "Vazia com NA"} <= {c for c, _k, _s in tr}
    assert all(s < 0 for _c, _k, s in tr)
