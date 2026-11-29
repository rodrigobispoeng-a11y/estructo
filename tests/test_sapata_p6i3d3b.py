"""P.6i3d3b: flexão, cortante, tirantes e punção da sapata ASSOCIADA lançada no modelo, contra cálculo à mão.

A associada é calculada pelo motor do SapataCalc (Q.9g4, `sapatas.motor`, ordem do Eng. Rodrigo de 15/11/2026: a sapata
usa o motor do SapataCalc, sem cálculo novo). Os oráculos de livro do próprio motor vieram com ele (tests/sapatacalc:
Bastos 2019, regra de 1/5 e concentração do CEB-70, punção conjunta). Este arquivo fecha o P.6i3d3b conferindo, pelo
caminho do modelo (pilares lançados → `calculo.calcular_sapata`), cada parte que o item pede, com a estática escrita à
mão em cada teste:

1. cortes em toda a largura (longitudinal, viga de fundação; Bastos, «Sapatas de fundação», 2019, 1.12) e o cortante
   a d da face (NBR 6118:2023, 19.4.1);
2. faixa transversal sob cada pilar (Bastos, 2019, Fig. 1.143: largura do pilar + d/2 de cada lado, recortada na meia
   distância ao vizinho), momento no engaste da face, As pelo bloco retangular (17.2.2) e a malha única pela maior taxa;
3. tirante da faixa na associada rígida (22.6.3; modelo de Lebelle, Bastos, 2019, 1.6.6), com tg θ ≤ 2 (22.3.1);
4. punção conjunta dos pilares próximos (19.5.2.1 com a envoltória convexa do grupo);
5. armadura de punção (19.5.3.3), Asw = (τSd − τc)·u·sr/(1,5·fywd);
6. ancoragem da malha superior e da transversal (9.3.2.1, 9.4.2.5; CEB-70, Bastos, 2019, 1.6.5.2).

Dados comuns: pilares 40 × 40 cm no eixo y da base, C25, CA-50, γc = 1,4, γs = 1,15. Reação líquida q − g: o peso
próprio não flete a placa apoiada no solo, então q − g = ΣN/(B·L) com a carga centrada. As bitolas e d vêm do arranjo
escolhido pelo motor (o oráculo confere a mecânica com as barras adotadas, como ρ1 no cortante).
"""
import math

import pytest

from estructo.fundacoes.blocos.contrato import Esforcos
from estructo.fundacoes.sapatas import calculo as sk
from estructo.fundacoes.sapatas import cargas as sc
from tests.test_sapata_motor_q9g4 import _associada

FCD = 25_000 / 1.4                 # kPa
SIGMA_CD = 0.85 * FCD              # 17.2.2 (C25: αc = 0,85, ηc = 1)
FYD = 500_000 / 1.15               # kPa
RHO_MIN = 0.0015                   # Tabela 17.3, C25
FCTD = 0.7 * 0.3 * 25 ** (2 / 3) / 1.4 * 1000      # kPa, 8.2.5


def _calcular(xs, dims, h, N, cob=0.05, phi=10.0):
    ed, fund, s = _associada(xs, dims, h, cob=cob)
    elu = sc.CombinacaoSapata("ELU1", "ELU", {f"P{k}": Esforcos(N=n) for k, n in enumerate(N, 1)})
    r = sk.calcular_sapata(ed, fund.id, s, [elu], gama_c=25.0, gama_reaterro=18.0, phi_mm=phi)
    assert r.erro is None and r.motor is not None
    res = r.motor["analise"]["results"][0]
    return r, res, res["design"], {c["verificacao"]: c for c in res["checks"]}


def _as_retangular(M, b, d):
    """17.2.2: λx = d − √(d² − 2M/(σcd·b)); As = M/(fyd·(d − λx/2))."""
    lx = d - math.sqrt(d * d - 2 * M / (SIGMA_CD * b))
    return M / (FYD * (d - lx / 2))


def test_flexivel_cortes_em_toda_a_largura_e_faixa_sob_cada_pilar():
    """Base 6,00 (x) × 2,60 (y) × 0,50 m, pilares em x = ±2,00 m, N = 900 kN cada.
    Longitudinal (viga de fundação): w = 1800/6 = 300 kN/m; no meio M = 300·3²/2 − 900·2 = −450 kN·m.
    Transversal: balanço c = (2,60 − 0,40)/2 = 1,10 m > 1,5h → flexível; faixa de largura 0,40 + d (d médio),
    carga do pilar distribuída em Bt: N/Bt = 346,15 kN/m, M = 346,15·1,10²/2 = 209,42 kN·m."""
    r, _res, det, checks = _calcular((5.0, 9.0), (6.0, 2.6), 0.5, (900.0, 900.0))
    assert det["transversal"] == "y"
    sup = [x for x in det["secoes"] if x["ref"] == "corte em toda a largura (superior)" and x["eixo"] == "x"]
    assert sup[0]["M"] == pytest.approx(-450.0, rel=2e-3)
    d = det["d"]
    for fx in det["faixas"]:
        assert fx["largura"] == pytest.approx(0.40 + d, rel=1e-9)
        M = 900.0 / 2.6 * 1.10 ** 2 / 2
        assert fx["M"] == pytest.approx(M, rel=1e-9)
        As = _as_retangular(M, fx["largura"], fx["d"])
        assert fx["As"] == pytest.approx(As * 1e4, rel=1e-6)                      # cm²
        assert fx["As_min"] == pytest.approx(RHO_MIN * fx["largura"] * 0.5 * 1e4, rel=1e-9)
        assert fx["req_m"] == pytest.approx(max(As, RHO_MIN * fx["largura"] * 0.5) / fx["largura"], rel=1e-6)
    malha = det["malha_transversal"]
    q_req = max(max(f["req_m"] for f in det["faixas"]), RHO_MIN * 0.5)
    assert malha["q_req"] == pytest.approx(q_req, rel=1e-12)
    assert malha["As"] / 6.0 >= q_req - 1e-12                   # a malha única cobre a faixa mais exigente
    assert det["armaduras"]["inferior_y"]["n"] == malha["n"]
    assert checks["Flexão e armaduras"]["estado"] == "Atende"
    assert r.flexao_atende is True


def test_flexivel_cortante_a_d_da_face_pela_viga_de_fundacao():
    """Mesma sapata. Cortes a d (camada x) das faces internas e externas: V(s) da parte à direita do corte.
    Face interna do P1 em x = −1,80: s = −1,80 + dx, V = 300·(3 − s) − 900 (o P2 inteiro do lado direito).
    Face externa em x = −2,20: s = −2,20 − dx, V = 300·(s + 3). VRd1 pela 19.4.1: τRd = 0,25·fctd,
    k = 1,6 − d, VRd1 = τRd·k·(1,2 + 40·ρ1)·bw·d, bw = 2,60 m, ρ1 da malha tracionada no corte."""
    _r, _res, det, checks = _calcular((5.0, 9.0), (6.0, 2.6), 0.5, (900.0, 900.0))
    cortes = {(c["pilar"], round(c["s"], 6)): c for c in det["cortes"] if c["eixo"] == "x"}
    dx = next(iter(cortes.values()))["d"]
    arm = det["armaduras"]
    for s, V, face in ((-1.80 + dx, 300 * (3 - (-1.80 + dx)) - 900, "superior"),
                       (-2.20 - dx, 300 * (-2.20 - dx + 3), "inferior")):
        c = cortes[("P1", round(s, 6))]
        assert c["V"] == pytest.approx(V, rel=1e-9)
        M_esq = 300 * (s + 3) ** 2 / 2 - 900 * max(s + 2, 0)          # momento pela esquerda: decide a face
        assert (M_esq < 0) == (face == "superior")
        rho1 = arm[f"{face}_x"]["As"] * 1e-4 / (2.6 * dx)
        assert c["rho1"] == pytest.approx(rho1, rel=1e-9)
        vrd1 = 0.25 * FCTD * (1.6 - dx) * (1.2 + 40 * rho1) * 2.6 * dx
        assert c["VRd"] == pytest.approx(vrd1, rel=1e-9)
        assert c["ok"] is (V <= vrd1)
    assert checks["Cortante (uma direção)"]["estado"] == "Atende"


def test_rigida_tirante_da_faixa_eleva_a_malha_transversal():
    """Base 6,00 × 1,50 × 0,80 m, pilares em x = ±2,00 m, N = 3000 kN cada. Transversal: c = 0,55 m ≤ 1,5h → rígida.
    Lebelle por metade da faixa (Bastos, 1.6.6): F = N/2 = 1500 kN no centro da metade, xR = 1,50/4 = 0,375 m;
    nó sob o pilar em xn = 0,40/4 = 0,10 m; dx = 0,275 m; tg θ = d/dx > 2 → braço d/2 (22.3.1, a favor da
    segurança): T = F·(d/2)/d = 750 kN. As = T/fyd = 17,25 cm² na faixa de largura 0,40 + d, maior que a flexão
    (M = 3000/1,50·0,55²/2 = 302,5 kN·m) e que a mínima: a malha única passa a ser governada pelo tirante."""
    _r, _res, det, checks = _calcular((5.0, 9.0), (6.0, 1.5), 0.8, (3000.0, 3000.0))
    d = det["d"]
    assert d / 0.275 > 2
    for b in det["bielas"]:
        for t in b["tirantes"]:
            assert t["F"] == pytest.approx(1500.0, rel=1e-9)
            assert abs(t["x_reacao"]) == pytest.approx(0.375, rel=1e-9)
            assert abs(t["x_no"]) == pytest.approx(0.10, rel=1e-9)
            assert t["limitado"] is True and t["T"] == pytest.approx(750.0, rel=1e-9)
    for fx in det["faixas"]:
        largura = 0.40 + d
        M = 3000.0 / 1.5 * 0.55 ** 2 / 2
        assert fx["M"] == pytest.approx(M, rel=1e-9)
        q_t = 750.0 / FYD / largura
        assert q_t > max(_as_retangular(M, largura, fx["d"]), RHO_MIN * largura * 0.8) / largura
        assert fx["tirante"] == pytest.approx(750.0) and fx["req_m"] == pytest.approx(q_t, rel=1e-9)
    malha = det["malha_transversal"]
    assert malha["q_req"] == pytest.approx(750.0 / FYD / (0.40 + d), rel=1e-9)
    assert "tirante das bielas" in malha["texto"]
    assert checks["Bielas e tirantes"]["estado"] == "Atende"


def test_faixa_recortada_na_meia_distancia_ao_vizinho():
    """Pilares em x = ±0,30 m (base 6,00 × 4,00 × 0,60 m): a faixa 0,40 + d de cada pilar passaria do eixo x = 0 e
    é recortada na meia distância (auditoria EST-03): P1 de −0,30 − (0,40 + d)/2 até 0, largura 0,50 + d/2."""
    _r, _res, det, _checks = _calcular((4.7, 5.3), (6.0, 4.0), 0.6, (420.0, 420.0), cob=0.04, phi=12.5)
    d = det["d"]
    assert (0.40 + d) / 2 > 0.30
    for fx in det["faixas"]:
        assert fx["largura"] == pytest.approx(0.30 + (0.40 + d) / 2, rel=1e-9)
        assert fx["M"] == pytest.approx(420.0 / 4.0 * 1.80 ** 2 / 2, rel=1e-9)     # c = (4,00 − 0,40)/2


def test_puncao_conjunta_dos_pilares_proximos_pelo_modelo():
    """Base 6,00 × 4,00 × 0,60 m, pilares em x = ±0,50 m, 420 kN cada, cobrimento 4 cm, Ø 12,5:
    d = 0,60 − 0,04 − 0,0125 = 0,5475 m; q = 840/24 = 35 kPa. Pilares a menos de 4d: contorno C′ conjunto a 2d da
    envoltória convexa 1,40 × 0,40 m: u = 2·(1,40 + 0,40) + 2π·2d; área = 1,40·0,40 + 2d·2·(1,40 + 0,40) + π(2d)²;
    τSd = (ΣN − q·área)/(u·d) (19.5.2.1, grupo simétrico sem momento)."""
    _r, _res, det, checks = _calcular((4.5, 5.5), (6.0, 4.0), 0.6, (420.0, 420.0), cob=0.04, phi=12.5)
    d = det["d"]
    assert d == pytest.approx(0.60 - 0.04 - 0.0125)
    g = next(x for x in det["puncao"] if x.get("contorno") == "C′ conjunto")
    rr = 2 * d
    u = 2 * (1.4 + 0.4) + 2 * math.pi * rr
    area = 1.4 * 0.4 + rr * 2 * (1.4 + 0.4) + math.pi * rr * rr
    tau = (840 - 35 * area) / (u * d)
    assert g["membros"] == ["P1", "P2"]
    assert g["u"] == pytest.approx(u, rel=1e-3)               # arcos discretizados em polígono inscrito
    assert g["reducao"] == pytest.approx(35 * area, rel=2e-3)
    assert g["tau_sd"] == pytest.approx(tau, rel=3e-3) and g["tau_sd"] >= tau * (1 - 1e-9)
    assert checks["Punção conjunta (pilares próximos)"]["estado"] == "Atende"


def test_armadura_de_puncao_da_associada_flexivel():
    """Base 10,00 × 4,00 × 0,40 m, pilares em x = ±3,00 m, N = 1800 kN cada; q = 3600/40 = 90 kPa.
    C′ a 2d (pilar interno, sem momento): u = 4·0,40 + 2π·2d, área = 0,16 + 2d·1,60 + π(2d)², τSd = (N − q·área)/(u·d).
    τRd1 = 0,13·(1 + √(20/d[cm]))·(100·ρ·fck)^(1/3) (19.5.3.2) < τSd: a armadura é exigida; ρ = √(ρx·ρy) das malhas sob
    o pilar. Parcela do concreto τc = 0,10·(1 + √(20/d[cm]))·(100·ρ·fck)^(1/3) (19.5.3.3, σcp = 0); estribos verticais (19.5.3.3), fywd = 435 MPa (h ≥ 35 cm), s0 = 0,5d e sr = 0,75d em cm para baixo,
    Asw = (τSd − τc)·u·sr/(1,5·fywd) por contorno; τRd3 = τc + 1,5·(d/sr)·Asw,ef·fywd/(u·d) ≥ τSd."""
    _r, _res, det, checks = _calcular((2.0, 8.0), (10.0, 4.0), 0.4, (1800.0, 1800.0))
    d = det["d"]
    assert len(det["armadura_puncao"]) == 2
    arm = det["armaduras"]
    for ap in det["armadura_puncao"]:
        fx = next(f for f in det["faixas"] if f["pilar"] == ap["pilar"])
        rx = arm["inferior_x"]["As"] * 1e-4 / (4.0 * next(c["d"] for c in det["cortes"] if c["eixo"] == "x"))
        ry = fx["arranjo"]["As"] * 1e-4 / (fx["largura"] * d)
        rho = math.sqrt(rx * ry)
        u = 1.6 + 2 * math.pi * 2 * d
        area = 0.16 + 2 * d * 1.6 + math.pi * (2 * d) ** 2
        tau_sd = (1800 - 90 * area) / (u * d)
        raiz = (1 + math.sqrt(20 / (d * 100))) * (100 * rho * 25) ** (1 / 3) * 1000
        tau_c = 0.10 * raiz
        c1 = next(x for x in det["puncao"] if x["pilar"] == ap["pilar"] and x.get("contorno") == "C′")
        assert c1["tau_rd"] == pytest.approx(0.13 * raiz, rel=1e-9) and tau_sd > 0.13 * raiz
        assert ap["tau_sd"] == pytest.approx(tau_sd, rel=3e-3) and ap["u"] == pytest.approx(u, rel=1e-3)
        assert ap["tau_c"] == pytest.approx(tau_c, rel=1e-9) and tau_sd > tau_c
        assert ap["fywd"] == pytest.approx(FYD, rel=1e-12)                       # 435 MPa, h = 40 cm
        sr = math.floor(0.75 * d * 100 + 1e-9) / 100
        assert ap["s0"] == pytest.approx(math.floor(0.5 * d * 100 + 1e-9) / 100) and ap["sr"] == pytest.approx(sr)
        asw = (ap["tau_sd"] - tau_c) * ap["u"] * sr / (1.5 * FYD)
        assert ap["Asw_req"] == pytest.approx(asw, rel=1e-9)
        assert ap["Asw_ef"] >= asw
        tau_rd3 = tau_c + 1.5 * (d / sr) * ap["Asw_ef"] * FYD / (ap["u"] * d)
        assert ap["tau_rd3"] == pytest.approx(tau_rd3, rel=1e-9) and tau_rd3 >= ap["tau_sd"]
        assert ap["n"] >= 3 and ap["ok"] is True                                 # no mínimo três contornos
    assert checks["Punção: contorno C′"]["estado"] == "Atende"


def test_ancoragem_da_associada_superior_e_transversal():
    """Sapata do primeiro teste (6,00 × 2,60 × 0,50 m, cobrimento 5 cm). fbd = η1·η2·η3·fctd (9.3.2.1), η1 = 2,25
    (CA-50), η2 = 1 em boa aderência (malha inferior) e 0,7 em má (malha superior, 9.3.1), η3 = 1 (Ø < 32);
    ℓb = (Ø/4)·fyd/fbd; ℓb,nec = ℓb·As,calc/As,ef com α = 1 (9.4.2.5; perna contada, leitura do CEB-70 adotada).
    Comprimento disponível (CEB-70, c > h): da seção a h da face até a ponta da perna vertical: reto = c − h − cobrimento,
    perna = h − 2·cobrimento. Superior em x: c = 3,00 − 2,20 = 0,80 m; transversal (inferior em y): c = 1,10 m."""
    _r, _res, det, checks = _calcular((5.0, 9.0), (6.0, 2.6), 0.5, (900.0, 900.0))
    arm = det["armaduras"]
    anc = {(a["face"], a["eixo"]): a for a in det["ancoragem"]}
    for chave, c, boa in ((("superior", "x"), 0.80, False), (("inferior", "y"), 1.10, True)):
        a, m = anc[chave], arm[f"{chave[0]}_{chave[1]}"]
        fbd = 2.25 * (1.0 if boa else 0.7) * FCTD / 1000                       # MPa
        lb = m["phi"] / 1000 / 4 * FYD / 1000 / fbd
        lb_nec = lb * m["req"] / m["As"]
        disponivel = (c - 0.5 - 0.05) + (0.5 - 2 * 0.05)
        assert a["c"] == pytest.approx(c) and a["boa"] is boa
        assert a["fbd"] == pytest.approx(fbd, rel=1e-9) and a["lb"] == pytest.approx(lb, rel=1e-9)
        assert a["lb_nec"] == pytest.approx(lb_nec, rel=1e-9) and a["disponivel"] == pytest.approx(disponivel)
        assert bool(a["ok_lb"]) == bool(lb_nec <= disponivel)
    # superior em x: com Ø 12,5 (a bitola que o espaçamento de 10 cm pediria) a má aderência dá ℓb = 0,6727 m e
    # ℓb,nec ≈ 65,5 cm > 65,0 cm; desde a fatia de 28/11/2026 a malha passa ao Ø 10 (ver o teste abaixo) e atende
    assert arm["superior_x"]["phi"] == 10.0 and anc[("superior", "x")]["ok_lb"]
    assert checks["Ancoragem das armaduras"]["estado"] == "Atende"


def test_ancoragem_que_nao_cabe_passa_a_bitola_menor():
    """Fatia «ancoragem que não fecha» (28/11/2026). Malha superior em x da sapata acima: As,calc = 25,11 cm² em
    L = 2,60 m. Com Ø 12,5 (21 barras, As,ef = 25,77 cm²): fbd (má) = 0,7·2,25·fctd = 2,0199 MPa,
    ℓb = (0,0125/4)·434,78/2,0199 = 0,6727 m, ℓb,nec = 0,6727·25,11/25,77 = 0,655 m > 0,65 m: não cabe. Com Ø 10
    (32 barras, As,ef = 25,13 cm², s = 2,49/31 = 8,0 cm, livre 7,0 cm ≥ 2,28 cm, 18.3.2.2): ℓb = 0,5381 m,
    ℓb,nec = 0,5381·25,11/25,13 = 0,538 m ≤ 0,65 m. No SapataCalc (opção desligada) a malha fica com Ø 12,5."""
    from estructo.fundacoes.sapatas.sapatacalc.analysis import analyze
    r, _res, det, _checks = _calcular((5.0, 9.0), (6.0, 2.6), 0.5, (900.0, 900.0))
    fbd = 0.7 * 2.25 * FCTD / 1000
    for phi, n in ((12.5, 21), (10.0, 32)):
        lb = phi / 1000 / 4 * FYD / 1000 / fbd
        as_ef = n * math.pi * (phi / 10) ** 2 / 4                                 # cm²
        assert (lb * 25.111 / as_ef <= 0.65) is (phi == 10.0)
    m = det["armaduras"]["superior_x"]
    assert m["phi"] == 10.0 and m["n"] == 32 and m["s"] == pytest.approx((2.6 - 0.10 - 0.010) / 31)
    assert r.motor["analise"]["bitolas_ancoragem"] == {"superior_x": 10.0}
    p = r.motor["projeto"]
    assert p["materials"]["ancoragem_reduz_phi"] is True
    sem = dict(p, materials=dict(p["materials"], ancoragem_reduz_phi=False))
    d0 = next(x for x in analyze(sem)["results"] if x["case"] == "ELU1")["design"]
    assert d0["armaduras"]["superior_x"]["phi"] == 12.5
    assert not next(a for a in d0["ancoragem"] if a["face"] == "superior" and a["eixo"] == "x")["ok_lb"]


def test_ancoragem_que_nao_fecha_nem_com_bitola_menor_mantem_a_bitola():
    """Pilares em x = 4,3 e 9,7 (balanço curto): comprimento disponível 0,45 m. A menor bitola com espaçamento livre
    possível (18.3.2.2: livre ≥ max(2 cm, Ø, 1,2·19 mm) = 2,28 cm) para a As exigida é Ø 12,5, cujo
    ℓb = (0,0125/4)·434,78/2,0199 = 0,6727 m > 0,45 m: nenhuma troca fecha a ancoragem, a malha fica com a bitola do
    dimensionamento (Ø 20) e a verificação segue «Não atende» (a troca só fica onde há ganho)."""
    r, _res, det, _checks = _calcular((4.3, 9.7), (6.0, 2.6), 0.5, (900.0, 900.0))
    m = det["armaduras"]["superior_x"]
    req = m["req"] * 1e-4                                                          # m²
    b = 2.6 - 2 * 0.05
    for phi in (10.0, 8.0):                                                        # sem arranjo possível
        ab = math.pi * (phi / 1000) ** 2 / 4
        n = math.ceil(req / ab - 1e-9)
        assert (b - phi / 1000) / (n - 1) - phi / 1000 < 0.0228
    fbd = 0.7 * 2.25 * FCTD / 1000
    assert 0.0125 / 4 * FYD / 1000 / fbd > 0.45
    a = next(x for x in det["ancoragem"] if x["face"] == "superior" and x["eixo"] == "x")
    assert a["disponivel"] == pytest.approx(0.45) and not a["ok_lb"]
    assert m["phi"] == 20.0
    assert "bitolas_ancoragem" not in r.motor["analise"]


def test_bitola_da_ancoragem_pela_maior_area_entre_as_combinacoes():
    """A troca vale para a envoltória: com a maior As exigida (34,17 cm² em 0,40 m, a S3 do edifício-modelo) o
    cobrimento 3 cm, útil 0,40 − 0,06 − Ø: o Ø 20 dá n = ⌈34,17/3,1416⌉ = 11 barras a 0,32/10 = 3,2 cm (livre 1,2 cm <
    2,28 cm, 18.3.2.2) e não serve, ainda que a combinação de 20,07 cm² coubesse (7 barras a 5,3 cm); o Ø 25 dá
    n = ⌈34,17/4,9087⌉ = 7 barras a 0,315/6 = 5,25 cm (livre 2,75 cm): fica o Ø 25. Malha escolhida pelo usuário: não
    troca."""
    from estructo.fundacoes.sapatas.sapatacalc.analysis import bitolas_ancoragem
    def caso(req, ok_lb):
        return dict(design=dict(armaduras={"superior_x": dict(req=req, largura=0.4, h_arr=0.8, phi=32.0)},
                                ancoragem=[dict(face="superior", eixo="x", eta1=1.0, ok_lb=ok_lb)]))
    analise = dict(results=[caso(34.174, True), caso(20.071, False)])
    assert bitolas_ancoragem(analise, set(), 0.03) == {"superior_x": 25.0}
    assert bitolas_ancoragem(analise, {"superior_x"}, 0.03) == {}
