"""MF.9b a MF.9d: pressão hidrostática, P-Δ e modos de vibração na calculadora de elementos finitos. Oráculos à mão e de livro,
citados em cada teste."""
from __future__ import annotations

import math

import numpy as np
import pytest

from estructo.mef import analise as an
from estructo.mef import modal as md
from estructo.mef import modelo as mo

SO_Z = (False, False, True, False, False, False)


def _modelo(tipo, e=30000.0, nu_=0.2, t=0.2, b=0.2, h=0.5, **k) -> mo.Modelo:
    return mo.Modelo(tipo=tipo, materiais=[mo.Material("M", e, nu_, 25.0)],
                     secoes=[mo.SecaoBarra("S", "M", "retangular", {"b": b, "h": h})],
                     espessuras=[mo.Espessura("T", "M", t)], casos=[mo.Caso("Q")], **k)


def _equilibrado(r: an.Resultado) -> None:
    assert np.abs(r.equilibrio).max() <= 1e-6 * max(1.0, np.abs(r.carga_total).max())


# ---------------------------------------------------------------------------------------------- pressão hidrostática
@pytest.mark.parametrize("inverter", (False, True))
def test_agua_em_muro_de_barras(inverter):
    """Muro em balanço de 5 m com 4 m de água e 1,5 m de largura: V = γ·h²/2·b = 120 kN e M = γ·h³/6·b = 160 kN·m na base. A linha
    sobe do pé ao topo: a água empurra para a direita (+X)."""
    m = _modelo(mo.PLANO)
    m.nova_barra((0, 0, 0), (0, 0, 5))
    m.ponto(1).vinculo = mo.ENGASTE
    m.hidrostaticas = [mo.Hidrostatica("Q", 4.0, 10.0, a=1, b=2, inverter=inverter, largura=1.5)]
    r = an.calcular(m)
    s = -1.0 if inverter else 1.0
    assert r.reacoes[r.malha.no_do_ponto[1], [0, 4], 0] == pytest.approx([-120.0 * s, -160.0 * s], rel=1e-9)
    x, v = r.diagrama(1, "Q")
    for z in (0.0, 2.0, 3.0, 4.5):                    # momento na altura z: γ·b·(h − z)³/6
        k = int(np.abs(x - z).argmin())
        assert abs(v["My"][k]) == pytest.approx(10 * 1.5 * max(4 - x[k], 0) ** 3 / 6, abs=1e-6)
    _equilibrado(r)


@pytest.mark.parametrize("inclinacao", (0.0, 1.0, -2.0))
def test_agua_em_parede_3d(inclinacao):
    """Parede plana de 4 × 3 m, a prumo ou inclinada, com água até 2,1 m: componente horizontal γ·h²/2·b = 88,2 kN e vertical igual ao peso da
    água sobre (ou deslocada pela) parede, γ·h²/2·b·tg; resultante a h/3 da base."""
    m = _modelo(mo.ESPACIAL)
    a = m.nova_area([(0, 0, 0), (0, 4, 0), (inclinacao, 4, 3), (inclinacao, 0, 3)])
    m.vinculos_linha = [mo.VinculoLinha(1, 2, mo.ENGASTE)]
    m.hidrostaticas = [mo.Hidrostatica("Q", 2.1, area=a.id)]
    r = an.calcular(m)
    F = 10 * 2.1 ** 2 / 2 * 4
    tg = inclinacao / 3
    s = np.sign(r.carga_total[0, 0])
    assert r.carga_total[:3, 0] == pytest.approx([s * F, 0, -s * F * tg], abs=1e-8)
    assert r.carga_total[4, 0] == pytest.approx(s * F * (0.7 + 0.7 * tg * tg), rel=1e-9)            # em torno da base
    _equilibrado(r)


def test_placa_quadrada_com_agua():
    """Placa quadrada apoiada nos quatro lados sob carga hidrostática (Timoshenko e Woinowsky-Krieger, art. 31, tabela 9): no
    centro, w = 0,00203·q0·a⁴/D e Mx = My = 0,0239·q0·a², a metade da carga uniforme."""
    m = _modelo(mo.ESPACIAL, nu_=0.3, t=0.05)
    a = m.nova_area([(0, 0, 0), (4, 0, 0), (4, 0, 4), (0, 0, 4)])
    for i, j in ((1, 2), (2, 3), (3, 4), (4, 1)):
        m.vinculos_linha.append(mo.VinculoLinha(i, j, (True, True, True, False, False, False)))
    m.hidrostaticas = [mo.Hidrostatica("Q", 4.0, 10.0, area=a.id)]
    m.malha.tamanho = 4 / 24
    r = an.calcular(m)
    k = int(np.linalg.norm(r.malha.nos - (2, 0, 2), axis=1).argmin())
    D = 3e7 * 0.05 ** 3 / 12 / 0.91
    assert abs(r.u[k, 1, 0]) == pytest.approx(0.00203 * 40 * 4 ** 4 / D, rel=0.01)
    g = int(np.flatnonzero(r.no == k)[0])
    assert np.abs(r.esf[g, 3:5, 0]) == pytest.approx([0.0239 * 40 * 16] * 2, rel=0.01)


def test_agua_em_barragem_plana():
    """Barragem de perfil triangular em estado plano de deformação, por metro, com água até 7,5 dos 10 m: γ·h²/2 = 281,25 kN."""
    m = _modelo(mo.PLANO, t=1.0, deformacao_plana=True)
    m.nova_area([(0, 0, 0), (7, 0, 0), (0, 0, 10)])
    m.vinculos_linha = [mo.VinculoLinha(1, 2, mo.ENGASTE)]
    m.hidrostaticas = [mo.Hidrostatica("Q", 7.5, a=1, b=3)]
    m.malha.tamanho = 1.0
    r = an.calcular(m)
    assert r.carga_total[[0, 2, 4], 0] == pytest.approx([281.25, 0, 10 * 7.5 ** 3 / 6], rel=1e-9, abs=1e-9)
    assert np.abs(r.malha.nos - (0, 0, 7.5)).max(axis=1).min() < 1e-9
    _equilibrado(r)


def test_agua_segue_o_modelo_e_o_arquivo():
    m = _modelo(mo.ESPACIAL)
    a = m.nova_area([(0, 0, 0), (0, 4, 0), (0, 4, 3), (0, 0, 3)])
    m.hidrostaticas = [mo.Hidrostatica("Q", 2.1, area=a.id)]
    m.replicar([], [a.id], (2, 0, 0))
    assert [h.area for h in m.hidrostaticas] == [1, 2]
    assert mo.Modelo.de_texto(m.para_texto()) == m
    m.renomear_caso("Q", "Água")
    assert {h.caso for h in m.hidrostaticas} == {"Água"}
    m.apagar(areas=[2])
    assert [h.area for h in m.hidrostaticas] == [1]
    m.apagar_caso("Água")
    assert not m.hidrostaticas


def test_agua_no_lugar_errado_e_recusada():
    m = _modelo(mo.PLANO)
    a = m.nova_area([(0, 0, 0), (1, 0, 0), (1, 0, 3), (0, 0, 3)])
    m.vinculos_linha = [mo.VinculoLinha(1, 2, mo.ENGASTE)]
    m.hidrostaticas = [mo.Hidrostatica("Q", 2.0, area=a.id)]
    with pytest.raises(mo.ModeloInvalido, match="linha molhada"):
        an.calcular(m)
    m.tipo, m.hidrostaticas = mo.ESPACIAL, [mo.Hidrostatica("Q", 2.0, a=1, b=4)]
    with pytest.raises(mo.ModeloInvalido, match="aplique na área"):
        an.calcular(m)


# ---------------------------------------------------------------------------------------------- segunda ordem
EI = 3e7 * 0.2 * 0.5 ** 3 / 12


def _com_p_delta(m: mo.Modelo, fatores=None) -> mo.Modelo:
    m.p_delta, m.cortante_barras = True, False
    m.combinacoes = [mo.Combinacao("Sem carga", mo.ELU, {}), mo.Combinacao("C", mo.ELU, fatores or {"Q": 1.0})]
    return m


@pytest.mark.parametrize("p", (0.5, 0.9, -1.5))
def test_viga_coluna(p):
    """Viga biapoiada com carga uniforme q e normal P (Timoshenko e Gere, *Theory of Elastic Stability*, 1.4 e 1.13): com
    u = (π/2)·√(P/Pe), M = q·L²/8 · 2·(1 − cos u)/(u²·cos u) e y = 5·q·L⁴/(384·EI) · 12·(2·sec u − 2 − u²)/(5·u⁴); na tração,
    cosh no lugar de cos."""
    L, q = 8.0, 10.0
    P = p * math.pi ** 2 * EI / L ** 2
    m = _com_p_delta(_modelo(mo.PLANO))
    b = m.nova_barra((0, 0, 0), (L, 0, 0))
    m.ponto(1).vinculo, m.ponto(2).vinculo = (True, True, True, False, False, False), SO_Z
    m.cargas_barra = [mo.CargaBarra("Q", b.id, (0, 0, -q))]
    m.cargas_ponto = [mo.CargaPonto("Q", 2, (-P, 0, 0, 0, 0, 0))]
    r = an.calcular(m)
    u = math.pi / 2 * math.sqrt(abs(p))
    if p > 0:
        fm, fy = 2 * (1 - math.cos(u)) / (u * u * math.cos(u)), 12 * (2 / math.cos(u) - 2 - u * u) / (5 * u ** 4)
    else:
        fm, fy = 2 * (math.cosh(u) - 1) / (u * u * math.cosh(u)), 12 * (2 / math.cosh(u) - 2 + u * u) / (5 * u ** 4)
    x, v = r.diagrama(1, "C")
    k = int(np.abs(x - L / 2).argmin())
    assert v["My"][k] == pytest.approx(q * L * L / 8 * fm, rel=2e-3)
    meio = int(np.abs(r.malha.nos - (L / 2, 0, 0)).max(axis=1).argmin())
    assert -r.deslocamentos("C")[meio, 2] == pytest.approx(5 * q * L ** 4 / (384 * EI) * fy, rel=1e-3)
    assert r.diagrama(1, "Q")[1]["My"][k] == pytest.approx(q * L * L / 8, rel=1e-9)          # o caso segue em primeira ordem
    assert v["N"] == pytest.approx(-P * np.ones(len(x)), rel=1e-6)


def test_pilar_em_balanco_em_segunda_ordem():
    """Balanço com H e P no topo (Timoshenko e Gere, 1.12): com k = √(P/EI), M na base = H·tg(kL)/k e Δ = H/P·(tg(kL)/k − L)."""
    L, H, P = 5.0, 20.0, 8000.0
    m = _com_p_delta(_modelo(mo.ESPACIAL, b=0.5), {"Q": 2.0})
    EI = 3e7 * 0.5 ** 4 / 12
    m.nova_barra((0, 0, 0), (0, 0, L))
    m.ponto(1).vinculo = mo.ENGASTE
    m.cargas_ponto = [mo.CargaPonto("Q", 2, (H / 2, 0, -P / 2, 0, 0, 0))]
    r = an.calcular(m)
    k = math.sqrt(P / EI)
    d = H / P * (math.tan(k * L) / k - L)
    assert r.deslocamentos("C")[r.malha.no_do_ponto[2], 0] == pytest.approx(d, rel=1e-4)
    assert -r.reacao("C")[r.malha.no_do_ponto[1], 4] == pytest.approx(H * math.tan(k * L) / k, rel=1e-4)
    assert r.amplificacao["C"] == pytest.approx(d / (H * L ** 3 / 3 / EI), rel=1e-3)
    _equilibrado(r)


def test_coluna_articulada_que_se_apoia_na_engastada():
    """O pilar articulado carregado empurra o engastado pela biela do topo: rigidez lateral 3·EI/L³ − P/L, com a
    biela (EA/4 m) em série na primeira parcela."""
    L, H, P = 5.0, 20.0, 1500.0
    m = _com_p_delta(_modelo(mo.PLANO))
    for x in (0, 4):
        m.nova_barra((x, 0, 0), (x, 0, L))
    b = m.nova_barra((0, 0, L), (4, 0, L))
    b.rotula_i = b.rotula_j = True
    m.barras[1].rotula_i = m.barras[1].rotula_j = True
    for p in m.pontos:
        if p.z == 0:
            p.vinculo = mo.ENGASTE
    topo = [m.ponto_em((x, 0, L)) for x in (0, 4)]
    m.cargas_ponto = [mo.CargaPonto("Q", topo[1], (H, 0, -P, 0, 0, 0))]
    r = an.calcular(m)
    assert r.deslocamentos("C")[r.malha.no_do_ponto[topo[1]], 0] == pytest.approx(
        H / (1 / (L ** 3 / 3 / EI + 4 / (3e7 * 0.1)) - P / L), rel=1e-5)


@pytest.mark.parametrize("fator", (0.99, 1.01))
def test_carga_critica_de_euler(fator):
    L = 6.0
    P = fator * math.pi ** 2 * EI / L ** 2
    m = _com_p_delta(_modelo(mo.PLANO))
    m.nova_barra((0, 0, 0), (0, 0, L))
    m.ponto(1).vinculo, m.ponto(2).vinculo = (True, True, True, False, False, False), (True, False, False, False, False, False)
    m.cargas_ponto = [mo.CargaPonto("Q", 2, (0, 0, -P, 0, 0, 0))]
    if fator < 1:
        an.calcular(m)
    else:
        with pytest.raises(mo.ModeloInvalido, match="carga crítica"):
            an.calcular(m)


@pytest.mark.parametrize("fator", (0.97, 1.03))
def test_flambagem_de_placa(fator):
    """Placa quadrada apoiada nos quatro lados, comprimida numa direção: Ncr = 4·π²·D/b² (Timoshenko e Gere, 9.2)."""
    a, t = 3.0, 0.05
    N = fator * 4 * math.pi ** 2 * 3e7 * t ** 3 / 12 / 0.91 / a ** 2
    m = _com_p_delta(_modelo(mo.ESPACIAL, nu_=0.3, t=t))
    m.nova_area([(0, 0, 0), (a, 0, 0), (a, 0, a), (0, 0, a)])
    for i, j in ((1, 2), (2, 3), (3, 4), (4, 1)):
        m.vinculos_linha.append(mo.VinculoLinha(i, j, (False, True, False, False, False, False)))
    m.vinculos_linha.append(mo.VinculoLinha(1, 2, SO_Z))
    m.ponto(1).vinculo = (True, True, True, False, False, False)
    m.cargas_linha = [mo.CargaLinha("Q", 4, 3, (0, 0, -N), (0, 0, -N))]
    m.malha.tamanho = a / 16
    if fator < 1:
        an.calcular(m)
    else:
        with pytest.raises(mo.ModeloInvalido, match="carga crítica"):
            an.calcular(m)


def test_parede_em_balanco_em_segunda_ordem():
    """O pilar em balanço, agora de áreas no plano: mesma expressão, com a flecha do cortante somada (Timoshenko e Gere, 2.17:
    a rigidez ao cortante entra pela inclinação n·H/(G·A))."""
    L, H, P, b, h = 6.0, 20.0, 1500.0, 0.2, 0.4
    m = _com_p_delta(_modelo(mo.PLANO, nu_=0.0, t=b))
    m.nova_area([(0, 0, 0), (h, 0, 0), (h, 0, L), (0, 0, L)])
    m.vinculos_linha = [mo.VinculoLinha(1, 2, mo.ENGASTE)]
    m.cargas_linha = [mo.CargaLinha("Q", 4, 3, (H / h, 0, -P / h), (H / h, 0, -P / h))]
    m.malha.tamanho = 0.1
    r = an.calcular(m)
    k = math.sqrt(P / (3e7 * b * h ** 3 / 12))
    topo = r.deslocamentos("C")[r.malha.no_do_ponto[4], 0]
    assert topo == pytest.approx(H / P * (math.tan(k * L) / k - L), rel=0.01)
    assert r.amplificacao["C"] > 1.4


def test_um_trecho_pedido_nao_deixa_passar_da_carga_de_euler():
    """Com 1 trecho por barra, a biapoiada só cairia a 1,22 vez a carga de Euler: o P-Δ divide a barra por conta própria."""
    L = 6.0
    m = _com_p_delta(_modelo(mo.PLANO))
    b = m.nova_barra((0, 0, 0), (0, 0, L))
    m.ponto(b.i).vinculo, m.ponto(b.j).vinculo = mo.ARTICULADO, (True,) + (False,) * 5
    m.cargas_ponto = [mo.CargaPonto("Q", b.j, (0, 0, -1.05 * math.pi ** 2 * EI / L ** 2, 0, 0, 0))]
    m.cargas_barra = [mo.CargaBarra("Q", b.id, (0.1, 0, 0))]
    m.malha.divisoes_barra = 1
    with pytest.raises(mo.ModeloInvalido, match="carga crítica"):
        an.calcular(m)


@pytest.mark.parametrize("vento", (5.0, 2.0))
def test_ampliacao_mostra_o_lateral_mesmo_com_viga_flexivel(vento):
    """Dois balanços ligados por viga rotulada: o topo amplia por 3·(tg(kL) − kL)/(kL)³ (Timoshenko e Gere, 1.12), com a carga
    dividida entre os pilares; a flecha da viga, muito maior, não esconde isso."""
    L, P, q, vao = 5.0, 1500.0, 15.0, 14.0
    m = _com_p_delta(_modelo(mo.PLANO))
    for x in (0, vao):
        m.nova_barra((x, 0, 0), (x, 0, L))
        m.ponto(m.ponto_em((x, 0, 0))).vinculo = mo.ENGASTE
        m.cargas_ponto.append(mo.CargaPonto("Q", m.ponto_em((x, 0, L)), (vento / 2, 0, -P, 0, 0, 0)))
    v = m.nova_barra((0, 0, L), (vao, 0, L))
    v.rotula_i = v.rotula_j = True
    m.cargas_barra = [mo.CargaBarra("Q", v.id, (0, 0, -q))]
    r = an.calcular(m)
    kl = L * math.sqrt((P + q * vao / 2) / EI)
    u = np.abs(r.deslocamentos("C")).max(axis=0)
    assert u[2] > 3 * u[0]
    assert r.amplificacao["C"] == pytest.approx(3 * (math.tan(kl) - kl) / kl ** 3, rel=0.01)


def test_ampliacao_na_beira_da_carga_critica():
    """Balanço a 0,99 da carga crítica: a ampliação 3·(tg(kL) − kL)/(kL)³ passa de 100."""
    L = 5.0
    m = _com_p_delta(_modelo(mo.PLANO))
    b = m.nova_barra((0, 0, 0), (0, 0, L))
    m.ponto(b.i).vinculo = mo.ENGASTE
    P = 0.99 * math.pi ** 2 * EI / 4 / L ** 2
    m.cargas_ponto = [mo.CargaPonto("Q", b.j, (1.0, 0, -P, 0, 0, 0))]
    kl = L * math.sqrt(P / EI)
    exata = 3 * (math.tan(kl) - kl) / kl ** 3
    assert exata > 95 and an.calcular(m).amplificacao["C"] == pytest.approx(exata, rel=0.02)


def test_combinacao_nova_pede_novo_calculo():
    m = _com_p_delta(_modelo(mo.PLANO))
    m.nova_barra((0, 0, 0), (0, 0, 3))
    m.ponto(1).vinculo = mo.ENGASTE
    m.cargas_ponto = [mo.CargaPonto("Q", 2, (1, 0, -10, 0, 0, 0))]
    r = an.calcular(m)
    m.combinacoes.append(mo.Combinacao("D", mo.ELU, {"Q": 3.0}))
    with pytest.raises(mo.ModeloInvalido, match="calcule de novo"):
        r.deslocamentos("D")


# ---------------------------------------------------------------------------------------------- modos de vibração
G = 9.80665


@pytest.mark.parametrize("apoio", ("biapoiada", "balanço"))
def test_frequencias_de_viga(apoio):
    """Viga de massa m por metro: ω = (βL)²·√(EI/(m·L⁴)), com βL = π, 2π, 3π na biapoiada e 1,8751, 4,6941, 7,8548 no balanço
    (Clough e Penzien, 2.ª ed., 18-3). Massa do peso próprio: 25 kN/m³ · 0,1 m²/g."""
    L = 6.0
    m = _modelo(mo.PLANO, cortante_barras=False)
    m.casos = [mo.Caso("PP", mo.PERMANENTE, 1.0), mo.Caso("Q", mo.VARIAVEL)]
    m.nova_barra((0, 0, 0), (L, 0, 0))
    if apoio == "balanço":
        m.ponto(1).vinculo, bl = mo.ENGASTE, (1.875104, 4.694091, 7.854757)
    else:
        m.ponto(1).vinculo, m.ponto(2).vinculo = (True, True, True, False, False, False), SO_Z
        bl = (math.pi, 2 * math.pi, 3 * math.pi)
    m.malha.divisoes_barra = 40
    r = md.calcular(m, 8)
    livro = [b * b * math.sqrt(EI / (2.5 / G * L ** 4)) / (2 * math.pi) for b in bl]
    flexao = r.frequencias[r.participacao[:, 0] < 1e-9][:3]
    assert flexao == pytest.approx(livro, rel=3e-3)
    if apoio == "balanço":                      # 61,3 %, 18,8 % e 6,5 % da massa (Chopra, 16.4: h = 0,613·m·L, …)
        # a participação é sobre a massa que se move; a do meio trecho do engaste fica de fora
        total = 2.5 / G * L
        assert r.massa[2] == pytest.approx(total * (1 - 1 / 80))
        assert r.participacao[r.participacao[:, 0] < 1e-9][:3, 2] * r.massa[2] / total == pytest.approx([0.613, 0.188, 0.065], abs=0.003)


def test_dois_graus_de_liberdade():
    """Cadeia de duas molas k e duas massas M: ω² = (3 ∓ √5)/2 · k/M; participações 94,7 % e 5,3 % (Chopra, cap. 12 e 13, prédio de dois
    andares iguais)."""
    m = _modelo(mo.PLANO)
    m.casos = [mo.Caso("Massa"), mo.Caso("Q", mo.VARIAVEL)]
    m.nova_barra((0, 0, 0), (0, 0, 3))
    m.nova_barra((0, 0, 3), (0, 0, 6))
    m.ponto(1).vinculo = mo.ENGASTE
    for p in (2, 3):
        m.ponto(p).vinculo = (True, False, False, False, True, False)
        m.cargas_ponto.append(mo.CargaPonto("Massa", p, (0, 0, -100.0, 0, 0, 0)))
    r = md.calcular(m)
    k = 3e7 * 0.1 / 3
    assert (2 * math.pi * r.frequencias) ** 2 == pytest.approx([(3 - math.sqrt(5)) / 2 * k / (100 / G), (3 + math.sqrt(5)) / 2 * k / (100 / G)])
    assert r.participacao[:, 2] == pytest.approx([0.9472, 0.0528], abs=1e-4)
    assert r.massa[2] == pytest.approx(200 / G)
    assert r.u[r.malha.no_do_ponto[2], 2, 0] == pytest.approx((math.sqrt(5) - 1) / 2) and r.u[r.malha.no_do_ponto[3], 2, 0] == 1


def test_frequencias_de_placa():
    """Placa quadrada apoiada: ω = π²·(i² + j²)/a²·√(D/(ρ·t)) (Timoshenko, *Vibration Problems in Engineering*, 3.ª ed., art. 68). O
    par (1, 2) e (2, 1) tem a mesma frequência. São 841 GL com massa: o caminho esparso."""
    a, t = 4.0, 0.1
    m = _modelo(mo.PLACA, nu_=0.3, t=t)
    m.casos = [mo.Caso("PP", mo.PERMANENTE, 1.0)]
    m.nova_area([(0, 0, 0), (a, 0, 0), (a, a, 0), (0, a, 0)])
    m.vinculos_linha = [mo.VinculoLinha(i, j, SO_Z) for i, j in ((1, 2), (2, 3), (3, 4), (4, 1))]
    m.malha.tamanho = a / 30
    r = md.calcular(m, 4)
    c = math.pi / 2 / a ** 2 * math.sqrt(3e7 * t ** 3 / 12 / 0.91 / (25 / G * t))
    assert r.frequencias == pytest.approx([2 * c, 5 * c, 5 * c, 8 * c], rel=5e-3)
    assert r.participacao[0, 2] * r.massa[2] == pytest.approx((8 / math.pi ** 2) ** 2 * 25 / G * t * a * a, rel=0.005)
    m.malha.tamanho = a / 20                                   # 361 GL com massa: o caminho denso
    assert md.calcular(m, 4).frequencias == pytest.approx(r.frequencias, rel=0.01)


def test_recusas_dos_modos():
    m = _modelo(mo.PLANO)
    m.nova_barra((0, 0, 0), (0, 0, 3))
    m.ponto(1).vinculo = mo.ENGASTE
    with pytest.raises(mo.ModeloInvalido, match="não há carga vertical"):
        md.calcular(m)
    m.cargas_ponto = [mo.CargaPonto("Q", 2, (0, 0, 5.0, 0, 0, 0))]
    with pytest.raises(mo.ModeloInvalido, match="para cima"):
        md.calcular(m)
    m.massa = {"X": 1.0}
    with pytest.raises(mo.ModeloInvalido, match="não existe"):
        md.calcular(m)
