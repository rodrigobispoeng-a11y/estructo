"""VI.10e8 (D-3000 a D-3005): os lances lisos e o patamar que só eles sustentam, calculados e armados juntos.

Oráculos independentes:
1. Análise com patamar mais espesso, lances de larguras diferentes e n − 1 pisos por lance: pórtico espacial de barras nos eixos
   (elementos de barra do ADR-0009, sem casca), com a seção de cada trecho; cargas por área à mão.
2. Mínima, altura útil e VRd1 do patamar com a espessura dele: contas da NBR 6118 (Tabela 17.3, 19.4.1) no próprio teste.
3. Dobras das barras: interseção das retas das faces, à mão.
"""
from __future__ import annotations

import math

import numpy as np
import pytest

from estructo.analitico.solver import nucleo as nu
from estructo.escadas_especiais import analise as an
from estructo.escadas_especiais import dimensionamento as di
from estructo.geometria.secoes import j_retangulo


# ------------------------------------------------------------------------------------------------------------- análise
def _portico(e, pontos, secoes, por_metro):
    """Barras no eixo, engastadas nas pontas: `secoes` (largura, espessura) e carga por metro em planta de cada trecho."""
    nos, barras, mod = [pontos[0]], [], an.modulo(e)
    for a, b, (larg, t), w in zip(pontos, pontos[1:], secoes, por_metro):
        a, b = np.array(a, float), np.array(b, float)
        for k in range(20):
            nos.append(tuple(a + (b - a) * (k + 1) / 20))
            barras.append(nu.Elemento(len(nos) - 2, len(nos) - 1, mod, mod / 2.4, larg * t, larg * t ** 3 / 12,
                                      t * larg ** 3 / 12, j_retangulo(larg, t),
                                      q=(0, 0, -w * math.hypot(*(b - a)[:2]) / math.dist(a, b))))
    return nu.resolver(nu.Problema(nos, barras, restricoes={0: (True,) * 6, len(nos) - 1: (True,) * 6}))


def test_l_com_larguras_e_espessuras_diferentes_contra_o_portico_de_barras():
    """Lances de 0,15 e 0,20 m, h 12; patamar de 0,20 (em x) × 0,15 (em y), h 20. Com 15 espelhos por lance e o último degrau no
    patamar são 14 pisos: L = 3,92 m, H = 15·0,17 = 2,55 m. Q = 3·(3,92·0,15 + 0,20·0,15 + 3,92·0,20) = 4,206 kN. Os momentos chegam
    aos das barras quando a largura diminui: 5,5 % com 0,30 e 0,40 m, 2 % com estas e 0,9 % com a metade delas."""
    e = an.EscadaEspecial("Em L", 0.15, 0.12, 0.28, 0.17, 15, 15, largura_2=0.20, espessura_patamar=0.20, degrau_no_patamar=True)
    m, r = an.analisar(e, tamanho=0.03)
    L, H = 3.92, 2.55
    xs = max(p[0] for p in m.nos), max(p[1] for p in m.nos), max(p[2] for p in m.nos)
    assert xs == pytest.approx((L + 0.20, 0.075 + L, 2 * H))
    assert r["Q"].carga == pytest.approx(4.206)
    # G: 25·h na superfície média, 25·e/2 dos degraus nos lances, revestimento 1,0
    incl = math.hypot(L, H) / L
    g = (L * 0.35) * (25 * 0.12 * incl + 25 * 0.17 / 2 + 1.0) + 0.03 * (25 * 0.20 + 1.0)
    assert r["G"].carga == pytest.approx(g)
    s = _portico(e, [(0, 0, 0), (L, 0, H), (L + 0.1, 0, H), (L + 0.1, 0.075, H), (L + 0.1, 0.075 + L, 2 * H)],
                 [(0.15, 0.12), (0.15, 0.20), (0.20, 0.20), (0.20, 0.12)], [0.45, 0.45, 0.0, 0.6])
    for lado, no in (("pe", 0), ("topo", -1)):
        f, mo = r["Q"].reacoes[lado]
        assert f == pytest.approx(s.reacoes[no][:3], abs=0.02 * r["Q"].carga)
        assert mo == pytest.approx(s.reacoes[no][3:], abs=0.03 * np.abs(s.reacoes[no][3:]).max())


def test_u_com_patamar_mais_espesso_contra_o_portico_de_barras():
    """Em U estreito, vão central de 0,30, lances de 0,30 e h 12, patamar 0,30 × 0,90 m com h 20 e 14 pisos (15 espelhos)."""
    e = an.EscadaEspecial("Em U", 0.30, 0.12, 0.28, 0.17, 15, 15, patamar=0.30, vao_central=0.30, espessura_patamar=0.20,
                          degrau_no_patamar=True)
    m, r = an.analisar(e, tamanho=0.05)
    L, H = 3.92, 2.55
    s = _portico(e, [(0, 0, 0), (L, 0, H), (L + 0.15, 0, H), (L + 0.15, 0.6, H), (L, 0.6, H), (0, 0.6, 2 * H)],
                 [(0.3, 0.12), (0.3, 0.2), (0.3, 0.2), (0.3, 0.2), (0.3, 0.12)], [0.9, 0, 3 * 0.9 * 0.3 / 0.6, 0, 0.9])
    assert r["Q"].carga == pytest.approx(3 * (2 * L * 0.3 + 0.9 * 0.3))
    for lado, no in (("pe", 0), ("topo", -1)):
        f, mo = r["Q"].reacoes[lado]
        assert f == pytest.approx(s.reacoes[no][:3], abs=0.02 * r["Q"].carga)
        assert mo == pytest.approx(s.reacoes[no][3:], abs=0.03 * np.abs(s.reacoes[no][3:]).max())


def test_patamar_com_a_carga_dele():
    """Lances de 1,2 × 1,96 m com 3,0 kN/m² e patamar de 1,2 × 1,2 m com 5,0: Q = 2·1,2·1,96·3 + 1,44·5 = 21,312 kN. No revestimento, 2 kN/m² a
    mais no patamar são 2,88 kN."""
    base = dict(degrau_no_patamar=True, acidental=3.0)
    e = an.EscadaEspecial("Em L", 1.2, 0.12, 0.28, 0.17, 8, 8, acidental_patamar=5.0, revestimento_patamar=3.0, **base)
    g0 = an.analisar(an.EscadaEspecial("Em L", 1.2, 0.12, 0.28, 0.17, 8, 8, **base), tamanho=0.3)[1]["G"].carga
    _m, r = an.analisar(e, tamanho=0.3)
    assert r["Q"].carga == pytest.approx(21.312) and r["G"].carga == pytest.approx(g0 + 2.88)


def test_sem_os_campos_novos_nada_muda():
    a = an.EscadaEspecial("Em L", 1.2, 0.15, 0.28, 0.17, 8, 8)
    b = an.EscadaEspecial("Em L", 1.2, 0.15, 0.28, 0.17, 8, 8, largura_2=1.2, espessura_patamar=0.15)
    ma, mb = an.gerar_malha(a), an.gerar_malha(b)
    assert ma.nos == mb.nos and ma.cascas == mb.cascas
    assert (a.planta_1, a.planta_2) == pytest.approx((8 * 0.28, 8 * 0.28))


# ------------------------------------------------------------------------------------------------------- dimensionamento
@pytest.fixture(scope="module")
def u_da_obra():
    """U de lances de 1,215 m, h 12, 9 espelhos de 18 cm e pisos de 28; patamar de 1,149 m, h 16."""
    e = an.EscadaEspecial("Em U", 1.215, 0.12, 0.28, 0.18, 9, 9, patamar=1.149, espessura_patamar=0.16, degrau_no_patamar=True,
                          revestimento=1.0, acidental=3.0, fck=40.0, apoio_pe="Apoiado", apoio_topo="Apoiado")
    return di.dimensionar(e, di.Parametros(cobrimento=0.025))


def test_patamar_dimensionado_com_a_espessura_dele(u_da_obra):
    """C40: ρmin = 0,179 % de Ac (Tabela 17.3). Patamar h 16: 0,00179·100·16 = 2,864 cm²/m; lances h 12:
    2,148 cm²/m."""
    r = u_da_obra
    assert not [x for x in r.recusas if "flecha" not in x], r.recusas
    for x in r.malhas:
        if x.trecho == "Patamar":
            assert x.as_minima == pytest.approx(2.864, rel=1e-3)
            assert x.area >= x.as_minima - 1e-9
        elif x.direcao == 1:
            assert x.as_minima == pytest.approx(2.148, rel=1e-3)
            assert x.area >= x.as_minima - 1e-9


def test_vrd1_do_patamar_com_a_altura_util_dele(u_da_obra):
    """Direção 2 do patamar, por fora, sem tração: VRd1 = τRd·k·(1,2 + 40·ρ1)·d (19.4.1), τRd = 0,25·0,7·0,3·fck^(2/3)/1,4,
    k = 1,6 − d, ρ1 a da menor face; a tração média só reduz."""
    r = u_da_obra
    a, b = (r.malha("Patamar", 2, f) for f in ("inferior", "superior"))
    d = 0.16 - 0.025 - max(a.bitola, b.bitola) / 2000
    rho = min(a.area, b.area) / 1e4 / d
    tau = 1000 * 0.25 * 0.7 * 0.3 * 40 ** (2 / 3) / 1.4
    cheio = tau * (1.6 - d) * (1.2 + 40 * rho) * d
    c = next(c for c in r.cortantes if (c.trecho, c.direcao) == ("Patamar", 2))
    assert 0.80 * cheio <= c.vrd1 <= cheio * 1.0001


# --------------------------------------------------------------------------------------------------------------- armação
def test_corte_dos_lances_com_o_ultimo_degrau_no_patamar(u_da_obra):
    """O perfil do 1º lance tem os 9 pisos, o último no nível do patamar (h 16): sobram 1,149 − 0,28 = 0,869 m dele. O fundo do lance,
    z = −h/cos α + s·tg α, encontra o do patamar, z = 1,62 − 0,16, em s = (1,46 + 0,12·1,18882)/0,642857 = 2,49303 m."""
    from estructo.aplicacoes import escada_especial_armacao as ea
    l1, l2 = ea.lances(u_da_obra.escada)
    assert (l1.L, l1.H, l1.patamar_depois) == pytest.approx((2.52, 1.62, 0.869))
    assert l1.L + l1.quina == pytest.approx(2.49303, abs=1e-4)
    p = ea.perfil(l1)
    assert (l1.L + 0.869, pytest.approx(1.46)) in [(x, z) for x, z in p]
    assert l2.patamar_antes == pytest.approx(1.149)


def test_barras_do_patamar_ficam_no_concreto_dele_e_ancoram_a_partir_da_borda(u_da_obra):
    """Em cada barra do patamar que entra no 1º lance, o trecho na rampa vai pelo menos ℓb além da borda do patamar em planta
    (s = 2,24 m); a de baixo corre no fundo do patamar de 16 cm, não no do lance."""
    from estructo.aplicacoes import escada_especial_armacao as ea
    arm = ea.armar(u_da_obra, ea.Apoio(1.5, 0.14, laje=True), ea.Apoio(1.5, 0.14, dentro=0.28, laje=True))
    c = 0.025
    for b in arm.da_vista("Patamar"):
        if not b.familia.endswith("Lance 1"):
            continue
        _g, borda, dobra, fim = b.pontos
        z = 1.62 - 0.16 + c if b.face == "inferior" else 1.62 - c
        assert abs(borda[1] - z) <= 0.030                  # a da outra direção e meia bitola
        lb = ea._lb(40.0, b.bitola, False)
        if b.face == "superior":
            assert (2.24 - fim[0]) * math.hypot(1, 0.18 / 0.28) >= lb - 0.02 - 1e-6
        assert borda[0] == pytest.approx(2.24 + 1.149 - c - b.bitola / 2000)


def test_lance_2_mais_largo_tem_mais_estribo_e_mais_barras():
    e = an.EscadaEspecial("Em L", 1.2, 0.14, 0.29, 0.17, 6, 6, largura_2=1.5, espessura_patamar=0.16, degrau_no_patamar=True, fck=40.0)
    from estructo.aplicacoes import escada_especial_armacao as ea
    arm = ea.armar(di.dimensionar(e, di.Parametros()))
    for nome, b in (("Lance 1", 1.2), ("Lance 2", 1.5)):
        est = next(x for x in arm.da_vista(nome) if x.familia == "estribo")
        assert max(p[0] for p in est.pontos) == pytest.approx(b - 0.05 - est.bitola / 1000)
        longas = [x for x in arm.da_vista(nome) if x.familia == "inferior"]
        assert max(longas[0].posicoes) == pytest.approx(b / 2 - 0.025 - (est.bitola + longas[0].bitola / 2) / 1000)
    p2 = next(x for x in arm.da_vista("Patamar") if x.direcao == 2 and x.face == "superior")
    assert max(p2.posicoes) - min(p2.posicoes) == pytest.approx(1.5 - 0.05 - p2.bitola / 1000)
