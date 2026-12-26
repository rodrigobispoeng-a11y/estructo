"""AS.5c: a placa do pé, a ligação do topo e a torção que o guarda-corpo causa no apoio. As contas de referência estão feitas à mão em cada teste."""
from __future__ import annotations

import copy
import math

import numpy as np
import pytest

from estructo.aco import pe_topo_escada as pt
from estructo.aco import verificacao_edificio as ve
from estructo.aco.fabricacao import PARAFUSOS
from estructo.aco.materiais import aco
from estructo.aco.secoes import secao
from estructo.aplicacoes import pilares_do_modelo as pdm
from estructo.modelo import comandos as cm
from estructo.modelo import conjuntos_metalicos as cj
from tests.test_escada_metalica_as5 import VIGA, _com_viga, _escada
from tests.test_macros_metalicas_met20d import _por

A36 = aco("ASTM A36")


def _resolver(p, e):
    v = ve.Verificador(p, e, pdm.portico_resolvido(p, e))
    return v, v.resultado()


def _uma(lista, titulo):
    return next(c for c in lista if c.titulo == titulo)


def test_o_pe_e_o_topo_levam_toda_a_carga():
    p, e = _com_viga()
    c = _escada(e, variavel=3.0)
    v, _r = _resolver(p, e)
    lados = {}
    for letra in "ED":
        trechos = [c.barras[k] for k in sorted(c.barras) if k.startswith(f"L{letra}")]
        nomes, pe = v.no_apoio(trechos[0], False)
        _n, topo = v.no_apoio(trechos[-1], True)
        # para baixo nas duas pontas, com a carga dividida por igual: a escada é quase simétrica
        assert (pe[:, 2] < 0).all() and (topo[:, 2] < 0).all()
        lados[letra] = -(pe[:, 2] + topo[:, 2]).max(), -(pe[:, 2] + topo[:, 2]).min()
    from estructo.modelo.macros_escada import resolver
    s = resolver(c, cj.conferir(c.tipo, c.parametros), e)
    # sobrecarga: 3,0 kN/m² nos degraus e no patamar, 1,0 m de largura, repartida pelos dois lados e com γ = 1,5
    variavel = 1.5 * 3.0 * sum(g.comprimento for g in s.degraus) * 1.0
    menor, maior = (sum(x[k] for x in lados.values()) for k in (0, 1))
    assert variavel < maior < 1.45 * variavel                # o resto é o peso próprio, com 1,25 e 1,5
    assert menor < maior


def test_placa_do_pe_a_mao():
    furos = [(i * 200.0, j * 40.0) for i in (-1, 1) for j in (-1, 1)]
    r = pt.placa_do_pe((3.0, 0.0, -40.0), furos, (460.0, 150.0), 12.5, (300.0, 57.4), 5.59, 5.0, 485.0, 12.0, 70.0, 25.0, 25.0, A36)
    # 40 kN em 460 × 150 mm: 0,580 MPa
    assert _uma(r, "Pressão no concreto do pé").sd == pytest.approx(40000 / 460 / 150)
    # do lado aberto do U, da alma à borda: 57,4 − 5,59 + (150 − 57,4)/2 = 98,11 mm; m = 0,580 · 98,11²/2 = 2790 N·mm/mm; MRd = 12,5²/4 · 250/1,10 = 8878
    c = _uma(r, "Flexão da placa do pé")
    assert c.sd == pytest.approx(0.57971 * 98.11 ** 2 / 2000, rel=1e-3) and c.rd == pytest.approx(8.878, rel=1e-3)
    # solda: resultante de 40,11 kN em 2 · 57,4 + 300 mm
    assert _uma(r, "Solda do pé").sd == pytest.approx(math.hypot(3000, 40000) / 414.8)
    # chumbador fletido pelo graute: braço 6 + 25 + 6,25 = 37,25 mm, placa livre para girar: 78,6/37,25 = 2,11 kN; ÷ 1,25
    v = _uma(r, "Chumbadores do pé: cortante no chumbador")
    assert v.sd == pytest.approx(0.75)
    assert v.rd == pytest.approx(78.6 / 37.25 / 1.25, rel=1e-3)
    # puxada para cima, a placa se flete entre o chumbador e a longarina, e o chumbador leva um quarto
    r = pt.placa_do_pe((0.0, 0.0, 8.0), furos, (460.0, 150.0), 12.5, (300.0, 57.4), 5.59, 5.0, 485.0, 12.0, 70.0, 25.0, 25.0, A36)
    assert _uma(r, "Chumbadores do pé: tração no chumbador").sd == pytest.approx(2.0)
    c = _uma(r, "Flexão da placa do pé")                      # b = 200 − 150 = 50; p = min(175; 75) = 75
    assert c.sd == pytest.approx(2.0) and c.rd == pytest.approx(12.5 ** 2 * 75 * 400 / (4 * 44 * 1.10) / 1000)


def test_topo_na_viga_de_aco_a_mao():
    # três parafusos de 5/8" a 40 mm um do outro, furo a 35 mm da ponta, 60 mm até a solda e 65 até o eixo da viga
    r = pt.topo_no_aco((2.0, 0.0, -30.0), [35.0, 75.0, 115.0], 150.0, 35.0, 60.0, 65.0, 9.5, '5/8"', 5.0, 485.0, (5.59, 400.0), (6.1, 345.0), A36)
    # M = 30 · 65 = 1950 kN·mm; Σz² = 2 · 40² = 3200; H = 1950 · 40/3200 + 2/3 = 25,04; V = 10
    ab = math.pi * (PARAFUSOS['5/8"'][0]) ** 2 / 4
    assert _uma(r, "Parafusos do topo").sd == pytest.approx((1950 * 40 / 3200 + 2 / 3) ** 2 / (0.4 * ab * 825 / 1350) ** 2 + 100 / (0.4 * ab * 825 / 1350) ** 2)
    # solda dos dois lados: 30000/300 na vertical; 2000/300 + 3 · 1,8e6/150² = 246,7 na horizontal
    assert _uma(r, "Solda da chapa do topo").sd == pytest.approx(math.hypot(100.0, 2000 / 300 + 240.0))
    # chapa: M = 30 · 60 = 1,8 kN·m; W = 9,5 · 150²/6 = 35625 mm³ → 8,097 kN·m; axial de 2 kN na menor entre a bruta e a líquida
    furo = PARAFUSOS['5/8"'][1] + 2.0
    n_rd = min(250 * 9.5 * 150 / 1.10, 400 * 9.5 * (150 - 3 * furo) / 1.35) / 1000
    assert _uma(r, "Flexão da chapa do topo").sd == pytest.approx(1.8 / (35625 * 250 / 1.10 / 1e6) + 2.0 / n_rd)
    # cortante: 0,6 · 250 · 9,5 · 150/1,10 ou, na líquida, 0,6 · 400 · An/1,35
    v_rd = min(0.6 * 250 * 9.5 * 150 / 1.10, 0.6 * 400 * 9.5 * (150 - 3 * furo) / 1.35) / 1000
    assert _uma(r, "Cortante na chapa do topo").rd == pytest.approx(v_rd)
    # rasgamento: 115 mm da ponta ao último furo, com dois furos e meio, e 35 mm até a borda, com meio
    rd = (min(0.6 * 400 * (115 - 2.5 * furo), 0.6 * 250 * 115) + 400 * (35 - furo / 2)) * 9.5 / 1.35 / 1000
    assert _uma(r, "Rasgamento da chapa do topo").rd == pytest.approx(rd)
    # 4 kN de través fletem a chapa no lado fraco: 0,24 kN·m em W = 9,5² · 150/6 = 2256 mm³ → 0,5128 kN·m; na solda, 0,24e6/(150 · 9,5)
    de_lado = pt.topo_no_aco((2.0, 4.0, -30.0), [35.0, 75.0, 115.0], 150.0, 35.0, 60.0, 65.0, 9.5, '5/8"', 5.0, 485.0, (5.59, 400.0), (6.1, 345.0), A36)
    assert _uma(de_lado, "Flexão da chapa do topo").sd - _uma(r, "Flexão da chapa do topo").sd == pytest.approx(0.24 / (2256.25 * 250 / 1.10 / 1e6))
    assert _uma(de_lado, "Solda da chapa do topo").sd == pytest.approx(math.hypot(100.0, 2000 / 300 + 240.0 + 240000 / 1425, 4000 / 300))
    # alma da viga puxada: 6,1² · 345/1,10 = 11,67 kN
    assert _uma(r, "Flexão da alma da viga do topo").rd == pytest.approx(11.67, rel=1e-3)


def test_topo_no_concreto_a_mao():
    furos = [(i * 100.0, j * 65.0) for i in (-1, 1) for j in (-1, 1)]
    r = pt.topo_no_concreto((1.0, 0.0, -20.0), furos, (300.0, 200.0), 9.5, 57.4, 240.0, 150.0, 5.0, 485.0, 12.0, 70.0, (600.0, 3000.0, 300.0), 25.0, A36)
    # M = 20 · 0,15 = 3,0 kN·m com 200 mm entre filas: 15 kN em cada fila, 7,5 por chumbador; mais a força horizontal, que aqui empurra a viga
    assert max(c.sd for c in r if c.titulo == "Chumbadores do topo: tração no chumbador") == pytest.approx(7.5)
    assert max(c.sd for c in r if c.titulo == "Chumbadores do topo: cortante no chumbador") == pytest.approx(5.0)
    # solda: 1000 · 20,02/240 + 6 · 3e6/240²
    assert _uma(r, "Solda da chapa do topo").sd == pytest.approx(1000 * math.hypot(20, 1) / 240 + 18e6 / 57600)
    # b = 65 − 28,7 = 36,3; p = min(63,5; 50) + min(63,5; 100) = 113,5
    assert _uma(r, "Flexão da chapa do topo").rd == pytest.approx(9.5 ** 2 * (50 + 63.525) * 400 / (4 * 30.3 * 1.10) / 1000, rel=1e-3)
    # puxando a viga (para trás), a força soma um quarto
    r = pt.topo_no_concreto((-4.0, 0.0, -20.0), furos, (300.0, 200.0), 9.5, 57.4, 240.0, 150.0, 5.0, 485.0, 12.0, 70.0, (600.0, 3000.0, 300.0), 25.0, A36)
    assert max(c.sd for c in r if c.titulo == "Chumbadores do topo: tração no chumbador") == pytest.approx(8.5)


def test_torcao_na_viga_i_por_diferencas_finitas():
    """Oráculo independente: G·J·φ″ − E·Cw·φ⁗ = −t integrada por diferenças finitas, com φ = φ″ = 0 nas pontas."""
    s, q, braco, vao = secao(VIGA), 1.5, 1.2, 6.0
    n = 1200
    h = vao / n
    d2 = (np.diag(-2.0 * np.ones(n - 1)) + np.diag(np.ones(n - 2), 1) + np.diag(np.ones(n - 2), -1)) / h ** 2
    ecw, gj = 200e6 * s.cw, 77e6 * s.j                       # kN·m⁴ e kN·m²
    # com c = φ″, nula nas pontas: E·Cw·c″ − G·J·c = t
    curva = np.linalg.solve(ecw * d2 - gj * np.eye(n - 1), np.full(n - 1, q * braco))
    bimomento = ecw * abs(curva).max()
    c, corte = pt.torcao_no_i(q, braco, vao, 0.05, s, aco("ASTM A572 Gr. 50"), 0.10, 0.0)
    assert next(x.valor for x in c.passos if x.simbolo == "bimomento") == pytest.approx(bimomento, rel=2e-3)
    # σ do empenamento = B·ω/Cw, com ω = b·h0/4 na ponta da mesa; flexão lateral: 1,5 · 6²/8 = 6,75 kN·m em Wy
    sigma = bimomento * (0.165 * (0.310 - 0.0097) / 4) / s.cw / 1000 + 6.75 / s.wy / 1000
    assert c.sd == pytest.approx(0.10 + sigma / (345 / 1.10), rel=2e-3)
    # na ponta, o torçor t·L/2 menos o do empenamento, E·Cw·dc/dx, é o de Saint-Venant
    na_ponta = q * braco * vao / 2 - ecw * abs(4 * curva[0] - curva[1]) / (2 * h)
    assert next(x.valor for x in corte.passos if x.simbolo == "T de Saint-Venant") == pytest.approx(na_ponta, rel=0.02)


def test_alma_sob_a_mesa_a_mao():
    # U 8" × 17,10: mesa torcida a 0,6·fy: 9,5² · (57,4 − 9,5/3)/2 · 136,4 = 333,7 N·m de cada lado; alma: 5,59² · 400/4/1,1 = 2,841 kN·m/m
    u = secao('U 8" × 17,10')
    c = pt.alma_sob_a_mesa(1.2, 240.0, 800.0, u, A36)
    assert c.rd == pytest.approx(2 * 0.3337 + 2.841 * 0.240, rel=3e-3)
    # com montantes juntos, só a alma que fica entre eles
    assert pt.alma_sob_a_mesa(1.2, 240.0, 300.0, u, A36).rd == pytest.approx(2.841 * 0.300, rel=3e-3)


def test_torcao_entra_no_resultado_e_o_piso_dispensa():
    p, e = _com_viga()
    g = _por(e, cj.GUARDA_CORPO, base=[e.pavimentos[-1].vigas[-1].id])
    _v, r = _resolver(p, e)
    x = next(x for x in r.perfis if x.tipo == "Guarda-corpo")
    # 12 m de vão com a força no corrimão: não passa
    assert next(v for v in x.verificacoes if v.nome == "Torção na viga de apoio").aproveitamento > 1.0 and not x.ok
    m = copy.deepcopy(g)
    m.parametros["piso_segura"] = True
    cm.aplicar(e, cj.lancar(e, m))
    _v, r = _resolver(p, e)
    x = next(x for x in r.perfis if x.tipo == "Guarda-corpo")
    assert x.ok and not any("orção" in v.nome for v in x.verificacoes)


def test_topo_em_viga_de_concreto_e_o_que_falta():
    p, e = _com_viga(perfil="")
    c = _escada(e)
    _v, r = _resolver(p, e)
    topo = next(x for x in r.perfis if x.nome == f"{c.nome}-topo")
    assert any(v.nome.startswith("Chumbadores do topo") for v in topo.verificacoes)
    e.chapas_metalicas = [x for x in e.chapas_metalicas if x.id not in (c.criadas["PBE"], c.criadas["CTD"])]
    _v, r = _resolver(p, e)
    avisos = [a for a in r.avisos if "sem verificação" in a]
    assert any("placa do pé" in a for a in avisos) and any("ligação do topo" in a for a in avisos)


def test_a_chapa_do_topo_esta_soldada_na_viga():
    _p, e = _com_viga()
    c = _escada(e)
    viga = e.pavimentos[-1].vigas[-1].id
    soldas = [x for x in e.soldas_metalicas if x.principal == viga]
    assert {i for x in soldas for i in x.secundarias} == {c.criadas["CTE"], c.criadas["CTD"]}


def _porticos(vaos, perfil: str):
    """Um pórtico de dois pilares e uma viga para cada vão, com o guarda-corpo pedido."""
    from estructo.modelo import Edificio, Material, Pavimento, Projeto
    from estructo.modelo import elementos as el
    pavs = [Pavimento("Fundação", 0.0, 1.0, "Fundação"), Pavimento("Piso", 3.4, 3.4, "Cobertura")]
    e = Edificio("Teste", "Residencial", pavimentos=pavs)
    do_pilar = {"perfil": "HP 250 × 62,0"} if perfil else {}
    for k, vao in enumerate(vaos):
        dois = [el.Pilar(nome=f"P{2 * k + n}", x=x, y=5.0 * k, nasce_pavimento_id=pavs[0].id, morre_pavimento_id=pavs[1].id,
                         lances=[el.LancePilar(pavs[1].id, **do_pilar)]) for n, x in enumerate((0.0, vao), 1)]
        e.pilares.extend(dois)
        medidas = {"perfil": perfil} if perfil else {"b": 0.40}
        pavs[1].vigas.append(el.Viga(nome=f"V{k + 1}", pontos=[(0.0, 5.0 * k), (vao, 5.0 * k)], apoios=[q.id for q in dois], **medidas))
    _por(e, cj.GUARDA_CORPO, base=[v.id for v in pavs[1].vigas])
    return _resolver(Projeto(edificios=[e], materiais=[Material("C30", 30.0)]), e)


def test_torcao_em_cada_viga_de_apoio():
    def torcao(vaos):
        _v, r = _porticos(vaos, VIGA)
        return next(v.aproveitamento for x in r.perfis if x.tipo == "Guarda-corpo" for v in x.verificacoes if v.nome == "Torção na viga de apoio")
    # o montante mais carregado está na viga de 5 m, e a torção governa na de 8
    assert torcao((5.0, 8.0)) == pytest.approx(torcao((8.0,)), rel=0.02) and torcao((5.0,)) < 0.8 * torcao((8.0,))


def test_torcao_na_viga_de_concreto_e_avisada_sem_peca_de_aco():
    v, r = _porticos((5.0,), "")
    assert v.pecas == [] and any("viga de concreto" in a for a in r.avisos)


def test_a_forca_no_corrimao_chega_ao_pe_e_ao_topo():
    from estructo.modelo.macros_escada import resolver
    p, e = _com_viga()
    c = _escada(e, patamares=cj.SEM_PATAMAR)
    _v, r = _resolver(p, e)
    def corte(r):
        return next(v.solicitante for x in r.perfis if x.nome == f"{c.nome}-pé" for v in x.verificacoes if v.nome == "Chumbadores do pé: cortante no chumbador")
    antes = corte(r)
    _por(e, cj.GUARDA_CORPO, base=[c.barras["LE1"]])
    v, r = _resolver(p, e)
    s = resolver(c, cj.conferir(c.tipo, c.parametros), e)
    # 1,5 kN/m na inclinação: um quarto do total em cada ponta de cada longarina, em 4 chumbadores; e a sobra do corrimão além
    # da escada, 30 cm no pé e 30 no topo, toda numa ponta
    dela = next(x for x in e.barras_metalicas if x.id == c.barras["LE1"])
    sobra = dela.comprimento + 0.60 - math.dist(*s.nos)
    lado = 1.5 * (math.dist(*s.nos) / 2 + sobra) / 2 / 4
    assert antes < 0.2 and corte(r) == pytest.approx(math.hypot(lado, _horizontal(v, c) / 4), rel=0.05)


@pytest.mark.parametrize("comprimento", [2.0, 6.0])
def test_o_corrimao_sobre_a_viga_alinhada_nao_vai_ao_pe_nem_ao_topo(comprimento):
    from estructo.aco import escadas as esc
    from estructo.modelo import barras_metalicas as bm
    from estructo.modelo.macros_escada import resolver
    from estructo.modelo.macros_guarda_corpo import e_montante
    _p, e = _com_viga()
    c = _escada(e, patamares=cj.SEM_PATAMAR)
    dela = next(x for x in e.barras_metalicas if x.id == c.barras["LE1"])
    x, y, z = dela.fim
    viga = bm.BarraMetalica(nome="VX", inicio=(x, y, z), fim=(x, y + comprimento, z), perfil='U 8" × 17,10')
    e.barras_metalicas.append(viga)
    g = _por(e, cj.GUARDA_CORPO, base=[dela.id, viga.id])
    s = resolver(c, cj.conferir(c.tipo, c.parametros), e)
    barras = {b.id: b for b in e.barras_metalicas}
    # o tubo a 92 cm: 30 cm além do pé, a longarina e, no topo, até o meio do vão entre os montantes dos dois lados da ponta dela
    onde = sorted(barras[i].inicio[1] for k, i in g.barras.items() if e_montante(k))
    ultimo, seguinte = max(q for q in onde if q <= y), min(q for q in onde if q > y)
    escada = math.dist(*s.nos)
    leva = escada / 2 + max(0.0, dela.comprimento + 0.30 + (ultimo + seguinte) / 2 - y - escada)
    assert esc._corrimao_da_escada(e, c, s, barras, 1.5)[0] == pytest.approx(1.5 * leva / 2, rel=0.01)


def _horizontal(v, c):
    return max(float((f[:, 0] ** 2 + f[:, 1] ** 2).max()) ** 0.5 for k in ("LE1", "LD1") for _n, f in [v.no_apoio(c.barras[k], False)])


def test_montantes_na_pior_posicao_a_mao():
    # biapoiada de 5 m, 1 kN/m por montantes a cada 2,5 m: trem de duas forças, P·(2·L − s)²/(8·L) = 2,5 · 7,5²/40 = 3,516
    assert pt.pior_trem(5.0, 2.5) == pytest.approx(3.516, rel=1e-3)
    # vão menor que o espaço: um só, no meio: P·L/4 = 1,2 · 1,0/4, e não L²/8 = 0,125
    assert pt.pior_trem(1.0, 1.2) == pytest.approx(0.30, rel=1e-3)
    # três no vão de 3 m a cada 1 m: reação 1,5 · 1,5 − 1 · 1 = 1,25, mais que 9/8
    assert pt.pior_trem(3.0, 1.0) == pytest.approx(1.25, rel=1e-3)
    # um torçor concentrado no meio: T·a/2·tanh(L/2a)
    assert pt.pior_trem(2.0, 2.0, 1.5) == pytest.approx(2.0 * 1.5 / 2 * math.tanh(2.0 / 3.0), rel=1e-3)


def _vigas(pilares, vigas):
    """Um pavimento com pilares e vigas de aço, e o guarda-corpo na primeira viga: [(aviso da torção), (vãos conferidos)]."""
    from estructo.modelo import Edificio, Material, Pavimento, Projeto
    from estructo.modelo import elementos as el
    pavs = [Pavimento("Fundação", 0.0, 1.0, "Fundação"), Pavimento("Piso", 3.4, 3.4, "Cobertura")]
    e = Edificio("Teste", "Residencial", pavimentos=pavs)
    for n, (x, y) in enumerate(pilares, 1):
        e.pilares.append(el.Pilar(nome=f"P{n}", x=x, y=y, nasce_pavimento_id=pavs[0].id, morre_pavimento_id=pavs[1].id,
                                  lances=[el.LancePilar(pavs[1].id, perfil="HP 250 × 62,0")]))
    for n, pontos in enumerate(vigas, 1):
        (x0, y0), (x1, y1) = pontos
        nela = [p.id for p in e.pilares if min(x0, x1) - 1e-6 <= p.x <= max(x0, x1) + 1e-6 and min(y0, y1) - 1e-6 <= p.y <= max(y0, y1) + 1e-6]
        pavs[1].vigas.append(el.Viga(nome=f"V{n}", pontos=list(pontos), perfil=VIGA, apoios=nela))
    _por(e, cj.GUARDA_CORPO, base=[pavs[1].vigas[0].id])
    _v, r = _resolver(Projeto(edificios=[e], materiais=[Material("C30", 30.0)]), e)
    montante = next(x for x in r.perfis if x.tipo == "Guarda-corpo")
    avisado = any("sem verificação da torção que ele causa na viga em balanço" in a for a in r.avisos)
    assert avisado == any("em balanço" in a for a in montante.avisos)
    return avisado, any(v.nome == "Torção na viga de apoio" for v in montante.verificacoes)


@pytest.mark.parametrize("pilares, vigas, avisa, confere", [
    ([(0, 0), (5, 0)], [((0, 0), (5, 0))], False, True),
    ([(0, 0), (5, 0)], [((0, 0), (7.5, 0))], True, True),                                                            # balanço livre
    ([(0, 0), (5, 0), (0, 4), (5, 4)], [((0, 0), (7.5, 0)), ((0, 4), (7.5, 4)), ((7.5, 0), (7.5, 4))], True, True),  # com viga de borda
    ([(0, 0), (8, 0)], [((0, 0), (4, 0)), ((4, 0), (8, 0))], True, False),                                           # emendada no meio
    ([(0, 0), (6, 0), (0, 5), (6, 5)], [((3, 0), (3, 5)), ((0, 0), (6, 0)), ((0, 5), (6, 5))], False, True),         # secundária entre duas principais
])
def test_torcao_so_com_as_pontas_em_apoio(pilares, vigas, avisa, confere):
    assert _vigas(pilares, vigas) == (avisa, confere)


@pytest.mark.parametrize("prender", [cj.PARAFUSADO, cj.SOLDADO])
def test_a_forca_no_corrimao_dentro_da_escada_e_avisada(prender):
    p, e = _com_viga()
    c = _escada(e, prender=prender)
    _v, r = _resolver(p, e)
    assert not any("sem verificação" in a for a in r.avisos)
    g = _por(e, cj.GUARDA_CORPO, base=[c.barras["LE1"]])
    _v, r = _resolver(p, e)
    assert [a for a in r.avisos if g.nome in a and "flexão de lado e torção das longarinas, degraus e travessas" in a]
    nomes = {v.nome for x in r.perfis if x.tipo == "Guarda-corpo" for v in x.verificacoes}
    assert "Flexão da alma do apoio" in nomes and not any("degrau" in n or "ongarina" in n for n in nomes)
