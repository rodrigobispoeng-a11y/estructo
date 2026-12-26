"""K.9d1 (D-2723): escadas especiais em cascas. Oráculos independentes do elemento de casca:

1. Helicoidal engastada no pé e no topo: método das forças na linha do eixo (corte no topo, seis incógnitas, energia de
   flexão nos dois planos e de torção), com a carga por radiano no raio do centro de gravidade do setor, R1 = R + b²/(12R)
   (∫r² dr / ∫r dr), resolvido no próprio teste. É o modelo clássico da viga helicoidal (Santathadaporn e Cusens, 1966).
   Torção do retângulo de Saint-Venant, J = b·t³/3·[1 − 0,63·t/b·(1 − t⁴/(12·b⁴))].
2. Em L e Em U estreitas: pórtico espacial de barras no eixo dos lances e do patamar, engastado nas pontas (elementos de
   barra do ADR-0009, sem casca).
3. Balanço, viga 20 × 40 biengastada, degraus de 1,20 m: contas à mão. Viga inclinada, carga vertical por metro do eixo w
   e momento de torção por metro m = w·(b/2 + b_v/2): flecha vertical (w·cos α)·l⁴/(384·E·I)·cos α, giro no meio
   m·cos α·l²/(8·G·J), engaste do degrau q·b²/2 e ponta = flecha + giro·cos α·(b + b_v/2) + q·b⁴/(8·E·I_placa).
4. Viga central biapoiada: M = q·b·L²/8 no meio (L em planta), à mão.
5. Equilíbrio: ΣF e as reações iguais às cargas por m² em planta vezes a área em planta.
"""
from __future__ import annotations

import math

import numpy as np
import pytest

from estructo.analitico.solver import casca as cs
from estructo.analitico.solver import nucleo as nu
from estructo.escadas_especiais import analise as an
from estructo.geometria.secoes import j_retangulo


def _viga_helicoidal(e, q, n=300):
    """{φ → esforços} pelo método das forças (item 1)."""
    R, b, t = e.raio, e.largura, e.espessura
    ang, alt = e.degraus * e.piso / R, e.degraus * e.espelho
    jt = b * t ** 3 / 3 * (1 - 0.63 * t / b * (1 - (t / b) ** 4 / 12))
    flex = np.diag([2 * 1.2 / jt, 12 / (b * t ** 3), 12 / (t * b ** 3)])        # E = 1, G = E/2,4: T, M, M_lat
    ds, r1, w = math.hypot(R * ang, alt) / n, R + b * b / 12 / R, q * b * R

    def x(fi, r=R):
        return np.array([r * math.sin(fi), R - r * math.cos(fi), alt * fi / ang])

    def base(fi):
        tg = np.array([R * ang * math.cos(fi), R * ang * math.sin(fi), alt])
        tg /= np.linalg.norm(tg)
        esq = np.array([-math.sin(fi), math.cos(fi), 0.0])
        return np.array([tg, esq, np.cross(tg, esq)])

    def acima(fi):
        d = (ang - fi) / 40
        mom = sum((np.cross(x(fi + d * (k + 0.5), r1) - x(fi), (0, 0, -w * d)) for k in range(40)), np.zeros(3))
        return np.array([0, 0, -w * (ang - fi)]), mom

    def leva(fi):
        d = x(ang) - x(fi)
        return np.hstack([np.array([[0, -d[2], d[1]], [d[2], 0, -d[0]], [-d[1], d[0], 0]]), np.eye(3)])

    k, d0 = np.zeros((6, 6)), np.zeros(6)
    for i in range(n):
        fi = ang * (i + 0.5) / n
        bm = base(fi) @ leva(fi)
        k += bm.T @ flex @ bm * ds
        d0 += bm.T @ flex @ (base(fi) @ acima(fi)[1]) * ds
    inc = np.linalg.solve(k, -d0)

    def secao(fi):
        f0, m0 = acima(fi)
        f, m = base(fi) @ (f0 + inc[:3]), base(fi) @ (m0 + leva(fi) @ inc)
        return {"n": f[0], "v": f[2], "v_lat": f[1], "m": -m[1], "m_lat": m[2], "t": m[0]}
    return secao, ang


@pytest.mark.parametrize("raio, degraus, erro", [(4.0, 30, 0.015), (8.0, 60, 0.005)])
def test_helicoidal_contra_o_metodo_das_forcas(raio, degraus, erro):
    """A teoria de viga é o limite da laje quando b/R → 0: o desvio dos fletores fica abaixo de 0,6 % com
    R = 2 m e de 0,3 % com 4 e 8 m. A torção de R = 4 m tem 2,5 % (Eng. Rodrigo, 24/12/2026, D-2725): o desvio é da teoria de
    viga, e um modelo em sólidos dá cerca de 2 %."""
    e = an.EscadaEspecial("Helicoidal", 0.40, 0.10, 0.28, 0.17, degraus, raio=raio)
    m, r = an.analisar(e, tamanho=0.10)
    secao, ang = _viga_helicoidal(e, 3.0)
    n = len(m.faixas[0])
    maior = {}
    for i in (0, n // 4, n // 2, 3 * n // 4):
        a, o = an.esforcos_na_secao(m, r["Q"], "Lance", i), secao(ang * i / n)
        for k in a:
            maior.setdefault(k, []).append((abs(a[k] - o[k]), abs(o[k])))
    for k, pares in maior.items():                         # em fração do maior valor de cada esforço na escada
        limite = 0.025 if (k, raio) == ("t", 4.0) else erro
        assert max(d for d, _o in pares) <= limite * max(o for _d, o in pares), k


def test_helicoidal_equilibrio_e_malha():
    """Área em planta b·R·Φ = 1,2·18·0,28 = 6,048 m²; Q = 3 kN/m² → 18,144 kN. Refinar a malha muda a flecha menos de 2 %."""
    e = an.EscadaEspecial("Helicoidal", 1.20, 0.18, 0.28, 0.17, 18, raio=2.0)
    flechas = []
    for tam in (0.2, 0.1):
        m, r = an.analisar(e, tamanho=tam)
        assert r["Q"].carga == pytest.approx(18.144, rel=2e-3)
        assert r["Q"].reacoes["pe"][0][2] + r["Q"].reacoes["topo"][0][2] == pytest.approx(r["Q"].carga, rel=1e-8)
        flechas.append(r["Q"].deslocamentos[:, 2].min())
    assert flechas[1] == pytest.approx(flechas[0], rel=0.02)


def _portico(e, pontos, larguras, por_metro):
    nos, barras, mod, t = [pontos[0]], [], an.modulo(e), e.espessura
    for a, b, larg, w in zip(pontos, pontos[1:], larguras, por_metro):
        a, b = np.array(a, float), np.array(b, float)
        for k in range(20):
            nos.append(tuple(a + (b - a) * (k + 1) / 20))
            barras.append(nu.Elemento(len(nos) - 2, len(nos) - 1, mod, mod / 2.4, larg * t, larg * t ** 3 / 12,
                                      t * larg ** 3 / 12, j_retangulo(larg, t),
                                      q=(0, 0, -w * math.hypot(*(b - a)[:2]) / math.dist(a, b))))
    p = nu.Problema(nos, barras, restricoes={0: (True,) * 6, len(nos) - 1: (True,) * 6})
    return nu.resolver(p)


@pytest.mark.parametrize("tipo", ["Em L", "Em U"])
def test_l_e_u_estreitas_contra_o_portico_de_barras(tipo):
    b, L, H = 0.30, 14 * 0.28, 14 * 0.17
    e = an.EscadaEspecial(tipo, b, 0.12, 0.28, 0.17, 14, 14, patamar=0.30, vao_central=0.30)
    m, r = an.analisar(e, tamanho=0.05)
    if tipo == "Em L":
        s = _portico(e, [(0, 0, 0), (L, 0, H), (L + b / 2, 0, H), (L + b / 2, b / 2, H), (L + b / 2, b / 2 + L, 2 * H)],
                     [b] * 4, [3 * b] * 4)
        area = 2 * L * b + b * b
    else:
        s = _portico(e, [(0, 0, 0), (L, 0, H), (L + 0.15, 0, H), (L + 0.15, 0.6, H), (L, 0.6, H), (0, 0.6, 2 * H)],
                     [b] * 5, [3 * b, 0, 3 * 0.9 * 0.3 / 0.6, 0, 3 * b])
        area = 2 * L * b + 0.9 * 0.3
    assert r["Q"].carga == pytest.approx(3 * area)
    for lado, no in (("pe", 0), ("topo", -1)):
        f, mo = r["Q"].reacoes[lado]
        assert f == pytest.approx(s.reacoes[no][:3], abs=0.01 * r["Q"].carga)
        assert mo == pytest.approx(s.reacoes[no][3:], abs=0.01 * np.abs(s.reacoes[no][3:]).max())


def test_patamar_apoiado_alivia_o_lance():
    e = an.EscadaEspecial("Em U", 1.2, 0.15, 0.28, 0.17, 8, 8, patamar=1.2, vao_central=0.2)
    livre = an.analisar(e)[1]["Q"]
    e.patamar_apoiado = True
    m, r = an.analisar(e)
    assert r["Q"].deslocamentos[:, 2].min() > 0.5 * livre.deslocamentos[:, 2].min()
    assert sum(r["Q"].reacoes[k][0][2] for k in ("pe", "topo", "patamar")) == pytest.approx(r["Q"].carga)
    assert {"Lance 1", "Patamar", "Lance 2"} == set(m.nomes)


@pytest.mark.parametrize("dados", [dict(tipo="Em L", degraus_2=6), dict(tipo="Em U", degraus_2=6, patamar=1.2, vao_central=0.2),
                                   dict(tipo="Helicoidal", raio=2.0)])
def test_secao_em_equilibrio_com_as_cargas_acima(dados):
    """No último lance: a seção equilibra a reação do topo e a carga acima. Componentes nas direções do próprio eixo, com
    a tangente calculada aqui pela geometria (na helicoidal, a derivada da hélice no raio do eixo)."""
    e = an.EscadaEspecial(largura=1.2, espessura=0.15, piso=0.28, espelho=0.17, degraus=8, **dados)
    m, r = an.analisar(e)
    trecho = "Lance" if e.tipo == "Helicoidal" else "Lance 2"
    k = m.nomes.index(trecho)
    n = len(m.faixas[k])
    for i in (0, n // 2):
        a = an.esforcos_na_secao(m, r["Q"], trecho, i)
        if e.tipo == "Helicoidal":
            fi = 8 * 0.28 / 2.0 * i / n
            tg = np.array([math.cos(fi), math.sin(fi), 0.17 / 0.28])
        else:
            tg = np.array([0, 1, 0.17 / 0.28]) if e.tipo == "Em L" else np.array([-1, 0, 0.17 / 0.28])
        tg = tg / np.linalg.norm(tg)
        esq = np.array([-tg[1], tg[0], 0]) / math.hypot(tg[0], tg[1])
        normal = np.cross(tg, esq)
        ini = m.cascas[m.faixas[k][i][0]][0], m.cascas[m.faixas[k][i][-1]][3]
        centro = (np.array(m.nos[ini[0]]) + np.array(m.nos[ini[1]])) / 2
        f, mo = r["Q"].reacoes["topo"]
        topo = np.mean([m.nos[no] for no in m.topo], axis=0)
        F, M = f.copy(), mo + np.cross(topo - centro, f)
        for el in (x for fila in m.faixas[k][i:] for x in fila):
            q = np.array([m.nos[no] for no in m.cascas[el]])
            for t in (q[[0, 1, 2]], q[[0, 2, 3]]):         # dois triângulos: o centro exato do trapézio em planta
                peso = np.array([0, 0, -3 * 0.5 * abs(np.cross(t[1] - t[0], t[2] - t[0])[2])])
                F += peso
                M += np.cross(t.mean(axis=0) - centro, peso)
        esperado = {"n": F @ tg, "v": F @ normal, "v_lat": F @ esq, "m": -(M @ esq), "m_lat": M @ normal, "t": M @ tg}
        for g, v in esperado.items():
            escala = np.linalg.norm(F if g in ("n", "v", "v_lat") else M)
            assert a[g] == pytest.approx(v, abs=3e-3 * escala), (g, i)


def test_patamar_sem_esforcos_de_secao():
    e = an.EscadaEspecial("Em L", 1.2, 0.15, 0.28, 0.17, 8, 6)
    m, r = an.analisar(e, tamanho=0.3)
    with pytest.raises(an.ErroEscada, match="por metro"):
        an.esforcos_na_secao(m, r["Q"], "Patamar", 0)


def test_balanco_a_mao():
    e = an.EscadaEspecial("Balanço", 1.2, 0.12, 0.28, 0.175, 14, viga_b=0.2, viga_h=0.4, fck=30.0)
    m, r = an.analisar(e, tamanho=0.1)
    q, l, cos = r["Q"], 14 * math.hypot(0.28, 0.175), 0.28 / math.hypot(0.28, 0.175)
    mod = an.modulo(e)
    w = 3 * 1.2 * cos
    flecha = w * cos * l ** 4 / (384 * mod * 0.2 * 0.4 ** 3 / 12) * cos
    giro = w * 0.7 * cos * l ** 2 / (8 * mod / 2.4 * j_retangulo(0.2, 0.4))
    ponta = flecha + giro * cos * 1.3 + 3 * 1.2 ** 4 / (8 * mod * 0.12 ** 3 / 12)
    assert q.carga == pytest.approx(3 * 1.2 * 14 * 0.28)
    assert -q.deslocamentos[m.viga, 2].min() == pytest.approx(flecha, rel=0.01)
    assert -q.deslocamentos[:, 2].min() == pytest.approx(ponta, rel=0.01)
    # degrau em balanço: traciona em cima, M22 médio na fila da raiz ≈ −q·x²/2 no centro do elemento
    meio = [k for k, nome in enumerate(m.nomes) if nome == "Degrau 7"][0]
    raiz = [fila[-1] for fila in m.faixas[meio]]
    x = 1.2 - 1.2 / len(m.faixas[meio][0]) / 2
    assert np.mean(q.elementos[raiz, 4]) == pytest.approx(-3 * x ** 2 / 2, rel=0.02)
    # G: placas 0,12·25 + revestimento 1,0 em planta e a viga 0,08·25 por metro do eixo
    assert r["G"].carga == pytest.approx((3 + 1) * 1.2 * 14 * 0.28 + 2 * l)


def test_viga_central_a_mao():
    e = an.EscadaEspecial("Viga central", 1.2, 0.12, 0.28, 0.175, 14, viga_b=0.2, viga_h=0.4, apoio_pe="Apoiado",
                          apoio_topo="Apoiado")
    _m, r = an.analisar(e)
    m_meio = max(abs(r["Q"].viga[7][4]), abs(r["Q"].viga[7][10]))
    assert m_meio == pytest.approx(3 * 1.2 * (14 * 0.28) ** 2 / 8, rel=0.02)
    assert r["Q"].reacoes["pe"][0] == pytest.approx([0, 0, 3 * 1.2 * 14 * 0.28 / 2], abs=1e-6)


def test_combinar_e_linear():
    e = an.EscadaEspecial("Em L", 1.0, 0.12, 0.28, 0.17, 6, 6)
    m, r = an.analisar(e, tamanho=0.25)
    c = an.combinar(r, {"G": 1.4, "Q": 1.4})
    assert c.carga == pytest.approx(1.4 * (r["G"].carga + r["Q"].carga))
    a = [an.esforcos_na_secao(m, x, "Lance 2", 2)["m"] for x in (r["G"], r["Q"], c)]
    assert a[2] == pytest.approx(1.4 * (a[0] + a[1]))


def test_casca_empenada_move_se_sem_esforco():
    """Quadrilátero empenado em 2 % da diagonal: os seis movimentos de corpo rígido não dão força; sem a opção, recusa."""
    nos = [(0.0, 0.0, 0.0), (0.3, 0.0, 0.01), (0.32, 0.25, -0.01), (0.0, 0.2, 0.01)]
    loc = cs._Local(cs.Casca((0, 1, 2, 3), 2.5e7, 0.2, 0.15, empenada=True), nos)
    kg = loc.t.T @ loc.k @ loc.t
    for g in range(6):
        u = np.zeros(24)
        for a in range(4):
            if g < 3:
                u[6 * a + g] = 1.0
            else:
                eixo = np.eye(3)[g - 3]
                u[6 * a:6 * a + 3], u[6 * a + 3:6 * a + 6] = np.cross(eixo, nos[a]), eixo
        assert np.linalg.norm(kg @ u) < 1e-8 * np.abs(kg).max()
    with pytest.raises(ValueError, match="empenada"):
        cs._Local(cs.Casca((0, 1, 2, 3), 2.5e7, 0.2, 0.15), nos)


@pytest.mark.parametrize("dados, texto", [
    (dict(tipo="Helicoidal", raio=0.5), "raio"), (dict(tipo="Helicoidal", raio=2.0, apoio_pe="Apoiado"), "engastada"),
    (dict(tipo="Em L"), "segundo lance"), (dict(tipo="Em U", degraus_2=5), "patamar"), (dict(tipo="Balanço"), "viga"),
    (dict(tipo="Helicoidal", raio=math.nan), "raio"), (dict(tipo="Caracol"), "desconhecido"), (dict(tipo="Em L", degraus_2=5, espessura=0.0), "espessura")])
def test_recusas(dados, texto):
    base = dict(largura=1.2, espessura=0.15, piso=0.28, espelho=0.17, degraus=8)
    with pytest.raises(an.ErroEscada, match=texto):
        an.gerar_malha(an.EscadaEspecial(**(base | dados)))
