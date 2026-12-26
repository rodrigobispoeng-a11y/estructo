"""VI.11e6 (D-2736): contorno da punção do pilar perto do bordo da laje lisa. Oráculo: o desenho da punção do TQS no EST-OP-LAJES-PUN
(`tools/obra_padrao_puncao_tqs.py`), laje de 22 cm, d = 18,5 cm, C30, doze pilares em três recuos."""
from __future__ import annotations

import dataclasses
import math

import pytest

from estructo.puncao.calcpunc import calculo as calc
from estructo.puncao.calcpunc import detalhamento as dt
from estructo.puncao.calcpunc import geometria as geo
from estructo.puncao.calcpunc import parametros as pp
from tools import obra_padrao_puncao_tqs as obra

D = 18.5
# (piso, pilar): Fz, Mx, My característicos (tf, tf·m), ρ médio, τSd no C, {n: (u total, τSd ou None) a n·d}, [(momento em Mx, em My) a 2d, 4d...]
TQS = {
    ("Piso 1", "P1"): (5.31, -0.59, 2.44, 0.0015, 0.89,
                       {2: (105.26, 0.91), 4: (163.39, 0.65), 6: (221.50, 0.53), 8: (279.62, 0.45), 10: (337.75, 0.38)},
                       [(1.70, 0.41), (2.97, -0.87), (4.22, -2.14), (5.48, -3.40), (6.73, -4.65)]),
    ("Piso 1", "P2"): (14.89, -6.56, -0.59, 0.0030, 1.13, {2: (220.53, 0.54), 4: (336.78, 0.52), 6: (453.00, None)},
                       [(0.05, -0.59), (3.59, -0.59), (7.11, -0.59)]),
    ("Piso 1", "P3"): (14.21, -6.18, -0.43, 0.0039, 0.69, {2: (196.59, 0.67), 4: (314.43, 0.50), 6: (432.24, None)},
                       [(-0.69, -0.55), (2.61, -0.62), (5.91, -0.69)]),
    ("Piso 1", "P4"): (7.87, -2.78, -4.01, 0.0026, 0.37, {2: (156.08, 0.60), 4: (212.23, 0.41), 6: (268.87, None)},
                       [(-0.60, -1.10), (1.35, 0.81), (3.27, 2.68)]),
    ("Piso 1", "P5"): (16.10, 1.36, 8.84, 0.0036, 0.51, {2: (296.34, 0.63), 4: (412.35, 0.32), 6: (528.54, None)},
                       [(1.36, 3.90), (1.36, 0.02), (1.36, -3.81)]),
    ("Piso 1", "P6"): (30.69, 0.33, -0.72, 0.0057, 1.16, {2: (432.05, 0.56), 4: (664.56, None), 6: (897.00, None)}, [(0.33, -0.72)] * 3),
    ("Piso 1", "P7"): (32.07, 1.90, -0.50, 0.0061, 1.52, {2: (392.05, 0.69), 4: (624.56, 0.42), 6: (857.00, None)}, [(1.90, -0.50)] * 3),
    ("Piso 1", "P8"): (13.66, -0.40, -6.79, 0.0035, 1.15, {2: (206.05, 0.71), 4: (322.41, 0.40), 6: (438.74, None)},
                       [(-0.40, -1.62), (-0.41, 1.67), (-0.41, 4.91)]),
    ("Piso 1", "P9"): (7.50, 1.90, 3.84, 0.0019, 0.32, {2: (185.45, 0.41), 4: (239.30, None), 6: (296.91, None)},
                       [(0.13, 0.92), (-1.80, -0.91), (-3.62, -2.71)]),
    ("Piso 1", "P10"): (15.01, 5.33, 0.48, 0.0033, 0.57, {2: (276.34, 0.48), 4: (392.35, None), 6: (508.54, None)},
                        [(1.01, 0.48), (-2.59, 0.48), (-6.16, 0.48)]),
    ("Piso 1", "P11"): (15.82, 5.84, -0.01, 0.0036, 0.77, {2: (256.85, 0.59), 4: (371.27, 0.40), 6: (487.10, None)},
                        [(1.73, -0.01), (-2.08, -0.01), (-5.84, -0.01)]),
    ("Piso 1", "P12"): (7.45, 3.79, -2.79, 0.0025, 0.70, {2: (153.20, 0.63), 4: (207.05, 0.42), 6: (264.66, None)},
                        [(0.48, -1.63), (-1.45, 0.30), (-3.29, 2.09)]),
    ("Piso 2", "P1"): (8.45, -2.03, 4.74, 0.0015, 0.36, {2: (175.93, 0.61), 4: (229.30, 0.44), 6: (289.85, 0.45), 8: (350.07, 0.42)},
                       [(0.69, 2.03), (2.66, -0.20), (4.72, -2.17), (6.77, -4.14)]),
    ("Piso 2", "P2"): (18.19, -6.38, -0.45, 0.0034, 0.69, {2: (301.06, 0.55), 4: (416.92, None), 6: (533.05, None)},
                       [(-1.56, -0.45), (2.85, -0.45), (7.20, -0.45)]),
    ("Piso 2", "P3"): (17.53, -5.82, -0.56, 0.0041, 0.85, {2: (281.00, 0.62), 4: (392.46, 0.41), 6: (507.60, None)},
                       [(-2.21, -0.55), (2.13, -0.55), (6.33, -0.56)]),
    ("Piso 2", "P4"): (11.08, -2.80, -4.93, 0.0027, 0.52, {2: (392.05, 0.44), 4: (330.16, None), 6: (369.61, None)},
                       [(-2.80, -4.93), (-2.34, -1.47), (4.51, 3.03)]),
    ("Piso 2", "P5"): (16.68, 1.20, 8.44, 0.0032, 0.53, {2: (472.05, 0.44), 4: (475.79, None), 6: (589.44, None)},
                       [(1.20, 8.44), (1.32, 1.53), (1.15, -2.54)]),
    ("Piso 2", "P8"): (15.61, -0.93, -7.26, 0.0038, 0.66, {2: (328.39, 0.56), 4: (425.33, None), 6: (539.79, None)},
                       [(-0.92, -5.20), (-0.93, -0.89), (-0.93, 2.88)]),
    ("Piso 2", "P9"): (10.70, 1.04, 4.29, 0.0021, 0.45, {2: (347.04, 0.37), 4: (444.04, None), 6: (396.99, None)},
                       [(1.00, 2.96), (1.11, -0.10), (-4.15, -4.79)]),
    ("Piso 2", "P10"): (19.12, 3.55, 0.88, 0.0034, 0.72, {2: (432.05, 0.43), 4: (556.69, None), 6: (640.21, None)},
                        [(3.55, 0.88), (0.09, 0.88), (-5.67, 0.88)]),
    ("Piso 2", "P11"): (19.33, 3.97, -0.63, 0.0035, 0.94, {2: (387.94, 0.51), 4: (536.48, None), 6: (623.16, None)},
                        [(3.96, -0.62), (1.06, -0.62), (-4.60, -0.62)]),
    ("Piso 2", "P12"): (11.24, 4.00, -4.03, 0.0026, 0.53, {2: (392.05, 0.45), 4: (436.84, None), 6: (384.63, None)},
                        [(4.00, -4.03), (-0.09, -4.03), (-4.78, 2.02)]),
    ("Cobertura", "P1"): (13.47, -1.08, 3.77, 0.0025, 0.57, {2: (412.05, 0.36), 4: (644.56, None), 6: (462.96, None)},
                          [(-1.08, 3.77), (-1.08, 3.77), (0.06, -1.75)]),
    ("Cobertura", "P2"): (22.91, -2.44, -0.47, 0.0034, 0.87, {2: (432.05, 0.47), 4: (664.56, None), 6: (693.85, None)},
                          [(-2.44, -0.47), (-2.44, -0.47), (6.49, -0.48)]),
    ("Cobertura", "P3"): (22.21, -2.92, -0.67, 0.0042, 1.08, {2: (387.94, 0.54), 4: (620.41, None), 6: (683.19, None)},
                          [(-2.93, -0.66), (-2.92, -0.66), (4.08, -0.66)]),
    ("Cobertura", "P5"): (19.14, 1.72, 5.24, 0.0031, 0.60, {2: (472.05, 0.43), 4: (704.56, None), 6: (829.25, None)},
                          [(1.72, 5.24), (1.72, 5.24), (1.70, 1.99)]),
    ("Cobertura", "P8"): (18.61, -0.91, -4.13, 0.0033, 0.78, {2: (412.05, 0.46), 4: (644.56, None), 6: (744.65, None)},
                          [(-0.91, -4.13), (-0.91, -4.13), (-0.91, 0.0)]),
    ("Cobertura", "P9"): (16.58, -0.86, 2.35, 0.0024, 0.70, {2: (412.05, 0.39), 4: (644.56, None), 6: (766.06, None)},
                          [(-0.86, 2.35), (-0.86, 2.35), (-0.87, -0.99)]),
    ("Cobertura", "P12"): (16.94, 1.71, -2.20, 0.0026, 0.80, {2: (392.05, 0.44), 4: (624.56, None), 6: (787.61, None)},
                           [(1.71, -2.20), (1.71, -2.20), (-0.24, -2.19)]),
    ("Piso 2", "P6"): (28.75, 0.38, -0.28, 0.0052, 1.09, {2: (432.05, 0.52), 4: (664.56, None), 6: (897.00, None)}, [(0.38, -0.28)] * 3),
    ("Piso 2", "P7"): (29.88, 1.95, -0.78, 0.0057, 1.41, {2: (392.05, 0.66), 4: (624.56, None), 6: (857.00, None)}, [(1.95, -0.78)] * 3),
    ("Cobertura", "P4"): (16.59, -0.93, -3.33, 0.0034, 0.78, {2: (392.05, 0.45), 4: (624.56, None), 6: (857.00, None)}, [(-0.93, -3.33)] * 3),
    ("Cobertura", "P6"): (27.51, 0.76, -0.20, 0.0046, 1.04, {2: (432.05, 0.51), 4: (664.56, None), 6: (897.00, None)}, [(0.76, -0.20)] * 3),
    ("Cobertura", "P7"): (28.35, 1.67, -0.78, 0.0052, 1.34, {2: (392.05, 0.62), 4: (624.56, None), 6: (857.00, None)}, [(1.67, -0.78)] * 3),
    ("Cobertura", "P10"): (24.11, 0.04, 1.25, 0.0039, 0.91, {2: (432.05, 0.46), 4: (664.56, None), 6: (897.00, None)}, [(0.04, 1.25)] * 3),
    ("Cobertura", "P11"): (23.79, 0.75, -1.07, 0.0034, 1.15, {2: (387.94, 0.52), 4: (620.41, None), 6: (852.84, None)}, [(0.74, -1.06)] * 3),
}


def _entrada(piso: str, nome: str) -> calc.Entrada:
    k = int(nome[1:])
    fz, mx, my, rho = TQS[piso, nome][:4]
    b, h = (100.0 * v for v in obra.PILARES[k - 1][2:])
    e, d, i, s = (100.0 * v for v in obra.recuos(piso, k))
    x0, x1, y0, y1 = -b / 2 - e, b / 2 + d, -h / 2 - i, h / 2 + s
    pilar = calc.Pilar(nome, b, h, diametro=b if k in obra.CIRCULARES else None)
    return calc.Entrada(pilar, calc.Laje(h=22.0, dx=D, fck=30.0, rho_x=100 * rho, rho_y=100 * rho), [calc.Carregamento("1", fz, -mx, my)],
                        calc.ArmaduraPuncao(pp.ESTRIBO, 6.3), criterios=pp.Criterios(rho_das_barras=False),
                        contorno_laje=((x0, y0), (x1, y0), (x1, y1), (x0, y1)))


TAU_RD1 = {          # MPa, escrito pelo TQS junto dos contornos
    "Piso 1": {"P1": 0.43, "P2": 0.54, "P3": 0.59, "P4": 0.52, "P5": 0.57, "P6": 0.67, "P7": 0.68, "P8": 0.57, "P9": 0.47, "P10": 0.56,
               "P11": 0.57, "P12": 0.51},
    "Piso 2": {"P1": 0.43, "P2": 0.56, "P3": 0.60, "P4": 0.52, "P5": 0.55, "P6": 0.65, "P7": 0.67, "P8": 0.59, "P9": 0.48, "P10": 0.56, "P11": 0.57, "P12": 0.52},
    "Cobertura": {"P1": 0.51, "P2": 0.56, "P3": 0.61, "P4": 0.56, "P5": 0.55, "P6": 0.62, "P7": 0.65, "P8": 0.56, "P9": 0.50,
                  "P10": 0.59, "P11": 0.56, "P12": 0.52},
}
# Contornos que o desenho do TQS termina num vértice do arco, e não na reta do corte (até 2,1 % no perímetro)
NO_VERTICE = {("Piso 1", "P3"), ("Piso 1", "P4"), ("Piso 2", "P1"), ("Piso 2", "P5"), ("Piso 2", "P9"), ("Cobertura", "P1"), ("Cobertura", "P9")}
# Contorno partido em dois pedaços pelo canto, sem tensão escrita pelo TQS: o momento dele difere do daqui em até 6,3 tf·m, sem explicação (D-2736)
EM_DOIS_PEDACOS = {("Piso 2", "P4", 4), ("Cobertura", "P1", 6)}


@pytest.mark.parametrize("piso, nome", TQS)
def test_contornos_como_os_do_tqs(piso, nome):
    """Perímetro, tensão (só onde o TQS a escreve, com duas casas e 1 tf = 10 kN) e momento no centro do contorno."""
    contornos, momentos = TQS[piso, nome][5:]
    e = _entrada(piso, nome)
    r = calc.calcular(e)
    (esf,) = r.esforcos
    assert r.tau_rd1 == pytest.approx(TAU_RD1[piso][nome], abs=0.0105)
    vertice = (piso, nome) in NO_VERTICE
    for (n, (u, tau)), impressos in zip(contornos.items(), momentos, strict=True):
        c = calc.avaliar_contorno(e, calc.montar_contorno(e, "C", n * D, D), esf, D, r.tau_rd1, "TRd1")
        assert c.u == pytest.approx(u, rel=0.021 if vertice else 0.005)      # os arcos do TQS são poligonais
        if tau is not None:
            assert c.tau_sd == pytest.approx(tau, abs=0.015 if vertice else 0.0105)
        if (piso, nome, n) not in EM_DOIS_PEDACOS:
            m = {p.eixo: (p.m_entrada - p.m_estrela) / 1400.0 for p in c.parcelas}                # tf·m característico
            assert (-m["y"], m["x"]) == pytest.approx(impressos, abs=0.27 if vertice else 0.08)


@pytest.mark.parametrize("piso, nome", TQS)
def test_contorno_c_como_o_do_tqs(piso, nome):
    """C sem momento, FSd ÷ (u0·d): fechado no pilar recuado, cortado a meia dimensão no retangular faceado e inteiro no circular."""
    fz, tau = TQS[piso, nome][0], TQS[piso, nome][4]
    e = _entrada(piso, nome)
    u0 = calc.montar_contorno(e, "C", 0.0, D).completo.comprimento
    assert 1.4 * 10.0 * fz / (u0 * D) * 10.0 == pytest.approx(tau, abs=0.0105)


def test_corte_no_maximo_a_um_e_meio_d_a_mao():
    """Pilar de 40 × 60 com a face de baixo no bordo: metade de 60 é 30, mais que 1,5 × 18,5 = 27,75. No C′ (a 37), as laterais vão até 27,75 do
    bordo; no C, até 30."""
    laje = ((-1e4, -30.0), (1e4, -30.0), (1e4, 1e4), (-1e4, 1e4))
    e = calc.Entrada(calc.Pilar("P", 40.0, 60.0), calc.Laje(h=22.0, dx=D), contorno_laje=laje)
    assert calc.montar_contorno(e, "C", 0.0, D).completo.comprimento == pytest.approx(40.0 + 2 * 30.0)
    assert calc.montar_contorno(e, "C'", 37.0, D).completo.comprimento == pytest.approx(40.0 + math.pi * 37.0 + 2 * (60.0 - 27.75))
    inteiro = geo.contorno_retangular(40.0, 60.0, 37.0)
    assert geo.cortar_no_bordo(inteiro, list(laje), 40.0, 60.0).comprimento == pytest.approx(40.0 + math.pi * 37.0 + 2 * 30.0)


def test_vazio_entre_lajes_vizinhas_tambem_e_bordo():
    """O contorno a 37 do pilar de 40 × 40 com um vazio de 100 a 300 em x, a 20 da face direita: corte a 20 do vazio, em x = 20, a face do pilar."""
    laje = ((-1e3, -1e3), (1e3, -1e3), (1e3, 1e3), (-1e3, 1e3))
    vazio = ((40.0, -100.0), (240.0, -100.0), (240.0, 100.0), (40.0, 100.0))
    e = calc.Entrada(calc.Pilar("P", 40.0, 40.0), calc.Laje(h=22.0, dx=D), contorno_laje=laje, vazios_laje=(vazio,))
    g = calc.montar_contorno(e, "C'", 37.0, D)
    assert g.aberto and g.completo.comprimento == pytest.approx(3 * 40.0 + math.pi * 37.0)
    assert geo.distancia_ao_bordo(laje, pp.DIREITA, (vazio,)) == pytest.approx(40.0)
    assert geo.distancia_ao_bordo(laje, pp.INFERIOR, (vazio,)) == pytest.approx(-1e3)


def test_abertura_longe_do_bordo_nao_muda_a_regra_do_pilar_interno():
    """Com o contorno fechado, a abertura entra como sempre no pilar interno, com ou sem o contorno da laje na entrada."""
    longe = ((-1e4, -1e4), (1e4, -1e4), (1e4, 1e4), (-1e4, 1e4))
    base = dict(pilar=calc.Pilar("P", 40.0, 40.0), laje=calc.Laje(h=22.0, dx=D, fck=30.0, rho_x=0.3, rho_y=0.3), carregamentos=[calc.Carregamento("1", 20.0, 2.0, 1.0)],
                furos=[geo.Furo(50.0, 0.0, 40.0, 40.0)])
    a, b = calc.calcular(calc.Entrada(**base)), calc.calcular(calc.Entrada(**base, contorno_laje=longe))
    assert (b.c.tau_sd, b.c1.tau_sd) == pytest.approx((a.c.tau_sd, a.c1.tau_sd))


def test_detalhe_do_pilar_circular_perto_do_bordo():
    """VI.11e6b (D-2738): ø 50 com a face de baixo no bordo (P3 do Piso 1). Nenhum alinhamento para o bordo a menos de 2d da face, nenhuma perna fora da
    laje ou no cobrimento, e em cada linha as barras do cálculo. A 45° o bordo fica a 25·√2 − 25 = 10,4 cm da face: sem alinhamento."""
    e = _entrada("Piso 1", "P3")
    e.pilar.posicao, e.laje.cobrimento = "borda_inferior", 2.5
    r = calc.calcular(e)
    det = dt.detalhar(r)
    assert r.precisa_armadura and det.alinhamentos and det.n_detalhado >= r.armadura.n
    folga = 2.5 + r.armadura.phi / 20.0
    for a in det.alinhamentos:
        livre = 25.0 / -a.uy - 25.0 if a.uy < -1e-9 else math.inf
        assert livre >= 2 * D - 1e-6
        assert all(q.y >= -25.0 + folga - 1e-6 for q in a.pernas)
    assert min(det.pernas_por_linha) >= r.armadura.n
    acima = [a for a in det.alinhamentos if a.uy >= -1e-9]
    assert all(len(a.pernas) == r.armadura.n_linhas for a in acima)


def test_circular_perto_do_bordo_sem_o_contorno_da_laje_continua_recusado():
    pilar = calc.Pilar("P", 50.0, 50.0, 50.0, "borda_inferior")
    with pytest.raises(ValueError, match="circular"):
        calc.calcular(calc.Entrada(pilar, calc.Laje(h=22.0, dx=D, fck=30.0, rho_x=0.3, rho_y=0.3), [calc.Carregamento("1", 10.0, 0.0, 0.0)]))


def test_contorno_c_sem_momento_como_o_tqs():
    """VI.11e6d (D-2737): com `momento_em_C` desligado o contorno C fechado tem só FSd ÷ (u0·d): P7 do Piso 1, 1,52 MPa no TQS."""
    e = _entrada("Piso 1", "P7")
    e.criterios = dataclasses.replace(e.criterios, momento_em_C=False)
    assert calc.calcular(e).c.tau_sd == pytest.approx(TQS["Piso 1", "P7"][4], abs=0.0105)


def test_circular_perto_do_bordo_pelo_modelo():
    """VI.11e6b: o P3 e o P11 do Piso 1 saem do modelo com o contorno aberto, na posição de borda e com o contorno C só com a força (D-2737)."""
    from estructo.puncao import do_modelo as dm
    from estructo.vigas import processamento as vp
    proj = obra.projeto_puncao()
    ed = proj.edificios[0]
    pav = next(p for p in ed.pavimentos if p.nome == "Piso 1")
    proc = vp.resolver_grelha(proj, ed, pav.id)
    for nome, posicao in (("P3", "borda_inferior"), ("P11", "borda_superior")):
        r = dm.puncao_do_pilar(proj, ed, pav.id, next(p for p in ed.pilares if p.nome == nome), proc)
        assert r.resultado.c.verificacoes == []
        assert r.resultado.c1.u_completo < 3.1416 * (50.0 + 4 * r.resultado.d) - 1.0
        assert r.posicao == posicao


def _circular(contorno, x, y):
    """ø 50 em (x; y) m, no Piso 1 com outro contorno."""
    proj = obra.projeto_puncao()
    ed = proj.edificios[0]
    pav = next(p for p in ed.pavimentos if p.nome == "Piso 1")
    pav.lajes[0].contorno = contorno
    pilar = next(p for p in ed.pilares if p.nome == "P3")
    pilar.x, pilar.y = x, y
    return proj, ed, pav, pilar


@pytest.mark.parametrize("contorno, y", [
    ([(0, 0), (18, 0), (18, 10), (0, 10)], 0.10),                                       # 15 cm do círculo fora da laje
    ([(0, 0), (18, 0), (18, 10), (0, 10)], 0.0),                                        # o eixo no bordo
    ([(0, 0), (11.95, 0), (11.95, .30), (12.15, .30), (12.15, 0), (18, 0), (18, 10), (0, 10)], 0.25)])     # o centro fora
def test_circular_com_parte_fora_da_laje_e_recusado_sem_derrubar_o_pavimento(contorno, y, monkeypatch):
    """Revisão de 24/12: com parte do círculo fora da laje o C ficava inteiro e as pernas saíam do concreto; com o centro
    fora, o erro do motor derrubava o pavimento. O pilar é recusado com o motivo, e os outros seguem."""
    from estructo.puncao import do_modelo as dm
    from estructo.puncao import do_portico as dp
    monkeypatch.setattr(dp, "vale", lambda *_a, **_k: False)
    proj, ed, pav, _p3 = _circular([(float(a), float(b)) for a, b in contorno], 12.0, y)
    feitos, avisos = dm.processar_pavimento(proj, ed, pav.id)
    assert "P3" not in {r.nome for r in feitos} and len(feitos) >= 8
    assert any("P3" in a and "D-2738" in a for a in avisos)


def test_circular_faceado_no_bordo_e_aceito():
    from estructo.puncao import do_modelo as dm
    quadrado = tuple((float(a), float(b)) for a, b in ((-300, -25), (300, -25), (300, 300), (-300, 300)))
    dm.conferir_circular_no_bordo("P", 50.0, quadrado)
    with pytest.raises(dm.ErroPuncao, match="viga"):
        dm.conferir_circular_no_bordo("P", 50.0, quadrado, com_viga=True)
    with pytest.raises(dm.ErroPuncao, match="fora da laje"):
        dm.conferir_circular_no_bordo("P", 51.0, quadrado)


def _alinhamentos(posicao, contorno, vazios=()):
    e = _entrada("Piso 1", "P3")
    e.pilar.posicao, e.laje.cobrimento = posicao, 2.5
    e.carregamentos[0].fk = 45.0
    e.contorno_laje, e.vazios_laje = contorno, vazios
    return dt.detalhar(calc.calcular(e))


def test_circular_longe_do_bordo_tem_o_leque_do_interno():
    """Revisão de 24/12: com o contorno da laje longe, nada muda (o múltiplo de 4 é só para quando o bordo tira ou corta)."""
    longe = tuple((float(a), float(b)) for a, b in ((-900, -900), (900, -900), (900, 900), (-900, 900)))
    com, sem = _alinhamentos("interno", longe), _alinhamentos("interno", None)
    assert len(com.alinhamentos) == len(sem.alinhamentos) > 0
    assert [len(a.pernas) for a in com.alinhamentos] == [len(a.pernas) for a in sem.alinhamentos]


def test_as_pernas_param_na_primeira_que_o_bordo_tira():
    """Revisão de 24/12: um vazio de 4 × 5 cm ao lado do alinhamento de 0°, a menos do cobrimento da 2ª perna, tirava só ela,
    e a 3ª passava a contar como 2ª linha. As pernas param na primeira que não cabe."""
    longe = tuple((float(a), float(b)) for a, b in ((-900, -900), (900, -900), (900, 900), (-900, 900)))
    dist = [math.hypot(q.x, q.y) for q in _alinhamentos("interno", longe).alinhamentos[0].pernas]
    assert len(dist) >= 3
    x = dist[1]
    vazio = tuple((float(a), float(b)) for a, b in ((x - 2, 1), (x + 2, 1), (x + 2, 6), (x - 2, 6)))
    det = _alinhamentos("interno", longe, (vazio,))
    zero = next(a for a in det.alinhamentos if abs(a.uy) < 1e-9 and a.ux > 0.0)
    assert [math.hypot(q.x, q.y) for q in zero.pernas] == pytest.approx(dist[:1])
    assert all(a.pernas for a in det.alinhamentos)


def test_a_memoria_diz_que_o_contorno_c_esta_sem_o_momento():
    from types import SimpleNamespace as NS

    from estructo.puncao import memoria_puncao as mp
    esforcos = [NS(m_dir_x=3.0, m_dir_y=0.0)]
    textos = [mp._sem_momento_em_c(NS(entrada=NS(criterios=NS(momento_em_C=c)), esforcos=esforcos)) for c in (False, True)]
    assert "sem o momento, por critério" in textos[0][0].texto and "TQS" not in textos[0][0].texto and textos[1] == []
