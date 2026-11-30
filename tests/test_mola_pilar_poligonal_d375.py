"""D-375: molas G7 (grelha) e trecho P1 (pórtico) do pilar poligonal sem regra medida (L, U girado, viga inclinada num
pilar que não é retângulo) pelo retângulo Capo × Lapo das cordas do pilar no apoio, a ideia das regras medidas no
GREFOR.LST do TQS (D-794: círculo pela corda e pela largura; retângulo com viga inclinada pelas cordas).

Conta à mão (geometria do próprio teste; C30 granito: Ecs = αi·Eci, αi = 0,8 + 0,2·30/80, Eci = 5600·√30, NBR 6118:2023
8.2.8):
- P1 em L, abas 0,50 × 0,20 (em X, embaixo) e 0,40 × 0,20 (em Y, à esquerda), canto 1: o contorno é
  (−0,25; −0,20) (0,25; −0,20) (0,25; 0) (−0,05; 0) (−0,05; 0,20) (−0,25; 0,20), área 0,5·0,2 + 0,2·0,2 = 0,14 m²,
  centroide (−0,0429; −0,0429).
- V1 (em X, y = 0): a reta y = 0 fica dentro do pilar (com a borda) de x = −0,25 a 0,25: Capo = 0,50; meio em x = 0;
  a perpendicular x = 0 corta de y = −0,20 a 0: Lapo = 0,20 (a aba de baixo).
- V3 (em Y, x = 0): x = 0 corta de y = −0,20 a 0: Capo = 0,20; meio em y = −0,10; y = −0,10 corta de x = −0,25 a
  0,25: Lapo = 0,50.
- Lance de baixo 3,00 m, nenhum acima (Σ = 1/3); REDMOL 4, LEPMOL 1, bw = 0,20.
  V1: giro em torno de X 4·E·(0,50·0,20³/12)/3/4; flexão (em torno de Y) 4·E·mín(0,20; 0,20)·0,50³/12/3/4;
  V3: giro em torno de Y 4·E·(0,20·0,50³/12)/3/4; flexão (em torno de X) 4·E·mín(0,20; 0,50)·0,20³/12/3/4; Z = E·0,14/3.
- P1 do pórtico (D-188; LEPMOV 1,5, REDMOL 1, E_pórtico/E_grelha 1,1): I = 0,75·Leqv·Capo³/12·Σ/REDMOL/1,1;
  V1: Leqv = mín(0,30; 0,20) = 0,20, Capo = 0,50; V3: Leqv = mín(0,30; 0,50) = 0,30, Capo = 0,20.
"""
import math

import pytest

from estructo.analitico import cargas, grelha, portico
from estructo.analitico.solver import snapshot as ss
from estructo.modelo import Criterio
from estructo.modelo import elementos as el
from test_grelha_pavimento import _caso, _gerar
from test_mola_g7_s2b2b4 import ECS, _molas, _vinculo

pytestmark = pytest.mark.usefixtures("vigas_sem_trecho_rigido")    # D-1078: barra da viga no nó do pilar

L_POLIGONO = [(-0.25, -0.20), (0.25, -0.20), (0.25, 0.0), (-0.05, 0.0), (-0.05, 0.20), (-0.25, 0.20)]


def _carga_z(s, caso):
    """Σ das cargas verticais do caso (kN): uniformes no trecho (ou no trecho deformável inteiro), concentradas e nodais;
    o equilíbrio global pede Σ reações em Z = −Σ cargas em Z."""
    offsets = {o.id: o for o in s.offsets}
    barras = {b.id: b for b in s.barras}
    total = 0.0
    for c in s.cargas:
        if c.caso == caso:
            comp = (c.trecho[1] - c.trecho[0]) if c.trecho else ss._comprimento(s, barras[c.barra_id], offsets)
            total += c.q[2] * comp
    total += sum(c.forca[2] for c in s.cargas_concentradas if c.caso == caso)
    total += sum(c.forca[2] for c in s.cargas_nodais if c.caso == caso)
    return total


def _com_l(proj_ed_cob_laje):
    proj, ed, cob, laje = proj_ed_cob_laje
    p1 = ed.pilares[0]
    p1.forma = "Em L"
    for lc in p1.lances:
        el.definir_abas(p1, lc, [(0.50, 0.20), (0.40, 0.20)])
    return proj, ed, cob, laje


def test_cordas_no_apoio_da_l_conta_a_mao():
    assert grelha.cordas_no_apoio(L_POLIGONO, (-0.0429, 0.0), (1.0, 0.0)) == pytest.approx((0.50, 0.20))
    assert grelha.cordas_no_apoio(L_POLIGONO, (0.0, -0.0429), (0.0, 1.0)) == pytest.approx((0.20, 0.50))
    # a aba de cima (x de −0,25 a −0,05) pela reta x = −0,15: Capo 0,40 (y de −0,20 a 0,20), Lapo pelo meio (y = 0) 0,50
    assert grelha.cordas_no_apoio(L_POLIGONO, (-0.15, 0.10), (0.0, 1.0)) == pytest.approx((0.40, 0.50))
    assert grelha.cordas_no_apoio(L_POLIGONO, (0.0, 0.30), (1.0, 0.0)) is None      # reta fora do pilar


def test_g7_pilar_em_l_conta_a_mao():
    proj, ed, cob, _laje = _com_l(_caso(plastifica=False))
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    assert not any(d.codigo == "K3-G7-ASSIMETRICO" for d in s.diagnosticos)
    assert any(d.codigo == "K3-G7-CORDAS" for d in s.diagnosticos)
    L, bw = 3.0, 0.20
    k1 = _molas(s, _vinculo(s, 0.0, 0.0, True))
    assert k1[("RX", "RX")] == pytest.approx(4 * ECS * (0.50 * 0.20 ** 3 / 12) / L / 4, rel=1e-9)
    assert k1[("RY", "RY")] == pytest.approx(4 * ECS * min(bw, 0.20) * 0.50 ** 3 / 12 / L / 4, rel=1e-9)
    assert k1[("UZ", "UZ")] == pytest.approx(ECS * 0.14 / L, rel=1e-9)
    k3 = _molas(s, _vinculo(s, 0.0, 0.0, False))
    assert k3[("RY", "RY")] == pytest.approx(4 * ECS * (0.20 * 0.50 ** 3 / 12) / L / 4, rel=1e-9)
    assert k3[("RX", "RX")] == pytest.approx(4 * ECS * min(bw, 0.50) * 0.20 ** 3 / 12 / L / 4, rel=1e-9)
    # a mola da lâmina é menor que a do pilar inteiro (lado da segurança dos vãos): I da L em torno de y = cy
    cy = -0.3 / 7
    i_l = 0.5 * 0.2 ** 3 / 12 + 0.1 * (-0.1 - cy) ** 2 + 0.2 * 0.2 ** 3 / 12 + 0.04 * (0.1 - cy) ** 2
    assert k1[("RX", "RX")] < 4 * ECS * i_l / L / 4


def test_grelha_com_pilar_em_l_resolve_com_equilibrio():
    """Sem o bloqueio S2-MOLA-REGRA: Σ reações em Z = −Σ cargas do caso (equilíbrio global) e cada apoio segue
    R = −k·u em Z."""
    proj, ed, cob, _laje = _com_l(_caso(plastifica=False))
    g = cargas.carregar_grelha(proj, ed, _gerar(proj, ed, cob), cob.id)
    assert not any(d.codigo == "S2-MOLA-REGRA" for d in ss.capacidades(g, "PP")[0])
    r = ss.resolver_snapshot(g, "PP")
    assert _carga_z(g, "PP") < 0.0
    assert sum(v[2] for v in r.reacoes.values()) == pytest.approx(-_carga_z(g, "PP"), rel=1e-9)
    for v in g.vinculos:
        kz = _molas(g, v)[("UZ", "UZ")]
        assert r.reacoes[v.no][2] == pytest.approx(-kz * r.deslocamentos[v.no][2], rel=1e-9)


def test_viga_inclinada_no_pilar_em_l_tem_regra():
    """A viga a 32° chegando à L (antes K3-G7-INCLINADA e bloqueio) ganha a mola pelas cordas; Z = E·A/L do pilar
    inteiro e a matriz de giros é a do retângulo Capo × Lapo girado (traço = k_t + k_n, determinante = k_t·k_n)."""
    proj, ed, cob, _laje = _com_l(_caso(plastifica=False, vigas=()))
    cob.lajes.clear()
    cob.vigas.append(el.Viga("VD", b=0.20, h=0.50, pontos=[(0.0, 0.0), (4.0, 2.5)]))
    s = _gerar(proj, ed, cob)
    assert not any(d.codigo == "K3-G7-INCLINADA" for d in s.diagnosticos if ed.pilares[0].id == d.elemento_id)
    v = next(v for v in s.vinculos if v.origem[0].elemento_id == ed.pilares[0].id)
    k = _molas(s, v)
    assert k[("UZ", "UZ")] == pytest.approx(ECS * 0.14 / 3.0, rel=1e-9)
    # conta à mão: a reta y = 0,625·x (pelo canto do P1) entra pela face x = −0,25 (y = −0,15625) e sai no canto
    # (0; 0) da aba de baixo: Capo = 0,25·√(1 + 0,625²) = 0,29481. Meio M = (−0,125; −0,078125); a perpendicular
    # n = (−sen θ; cos θ), sen θ = 0,625/√(1,390625), corta o fundo y = −0,20 em μ = −0,121875/cos θ e a face x = −0,25
    # em μ = 0,125/sen θ (y = 0,1219, dentro da aba vertical): Lapo = 0,121875/cos θ + 0,125/sen θ
    raiz = math.sqrt(1 + 0.625 ** 2)
    cos_t, sen_t = 1 / raiz, 0.625 / raiz
    capo = 0.25 * raiz
    lapo = 0.121875 / cos_t + 0.125 / sen_t
    assert capo == pytest.approx(0.29481, abs=1e-5) and lapo == pytest.approx(0.37958, abs=1e-5)
    k_t = 4 * ECS * capo * lapo ** 3 / 12 / 3.0 / 4      # (abaixo do I da L inteira em torno da viga)
    k_n = 4 * ECS * min(0.20, lapo) * capo ** 3 / 12 / 3.0 / 4
    assert k[("RX", "RX")] + k[("RY", "RY")] == pytest.approx(k_t + k_n, rel=1e-9)
    assert k[("RX", "RX")] * k[("RY", "RY")] - k[("RX", "RY")] ** 2 == pytest.approx(k_t * k_n, rel=1e-9)
    g = cargas.carregar_grelha(proj, ed, s, cob.id)
    assert not any(d.codigo == "S2-MOLA-REGRA" for d in ss.capacidades(g, "PP")[0])


def _giros(k):
    """Traço e determinante do bloco de giros (invariantes ao girar o conjunto em planta) e a mola em Z."""
    rx, ry, rxy = k[("RX", "RX")], k[("RY", "RY")], k.get(("RX", "RY"), 0.0)
    return rx + ry, rx * ry - rxy ** 2, k[("UZ", "UZ")]


def test_pilar_em_t_girado_com_a_viga_no_eixo_mantem_a_mola():
    """Revisão do S.3h: a T (mesa 0,60 × 0,20, alma 0,80 de altura total e 0,20) com a viga ao longo da mesa tem a mesma
    mola girada ou não (as cordas não dependem do giro). Pelas cordas, Capo 0,60 × Lapo 0,80 daria 0,60·0,80³/12 =
    0,0256 m⁴, 1,9 vez o I da T inteira em torno da viga: o giro fica limitado ao pilar inteiro."""
    def molas(angulo, fim):
        proj, ed, cob, _laje = _caso(plastifica=False, vigas=())
        cob.lajes.clear()
        p1 = ed.pilares[0]
        p1.forma, p1.angulo = "Em T", angulo
        for lc in p1.lances:
            el.definir_abas(p1, lc, [(0.60, 0.20), (0.80, 0.20)])
        cob.vigas.append(el.Viga("VD", b=0.20, h=0.50, pontos=[(0.0, 0.0), fim]))
        s = _gerar(proj, ed, cob)
        assert any(d.codigo == "K3-G7-CORDAS" and d.elemento_id == p1.id for d in s.diagnosticos)
        v = next(v for v in s.vinculos if v.origem[0].elemento_id == p1.id)
        return _giros(_molas(s, v))
    reto = molas(0.0, (4.0, 0.0))
    girado = molas(math.atan2(2.5, 4.0), (4.0, 2.5))
    assert girado == pytest.approx(reto, rel=1e-6)


def test_pilar_em_u_pela_alma_como_o_tqs():
    """Conferência no TQS V26 (29/11/2026, EST-TESTE-VALIDACAO, GREFOR.LST): na U com a viga no eixo de simetria, ao
    longo da alma, o TQS grava Lapo = 0,15 (a espessura da alma, não a altura da U) e KRX/KRY = Capo·Lapo³/(Leqv·Capo³).
    Conta à mão na U 0,60 × 0,40 com abas de 0,15 no P1, viga pelo meio da alma (faixa de 0,15 numa ponta da caixa em
    y): Capo = 0,60 (a alma inteira) e Lapo = 0,15; giro 4·E·(0,60·0,15³/12)/3/4 e flexão 4·E·mín(0,20; 0,15)·0,60³/12/3/4."""
    proj, ed, cob, _laje = _caso(plastifica=False, vigas=())
    cob.lajes.clear()
    p1 = ed.pilares[0]
    p1.forma = "Em U"
    for lc in p1.lances:
        el.definir_abas(p1, lc, [(0.60, 0.15), (0.40, 0.15), (0.40, 0.15)])
    from estructo.geometria.solidos import contorno_do_pilar
    poli = list(contorno_do_pilar(p1, p1.lances[0]))
    ys = sorted({round(y, 9) for _x, y in poli})
    # a alma é a faixa de 0,15 numa das pontas em y; o meio dela
    y_alma = (ys[0] + ys[1]) / 2 if abs(ys[1] - ys[0] - 0.15) < 1e-9 else (ys[-1] + ys[-2]) / 2
    assert grelha.cordas_no_apoio(poli, (0.0, y_alma), (1.0, 0.0)) == pytest.approx((0.60, 0.15))
    ed.pilares[1].y = y_alma                         # P2 alinhado com a alma
    cob.vigas.append(el.Viga("VA", b=0.20, h=0.50, pontos=[(0.0, y_alma), (4.0, y_alma)]))
    s = _gerar(proj, ed, cob)
    v = next(v for v in s.vinculos if v.origem[0].elemento_id == p1.id)
    k = _molas(s, v)
    assert k[("RX", "RX")] == pytest.approx(4 * ECS * (0.60 * 0.15 ** 3 / 12) / 3.0 / 4, rel=1e-9)
    assert k[("RY", "RY")] == pytest.approx(4 * ECS * min(0.20, 0.15) * 0.60 ** 3 / 12 / 3.0 / 4, rel=1e-9)
    assert k[("RX", "RX")] / k[("RY", "RY")] == pytest.approx(0.60 * 0.15 ** 3 / (0.15 * 0.60 ** 3), rel=1e-9)


def test_eixo_fora_do_pilar_em_l_bloqueia():
    """O eixo da viga não corta a L (viga em y = 0,21, encostada pela largura na aba vertical, que vai até y = 0,20):
    sem cordas, a mola fica sem fórmula, com aviso, e o solver bloqueia."""
    proj, ed, cob, _laje = _com_l(_caso(plastifica=False, vigas=()))
    cob.lajes.clear()
    cob.vigas.append(el.Viga("VD", b=0.20, h=0.50, pontos=[(-0.15, 0.21), (4.0, 0.21)]))
    s = _gerar(proj, ed, cob)
    assert any(d.codigo == "K3-G7-POLIGONAL-FORA" for d in s.diagnosticos)
    g = cargas.carregar_grelha(proj, ed, s, cob.id)
    assert any(d.codigo == "S2-MOLA-REGRA" for d in ss.capacidades(g, "PP")[0])


def _portico_l():
    proj, ed, _cob, _laje = _com_l(_caso(plastifica=False))
    proj.criterios.append(Criterio("portico_secao_t", 0.0, "edifício", ed.id))
    return proj, ed, cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))


def test_p1_pilar_em_l_conta_a_mao_e_resolve():
    _proj, ed, p = _portico_l()
    assert not any(d.codigo == "K2-P1-SEM-FORMULA" for d in p.diagnosticos)
    assert any(d.codigo == "K2-P1-CORDAS" for d in p.diagnosticos)
    p1 = ed.pilares[0].id
    no_p1 = {n.id for n in p.nos if any(o.elemento_id == p1 for o in n.origem)}
    inercias = set()
    for b in p.barras:
        if b.origem[0].motivo != "trecho_viga":
            continue
        for m, no in ((b.mola_i, b.no_i), (b.mola_j, b.no_j)):
            if no in no_p1:
                inercias.add(round(m.inercia, 12))
    esperado = {round(0.75 * 0.20 * 0.50 ** 3 / 12 / 3.0 / 1.0 / 1.1, 12),     # V1, em X
                round(0.75 * 0.30 * 0.20 ** 3 / 12 / 3.0 / 1.0 / 1.1, 12)}     # V3, em Y
    assert inercias == esperado
    assert not any(e.codigo == "S2-MOLA-LIGACAO" for e in ss.capacidades(p, "PP")[0])
    r = ss.resolver_snapshot(p, "PP")
    # equilíbrio global; o peso dos pilares (3 de 0,20 × 0,20 e a L de 0,14 m², 3,00 m, 25 kN/m³) está nas cargas
    assert _carga_z(p, "PP") < -25.0 * 3.0 * (3 * 0.04 + 0.14)
    assert sum(v[2] for v in r.reacoes.values()) == pytest.approx(-_carga_z(p, "PP"), rel=1e-6)


@pytest.mark.parametrize("angulo_u", [0.0, 30.0])
def test_global_com_pilares_em_l_e_em_u_processa(angulo_u):
    """O bloqueio relatado na ponte TQS (EST-TESTE-VALIDACAO, 29/11/2026): pilares em L e em U faziam o global parar em
    S2-MOLA-LIGACAO (pórtico) e S2-MOLA-REGRA (grelhas). Agora pórtico, grelhas, vigas e pilares terminam sem erro, com
    a U também girada (viga a 30° dos lados dela)."""
    from test_fatia_pilar_2 import caso

    from estructo import execucao_global as eg
    proj, ed = caso()
    p_l, p_u = ed.pilares[0], ed.pilares[1]
    el.definir_forma(p_l, "Em L")
    el.definir_forma(p_u, "Em U")
    p_u.angulo = math.radians(angulo_u)
    r = eg.executar(proj, ed, ("formas", "grelhas", "portico", "vigas", "pilares"))
    assert r.ok, (r.erros, r.erros_vigas)
    assert {p_l.id, p_u.id} <= set(r.pilares.pilares)


def test_cordas_reproduzem_o_capo_e_o_lapo_do_tqs():
    """Conferência no TQS V26 (29/11/2026): a primeira rodada L/U levou ao TQS polígonos sem o último vértice (a ponte
    não fechava o Polygon), um pentágono no lugar da L e um heptágono no lugar da U. O GREFOR.LST listou, por apoio,
    Capo × Lapo = 0,372 × 0,15 (L, viga em X), 0,20 × 0,362 (L, viga em Y), 0,572 × 0,15 e 0,15 × 0,572 (U). As cordas
    nesses mesmos polígonos (geometria refeita aqui, em m) dão os mesmos valores à mão:
    - pentágono (−0,075; −0,075) (0,325; −0,075) (0,325; 0,075) (0,075; 0,075) (0,075; 0,325), fechado pela diagonal
      até o primeiro: em y = 0 a diagonal está em x = −0,075 + 0,15·(0,075/0,40) = −0,046875, Capo = 0,371875, e a
      perpendicular pelo meio vai de −0,075 a 0,075; em x = 0, de −0,075 à diagonal em y = 0,125, Capo = 0,20, e em
      y = 0,025 vai da diagonal (x = −0,0375) a 0,325, Lapo = 0,3625;
    - heptágono da U sem (20,30; −0,325): em y = 0 de 19,70 à diagonal em x = 20,15 + 0,15·(0,325/0,40) = 20,271875
      (Capo 0,571875), alma de 0,15; em x = 20,0 a alma (0,15) e, pelo meio, de novo 0,571875."""
    l5 = [(-0.075, -0.075), (0.325, -0.075), (0.325, 0.075), (0.075, 0.075), (0.075, 0.325)]
    assert grelha.cordas_no_apoio(l5, (0.175, 0.0), (1.0, 0.0)) == pytest.approx((0.371875, 0.15))
    assert grelha.cordas_no_apoio(l5, (0.0, 0.025), (0.0, 1.0)) == pytest.approx((0.20, 0.3625))
    u7 = [(20.30, 0.075), (19.70, 0.075), (19.70, -0.325), (19.85, -0.325), (19.85, -0.075), (20.15, -0.075),
          (20.15, -0.325)]
    assert grelha.cordas_no_apoio(u7, (19.85, 0.0), (1.0, 0.0)) == pytest.approx((0.571875, 0.15))
    assert grelha.cordas_no_apoio(u7, (20.0, 0.0), (0.0, 1.0)) == pytest.approx((0.15, 0.571875))
    # pilar-parede em L 100 × 100 com abas de 20 (EST-TESTE-EXTREMOS-L): o GREFOR.LST dá Capo 1,00 × Lapo 0,20 nas duas
    # vigas; à mão, a reta y = 0 vai de x = −0,10 a 0,90 e a perpendicular pelo meio (x = 0,40) de y = −0,10 a 0,10
    l100 = [(-0.10, -0.10), (0.90, -0.10), (0.90, 0.10), (0.10, 0.10), (0.10, 0.90), (-0.10, 0.90)]
    assert grelha.cordas_no_apoio(l100, (0.2222, 0.0), (1.0, 0.0)) == pytest.approx((1.00, 0.20))
    assert grelha.cordas_no_apoio(l100, (0.0, 0.2222), (0.0, 1.0)) == pytest.approx((1.00, 0.20))
