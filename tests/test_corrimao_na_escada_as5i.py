"""AS.5i: a força no corrimão que passa pela escada metálica (D-3723). Oráculos: contas à mão nos testes e o modelo de cascas do repositório."""
import math
import sys
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from estructo.aco import contencao_degraus as cg
from estructo.aco import corrimao_na_escada as cr
from estructo.aco import ligacoes as lg
from estructo.aco import quadro_da_escada as qe
from estructo.aco.materiais import aco
from estructo.modelo import conjuntos_metalicos as cj
from tests.test_escada_metalica_as5 import _com_viga, _escada

A36 = aco("ASTM A36")
PERFIL = qe.Perfil(29e-4, 2800e-8, 95.1e-8, 7.58e-8, 1.0e-8)
FECHADO = cg.Degrau(1.0, 280.0, 4.75, 75.0, 4.75, 1.0e-7, 8.0, 190.0, 12.7, fechado=True, perna=4.0)


def _barra(perfil, vao, n=8):
    q = qe.Quadro()
    ids = [q.no((x, 0.0, 0.0)) for x in np.linspace(0.0, vao, n + 1)]
    q.trechos = [qe.Trecho(a, b, perfil, np.eye(3), vao / n) for a, b in zip(ids, ids[1:])]
    q.prender(ids[0], 0, 1, 2, 3)
    q.prender(ids[-1], 1, 2, 3)
    return q, ids[n // 2]


# ------------------------------------------------------------------------------------------------ o quadro
def test_viga_biapoiada_e_torcao_com_empenamento():
    """P·L³/48EI nos dois planos. Torção T no meio, apoios de garfo com empenamento livre: k = √(GJ/ECw), φ = T/(2GJk)·(kL/2 − tanh(kL/2)) e
    B = T/(2k)·tanh(kL/2) (Vlasov, solução da equação ECw·φ⁗ − GJ·φ″ = 0)."""
    L = 4.0
    q, meio = _barra(PERFIL, L)
    r = q.resolver([(meio, np.array([0.0, 3.0, 5.0]), np.zeros(3))])
    assert r.u[meio, 1] == pytest.approx(3.0 * L ** 3 / (48 * qe.E_KN * PERFIL.fraca), rel=1e-6)
    assert r.u[meio, 2] == pytest.approx(5.0 * L ** 3 / (48 * qe.E_KN * PERFIL.forte), rel=1e-6)
    assert r.reacoes[:, 1:3].sum(axis=0) == pytest.approx([-3.0, -5.0])
    r = q.resolver([(meio, np.array([0.0, 0.0, 1.0]), np.array([0.0, 0.5, 0.0])), (meio, np.array([0.0, 0.0, -1.0]), np.zeros(3))])         # T = 0,5
    gj, k = qe.G_KN * PERFIL.j, math.sqrt(qe.G_KN * PERFIL.j / (qe.E_KN * PERFIL.cw))
    u = k * L / 2
    assert r.u[meio, 3] == pytest.approx(0.5 / (2 * gj * k) * (u - math.tanh(u)), rel=2e-3)
    assert np.abs(r.trechos[..., 6]).max() == pytest.approx(0.5 / (2 * k) * math.tanh(u), rel=5e-3)


def test_painel_so_sente_a_distorcao():
    q = qe.Quadro()
    lugares = [(x, y) for x in (1.0, 3.0) for y in (-0.5, 0.5)]
    p = qe.Painel([(q.no((x, y, 0.0)), np.zeros(3), x, y) for x, y in lugares], 1000.0)
    gl, g = p.distorcao()
    def gama(desloca):
        u = np.zeros(qe.GL * 4)
        for n, (x, y) in enumerate(lugares):
            u[qe.GL * n:qe.GL * n + 2] = desloca(x, y)
        return float(g @ u[gl])
    assert gama(lambda x, y: (0.7, -0.3)) == pytest.approx(0.0, abs=1e-12)                       # anda
    assert gama(lambda x, y: (-0.01 * y, 0.01 * x)) == pytest.approx(0.0, abs=1e-12)              # gira
    assert gama(lambda x, y: (0.0, 0.01 * x)) == pytest.approx(0.01) and gama(lambda x, y: (0.004 * y, 0.0)) == pytest.approx(0.004)
    # preso numa travessa e empurrado com 10 kN na outra, que só anda de través: γ = V/(G·t·b) = 0,01 e 2 m de comprimento
    for n in range(4):
        q.prender(n, *(range(qe.GL) if n < 2 else (0, 2, 3, 4, 5, 6)))
    q.travessas.append(qe.Travessa(2, 3, np.zeros(3), np.zeros(3), 1.0, 1.0, 1.0, (math.inf, math.inf), np.array([[0.0, 1.0, 0.0], [-1.0, 0.0, 0.0], [0.0, 0.0, 1.0]]), 1.0))
    q.paineis.append(p)
    r = q.resolver([(2, np.array([0.0, 5.0, 0.0]), np.zeros(3)), (3, np.array([0.0, 5.0, 0.0]), np.zeros(3))])
    assert (r.u[2, 1] + r.u[3, 1]) / 2 == pytest.approx(0.02, rel=1e-6) and abs(r.paineis[0]) == pytest.approx(10.0)


def test_bimomento_e_momento_nao_somam_forca_na_secao():
    """Σ σ·A na seção de linhas médias: o axial dá N; os momentos e o bimomento, zero. Conferido na alma e nas mesas de um U de cantos vivos."""
    s = _bench()._secao(0.243, 0.063, 0.0061, 0.0111)
    def nas_mesas(forcas):
        t = qe.tensoes(s, 1.0, np.array(forcas, float).reshape(1, 1, 7) * np.ones((1, 2, 1)))[:, 0, 1]              # canto e ponta de baixo, canto e ponta de cima
        # as tensões variam em linha reta: cada parede leva a média das pontas vezes a área
        return ((t[0] + t[1]) / 2 + (t[2] + t[3]) / 2) * 0.063 * 0.0111 + (t[0] + t[2]) / 2 * 0.243 * 0.0061
    assert nas_mesas((10.0, 0, 0, 0, 0, 0, 0)) == pytest.approx(0.010, rel=1e-6)
    for i in (4, 5, 6):
        assert nas_mesas([1.0 if k == i else 0.0 for k in range(7)]) == pytest.approx(0.0, abs=2e-4)


# ------------------------------------------------------------------------------------------------ a alma e a ligação
def test_flecha_da_alma_pela_serie_dupla():
    """Placa apoiada nas quatro bordas, comprida (8h): 4P/(D·a·h)·ΣΣ sen·sen/(α² + β²)² (Navier)."""
    h, a = 243.0, 8 * 243.0
    m, n = np.arange(1, 400)[:, None], np.arange(1, 200)[None, :]
    for u, v, w in ((0.0, 0.0, 0.0), (90.0, 30.0, -40.0), (190.0, 0.0, 0.0)):
        x = np.sin(m * math.pi * 0.5) * np.sin(m * math.pi * (0.5 + u / a)) * np.sin(n * math.pi * (v / h + 0.5)) * np.sin(n * math.pi * (w / h + 0.5))
        navier = 4 / (a * h) * (x / ((m * math.pi / a) ** 2 + (n * math.pi / h) ** 2) ** 2).sum() / h ** 2
        assert cg._na_faixa(h, u, v, w) == pytest.approx(navier, rel=2e-3)
    assert cg._na_faixa(h, 0.0, 0.0, 0.0) == pytest.approx(cg.FAIXA, rel=1e-3)
    # sozinho: a própria força menos a do outro parafuso; os vizinhos, que empurram ao contrário, tiram um pouco mais, e só os de perto contam
    so = cg.com_os_vizinhos(190.0, h, 1e6, 0.0)
    assert so == pytest.approx(cg._na_faixa(h, 0.0, 0.0, 0.0) - cg._na_faixa(h, 190.0, 0.0, 0.0), rel=1e-6)
    assert cg.com_os_vizinhos(190.0, h, 330.0, 0.0, 0, 0) == pytest.approx(so) and cg.com_os_vizinhos(190.0, h, 330.0, 0.0) < cg.com_os_vizinhos(190.0, h, 330.0, 0.0, 0) < so


def test_ligacao_com_as_frentes_soldadas_a_mao():
    """Chapa de 4,75, frentes de 75, lateral de 8: z = 35,125 e a = 40,25 mm; mp = 4,75²/4 · 0,22727 = 1,2820 e 8²/4 · 0,22727 = 3,6364 kN·mm/mm.
    Ao piso: faixa de 45 + 1,75 · 35,125 = 106,47 → 106,47/35,125 · 1,2820 = 3,886 kN. Às frentes: 70,25/40,25 · (3,6364 + 1,2820) = 8,584. Soma 12,470.
    Parafuso: 300/35,125/2 = 4,2705 kN, e mais 19/190 = 0,1, por equilíbrio no parafuso e na solda; a chapa leva o maior dos dois binários.
    Solda, pela frente: 4,3705 · 8,584/12,470/70,25 = 0,042827 kN/mm em 40,25 mm = 1,7238 kN·mm/mm, sobre 4,75 mm, e metade da força em cada filete:
    362,9 + 21,4 = 384,3 N/mm, contra 0,6 · 485 · 4 · 0,70711/1,35 = 609,7."""
    piso, frente = cg.faixas_da_lateral(FECHADO, 0.25 / 1.1)
    assert (piso[0], frente[0]) == (pytest.approx(3.886, rel=1e-3), pytest.approx(8.584, rel=1e-3))
    c = {x.titulo: x for x in cg.da_ligacao(FECHADO, 0.3, 0.019, A36, 6.1, 250.0)}
    assert (c["Flexão da chapa lateral"].sd, c["Flexão da chapa lateral"].rd) == (pytest.approx(4.2705, rel=1e-3), pytest.approx(12.470, rel=1e-3))
    assert c["Parafuso do degrau"].sd == pytest.approx(lg.combinados(4.3705, 0.0, 12.7, lg.classe("ASTM A325")).sd, rel=1e-3)
    assert (c["Solda do degrau"].sd, c["Solda do degrau"].rd) == (pytest.approx(384.3, rel=1e-3), pytest.approx(609.7, rel=1e-3))
    assert c["Flexão da alma da longarina"].aproveitamento == pytest.approx(4.2705 / 13.28, rel=1e-3) and "Flexão do piso na ligação" not in c
    # o local, por rigidez, só vai ao parafuso e à solda; a chapa não muda
    com = {x.titulo: x for x in cg.da_ligacao(FECHADO, 0.3, 0.019, A36, 6.1, 250.0, 0.0, (0.1, 0.05))}
    assert com["Flexão da chapa lateral"].sd == pytest.approx(4.2705, rel=1e-3) and com["Solda do degrau"].sd > c["Solda do degrau"].sd
    assert com["Parafuso do degrau"].sd == pytest.approx(lg.combinados(400 / 70.25 + 69 / 190, 0.0, 12.7, lg.classe("ASTM A325")).sd, rel=1e-3)


# ------------------------------------------------------------------------------------------------ as conferências
def test_combinacoes_a_mao():
    """Longarina: 0,5 no pórtico, 80 % da sobrecarga, 100 MPa do corrimão em 250/1,1: 0,44. Sobrecarga principal: 0,5 + 0,7 · 0,44 = 0,808; corrimão:
    0,5 · (1 − 0,3 · 0,8) + 0,44 = 0,82. Degrau: 0,3 + 0,2 contra 5 cm³ · 227,3 = 1,1364 kN·m, e 0,3 sozinho na ponta de 2 cm³, 0,4545: 0,66 manda.
    No meio do vão com a concentrada: 0,05 + 0,9 + 0,7 · 0,15 · 4/5 = 1,034 contra 4 cm³, 0,9091 kN·m: 1,137, que é o que manda.
    Travessa: (0,4 + 0,1)/(8 · 0,22727) + 0,05/(2 · 0,22727) = 0,385."""
    s = SimpleNamespace(forma="U", h=0.254, b=0.066, tw=0.0061, tf=0.0111, xg=0.0159, x0=-0.0361)
    t = SimpleNamespace(b=0.040, h=0.0762, tw=0.0043, wx=8e-6, wy=2e-6, ix=30e-8)
    e = cr.Esforcos(100.0, 0.3, (0.2, 0.2), 0.02, (0.01, 0.01), 0.03, 0.5, 0.4, 0.05, 1.5, 2.0)
    casos = cr.conferir(e, s, 250.0, 0.5, 0.8, FECHADO, 5e-6, 2e-6, 0.2, (0.05, 0.9, 4e-6), (0.1, 2.0), (t, 250.0, 0.1), A36, (replace(FECHADO, largura=230.0, entre=140.0),) * 2)
    pior = {}
    for x in casos:
        pior[x.titulo] = max(pior.get(x.titulo, 0.0), x.aproveitamento)
    assert pior["Longarina com a força no corrimão"] == pytest.approx(0.82) and pior["Flexão do degrau"] == pytest.approx(1.137, rel=1e-3)
    sem = cr.conferir(e, s, 250.0, 0.5, 0.8, FECHADO, 5e-6, 2e-6, 0.2, (0.0, 0.0, 4e-6), (0.1, 2.0), None, A36, (FECHADO, FECHADO))
    assert next(x for x in sem if x.titulo == "Flexão do degrau").aproveitamento == pytest.approx(0.66, rel=1e-3)
    assert pior["Flexão da travessa"] == pytest.approx(0.385, rel=1e-3)
    # solda da travessa, linha em U de 40 e 76,2: W = 4015,7 mm² e, de lado, xc = 1600/156,2 = 10,24 e W = (2 · (40³/12 + 40 · 9,76²) + 76,2 · 10,24²)/29,76
    # = 883 mm². O piso na ponta: mola de 10 · 3,3 · 200 · 1,5 · 6,1³/12/1000 = 187,3 kN·m/rad e 2EI/L = 120: 0,1 · 2/3/(1 + 120/187,3) = 0,0406.
    # 440,6/4,0157 = 109,7; 50/0,883 = 56,6; 2000/156,2 = 12,8; em esquadro, (1,5 + 4 · 0,1) kN em 156,2 mm = 12,2
    assert next(x for x in casos if x.titulo == "Solda da travessa").sd == pytest.approx(math.hypot(109.7 + 56.6 + 12.8, 12.2), rel=2e-3)
    # lateral, com a sobrecarga principal ou o corrimão: 0,3 + (0,1 + 0,7 · 2) · 0,0202 = 0,3303 ou 0,21 + 2,1 · 0,0202 = 0,2524 kN·m
    assert pior["Flexão da chapa lateral"] == pytest.approx(330.3 / 35.125 / 2 / 12.470, rel=1e-3)


def test_alma_no_degrau_soldado_com_as_frentes_e_filete_na_grade():
    """Uma charneira de cada lado da linha do piso: 200 contra 2 · 280 · 6,1²/4 · 250/1,1 = 1184 kN·mm; de lado, 19 contra 2π · 2,1142 · 2 · 280/3 = 2480."""
    d = replace(FECHADO, lateral=0.0, entre=0.0, parafuso=0.0)
    c = {x.titulo: x for x in cg.da_ligacao(d, 0.2, 0.019, A36, 6.1, 250.0)}
    assert c["Flexão da alma da longarina"].aproveitamento == pytest.approx(200 / 1184 + 19 / 2480, rel=1e-3)
    # filete de 13 mm em barra portante de 5: conta como 5
    g = replace(d, grade="25 × 5 / 30 × 100", piso=25.0, perna=13.0)
    assert {x.titulo: x for x in cg.da_ligacao(g, 0.2, 0.0, A36, 6.1, 250.0)}["Solda do degrau"].rd == pytest.approx(0.6 * 485 * 5 * 0.70711 / 1.35, rel=1e-3)


# ------------------------------------------------------------------------------------------------ as cascas
def _bench():
    pasta = str(Path(__file__).parents[1] / "tools" / "bench")
    sys.path.insert(0, pasta)
    try:
        import cascas_do_corrimao
    finally:
        sys.path.remove(pasta)
    return cascas_do_corrimao


@pytest.mark.parametrize("lateral, fechado, patamar", [(0.0, False, 0), (0.00635, True, 0), (0.0, True, 16)])
def test_o_quadro_com_os_fatores_cobre_as_cascas(lateral, fechado, patamar):
    b = _bench()
    c = b.Caso((3, 3) if patamar else (6,), 1.0, 0.00475, 0.05, (9, 24, 38) if patamar else (13, 28), lateral, fechado, patamar)
    cascas, quadros = b.cascas(c), (b.quadro(c), b.quadro(c, True))
    maior = np.abs(cascas["mesa"]).max(), np.abs(cascas["degrau"][..., 0]).max()
    conta = max(np.abs(x).max() for x in quadros[0]["mesa"].values()), max(np.abs(q["degrau"][..., 0]).max() for q in quadros)
    assert maior[0] <= cr.DAS_CASCAS * conta[0] and conta[0] < 1.35 * maior[0]
    assert maior[1] <= cr.DAS_CASCAS * (1 + cr.CONCENTRA * fechado) * conta[1] and conta[1] < 1.35 * maior[1]


def test_as_pontas_do_ultimo_degrau_nas_cascas():
    """Chegada de viés: um lado do último degrau 12 cm mais curto, com um montante junto dele. A força entra num corrimão de cada vez, então cada ponta leva
    o maior dos dois casos. O parafuso e a solda recebem o quadro mais a parte local do montante; a chapa, que escoa, só o quadro (D-3723)."""
    b = _bench()

    def lados(menos):                                        # em torno da vertical: o último degrau, na ponta do lado da força e na outra, e o maior de todos
        c = b.Caso((6,), 1.0, 0.00475, 0.075, (13, 34), 0.008, True, menos=menos)
        a, q = np.abs(b.cascas(c)["degrau"][..., 1]), np.max([np.abs(b.quadro(c, x)["degrau"][..., 1]) for x in (False, True)], axis=0)
        return a[-1], q[-1], a.max(), q.max()
    (inteiro, _q, comum, no_quadro), curta, longa = lados((0.0, 0.0)), lados((0.12, 0.0)), lados((0.0, 0.12))
    assert curta[0][0] < 0.65 * inteiro[0]                   # a ponta curta, mais mole, leva menos também nas cascas
    local = cr.NA_ALMA * b.FORCA * (b.ALTURA + (b.H - b.TF) / 2)
    for cascas, quadro in ((max(curta[0][0], longa[0][1]), max(curta[1][0], longa[1][1])), (max(curta[0][1], longa[0][0]), max(curta[1][1], longa[1][0]))):
        assert cascas <= cr.DAS_CASCAS * quadro + local
        assert cascas / quadro <= comum / no_quadro          # sem a parte local, não falta mais do que nos outros degraus


def test_cada_ponta_do_ultimo_degrau_com_a_sua_mola():
    """A mola em torno da vertical é o braço dos parafusos ao quadrado sobre duas vezes a flecha da alma: com 95 em vez de 190 mm e a mesma flecha, um
    quarto. Travessa muito rígida, presa numa ponta e girada na outra de φ = 0,01: M = 0,01 / (1/k_a + 1/k_b), com 100 e 25: 0,2 kN·m."""
    assert cg.mola_de_lado(replace(FECHADO, entre=95.0), 243.0, 6.1) == pytest.approx(cg.mola_de_lado(FECHADO, 243.0, 6.1) / 4)
    for a, b, esperado in ((100.0, 25.0, 0.2), (25.0, 100.0, 0.2), (100.0, 100.0, 0.5)):
        t = qe.Travessa(0, 1, np.zeros(3), np.zeros(3), 1.0, 1.0, 1.0, (math.inf, a), np.eye(3), 1.0, mola_b=(math.inf, b))
        k = t.rigidez()
        # a ponta b anda o que for preciso para não haver cortante: giro 0,01 com momento igual nas duas pontas
        k = k[np.ix_((5, 7, 11), (5, 7, 11))]
        u = np.linalg.solve(k[1:2, 1:2], -k[1:2, 2:3] * 0.01)
        assert abs(k[0, 1] * u[0, 0] + k[0, 2] * 0.01) == pytest.approx(esperado, rel=1e-3)


# ------------------------------------------------------------------------------------------------ a escada
@pytest.mark.parametrize("prender", [cj.PARAFUSADO, cj.SOLDADO])
def test_frentes_da_chapa_soldadas_e_escada_antiga(prender):
    from estructo.aco import escadas as ed
    _p, e = _com_viga()
    c = _escada(e, prender=prender)
    soldas, nome = {x.id: x for x in e.soldas_metalicas}, {i: k for k, i in c.criadas.items()}
    presas = {nome[i] for k, j in c.criadas.items() if j in soldas and k.startswith(("SL", "SD")) and not k.startswith("SDG") for i in soldas[j].secundarias}
    ultimo = max(int(k[2:]) for k in c.criadas if k.startswith("DG") and k[2:].isdigit())
    assert {f"DG{k}{x}" for k in range(1, ultimo) for x in "FT"} & set(c.criadas) <= presas and f"DG{ultimo}F" in presas
    assert (f"DG{ultimo}R" in presas) == (prender == cj.PARAFUSADO)

    def feito():
        v = cj.conferir(c.tipo, c.parametros)
        chapas = {x.id: x for x in e.chapas_metalicas}
        return ed._ligacao_do_degrau(e, c, v, ed.CRITERIOS, chapas, chapas | soldas | {x.id: x for x in e.parafusos_metalicos}, lambda t: None)
    assert feito()[3].fechado and feito()[3].perna == (4.0 if prender == cj.PARAFUSADO else 5.0)
    alvo = c.criadas["DG2F"]
    for k, j in c.criadas.items():
        if k.startswith(("SL2", "SD")) and not k.startswith("SDG") and j in soldas and alvo in soldas[j].secundarias:
            soldas[j].secundarias.remove(alvo)
    assert not feito()[3].fechado


@pytest.mark.parametrize("prender", [cj.PARAFUSADO, cj.SOLDADO])
def test_a_escada_de_partida_passa_com_um_quilonewton_por_metro(prender):
    """Piso a 3,40 m, com o que vem marcado: chapa num lance e grade com um patamar, corrimão dos dois lados com 1,0 kN/m."""
    from estructo.aco import escadas as ed
    from estructo.aco import verificacao_edificio as ve
    from estructo.aplicacoes import pilares_do_modelo as pdm
    pasta = str(Path(__file__).parents[1] / "tools" / "bench")
    sys.path.insert(0, pasta)
    try:
        import capturar_as5
    finally:
        sys.path.remove(pasta)
    p, e = capturar_as5.mezanino(prender=prender)
    r = ve.verificar(p, e, pdm.portico_resolvido(p, e))
    dela = [x for x in r.perfis if x.tipo == ed.CORRIMAO]
    assert len(dela) == 2 and all(0.5 < max(v.aproveitamento for v in x.verificacoes) <= 1.0 for x in dela)
    assert [(x.nome, v.nome) for x in r.perfis for v in x.verificacoes if v.aproveitamento > 1.0] == []


def test_rodape_do_patamar_com_a_longarina_acima_do_piso():
    """O U 12" passa 115 mm do piso do patamar e faz de rodapé; no U 8" o rodapé continua."""
    from tests.test_escada_metalica_as5 import _por, sem_contato
    for longarina, tem in (('U 12" × 30,80', False), ('U 8" × 17,10', True)):
        _p, e = _com_viga()
        c = _escada(e, longarina=longarina)
        g = _por(e, cj.GUARDA_CORPO, base=[c.barras["LE1"]])
        assert ("RD2" in g.criadas) == tem and {"RD1", "RD3"} <= set(g.criadas) and sem_contato(e) == []


def test_sem_placa_no_pe_a_longarina_gira_ali():
    """Sem ligação que a prenda ao giro, a torção do pé vai pelos degraus: a escada fica mais solicitada."""
    from estructo.aco import escadas as ed
    from estructo.aco import verificacao_edificio as ve
    from estructo.aplicacoes import pilares_do_modelo as pdm
    from tests.test_escada_metalica_as5 import _por
    pior = []
    for pe, apaga in ((cj.CHUMBADO, False), (cj.SEM_CHAPA, False), (cj.CHUMBADO, True)):
        p, e = _com_viga()
        c = _por(e, cj.ESCADA, [(6.0, -8.0, 0.0), (6.0, 0.0, 6.0)], pe=pe)
        _por(e, cj.GUARDA_CORPO, base=[c.barras["LE1"]])
        if apaga:                                        # a placa tirada do modelo à mão vale como a escada sem placa
            e.chapas_metalicas = [x for x in e.chapas_metalicas if x.id != c.criadas["PBE"]]
        r = ve.verificar(p, e, pdm.portico_resolvido(p, e))
        pior.append({v.nome: v.aproveitamento for x in r.perfis if x.tipo == ed.CORRIMAO for v in x.verificacoes})
    com, sem, apagada = pior
    assert apagada == pytest.approx(sem, rel=0.02)
    assert sem["Longarina com a força no corrimão"] > 1.02 * com["Longarina com a força no corrimão"]
