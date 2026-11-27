"""Detalhamento da armadura de punção em planta (detalhamento.py): gabaritos das seções 2.1 e 2.2
da especificação das fases 3 e 4 (D21 revisada, D22, D23, D26 e D27), verificações comuns nas 9
posições, pilar circular, aberturas, studs, cobrimento e o modelo do desenho."""

import itertools
import math
from collections import Counter
from dataclasses import replace

import pytest

from estructo.puncao.calcpunc import detalhamento as dt
from estructo.puncao.calcpunc import geometria as geo
from estructo.puncao.calcpunc import parametros as pm
from estructo.puncao.calcpunc import projeto as pj

NBR_PENTE = pm.CRITERIOS_NBR.com(detalhe_estribo=pm.PENTE)
MEMORIAL = [["C1", 20.0, 7.0, 5.0]]          # Fk 20, Mxk 7, Myk 5 (MEMORIAL-EXEMPLO COM ARMADURA)
E, D, I, S = pm.ESQUERDA, pm.DIREITA, pm.INFERIOR, pm.SUPERIOR
TOL = 1e-6


def resultado(crit=pm.CRITERIOS_NBR, cargas=None, posicao="interno", tipo=pm.ESTRIBO, phi=8.0,
              furos=None, circular=False, **laje):
    """Pilar 50 × 20 do PILAR_EXEMPLO (h 18, d 15, c 2,5), com as mudanças pedidas."""
    p = pj.novo_pilar("P1")
    p["posicao"] = posicao
    if cargas is not None:
        p["carregamentos"] = cargas
    if furos is not None:
        p["furos"] = furos
    if circular:
        p["secao"], p["diametro"] = "circular", 40.0
    p["puncao"]["tipo"], p["puncao"]["phi"] = tipo, phi
    p["laje"].update(laje)
    res, erro = pj.calcular_pilar(p, crit)
    assert erro is None, erro
    return res


def detalhe(*args, **kwargs) -> dt.Detalhamento:
    det = dt.detalhar(resultado(*args, **kwargs))
    assert det is not None
    return det


def dados(**mudancas) -> dt.DadosDetalhe:
    """O pilar do memorial (n 13, 4 linhas de 7 + 11k) sem o Resultado, preset alternativo."""
    base = dt.DadosDetalhe(pilar="P1", b=50.0, h=20.0, livres=frozenset(), tipo=pm.ESTRIBO,
                           phi=8.0, n=13, n_linhas=4, so=7.0, sr=11.0, se=30.0, d=15.0,
                           h_laje=18.0, cobrimento=2.5, crit=pm.CRITERIOS_ALTERNATIVO)
    return replace(base, **mudancas)


def rotulos(det):
    return [p.rotulo for p in det.posicoes]


def coordenadas(det, faces, eixo):
    return sorted(round(getattr(a, eixo), 2) for a in det.alinhamentos
                  if a.origem == dt.FACE and a.face in faces)


def angulo(a) -> float:
    return round(math.degrees(math.atan2(a.uy, a.ux)), 6)


def distancia_ao_pilar(x, y, b=50.0, h=20.0) -> float:
    dx, dy = max(abs(x) - b / 2, 0.0), max(abs(y) - h / 2, 0.0)
    return math.hypot(dx, dy)


# ---------------------------------------------------------------- critérios novos


def test_criterios_novos_padroes_e_presets():
    c = pm.Criterios()
    assert c.detalhe_estribo == pm.FECHADO == "fechado"
    assert (c.phi_porta_estribo, c.prolongamento_porta_estribo) == (8.0, 10.0)
    assert (c.gancho_fechado_fator_phi, c.gancho_fechado_minimo) == (5.0, 5.0)
    assert c.comprimento_adicional == 0.0
    assert pm.CRITERIOS_NBR.detalhe_estribo == pm.FECHADO
    assert pm.CRITERIOS_ALTERNATIVO.detalhe_estribo == pm.PENTE == "pente"
    assert set(pm.NOME_DETALHE) == {pm.FECHADO, pm.PENTE}
    for campo in ("detalhe_estribo", "phi_porta_estribo", "prolongamento_porta_estribo",
                  "gancho_fechado_fator_phi", "gancho_fechado_minimo", "comprimento_adicional"):
        assert pm.ROTULOS_CRITERIOS[campo]


@pytest.mark.parametrize("valor, esperado", [("pente", "pente"), ("fechado", "fechado"),
                                             ("cruz", "fechado"), (3, "fechado"),
                                             (None, "fechado"), (["pente"], "fechado")])
def test_saneado_detalhe_estribo(valor, esperado):
    assert pm.Criterios(detalhe_estribo=valor).saneado().detalhe_estribo == esperado


def test_saneado_porta_estribo_e_gancho():
    c = pm.Criterios(phi_porta_estribo=7.0, prolongamento_porta_estribo=-1.0,
                     gancho_fechado_fator_phi="x", gancho_fechado_minimo=0.0).saneado()
    assert c.phi_porta_estribo == 8.0                 # só bitolas comerciais
    assert c.prolongamento_porta_estribo == 10.0
    assert c.gancho_fechado_fator_phi == 5.0
    assert c.gancho_fechado_minimo == 0.0
    c = pm.Criterios(phi_porta_estribo=10, prolongamento_porta_estribo=15).saneado()
    assert (c.phi_porta_estribo, c.prolongamento_porta_estribo) == (10.0, 15.0)
    assert isinstance(c.phi_porta_estribo, float)


def test_estilo():
    assert dt.estilo(pm.STUD, pm.CRITERIOS_NBR) == dt.STUDS
    assert dt.estilo(pm.STUD, pm.CRITERIOS_ALTERNATIVO) == dt.STUDS
    assert dt.estilo(pm.ESTRIBO, pm.CRITERIOS_NBR) == dt.FECHADO
    assert dt.estilo(pm.ESTRIBO, pm.CRITERIOS_ALTERNATIVO) == dt.PENTE
    assert dt.estilo(pm.ESTRIBO, NBR_PENTE) == dt.PENTE
    assert dt.estilo(pm.ESTRIBO, pm.CRITERIOS_NBR, circular=True) == dt.PENTE


def test_bitola():
    assert [dt.bitola(b) for b in (5.0, 6.3, 8.0, 10.0, 12.5)] == ["5", "6,3", "8", "10", "12,5"]


# ---------------------------------------------------------------- 2.1 alinhamentos radiais (D21)


def test_gabarito_referencia_exemplo():
    """Captura da interface de referência: 10 pentes de 2 pernas, sem leques."""
    det = detalhe(pm.CRITERIOS_ALTERNATIVO)
    assert det.estilo == dt.PENTE
    assert (det.n_calculo, det.n_linhas, det.distancias) == (8, 2, [7.0, 18.0])
    assert det.partes_canto == 1
    assert det.espacamento_c1 == pytest.approx(30.0)
    assert det.n_detalhado == len(det.alinhamentos) == 10
    assert not [a for a in det.alinhamentos if a.origem == dt.CANTO]
    assert Counter(a.face for a in det.alinhamentos) == {I: 3, S: 3, E: 2, D: 2}
    assert coordenadas(det, (I, S), "x0") == [-25, -25, 0, 0, 25, 25]
    assert coordenadas(det, (E, D), "y0") == [-10, -10, 10, 10]
    assert rotulos(det) == ["10 N1 Ø8 C=52"]
    assert det.posicoes[0].segmentos == [7, 13, 12, 13, 7]
    assert (det.ponta, det.horizontal, det.altura) == (7.0, 12.0, 13.0)
    assert det.pernas_por_linha == [10, 10]
    assert det.avisos == []


def test_gabarito_referencia_memorial():
    """DET-ARMADURA.jpg: 24 pentes de 4 pernas, leques de 3 partes (30° e 60°)."""
    det = detalhe(pm.CRITERIOS_ALTERNATIVO, MEMORIAL)
    assert (det.n_calculo, det.n_linhas, det.distancias) == (13, 4, [7.0, 18.0, 29.0, 40.0])
    assert det.partes_canto == 3
    assert det.espacamento_c1 == pytest.approx(math.pi / 2 * 30.0 / 3)       # 47,12/3 = 15,71
    assert det.n_detalhado == len(det.alinhamentos) == 24
    assert Counter(a.face for a in det.alinhamentos) == {I: 5, S: 5, E: 3, D: 3, None: 8}
    assert coordenadas(det, (I,), "x0") == [-25, -12.5, 0, 12.5, 25]
    assert coordenadas(det, (S,), "x0") == [-25, -12.5, 0, 12.5, 25]
    assert coordenadas(det, (E,), "y0") == [-10, 0, 10]
    assert coordenadas(det, (D,), "y0") == [-10, 0, 10]
    cantos = [a for a in det.alinhamentos if a.origem == dt.CANTO]
    assert sorted(angulo(a) for a in cantos) == [-150, -120, -60, -30, 30, 60, 120, 150]
    for a in cantos:
        assert (abs(a.x0), abs(a.y0)) == (25.0, 10.0)
        assert a.face is None
    a30 = next(a for a in cantos if angulo(a) == 30)
    assert (a30.x0, a30.y0) == (25.0, 10.0)
    ultima = a30.pernas[-1]
    assert (ultima.x, ultima.y, ultima.linha) == (pytest.approx(25 + 40 * math.cos(math.pi / 6)),
                                                  pytest.approx(30.0), 4)
    assert rotulos(det) == ["24 N1 Ø8 C=102"]
    assert det.posicoes[0].segmentos == [7, 13, 12, 13, 12, 13, 12, 13, 7]
    assert det.comprimento_total == pytest.approx(24.48)
    assert f"{det.massa:.2f}" == "9.66"
    assert det.espacamento_ultima == pytest.approx(40 * (math.pi / 2) / 3)


def test_gabarito_nbr_pente():
    det = detalhe(NBR_PENTE)
    assert det.estilo == dt.PENTE
    assert (det.n_calculo, det.n_linhas, det.distancias[-1]) == (8, 3, 29.0)
    assert det.partes_canto == 2
    assert det.espacamento_c1 == pytest.approx(math.pi / 2 * 30.0 / 2)       # 23,56
    assert Counter(a.face for a in det.alinhamentos) == {I: 4, S: 4, E: 2, D: 2, None: 4}
    assert sorted(angulo(a) for a in det.alinhamentos if a.origem == dt.CANTO) == [-135, -45,
                                                                                  45, 135]
    assert det.n_detalhado == 16
    assert det.ponta == 8.0
    assert rotulos(det) == ["16 N1 Ø8 C=79"]
    assert det.posicoes[0].segmentos == [8, 13, 12, 13, 12, 13, 8]
    assert det.posicoes[0].comprimento == 79.0


def test_pente_cada_alinhamento_uma_peca_com_todas_as_linhas():
    det = detalhe(pm.CRITERIOS_ALTERNATIVO, MEMORIAL)
    assert len(det.pecas) == 24
    for peca, al in zip(sorted(det.pecas, key=lambda p: p.pontos), sorted(
            det.alinhamentos, key=lambda a: (a.pernas[0].x, a.pernas[0].y))):
        assert peca.forma == dt.F_PENTE and peca.posicao == "N1"
        assert [p.linha for p in peca.pernas] == [1, 2, 3, 4]
        assert peca.pontos == [(peca.pernas[0].x, peca.pernas[0].y),
                               (peca.pernas[-1].x, peca.pernas[-1].y)]


def test_comprimento_adicional():
    crit = NBR_PENTE.com(comprimento_adicional=2.0)
    det = detalhe(crit)
    assert det.altura == 15.0
    assert det.posicoes[0].segmentos == [8, 15, 12, 15, 12, 15, 8]
    assert rotulos(det) == ["16 N1 Ø8 C=85"]
    det = detalhe(pm.CRITERIOS_NBR.com(comprimento_adicional=2.0))
    assert det.posicoes[0].segmentos == [20, 15, 5]
    assert det.posicoes[0].comprimento == 2 * (20 + 15) + 10


# ---------------------------------------------------------------- 2.2 estribos fechados (D26, D27)


def test_gabarito_nbr_fechado_exemplo():
    det = detalhe()
    assert det.estilo == dt.FECHADO
    assert (det.n_calculo, det.n_linhas, det.distancias) == (8, 3, [7.0, 18.0, 29.0])
    # faces de 50: 2 faixas de 19 (19,07 → 19 inteiro, eixos a 19 − 0,8 − 1,6 = 16,6), rentes
    # às faces laterais do pilar (eixo a Øp/2 + Ø = 1,2 da quina); faces de 20: 1 faixa de 20,
    # rente às duas faces (D26, nota de 11/10/2026)
    assert coordenadas(det, (I,), "x0") == [-23.8, -7.2, 7.2, 23.8]
    assert coordenadas(det, (S,), "x0") == [-23.8, -7.2, 7.2, 23.8]
    assert coordenadas(det, (E,), "y0") == [-8.8, 8.8]
    assert coordenadas(det, (D,), "y0") == [-8.8, 8.8]
    assert rotulos(det) == ["14 N1 Ø8 C/11 C=76", "4x3 N2 Ø8 C/11 C=74",
                            "4x2 N3 Ø8 C=98 (porta-estribo)", "2x2 N4 Ø8 C=128 (porta-estribo)",
                            "8x2 N5 Ø8 C=27 (porta-estribo)"]
    n1, n2, n3, n4, n5 = det.posicoes
    # N1: 2 faixas laterais × 3 linhas + 4 faixas de canto (D28) × 2 linhas, todas de 20
    assert (n1.forma, n1.segmentos, n1.quantidade, n1.n_pernas) == (dt.F_FECHADO, [20, 13, 5],
                                                                   14, 2)
    assert (n2.forma, n2.segmentos, n2.quantidade) == (dt.F_FECHADO, [19, 13, 5], 12)
    assert (n1.comprimento, n2.comprimento) == (76.0, 74.0)
    assert (n3.forma, n3.segmentos, n3.quantidade, n3.n_pernas) == (dt.F_RETA, [98], 8, 0)
    assert (n4.forma, n4.segmentos, n4.quantidade) == (dt.F_RETA, [128], 4)
    assert (n5.forma, n5.segmentos, n5.quantidade) == (dt.F_RETA, [27], 16)
    assert det.n_detalhado == 12
    assert det.pernas_por_linha == [12, 20, 20]             # cantos nas linhas 2 e 3
    assert (det.altura, det.gancho, det.phi_porta, det.prolongamento) == (13.0, 5.0, 8.0, 10.0)
    assert det.delta == pytest.approx(2.5 + 0.4 + 0.8)          # c + Øp/2 + Ø (D23)
    assert det.espacamento_faces == pytest.approx(17.6)        # faces de 20: eixos a 17,6
    assert det.espacamento_ultima == pytest.approx(17.6)
    assert not any("Nos cantos" in a for a in det.avisos)
    assert det.comprimento_total == pytest.approx(
        (14 * 76 + 12 * 74 + 8 * 98 + 4 * 128 + 16 * 27) / 100)


def test_fechado_pecas_estribos_e_porta_estribos():
    det = detalhe()
    estribos = [p for p in det.pecas if p.forma == dt.F_FECHADO and p.canto is None]
    retas = [p for p in det.pecas if p.forma == dt.F_RETA and p.canto is None]
    assert len(estribos) == 18 and len(retas) == 6
    for e in estribos:
        (xa, ya), (xb, yb) = e.pontos
        assert [(p.x, p.y) for p in e.pernas] == e.pontos
        assert e.pernas[0].linha == e.pernas[1].linha
        r = det.distancias[e.pernas[0].linha - 1]
        if e.face in (I, S):                            # paralelo à face, a r_k dela
            assert ya == yb == pytest.approx((-1 if e.face == I else 1) * (10 + r))
            assert abs(xb - xa) == pytest.approx(19 - 0.8 - 1.6)
            assert e.posicao == "N2"
        else:
            assert xa == xb == pytest.approx((-1 if e.face == E else 1) * (25 + r))
            assert abs(yb - ya) == pytest.approx(20 - 0.8 - 1.6)
            assert e.posicao == "N1"
    # faixas em cruz: eixos 1–2 e 3–4 de cada face, nunca o vão do meio; a face externa do
    # estribo das pontas fica rente à face lateral do pilar (x = ±25)
    faixas = {tuple(sorted(round(x, 2) for x, _ in e.pontos)) for e in estribos if e.face == I}
    assert faixas == {(-23.8, -7.2), (7.2, 23.8)}
    for r in retas:
        assert r.camadas == 2 and r.pernas == []
        (xa, ya), (xb, yb) = sorted(r.pontos)
        if r.posicao == "N3":                           # verticais, contínuas pelo pilar
            assert xa == xb and (ya, yb) == (pytest.approx(-49), pytest.approx(49))
        else:
            assert r.posicao == "N4"
            assert ya == yb and (xa, xb) == (pytest.approx(-64), pytest.approx(64))


def test_fechado_largura_da_planta_e_do_croqui():
    """D26 (nota de 11/10/2026): a largura externa do estribo na planta (distância entre eixos
    + Øp + 2Ø) é exatamente a inteira do croqui, e nenhum estribo sobressai das faces laterais
    do pilar nem passa do cobrimento junto às bordas livres."""
    for posicao in pm.NOME_POSICAO:
        for cargas in (None, MEMORIAL):
            det = detalhe(pm.CRITERIOS_NBR, cargas, posicao)
            sobra = det.phi_porta / 20.0 + det.phi / 10.0
            por_nome = {p.nome: p for p in det.posicoes}
            for e in det.pecas:
                if e.forma != dt.F_FECHADO:
                    continue
                (xa, ya), (xb, yb) = e.pontos
                largura = math.hypot(xb - xa, yb - ya) + 2.0 * sobra
                assert largura == pytest.approx(por_nome[e.posicao].segmentos[0])
                assert largura == pytest.approx(round(largura))
                if e.canto is None:
                    # a face externa do estribo não passa das faces laterais do pilar
                    if e.face in (I, S):
                        assert max(abs(xa), abs(xb)) + sobra <= 25.0 + 1e-6
                    else:
                        assert max(abs(ya), abs(yb)) + sobra <= 10.0 + 1e-6


def test_faixas_de_canto_a_45_graus():
    """D28 (ENG-2): nos quatro cantos do pilar interno, uma faixa a 45° com dois porta-estribos
    paralelos à diagonal, estribos perpendiculares a ela a so + (k − 1)·sr do canto, só nas
    linhas em que a faixa fica 2 cm livre das faixas das faces, largura das faces laterais (20)
    e pernas a ≤ 2d das faixas das faces na última linha; porta-estribos retos, fora do pilar,
    no quantitativo e na massa."""
    det = detalhe()
    assert len(det.faixas_canto) == 4
    sobra = 0.4 + 0.8
    for fc in det.faixas_canto:
        assert abs(fc.ux) == abs(fc.uy) == pytest.approx(math.sqrt(0.5))
        assert (abs(fc.x), abs(fc.y)) == (25.0, 10.0)
        assert fc.largura == 20.0
        a, b = fc.eixos
        assert (a.origem, a.face) == (dt.CANTO, None)
        assert math.hypot(b.x0 - a.x0, b.y0 - a.y0) == pytest.approx(20 - 2 * sobra)
        for p, q in zip(a.pernas, b.pernas):
            r = det.distancias[p.linha - 1]
            meio = ((p.x + q.x) / 2, (p.y + q.y) / 2)
            assert meio == (pytest.approx(fc.x + r * fc.ux), pytest.approx(fc.y + r * fc.uy))
            # estribo perpendicular à diagonal
            assert (q.x - p.x) * fc.ux + (q.y - p.y) * fc.uy == pytest.approx(0.0)
        # linha 1 (r = 7) fica de fora: 7 < 8,8 + 1,2 + 2·√2
        assert [p.linha for p in a.pernas] == [2, 3]
        # a face externa do estribo fica ≥ 2 cm além dos planos das faces do pilar
        for p in a.pernas + b.pernas:
            for s in (1.0, -1.0):
                x = p.x + s * sobra * (-fc.uy)
                y = p.y + s * sobra * fc.ux
                assert abs(x) >= 25.0 + dt.FOLGA_CANTO - 1e-6 or abs(y) >= 10.0 + \
                    dt.FOLGA_CANTO - 1e-6
        assert fc.vao <= det.se
        assert fc.trecho[1] == pytest.approx(29.0 + 10.0)
    retas = [r for r in det.pecas if r.forma == dt.F_RETA and r.canto is not None]
    assert len(retas) == 8 and all(r.camadas == 2 for r in retas)
    for r in retas:
        (xa, ya), (xb, yb) = r.pontos
        assert abs(abs(xb - xa) - abs(yb - ya)) < 1e-9          # a 45°
        assert distancia_ao_pilar(xa, ya) > 0 and distancia_ao_pilar(xb, yb) > 0
        assert math.hypot(xb - xa, yb - ya) == pytest.approx(39.0 - (8.8 + 0.4
                                                                     + 2 * math.sqrt(2)))
    n5 = det.posicoes[-1]
    assert (n5.nome, n5.quantidade, n5.segmentos) == ("N5", 16, [27.0])
    assert det.por_bitola[8.0][0] == pytest.approx(det.comprimento_total)
    assert det.massa == pytest.approx(det.comprimento_total * pm.massa_linear(8.0))


def test_faixas_de_canto_so_nos_cantos_voltados_para_a_laje():
    """Borda livre em cima: só os dois cantos de baixo; canto de pilar (livres em cima e à
    esquerda): só o de baixo à direita."""
    for posicao, cantos in (("borda_superior", {(1, -1), (-1, -1)}),
                            ("canto_sup_esq", {(1, -1)})):
        det = detalhe(posicao=posicao)
        assert {(round(math.copysign(1, fc.ux)), round(math.copysign(1, fc.uy)))
                for fc in det.faixas_canto} == cantos


def test_fechado_largura_arredonda_para_baixo_quando_nao_cabe():
    """Uma faixa só na face: a largura inteira não passa do trecho (para baixo), e os eixos ficam
    centrados nele."""
    det = dt.detalhar_fechado(dados(crit=pm.CRITERIOS_NBR, h=21.5))
    esq = sorted(a.y0 for a in det.alinhamentos if a.face == E)
    sobra = 0.4 + 0.8
    assert len(esq) == 2
    assert esq[1] - esq[0] + 2 * sobra == pytest.approx(21.0)        # 21,5 → 21
    assert esq[0] == pytest.approx(-esq[1])


def test_gabarito_nbr_fechado_memorial():
    det = detalhe(pm.CRITERIOS_NBR, MEMORIAL)
    assert (det.n_calculo, det.n_linhas, det.distancias[-1]) == (13, 4, 40.0)
    # 3 faixas de 12 (11,92 → 12), as das pontas rentes às faces laterais, vãos de 7 entre elas
    assert coordenadas(det, (I,), "x0") == [-23.8, -14.2, -4.8, 4.8, 14.2, 23.8]
    assert coordenadas(det, (E,), "y0") == [-8.8, 8.8]
    # cantos (D28): faixas de 20 (as das faces laterais), estribos nas linhas 2 a 4
    assert rotulos(det) == ["6x4 N1 Ø8 C/11 C=60", "20 N2 Ø8 C/11 C=76",
                            "6x2 N3 Ø8 C=120 (porta-estribo)", "2x2 N4 Ø8 C=150 (porta-estribo)",
                            "8x2 N5 Ø8 C=38 (porta-estribo)"]
    assert det.posicoes[0].segmentos == [12, 13, 5]
    assert det.n_detalhado == 16
    assert det.pernas_por_linha == [16, 24, 24, 24]
    assert det.espacamento_ultima <= det.se


def test_fechado_ordem_das_posicoes():
    """Estribos primeiro, depois porta-estribos (os das faces, depois os das faixas de canto,
    D28); em cada grupo, mais peças primeiro e, no empate, a maior (como os gabaritos: N3 = 4x2
    C=98 antes de N4 = 2x2 C=128)."""
    for det in (detalhe(), detalhe(pm.CRITERIOS_NBR, MEMORIAL)):
        formas = [p.forma for p in det.posicoes]
        assert formas == sorted(formas, key=lambda f: f == dt.F_RETA)
        canto = {q.posicao for q in det.pecas if q.canto is not None and q.forma == dt.F_RETA}
        retas = [p for p in det.posicoes if p.forma == dt.F_RETA]
        assert [p.nome in canto for p in retas] == sorted(p.nome in canto for p in retas)
        for grupo in ([p for p in det.posicoes if p.forma == dt.F_FECHADO],
                      [p for p in retas if p.nome not in canto]):
            chaves = [(-p.quantidade, -p.comprimento) for p in grupo]
            assert chaves == sorted(chaves)
        assert [p.nome for p in det.posicoes] == [f"N{i}" for i in range(1, 6)]


def test_fechado_criterios_do_porta_estribo_e_do_gancho():
    crit = pm.CRITERIOS_NBR.com(phi_porta_estribo=10.0, prolongamento_porta_estribo=15.0,
                                gancho_fechado_minimo=7.0)
    det = detalhe(crit)
    # largura das faces de 20: 20 − 2·(0,5 + 0,8) = 17,4 entre eixos; gancho máx(4; 7) = 7
    assert det.posicoes[0].segmentos == [20, 13, 7]
    assert det.posicoes[0].comprimento == 2 * (20 + 13) + 14
    assert rotulos(det)[2:] == ["4x2 N3 Ø10 C=108 (porta-estribo)",
                                "2x2 N4 Ø10 C=138 (porta-estribo)",
                                "8x2 N5 Ø10 C=32 (porta-estribo)"]
    assert set(det.por_bitola) == {8.0, 10.0}
    crit = pm.CRITERIOS_NBR.com(gancho_fechado_fator_phi=10.0)
    assert detalhe(crit).gancho == 8.0                  # 10·Ø8 = 8 cm > 5 cm


POSICOES_BORDA = [p for p in pm.NOME_POSICAO if p != "interno"]


@pytest.mark.parametrize("posicao", POSICOES_BORDA)
@pytest.mark.parametrize("cargas", [None, MEMORIAL])
def test_fechado_bordas_e_cantos(posicao, cargas):
    res = resultado(pm.CRITERIOS_NBR, cargas, posicao)
    det = dt.detalhar(res)
    livres = res.entrada.pilar.livres
    c, delta = 2.5, det.delta
    r_ult, ext = det.distancias[-1], det.prolongamento
    assert livres and det.estilo == dt.FECHADO
    assert not {a.face for a in det.alinhamentos} & livres
    assert all(conta >= det.n_calculo for conta in det.pernas_por_linha)
    pernas = [(p.x, p.y) for a in det.alinhamentos for p in a.pernas]
    origens = [(a.x0, a.y0) for a in det.alinhamentos]
    pontas = [q for r in det.pecas if r.forma == dt.F_RETA for q in r.pontos]
    limites = {E: (0, -25.0, 1), D: (0, 25.0, -1), I: (1, -10.0, 1), S: (1, 10.0, -1)}
    for lado in livres:
        k, borda, sinal = limites[lado]
        # nada além da borda livre: pernas e eixos a δ dela, barras a c
        assert all(sinal * (q[k] - borda) >= delta - TOL for q in pernas + origens)
        assert all(sinal * (q[k] - borda) >= c - TOL for q in pontas)
        # o eixo mais perto da borda livre fica a δ dela
        assert min(sinal * (q[k] - borda) for q in origens) == pytest.approx(delta)
        # δ = c + Øp/2 + Ø: a face externa do estribo, que envolve o porta-estribo, fica a c
        # da borda livre, e o próprio porta-estribo também (NBR 7.4.7, D23)
        sobra = det.phi_porta / 20.0 + det.phi / 10.0
        assert delta == pytest.approx(c + sobra)
        for r in det.pecas:
            if r.forma != dt.F_FECHADO:
                continue
            (xa, ya), (xb, yb) = r.pontos
            comp = math.hypot(xb - xa, yb - ya)
            ux, uy = (xb - xa) / comp, (yb - ya) / comp
            for q in ((xa - sobra * ux, ya - sobra * uy), (xb + sobra * ux, yb + sobra * uy)):
                assert sinal * (q[k] - borda) >= c - TOL
        assert all(sinal * (q[k] - borda) >= c + det.phi_porta / 20.0 - TOL for q in origens)
    # faixas a 45° (D28) só nos cantos voltados para a laje, fora do pilar
    cantos_laje = {(sx, sy) for sx, fx in ((1, D), (-1, E)) for sy, fy in ((1, S), (-1, I))
                   if fx not in livres and fy not in livres}
    assert {(math.copysign(1, fc.ux), math.copysign(1, fc.uy)) for fc in det.faixas_canto
            if fc.eixos} == cantos_laje
    for r in det.pecas:
        if r.canto is not None:
            for x, y in r.pontos:
                assert distancia_ao_pilar(x, y) > 0.0
    for a in (a for a in det.alinhamentos if a.origem == dt.FACE):
        oposta = {E: D, D: E, I: S, S: I}[a.face]
        barra = next(r for r in det.pecas if r.forma == dt.F_RETA
                     and any(math.isclose(q[0], a.x0, abs_tol=1e-6) if a.face in (I, S)
                             else math.isclose(q[1], a.y0, abs_tol=1e-6) for q in r.pontos))
        k = 1 if a.face in (I, S) else 0
        meio = 10.0 if a.face in (I, S) else 25.0
        sinal = -1 if a.face in (I, E) else 1
        valores = sorted(q[k] * sinal for q in barra.pontos)
        assert valores[1] == pytest.approx(meio + r_ult + ext)          # ponta de fora
        if oposta in livres:
            assert valores[0] == pytest.approx(-(meio - c))          # face oposta − c
        else:
            assert valores[0] == pytest.approx(-(meio + r_ult + ext))   # contínua


def test_fechado_interno_todas_as_barras_continuas():
    det = detalhe()
    for r in det.pecas:
        if r.forma == dt.F_RETA:
            (xa, ya), (xb, yb) = r.pontos
            if r.canto is not None:                     # faixas de canto (D28): fora do pilar
                assert distancia_ao_pilar(xa, ya) > 0 and distancia_ao_pilar(xb, yb) > 0
            elif xa == xb:                              # vertical, de −(10 + 39) a +(10 + 39)
                assert ya == pytest.approx(-yb) and abs(ya) == pytest.approx(49.0)
            else:                                       # horizontal, de −64 a +64
                assert ya == yb and xa == pytest.approx(-xb) and abs(xa) == pytest.approx(64.0)


def test_fechado_aviso_de_canto_so_acima_de_2d():
    """D28: com a faixa a 45°, o aviso dos cantos só sai quando a distância entre pernas
    vizinhas na última linha ainda passa de 2d; o antigo aviso «sem armadura nos cantos» não
    existe mais."""
    for posicao in pm.NOME_POSICAO:
        det = detalhe(pm.CRITERIOS_NBR, None, posicao)
        assert not any("sem armadura nos cantos" in a for a in det.avisos)
        avisa = any("Nos cantos do pilar" in a for a in det.avisos)
        assert avisa == any(fc.vao > det.se + TOL for fc in det.faixas_canto)
    # 4 linhas (r = 40): a faixa de 20 fecha os cantos do 50 × 20 (pernas a ≤ 2d)
    det = detalhe(pm.CRITERIOS_NBR, MEMORIAL)
    assert all(fc.eixos and fc.vao <= det.se for fc in det.faixas_canto)
    assert not any("Nos cantos do pilar" in a for a in det.avisos)
    # 8 linhas (r = 84): uma faixa só, com vão ≤ 2d entre os porta-estribos, não fecha o canto
    det = dt.detalhar_fechado(dados(crit=pm.CRITERIOS_NBR, n_linhas=8))
    assert all(fc.vao > det.se for fc in det.faixas_canto)
    assert any("Nos cantos do pilar, mesmo com as faixas a 45°" in a for a in det.avisos)
    assert det.espacamento_ultima == pytest.approx(max(fc.vao for fc in det.faixas_canto))
    # 1 linha (r = 7): as pernas das faces já ficam a (7 + 1,2)·√2 = 11,6 ≤ 30 no canto, sem
    # faixa a 45°
    det = dt.detalhar_fechado(dados(crit=pm.CRITERIOS_NBR, n=8, n_linhas=1, so=7.0))
    assert all(not fc.eixos for fc in det.faixas_canto)
    assert det.faixas_canto[0].vao == pytest.approx(8.2 * math.sqrt(2))
    assert det.espacamento_ultima == pytest.approx(17.6)      # faces de 20: eixos a 17,6
    assert not any("Nos cantos do pilar" in a for a in det.avisos)


# ---------------------------------------------------------------- 2.3 verificações comuns


ESTILOS = {"pente": (NBR_PENTE, pm.ESTRIBO), "fechado": (pm.CRITERIOS_NBR, pm.ESTRIBO),
           "alternativo": (pm.CRITERIOS_ALTERNATIVO, pm.ESTRIBO), "studs": (pm.CRITERIOS_NBR, pm.STUD)}


# volta anti-horária em torno do pilar: face inferior, canto inferior direito, face direita...
_VOLTA = {I: 0, D: 2, S: 4, E: 6}
_CANTO_NA_VOLTA = {(1, -1): 1, (1, 1): 3, (-1, 1): 5, (-1, -1): 7}


def _na_volta(a) -> int:
    if a.face is not None:
        return _VOLTA[a.face]
    return _CANTO_NA_VOLTA[(1 if a.x0 > 0 else -1, 1 if a.y0 > 0 else -1)]


def _vizinhos_radiais(det, livres):
    """Pares de alinhamentos vizinhos na volta em torno do pilar, sem os que atravessam uma
    face de borda livre."""
    als = det.alinhamentos
    pares = []
    for a, b in zip(als, als[1:] + als[:1]):
        i, j = _na_volta(a), _na_volta(b)
        passa = [(i + k) % 8 for k in range(1, (j - i) % 8)]
        if not any(k % 2 == 0 and [f for f, v in _VOLTA.items() if v == k][0] in livres
                   for k in passa):
            pares.append((a, b))
    return pares


@pytest.mark.parametrize("posicao", list(pm.NOME_POSICAO))
@pytest.mark.parametrize("estilo", list(ESTILOS))
@pytest.mark.parametrize("cargas", [None, MEMORIAL])
def test_verificacoes_comuns(posicao, estilo, cargas):
    crit, tipo = ESTILOS[estilo]
    res = resultado(crit, cargas, posicao, tipo)
    det = dt.detalhar(res)
    assert det is not None
    livres = res.entrada.pilar.livres
    assert det.estilo == {"pente": dt.PENTE, "alternativo": dt.PENTE, "fechado": dt.FECHADO,
                          "studs": dt.STUDS}[estilo]
    assert det.n_calculo == res.armadura.n and det.n_linhas == res.armadura.n_linhas
    # pernas por linha ≥ n (sem aberturas)
    assert len(det.pernas_por_linha) == det.n_linhas
    assert all(conta >= det.n_calculo for conta in det.pernas_por_linha)
    assert det.retiradas == 0
    # pernas fora do pilar, à distância da sua linha, e dentro da laje; nas faixas a 45° dos
    # cantos (D28), as últimas linhas, com o estribo a r do canto ao longo da diagonal
    for a in det.alinhamentos:
        if a.origem == dt.CANTO and det.estilo == dt.FECHADO:
            fc = next(fc for fc in det.faixas_canto if a in fc.eixos)
            linhas = [p.linha for p in a.pernas]
            assert linhas == list(range(linhas[0], det.n_linhas + 1))
            for p in a.pernas:
                assert distancia_ao_pilar(p.x, p.y) > 0.0
                assert (p.x - fc.x) * fc.ux + (p.y - fc.y) * fc.uy == pytest.approx(
                    det.distancias[p.linha - 1])
            continue
        assert [p.linha for p in a.pernas] == list(range(1, det.n_linhas + 1))
        for p in a.pernas:
            assert distancia_ao_pilar(p.x, p.y) == pytest.approx(det.distancias[p.linha - 1])
            if E in livres:
                assert p.x >= -25 + det.delta - TOL
            if D in livres:
                assert p.x <= 25 - det.delta + TOL
            if I in livres:
                assert p.y >= -10 + det.delta - TOL
            if S in livres:
                assert p.y <= 10 - det.delta + TOL
    if det.estilo != dt.FECHADO:
        assert det.espacamento_ultima <= det.se + TOL
        # vizinhos na última linha a no máximo se (a corda é menor que o arco)
        pares = _vizinhos_radiais(det, livres)
        assert len(pares) == len(det.alinhamentos) - (1 if livres else 0)
        for a, b in pares:
            pa, pb = a.pernas[-1], b.pernas[-1]
            assert math.hypot(pa.x - pb.x, pa.y - pb.y) <= det.se + TOL
        assert len(det.pecas) == len(det.alinhamentos)
        assert all(len(p.pernas) == det.n_linhas for p in det.pecas)
    else:
        faces = [a for a in det.alinhamentos if a.origem == dt.FACE]
        cantos = [a for a in det.alinhamentos if a.origem == dt.CANTO]
        assert det.n_detalhado == len(faces)
        assert sum(p.quantidade for p in det.posicoes if p.forma == dt.F_FECHADO) == (
            det.n_detalhado // 2 * det.n_linhas + sum(len(a.pernas) for a in cantos) // 2)
        assert det.espacamento_ultima == pytest.approx(max(
            [det.espacamento_faces] + [fc.vao for fc in det.faixas_canto]))
    # quantitativo
    assert sum(p.quantidade for p in det.posicoes if p.forma != dt.F_RETA) == (
        det.quantidade_pecas)
    assert sum(p.quantidade for p in det.posicoes if p.forma != dt.F_RETA) == len(
        [p for p in det.pecas if p.forma != dt.F_RETA])
    for pos in det.posicoes:
        assert pos.massa == pytest.approx(pos.comprimento_total * pm.massa_linear(pos.phi))
        pecas = [p for p in det.pecas if p.posicao == pos.nome]
        if pos.forma == dt.F_RETA:
            assert pos.quantidade == 2 * len(pecas)
        else:
            assert pos.quantidade == len(pecas)
    m = sum(v[0] for v in det.por_bitola.values())
    kg = sum(v[1] for v in det.por_bitola.values())
    assert m == pytest.approx(det.comprimento_total)
    assert kg == pytest.approx(det.massa)


def test_por_bitola_com_duas_bitolas():
    det = detalhe(pm.CRITERIOS_NBR, phi=10.0)       # estribos Ø10, porta-estribos Ø8
    assert list(det.por_bitola) == [8.0, 10.0]
    retas = [p for p in det.posicoes if p.forma == dt.F_RETA]
    fechados = [p for p in det.posicoes if p.forma == dt.F_FECHADO]
    m8, kg8 = det.por_bitola[8.0]
    m10, kg10 = det.por_bitola[10.0]
    assert m8 == pytest.approx(sum(p.comprimento_total for p in retas))
    assert m10 == pytest.approx(sum(p.comprimento_total for p in fechados))
    assert kg8 == pytest.approx(m8 * pm.massa_linear(8.0))
    assert kg10 == pytest.approx(m10 * pm.massa_linear(10.0))
    assert all("Ø10" in p.rotulo for p in fechados)


# ---------------------------------------------------------------- pilar circular


@pytest.mark.parametrize("crit, tipo", [(pm.CRITERIOS_NBR, pm.ESTRIBO), (NBR_PENTE, pm.ESTRIBO),
                                        (pm.CRITERIOS_NBR, pm.STUD),
                                        (pm.CRITERIOS_ALTERNATIVO, pm.ESTRIBO)])
def test_circular(crit, tipo):
    det = detalhe(crit, tipo=tipo, circular=True)
    r_ult = det.distancias[-1]
    total = max(det.n_calculo, math.ceil(2 * math.pi * (20 + r_ult) / det.se - 1e-9))
    assert det.estilo == (dt.STUDS if tipo == pm.STUD else dt.PENTE)
    assert len(det.alinhamentos) == det.n_detalhado == total
    for i, a in enumerate(det.alinhamentos):
        assert math.atan2(a.uy, a.ux) % (2 * math.pi) == pytest.approx(
            2 * math.pi * i / total, abs=1e-9)
        assert math.hypot(a.x0, a.y0) == pytest.approx(20.0)
        assert a.face is None
        for p in a.pernas:
            assert math.hypot(p.x, p.y) == pytest.approx(20 + det.distancias[p.linha - 1])
    assert det.espacamento_ultima == pytest.approx(2 * math.pi * (20 + r_ult) / total)
    assert det.espacamento_ultima <= det.se + TOL
    circular_aviso = any(a.startswith("Pilar circular") for a in det.avisos)
    assert circular_aviso == (crit.detalhe_estribo == pm.FECHADO and tipo == pm.ESTRIBO)


def test_circular_numero_de_alinhamentos():
    det = detalhe(pm.CRITERIOS_NBR, circular=True)
    assert (det.n_calculo, det.distancias[-1]) == (9, 29.0)
    assert det.n_detalhado == 11                     # ⌈2π·49/30⌉ = 11 > 9
    assert rotulos(det) == ["11 N1 Ø8 C=79"]


# ---------------------------------------------------------------- aberturas (D23)


def test_abertura_pente_retira_perna_e_divide_a_peca():
    det = dt.detalhar_dados(dados(furos=[geo.Furo(54.0, -10.0, 4.0, 4.0)]))
    assert det.retiradas == 1
    assert det.pernas_por_linha == [24, 24, 23, 24]
    al = next(a for a in det.alinhamentos if (a.x0, a.y0, a.ux) == (25.0, -10.0, 1.0))
    assert [p.x for p in al.pernas] == [32.0, 43.0, 65.0] and al.retiradas == 1
    trechos = sorted([p.x for p in q.pernas] for q in det.pecas
                     if q.pernas[0].y == -10.0 and q.pernas[0].x > 25)
    assert trechos == [[32.0, 43.0], [65.0]]
    assert rotulos(det) == ["23 N1 Ø8 C=102", "1 N2 Ø8 C=52", "1 N3 Ø8 C=27"]
    assert det.avisos == ["Aberturas: 1 perna retirada (dentro da abertura acrescida de c + "
                          "Ø/2 = 2,9 cm em volta) e 1 pente dividido em trechos."]
    assert det.n_detalhado == 24                     # antes das aberturas


def test_abertura_aviso_de_linha_abaixo_do_calculo():
    det = dt.detalhar_dados(dados(n=24, furos=[geo.Furo(54.0, -10.0, 4.0, 4.0)]))
    assert ("Linha 3: 23 pernas, menos que as 24 do cálculo (τRd3), por causa das aberturas.") in det.avisos
    assert not any(a.startswith("Linha 1") for a in det.avisos)


def test_abertura_entre_pernas_divide_o_pente():
    """A dobra entre duas pernas atravessa a abertura: nenhuma perna sai, mas o pente é
    dividido."""
    det = dt.detalhar_dados(dados(furos=[geo.Furo(48.5, -10.0, 0.2, 0.2)]))
    assert det.retiradas == 0 and det.pernas_por_linha == [24] * 4
    assert rotulos(det) == ["23 N1 Ø8 C=102", "2 N2 Ø8 C=52"]
    assert det.avisos == ["Aberturas: 1 pente dividido em trechos."]


def test_abertura_studs():
    det = dt.detalhar_dados(dados(tipo=pm.STUD, n=12, furos=[geo.Furo(54.0, -10.0, 4.0, 4.0)]))
    assert det.estilo == dt.STUDS
    assert rotulos(det) == ["23 T1 · 4 conectores Ø8 h=13", "1 T2 · 2 conectores Ø8 h=13",
                            "1 T3 · 1 conector Ø8 h=13"]
    assert det.avisos[0].startswith("Aberturas: 1 conector retirado")
    assert sum(p.conectores for p in det.posicoes) == 95


NBR_DADOS = dict(crit=pm.CRITERIOS_NBR, n=8, n_linhas=3)


def test_abertura_fechado_estribo_atravessa():
    """Abertura entre os dois eixos da faixa: o estribo da linha 2 que a atravessa sai."""
    det = dt.detalhar_dados(dados(**NBR_DADOS, furos=[geo.Furo(-16.0, -28.0, 4.0, 4.0)]))
    assert det.pernas_por_linha == [12, 18, 20]           # 20 com as faixas de canto (D28)
    assert rotulos(det)[:2] == ["14 N1 Ø8 C/11 C=76", "11 N2 Ø8 C/11 C=74"]
    assert rotulos(det)[2:] == ["4x2 N3 Ø8 C=98 (porta-estribo)",
                                "2x2 N4 Ø8 C=128 (porta-estribo)",
                                "8x2 N5 Ø8 C=27 (porta-estribo)"]
    assert ("Aberturas: 1 estribo retirado (com perna dentro da abertura acrescida de c + Øp/2 "
            "+ Ø = 3,7 cm em volta, ou atravessando-a).") in det.avisos


def test_abertura_fechado_corta_porta_estribo():
    """Abertura sobre o eixo x = −23,8, entre as linhas 2 e 3: a barra vira dois trechos, cada
    um sustentando estribos. Abertura de 2 × 2 cm: acrescida de c + Øp/2 + Ø = 3,7 cm em volta,
    cabe entre as linhas (11 cm)."""
    det = dt.detalhar_dados(dados(**NBR_DADOS, furos=[geo.Furo(-23.8, -33.5, 2.0, 2.0)]))
    assert det.pernas_por_linha == [12, 20, 20]
    assert rotulos(det) == ["14 N1 Ø8 C/11 C=76", "4x3 N2 Ø8 C/11 C=74",
                            "3x2 N3 Ø8 C=98 (porta-estribo)", "2x2 N4 Ø8 C=128 (porta-estribo)",
                            "1x2 N5 Ø8 C=78 (porta-estribo)", "1x2 N6 Ø8 C=11 (porta-estribo)",
                            "8x2 N7 Ø8 C=27 (porta-estribo)"]
    trechos = sorted(tuple(sorted(round(y, 2) for _, y in r.pontos)) for r in det.pecas
                     if r.forma == dt.F_RETA and r.pontos[0][0] == pytest.approx(-23.8))
    assert trechos == [(-49.0, -38.2), (-28.8, 49.0)]
    assert "Aberturas: 1 eixo de porta-estribos cortado onde cruza a abertura." in (
        det.avisos)


def test_abertura_fechado_trecho_sem_estribo_sai():
    """A abertura tira a perna da linha 3 do eixo x = −23,8: o estribo sai e a ponta da barra,
    que não sustenta mais nada, também."""
    det = dt.detalhar_dados(dados(**NBR_DADOS, furos=[geo.Furo(-23.8, -39.0, 4.0, 4.0)]))
    assert det.pernas_por_linha == [12, 20, 18]
    assert rotulos(det)[1] == "11 N2 Ø8 C/11 C=74"
    assert rotulos(det)[2:] == ["3x2 N3 Ø8 C=98 (porta-estribo)",
                                "2x2 N4 Ø8 C=128 (porta-estribo)",
                                "1x2 N5 Ø8 C=83 (porta-estribo)",
                                "8x2 N6 Ø8 C=27 (porta-estribo)"]
    barra = [r for r in det.pecas if r.forma == dt.F_RETA
             and r.pontos[0][0] == pytest.approx(-23.8)]
    assert len(barra) == 1
    assert sorted(y for _, y in barra[0].pontos) == [pytest.approx(-33.3), pytest.approx(49.0)]
    assert any("1 estribo retirado" in a and "1 eixo de porta-estribos cortado" in a
               for a in det.avisos)


def test_abertura_pelo_resultado():
    det = detalhe(pm.CRITERIOS_ALTERNATIVO, MEMORIAL, furos=[[4.0, 4.0, 54.0, -10.0]])
    assert det.retiradas == 1
    assert rotulos(det) == ["23 N1 Ø8 C=102", "1 N2 Ø8 C=52", "1 N3 Ø8 C=27"]
    det = detalhe(furos=[[4.0, 4.0, -16.0, -28.0]])
    assert det.estilo == dt.FECHADO
    assert det.retiradas == 2 and det.pernas_por_linha == [12, 18, 20]
    assert any(a.startswith("Aberturas:") for a in det.avisos)


def test_abertura_na_faixa_de_canto():
    """D28 com aberturas (D23): a abertura sobre a faixa a 45° do canto superior direito tira
    os estribos dela que a tocam e corta os porta-estribos; o que sobra sem estribo sai."""
    sem = dt.detalhar_dados(dados(**NBR_DADOS))
    fc = next(fc for fc in sem.faixas_canto if fc.ux > 0 and fc.uy > 0)
    # sobre o centro do estribo da linha 3 (r = 29 do canto, na diagonal)
    xc, yc = fc.x + 29.0 * fc.ux, fc.y + 29.0 * fc.uy
    det = dt.detalhar_dados(dados(**NBR_DADOS, furos=[geo.Furo(xc, yc, 4.0, 4.0)]))
    canto = next(fc for fc in det.faixas_canto if fc.ux > 0 and fc.uy > 0)
    assert [p.linha for p in canto.eixos[0].pernas] == [2]
    assert det.pernas_por_linha == [12, 20, 18]
    assert det.retiradas == 2
    caixa = dt._furos_expandidos([geo.Furo(xc, yc, 4.0, 4.0)], det.delta)[0]
    for r in det.pecas:
        if r.canto is not None and r.forma == dt.F_RETA:
            assert not dt._cruza_furo(r.pontos[0], r.pontos[1], [caixa])
    estribos = [r for r in det.pecas if r.forma == dt.F_FECHADO and r.canto is not None]
    assert len(estribos) == 7                     # 3 faixas × 2 linhas + 1
    assert any("1 estribo retirado" in a for a in det.avisos)


# ---------------------------------------------------------------- studs


def test_studs():
    det = detalhe(tipo=pm.STUD)
    assert det.estilo == dt.STUDS and det.tipo == pm.STUD
    assert (det.n_calculo, det.n_linhas) == (7, 3)
    assert rotulos(det) == ["16 T1 · 3 conectores Ø8 h=13"]
    pos = det.posicoes[0]
    assert (pos.nome, pos.forma, pos.quantidade, pos.n_pernas, pos.segmentos) == (
        "T1", dt.F_TRILHO, 16, 3, [13.0])
    assert pos.conectores == 48
    assert pos.comprimento == 13.0
    assert pos.comprimento_total == pytest.approx(48 * 13 / 100)        # só os fustes
    assert pos.massa == pytest.approx(6.24 * pm.massa_linear(8.0))
    assert det.ponta is None and det.horizontal is None
    assert all(p.forma == dt.F_TRILHO and p.posicao == "T1" for p in det.pecas)


def test_studs_phi10():
    det = detalhe(tipo=pm.STUD, phi=10.0)
    assert rotulos(det) == ["16 T1 · 3 conectores Ø10 h=13"]
    assert det.massa == pytest.approx(6.24 * pm.massa_linear(10.0))


# ---------------------------------------------------------------- sem detalhamento


def test_sem_cobrimento():
    res = resultado(cobrimento=None)
    assert res.armadura is not None and res.armadura.ok
    assert dt.detalhar(res) is None
    assert dt.motivo_sem_detalhamento(res) == ("Informe o cobrimento c da laje para detalhar "
                                               "as peças.")


def test_cobrimento_sem_altura():
    res = resultado(cobrimento=9.0)
    assert dt.detalhar(res) is None
    assert dt.motivo_sem_detalhamento(res).startswith(
        "O cobrimento c = 9 cm não deixa altura para as pernas")


def test_dispensa_armadura():
    res = resultado(cargas=[["C1", 1.0, 0.0, 0.0]])
    assert res.armadura is None and not res.precisa_armadura
    assert dt.detalhar(res) is None
    assert dt.motivo_sem_detalhamento(res) == ("O pilar dispensa armadura de punção (τSd ≤ τRd1 "
                                               "em C′).")


def test_sem_solucao():
    res = resultado(cargas=[["C1", 200.0, 0.0, 0.0]])
    assert dt.detalhar(res) is None
    assert dt.motivo_sem_detalhamento(res).startswith("Sem solução de armadura: ")


def test_com_detalhamento_motivo_vazio():
    assert dt.motivo_sem_detalhamento(resultado()) == ""


# ---------------------------------------------------------------- modelo do desenho


def _textos_e_cotas(des):
    """Caixas dos textos e dos textos das cotas."""
    caixas = []
    for i in des.itens:
        if isinstance(i, dt.Texto):
            caixas.append((i.texto, dt.caixa_texto(i)))
        elif isinstance(i, dt.Cota):
            _, _, centro, ang = dt.pontos_cota(i, des.altura_texto)
            t = dt.Texto("", centro[0], centro[1], i.texto, des.altura_texto, "centro", "meio",
                         ang)
            caixas.append((i.texto, dt.caixa_texto(t)))
    return caixas


def _confere_caixa(des):
    x0, y0, x1, y1 = des.caixa
    for item in des.itens:
        e = dt.extensao(item, des.altura_texto)
        assert x0 <= e[0] + TOL and y0 <= e[1] + TOL and e[2] <= x1 + TOL and e[3] <= y1 + TOL, (
            item)
    assert set(des.camadas) <= set(dt.CAMADAS)


def test_desenho_pente():
    res = resultado(pm.CRITERIOS_ALTERNATIVO)
    det = dt.detalhar(res)
    des = dt.desenho(res, det)
    assert (des.pilar, des.escala, des.altura_texto, des.estilo) == ("P1", 25, 5.0, dt.PENTE)
    assert des.camadas == {dt.PILAR, dt.ARMADURA, dt.COTAS, dt.TEXTOS, dt.TABELA}
    circulos = [i for i in des.itens if isinstance(i, dt.Circulo) and i.camada == dt.ARMADURA]
    assert len(circulos) == 20 and all(c.r == pytest.approx(0.8) for c in circulos)
    textos = des.textos
    for txt in ("ARMADURA DE PUNÇÃO – P1", "ESCALA 1:25", "P1", "50", "20", "10 N1 Ø8 C=52",
                "7", "11", "13", "12", "AÇO", "POS", "BIT", "(mm)", "QUANT", "COMPRIMENTO",
                "UNIT", "TOTAL", "(cm)", "PILAR P1 - ARMADURA DE PUNÇÃO", "50A", "1", "52",
                "520", "RESUMO AÇO CA 50", "COMPR", "PESO", "5,2", "2,1", "Peso Total", "50A =",
                "2,1 kg"):
        assert txt in textos, txt
    cotas = [i for i in des.itens if isinstance(i, dt.Cota)]
    assert all(c.camada == dt.COTAS for c in cotas)
    assert [c.texto for c in cotas if c.texto in ("7", "11")] == ["7", "11"]
    _confere_caixa(des)


def test_desenho_titulo_no_alto():
    res = resultado(pm.CRITERIOS_ALTERNATIVO)
    des = dt.desenho(res, dt.detalhar(res), escala=50)
    titulo = next(i for i in des.itens if isinstance(i, dt.Texto)
                  and i.texto == "ARMADURA DE PUNÇÃO – P1")
    escala = next(i for i in des.itens if isinstance(i, dt.Texto) and i.texto == "ESCALA 1:50")
    assert titulo.camada == escala.camada == dt.TEXTOS
    # título de 4 mm em todo detalhe de armadura (Eng. Rodrigo, 27/11/2026), texto de 2 mm: 2 × altura do texto
    assert titulo.altura == pytest.approx(2.0 * des.altura_texto) and des.altura_texto == 10.0
    assert titulo.y > escala.y
    outros = [dt.extensao(i, des.altura_texto)[3] for i in des.itens
              if i is not titulo and i is not escala]
    assert escala.y > max(outros)


def test_desenho_studs():
    res = resultado(tipo=pm.STUD)
    det = dt.detalhar(res)
    des = dt.desenho(res, det)
    assert des.estilo == dt.STUDS
    trilhos = [i for i in des.itens if isinstance(i, dt.Linha) and i.camada == dt.ARMADURA]
    assert len(trilhos) == 16
    assert "16 T1 · 3 conectores Ø8 h=13" in des.textos
    assert "48" in des.textos                       # QUANT da tabela: conectores
    _confere_caixa(des)


def test_desenho_fechado():
    res = resultado()
    det = dt.detalhar(res)
    des = dt.desenho(res, det)
    assert des.estilo == dt.FECHADO
    assert des.camadas == {dt.PILAR, dt.ARMADURA, dt.PORTA, dt.COTAS, dt.TEXTOS, dt.TABELA}
    estribos = [i for i in des.itens if isinstance(i, dt.Linha) and i.camada == dt.ARMADURA]
    assert len(estribos) == 18 + 8 and all(i.tracejada for i in estribos)   # 8 nos cantos
    portas = [i for i in des.itens if isinstance(i, dt.Linha) and i.camada == dt.PORTA]
    assert len(portas) == 6 + 8 and not any(i.tracejada for i in portas)
    # o estribo vai até as faces externas: a largura da planta é a do croqui (D26)
    larguras = {p.nome: p.segmentos[0] for p in det.posicoes if p.forma == dt.F_FECHADO}
    for e, peca in zip(estribos, [q for q in det.pecas if q.forma == dt.F_FECHADO]):
        assert math.hypot(e.x2 - e.x1, e.y2 - e.y1) == pytest.approx(larguras[peca.posicao])
    # faixas a 45° nos cantos (D28)
    diagonais = [i for i in portas if abs(abs(i.x2 - i.x1) - abs(i.y2 - i.y1)) < 1e-6]
    assert len(diagonais) == 8
    textos = des.textos
    for txt in ("ARMADURA DE PUNÇÃO – P1", "ESCALA 1:25", "P1", "50/20", "2x3 N1 Ø8 C/11 C=76",
                "4x2 N1 Ø8 C/11 C=76", "4x3 N2 Ø8 C/11 C=74", "4x2 N3 Ø8 C=98",
                "2x2 N4 Ø8 C=128", "8x2 N5 Ø8 C=27", "(porta-estribo)", "20", "19", "13", "7",
                "11", f"{dt.tabela_aco(det).peso_total} kg", "RESUMO AÇO CA 50", "Peso Total"):
        assert txt in textos, txt
    assert textos.count("(porta-estribo)") == 3
    # cadeias so | sr | sr das faces, a cota que situa uma faixa de canto (18, do canto do
    # pilar ao primeiro estribo dela) e as larguras dos estribos na planta (uma por posição e
    # orientação: 20 nas faces laterais e nos cantos, 19 nas de cima e de baixo)
    cotas = [i for i in des.itens if isinstance(i, dt.Cota)]
    assert sorted(c.texto for c in cotas) == sorted(["7", "11", "11"] * 2
                                                    + ["18", "20", "20", "19"])
    _confere_caixa(des)


def test_desenho_fechado_cota_da_largura_igual_ao_croqui():
    """A cota da largura na planta mede a face externa do estribo de uma faixa, igual ao texto
    do croqui (D26)."""
    for posicao in pm.NOME_POSICAO:
        res = resultado(posicao=posicao)
        det = dt.detalhar(res)
        des = dt.desenho(res, det)
        larguras = {dt._br(p.segmentos[0]) for p in det.posicoes if p.forma == dt.F_FECHADO}
        for c in des.itens:
            if isinstance(c, dt.Cota) and c.texto in larguras:
                medida = math.hypot(c.x2 - c.x1, c.y2 - c.y1)
                if medida == pytest.approx(float(c.texto.replace(",", "."))):
                    break
        else:
            pytest.fail(f"sem cota da largura em {posicao}")


def test_desenho_contornos_bordas_e_furos():
    res = resultado(pm.CRITERIOS_ALTERNATIVO, posicao="borda_superior",
                    furos=[[6.0, 6.0, 0.0, -40.0]])
    det = dt.detalhar(res)
    des = dt.desenho(res, det, contornos=True)
    assert {dt.CONTORNOS, dt.BORDA, dt.FUROS} <= des.camadas
    assert "C′" in des.textos and "C″" in des.textos and "A1" in des.textos
    linhas_contorno = [i for i in des.itens if i.camada == dt.CONTORNOS
                       and isinstance(i, (dt.Linha, dt.Arco))]
    assert linhas_contorno and all(i.tracejada for i in linhas_contorno)
    bordas = [i for i in des.itens if i.camada == dt.BORDA]
    assert len(bordas) == 1
    b = bordas[0]
    assert b.y1 == b.y2 == 10.0
    pernas = [i for i in des.itens if isinstance(i, dt.Circulo)]
    assert min(b.x1, b.x2) < min(c.x for c in pernas) and max(b.x1, b.x2) > max(
        c.x for c in pernas)
    furo = [i for i in des.itens if i.camada == dt.FUROS and isinstance(i, dt.Polilinha)]
    assert len(furo) == 1 and furo[0].fechada
    assert len([i for i in des.itens if i.camada == dt.FUROS and isinstance(i, dt.Linha)]) == 2
    _confere_caixa(des)
    sem = dt.desenho(res, det)
    assert dt.CONTORNOS not in sem.camadas


def test_desenho_circular():
    res = resultado(pm.CRITERIOS_NBR, circular=True)
    det = dt.detalhar(res)
    des = dt.desenho(res, det, contornos=True)
    assert any(isinstance(i, dt.Circulo) and i.camada == dt.PILAR and i.r == 20.0
               for i in des.itens)
    assert "Ø40" in des.textos
    _confere_caixa(des)


@pytest.mark.parametrize("posicao", list(pm.NOME_POSICAO))
@pytest.mark.parametrize("estilo", list(ESTILOS))
@pytest.mark.parametrize("escala", [25, 50])
def test_desenho_caixa_e_rotulos_sem_sobreposicao(posicao, estilo, escala):
    """A caixa contém tudo; nos casos comuns, os textos (inclusive os das cotas) não se
    sobrepõem."""
    crit, tipo = ESTILOS[estilo]
    for cargas in (None, MEMORIAL):
        res = resultado(crit, cargas, posicao, tipo)
        det = dt.detalhar(res)
        for contornos in (False, True):
            des = dt.desenho(res, det, escala, contornos)
            _confere_caixa(des)
            assert "ARMADURA DE PUNÇÃO – P1" in des.textos
            assert f"ESCALA 1:{escala}" in des.textos
            if det.estilo == dt.FECHADO:
                for pos in det.posicoes:
                    if pos.forma == dt.F_RETA:
                        assert pos.rotulo.replace(" (porta-estribo)", "") in des.textos
            else:
                assert all(pos.rotulo in des.textos for pos in det.posicoes)
            caixas = _textos_e_cotas(des)
            for (ta, a), (tb, b) in itertools.combinations(caixas, 2):
                assert not (a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]), (
                    ta, tb)
            # o nome do pilar (e o b/h) não cai sobre linhas: chamadas, barras, estribos
            for texto in (i for i in des.itens if isinstance(i, dt.Texto) and i.camada == dt.PILAR):
                caixa = dt.caixa_texto(texto)
                for p, q, camada in _segmentos(des):
                    if camada != dt.PILAR:
                        assert dt._corte(p, q, caixa) is None, (texto.texto, camada, p, q)
            # a linha da borda livre não passa pelo texto de uma cota
            bordas = [(p, q) for p, q, camada in _segmentos(des) if camada == dt.BORDA]
            for txt, caixa in caixas:
                assert not any(dt._corte(p, q, caixa) for p, q in bordas), txt
            if det.estilo == dt.FECHADO:
                continue
            # pente e studs: a cadeia so | sr | ... não passa de uma borda livre (fica sobre ela
            # ou fora da laje); as cotas b e h do pilar podem ficar além dela
            pilar = res.entrada.pilar
            for cota in (i for i in des.itens if isinstance(i, dt.Cota)
                         and i.texto not in (dt._br(pilar.b), dt._br(pilar.h))):
                a, b, _, _ = dt.pontos_cota(cota, des.altura_texto)
                for x, y in (a, b, (cota.x1, cota.y1), (cota.x2, cota.y2)):
                    if pm.INFERIOR in pilar.livres:
                        assert y >= -pilar.h / 2 - TOL, cota
                    if pm.SUPERIOR in pilar.livres:
                        assert y <= pilar.h / 2 + TOL, cota
                    if pm.ESQUERDA in pilar.livres:
                        assert x >= -pilar.b / 2 - TOL, cota
                    if pm.DIREITA in pilar.livres:
                        assert x <= pilar.b / 2 + TOL, cota


def _segmentos(des):
    """(p, q, camada) de cada Linha e de cada trecho de Polilinha."""
    for i in des.itens:
        if isinstance(i, dt.Linha):
            yield (i.x1, i.y1), (i.x2, i.y2), i.camada
        elif isinstance(i, dt.Polilinha):
            pts = i.pontos + (i.pontos[:1] if i.fechada else [])
            for p, q in zip(pts, pts[1:]):
                yield p, q, i.camada


def test_desenho_sem_detalhamento():
    res = resultado(cargas=[["C1", 1.0, 0.0, 0.0]])
    des = dt.desenho(res, None)
    assert des.estilo is None
    assert dt.ARMADURA not in des.camadas and dt.TABELA not in des.camadas
    assert {dt.PILAR, dt.COTAS, dt.TEXTOS} <= des.camadas
    for txt in ("Dispensa armadura de punção (τSd ≤ τRd1 em C′).", "P1", "50", "20",
                "ARMADURA DE PUNÇÃO – P1", "ESCALA 1:25"):
        assert txt in des.textos, txt
    _confere_caixa(des)
    res = resultado(cobrimento=None, posicao="canto_inf_dir")
    des = dt.desenho(res, dt.detalhar(res), contornos=True)
    assert "Informe o cobrimento c da laje para detalhar as peças." in des.textos
    assert dt.BORDA in des.camadas and dt.CONTORNOS in des.camadas
    _confere_caixa(des)


def test_desenho_sem_calculo():
    msg = ("a dimensão b do pilar deve ser maior que zero; confira a planilha do projeto e "
           "calcule de novo")
    des = dt.desenho_sem_calculo("P7", msg, escala=20)
    assert (des.pilar, des.escala, des.altura_texto, des.estilo) == ("P7", 20, 4.0, None)
    assert "ARMADURA DE PUNÇÃO – P7" in des.textos and "ESCALA 1:20" in des.textos
    assert " ".join(t for t in des.textos if t not in ("ARMADURA DE PUNÇÃO – P7",
                                                       "ESCALA 1:20")) == msg
    _confere_caixa(des)


def test_nome_do_pilar_numa_linha():
    res = resultado()
    res.entrada.pilar.nome = "P\n12\t a"
    det = dt.detalhar(res)
    assert det.pilar == "P 12 a"
    des = dt.desenho(res, det)
    assert des.pilar == "P 12 a" and "ARMADURA DE PUNÇÃO – P 12 a" in des.textos


# ---------------------------------------------------------------- primitivas


def test_pontos_cota_lado_e_texto():
    t = 5.0
    a, b, centro, ang = dt.pontos_cota(dt.Cota(dt.COTAS, 0, 0, 10, 0, 5.0, "10"), t)
    assert (a, b, ang) == ((0, 5.0), (10, 5.0), 0.0)
    assert centro == (pytest.approx(5.0), pytest.approx(5.0 + 0.75 * t))
    # sentido contrário: a esquerda de p1→p2 é para baixo; o texto continua lido da esquerda
    a, b, centro, ang = dt.pontos_cota(dt.Cota(dt.COTAS, 10, 0, 0, 0, 5.0, "10"), t)
    assert a == (pytest.approx(10), pytest.approx(-5.0)) and ang == pytest.approx(0.0)
    assert centro == (pytest.approx(5.0), pytest.approx(-5.0 + 0.75 * t))
    # vertical para cima: a esquerda é −x; texto a 90°, do lado de cima da leitura (−x)
    a, b, centro, ang = dt.pontos_cota(dt.Cota(dt.COTAS, 0, 0, 0, 10, 5.0, "10"), t)
    assert a == (pytest.approx(-5.0), pytest.approx(0)) and ang == pytest.approx(90.0)
    assert centro == (pytest.approx(-5.0 - 0.75 * t), pytest.approx(5.0))
    # distância negativa: à direita
    a, _, _, _ = dt.pontos_cota(dt.Cota(dt.COTAS, 0, 0, 10, 0, -3.0, "10"), t)
    assert a == (0, -3.0)


def test_texto_e_extensoes():
    assert dt.largura_texto("Ø8", 1.0) > dt.largura_texto("8", 1.0) > 0
    assert dt.largura_texto("10", 2.0) == pytest.approx(2 * dt.largura_texto("10", 1.0))
    assert dt.FONTE_POR_ALTURA == pytest.approx(1 / dt.ALTURA_MAIUSCULA)
    w = dt.largura_texto("ABC", 5.0)
    esq = dt.caixa_texto(dt.Texto(dt.TEXTOS, 0, 0, "ABC", 5.0))
    cen = dt.caixa_texto(dt.Texto(dt.TEXTOS, 0, 0, "ABC", 5.0, "centro", "meio"))
    dir_ = dt.caixa_texto(dt.Texto(dt.TEXTOS, 0, 0, "ABC", 5.0, "direita", "topo"))
    assert (esq[0], esq[2]) == (pytest.approx(0), pytest.approx(w)) and esq[3] > 5.0
    assert (cen[0], cen[2]) == (pytest.approx(-w / 2), pytest.approx(w / 2))
    assert cen[1] == pytest.approx(-cen[3])
    assert dir_[2] == pytest.approx(0) and dir_[3] == pytest.approx(0)
    girado = dt.caixa_texto(dt.Texto(dt.TEXTOS, 0, 0, "ABC", 5.0, angulo=90.0))
    assert girado[3] == pytest.approx(w) and girado[1] == pytest.approx(0, abs=1e-9)
    assert dt.extensao(dt.Arco(dt.CONTORNOS, 0, 0, 10, 0, 360), 1) == pytest.approx(
        (-10, -10, 10, 10))
    assert dt.extensao(dt.Arco(dt.CONTORNOS, 0, 0, 10, 0, 90), 1) == pytest.approx(
        (0, 0, 10, 10))
    assert dt.extensao(dt.Polilinha(dt.PILAR, [(0, 0), (3, -2), (1, 4)]), 1) == (0, -2, 3, 4)
    with pytest.raises(TypeError):
        dt.extensao(object(), 1)


def test_camadas():
    assert set(dt.CAMADAS) == {"PUNC-PILAR", "PUNC-ARMADURA", "PUNC-PORTA-ESTRIBO",
                               "PUNC-COTAS", "PUNC-TEXTOS", "PUNC-TABELA", "PUNC-CONTORNOS",
                               "PUNC-BORDA", "PUNC-FUROS"}
    assert {k: v[0] for k, v in dt.CAMADAS.items()} == {
        "PUNC-PILAR": 1, "PUNC-ARMADURA": 4, "PUNC-PORTA-ESTRIBO": 150, "PUNC-COTAS": 3,
        "PUNC-TEXTOS": 2, "PUNC-TABELA": 2, "PUNC-CONTORNOS": 8, "PUNC-BORDA": 7,
        "PUNC-FUROS": 6}
    assert dt.CAMADAS["PUNC-PORTA-ESTRIBO"][1:] == ("#4d7cff", "#2a4fd6")
    assert dt.TRACEJADAS == {dt.CONTORNOS}
    assert 25 in dt.ESCALAS


# ---------------------------------------------------------------- correções da revisão


def test_rotulo_de_uma_faixa_sem_1x():
    """Com uma faixa só, a chamada é a quantidade («3 N2 ...»), como na referência TQS, e não
    «1x3 N2 ...»."""
    det = detalhe(posicao="borda_esquerda")
    assert not any(r.startswith("1x") for r in rotulos(det) if "porta-estribo" not in r)
    des = dt.desenho(resultado(posicao="borda_esquerda"), det)
    assert not any(t.startswith("1x") and "C/" in t for t in des.textos)
    assert any(t.split()[0] == "3" and " C/11 " in t for t in des.textos)


@pytest.mark.parametrize("crit", [pm.CRITERIOS_NBR, NBR_PENTE])
@pytest.mark.parametrize("b, h", [(1.0, 1.0), (4.0, 50.0), (50.0, 20.0)])
def test_aviso_de_linha_so_com_aberturas(crit, b, h):
    """Sem aberturas, nenhum aviso «Linha k: ... por causa das aberturas (D23)» (a falta de
    pernas, se houver, já tem o aviso «Só N ...»)."""
    for livres in (frozenset(), frozenset({E, I}), frozenset({S})):
        det = dt.detalhar_dados(dados(crit=crit, b=b, h=h, n=13, livres=livres))
        assert not any(a.startswith("Linha ") for a in det.avisos)
    assert dt._avisos_linhas([3, 5], 4, 0) == []
    assert dt._avisos_linhas([3, 5], 4, 1) == [
        "Linha 1: 3 pernas, menos que as 4 do cálculo (τRd3), por causa das aberturas."]


def test_pilar_minusculo_fechado_vai_para_o_pente():
    """Pilar de canto 1 × 1: as faces junto às bordas livres não têm trecho útil para as faixas
    do estribo fechado; o detalhamento usa o pente, com aviso, e não um detalhamento vazio."""
    det = dt.detalhar_dados(dados(crit=pm.CRITERIOS_NBR, b=1.0, h=1.0, n=8, n_linhas=3,
                                  livres=frozenset({E, I})))
    assert det.estilo == dt.PENTE and det.n_detalhado > 0 and det.posicoes
    assert det.avisos[0].startswith("As faces do pilar junto às bordas livres não deixam")
    res = resultado(posicao="canto_inf_esq")
    res.entrada.pilar.b = res.entrada.pilar.h = 1.0
    assert dt.detalhar(res).posicoes


def test_aviso_dos_leques_com_pernas_juntas():
    """V5: com 10 linhas, os leques de 6 partes deixam as pernas da linha 1 a 1,8 cm entre
    centros nos cantos: aviso (pente: Ø + 2 cm; studs: cabeça de 3Ø + 2 cm)."""
    dez = [["C1", 50.0, 5.0, 5.0]]
    det = detalhe(NBR_PENTE, dez)
    assert det.partes_canto == 6
    assert any(a.startswith("Nos leques dos cantos (6 partes), as pernas da linha 1") and
               "1,8 cm entre centros, menos que 2,8 cm" in a for a in det.avisos)
    det = detalhe(pm.CRITERIOS_NBR, dez, tipo=pm.STUD, phi=10.0)
    assert any("os conectores da linha 1" in a and "menos que 5,0 cm" in a for a in det.avisos)
    # o exemplo do DET-ARMADURA (leques de 3 partes, Ø8): 3,6 cm, sem aviso
    assert not any("leques" in a for a in detalhe(pm.CRITERIOS_ALTERNATIVO, MEMORIAL).avisos)


def test_cadeia_resumida_quando_nao_cabe():
    """V7: a 1:50, os trechos iguais da cadeia viram «2x11» (so | k·sr); a 1:25 a cadeia fica
    completa."""
    res = resultado()
    det = dt.detalhar(res)
    a50 = dt.desenho(res, det, 50).textos
    a25 = dt.desenho(res, det, 25).textos
    assert "2x11" in a50 and "11" not in a50
    assert a25.count("11") >= 4 and "2x11" not in a25


@pytest.mark.parametrize("posicao", ["borda_inferior", "canto_inf_esq", "canto_inf_dir",
                                     "borda_direita"])
@pytest.mark.parametrize("estilo", ["pente", "studs"])
def test_cadeia_radial_voltada_para_a_laje(posicao, estilo):
    """V3: a cadeia so | sr | ... do pente e dos studs não fica sobre a borda livre: com a borda
    embaixo, vai na extremidade de cima da face, com a cota em cima."""
    crit, tipo = ESTILOS[estilo]
    res = resultado(crit, None, posicao, tipo)
    des = dt.desenho(res, dt.detalhar(res))
    cadeia = [c for c in des.itens if isinstance(c, dt.Cota) and c.texto in ("7", "11")]
    assert cadeia
    livres = res.entrada.pilar.livres
    for c in cadeia:
        a, b, _, _ = dt.pontos_cota(c, des.altura_texto)
        if I in livres:
            assert min(a[1], b[1], c.y1, c.y2) > -10.0 + TOL
        if D in livres:
            assert max(a[0], b[0], c.x1, c.x2) < 25.0 - TOL


def test_croqui_fechado_gancho_por_cima():
    """V13: os ganchos ficam no mesmo canto, com a diagonal por cima do estribo, para dentro
    (como no DET-ARMADURA-ESTRIBO), sem sair para o lado."""
    pos = detalhe().posicoes[0]
    t = 5.0
    linha = next(i for i in dt._croqui_fechado(pos, False, t) if isinstance(i, dt.Polilinha))
    xs = [x for x, _ in linha.pontos]
    ys = [y for _, y in linha.pontos]
    w0 = max(xs[:6])
    h0 = max(ys[:6])
    ex, ey = linha.pontos[6]
    assert 0.0 <= ex < w0 and ey > h0                   # acima do retângulo, dentro da largura
    assert min(xs) >= -TOL                              # nada à esquerda do estribo
    # gancho absurdo (critério de arquivo): a diagonal não passa da largura
    enorme = replace(pos, segmentos=[pos.segmentos[0], pos.segmentos[1], 1e9])
    linha = next(i for i in dt._croqui_fechado(enorme, False, t) if isinstance(i, dt.Polilinha))
    assert max(abs(v) for q in linha.pontos for v in q) < 10 * t


def test_criterios_absurdos_nao_travam_o_desenho():
    """R1: um gancho, uma ponta ou um prolongamento enormes vindos de um arquivo voltam ao
    padrão no saneado; mesmo sem o saneado, o desenho sai rápido e uma medida infinita é
    recusada com ValueError."""
    import time
    c = pm.Criterios(gancho_fechado_minimo=1e9, prolongamento_porta_estribo=1e308,
                     comprimento_adicional=1e308, ponta_minima=1e6,
                     gancho_fechado_fator_phi=1e3, ponta_fator_phi=51.0).saneado()
    assert (c.gancho_fechado_minimo, c.prolongamento_porta_estribo) == (5.0, 10.0)
    assert (c.comprimento_adicional, c.ponta_minima) == (0.0, 7.0)
    assert (c.gancho_fechado_fator_phi, c.ponta_fator_phi) == (5.0, 10.0)
    c = pm.Criterios(gancho_fechado_minimo=50.0, prolongamento_porta_estribo=200.0).saneado()
    assert (c.gancho_fechado_minimo, c.prolongamento_porta_estribo) == (50.0, 200.0)
    assert pm.maximo("gancho_fechado_minimo") == 50.0 and pm.maximo("gama_f") == math.inf
    res = resultado(pm.CRITERIOS_NBR.com(gancho_fechado_minimo=1e9), MEMORIAL)
    inicio = time.perf_counter()
    des = dt.desenho(res, dt.detalhar(res))
    assert time.perf_counter() - inicio < 5.0
    assert des.caixa[2] - des.caixa[0] < 2000.0
    with pytest.raises(ValueError):
        dt._arred(math.inf)
    with pytest.raises(ValueError):
        dt._arred(math.nan)
    res = resultado(pm.CRITERIOS_NBR.com(prolongamento_porta_estribo=1e308))
    with pytest.raises(ValueError):
        dt.detalhar(res)


def test_nome_longo_encurtado_no_desenho():
    """R5: o nome longo é encurtado nos textos do desenho (título e rótulo do pilar), como na
    planta da página Punção; o nome inteiro fica em Desenho.pilar."""
    res = resultado()
    longo = "P/1:ção<b>x</b>" + "y" * 120
    res.entrada.pilar.nome = longo
    det = dt.detalhar(res)
    des = dt.desenho(res, det)
    curto = res.entrada.pilar.nome[:dt.NOME_MAX - 1] + "…"
    assert des.pilar == longo
    assert f"ARMADURA DE PUNÇÃO – {curto}" in des.textos and curto in des.textos
    assert max(len(t) for t in des.textos) < 60
    curto_p1 = dt.desenho(resultado(), dt.detalhar(resultado()))
    largura = lambda d: d.caixa[2] - d.caixa[0]                           # noqa: E731
    assert largura(des) < 1.5 * largura(curto_p1)


def test_chamadas_de_posicoes_cortadas_em_pontas_opostas():
    """V2: com a abertura cortando as barras do meio, N4 (barras inteiras) e N5 (trechos de
    baixo) têm chamadas em pontas opostas: a linha de uma não passa pelas setas da outra; os
    dois andares da chamada ficam alinhados à esquerda."""
    res = resultado(furos=[[20.0, 15.0, 0.0, 45.0]])
    det = dt.detalhar(res)
    des = dt.desenho(res, det, 25, True)
    canto = {q.posicao for q in det.pecas if q.canto is not None}
    nomes = {p.nome: p for p in det.posicoes if p.forma == dt.F_RETA and p.segmentos[0] < 120
             and p.nome not in canto}
    assert len(nomes) == 2
    alturas = {}
    for nome in nomes:
        txt = next(i for i in des.itens if isinstance(i, dt.Texto)
                   and i.texto.startswith(f"2x2 {nome} "))
        baixo = next(i for i in des.itens if isinstance(i, dt.Texto)
                     and i.texto == "(porta-estribo)" and abs(i.x - txt.x) < TOL
                     and 0 < txt.y - i.y < 2 * des.altura_texto)
        assert txt.alinhar == baixo.alinhar == "esquerda"
        alturas[nome] = txt.y
    a, b = alturas.values()
    assert (a > 10.0) != (b > 10.0)                     # uma em cima, outra embaixo


# ---------------------------------------------------------------- tabela de aço


def test_tabela_de_aco_no_formato_da_prancha():
    """AÇO | POS | BIT | QUANT | UNIT | TOTAL (cm) = QUANT × UNIT; resumo por bitola em m e kg
    com uma casa e o peso total."""
    det = dt.detalhar(resultado(pm.CRITERIOS_ALTERNATIVO))        # 10 N1 Ø8 C=52
    tab = dt.tabela_aco(det)
    assert tab.titulo == "PILAR P1 - ARMADURA DE PUNÇÃO"
    assert tab.linhas == [["50A", "1", "8", "10", "52", "520"]]
    assert tab.titulo_resumo == "RESUMO AÇO CA 50"
    assert tab.resumo == [["50A", "8", "5,2", "2,1"]]
    assert tab.texto_total == "Peso Total 50A = 2,1 kg"
    # estribos fechados com porta-estribos: uma linha por posição, TOTAL = QUANT × UNIT
    det = dt.detalhar(resultado())
    tab = dt.tabela_aco(det)
    assert [l[1] for l in tab.linhas] == [p.nome[1:] for p in det.posicoes]
    assert all(int(l[5]) == int(l[3]) * int(l[4]) for l in tab.linhas)
    total_cm = sum(int(linha[5]) for linha in tab.linhas)
    assert total_cm == pytest.approx(det.comprimento_total * 100)


def test_tabela_de_aco_studs_e_categoria_do_aco():
    det = dt.detalhar(resultado(tipo=pm.STUD, phi=10.0, crit=pm.CRITERIOS_NBR.com(fyk=600.0)))
    tab = dt.tabela_aco(det)
    (linha,) = tab.linhas
    pos = det.posicoes[0]
    # studs: QUANT = conectores, UNIT = altura de cada um
    assert linha[:4] == ["60B", "1", "10", str(pos.conectores)]
    assert int(linha[5]) == pos.conectores * int(linha[4])
    assert tab.titulo_resumo == "RESUMO AÇO CA 60"
    assert (dt.categoria_aco(500.0), dt.categoria_aco(250.0), dt.categoria_aco(450.0)) == \
        ("50A", "25A", "50A")


def test_tabela_de_aco_desenhada_com_linhas_e_textos():
    det = dt.detalhar(resultado())
    itens = dt._tabela(det, 5.0)
    assert {i.camada for i in itens} == {dt.TABELA}
    textos = [i for i in itens if isinstance(i, dt.Texto)]
    assert all(i.altura == 5.0 for i in textos)
    # números à direita da coluna; cabeçalho centrado
    total = dt.tabela_aco(det).linhas[0][5]
    assert {i.alinhar for i in textos if i.texto == total} == {"direita"}
    assert {i.alinhar for i in textos if i.texto == "COMPRIMENTO"} == {"centro"}
    # tudo abaixo e à direita do canto (0, 0)
    x0, y0, x1, y1 = dt._uniao([dt.extensao(i, 5.0) for i in itens])
    assert x0 >= -1e-9 and y1 <= 1e-9


def _retangulos_croquis(polilinhas) -> list[tuple[float, float]]:
    """Largura × altura do retângulo de cada croqui de estribo fechado (as polilinhas de 8
    pontos: as duas pontas dos ganchos e os quatro cantos), em ordem."""
    medidas = []
    for pts in polilinhas:
        if len(pts) == 8:
            cantos = pts[1:6]
            xs, ys = [x for x, _ in cantos], [y for _, y in cantos]
            medidas.append((round(max(xs) - min(xs), 6), round(max(ys) - min(ys), 6)))
    return sorted(medidas)


def test_croquis_na_escala_da_planta():
    """Os croquis das peças ficam na escala da planta (1 cm = 1 unidade), em qualquer escala do
    desenho, no modelo e no DXF: o estribo de 38 × 18 sai maior que o de 18 × 18, a razão
    largura/altura é a verdadeira e o tamanho não muda com a escala (antes, cada croqui era
    normalizado a um tamanho de papel fixo e saía fora de proporção com a planta)."""
    import io

    import ezdxf

    from estructo.puncao.calcpunc import exportar_dxf
    crit, tipo = ESTILOS["fechado"]
    res = resultado(crit, MEMORIAL, "interno", tipo)
    det = dt.detalhar(res)
    # cada posição de estribo fechado, nas duas orientações possíveis (faces de cima e de
    # baixo: largura na horizontal; laterais: girado)
    verdadeiras = {(round(pos.segmentos[0], 6), round(pos.segmentos[1], 6))
                   for pos in det.posicoes if pos.forma == dt.F_FECHADO}
    assert len(verdadeiras) >= 2
    por_escala = {}
    for escala in (25, 50):
        des = dt.desenho(res, det, escala)
        modelo = _retangulos_croquis([i.pontos for i in des.itens if isinstance(i, dt.Polilinha)
                                      and i.camada == dt.ARMADURA])
        assert modelo
        for w, h in modelo:
            assert (w, h) in verdadeiras or (h, w) in verdadeiras, (escala, w, h)
        doc = ezdxf.read(io.StringIO(exportar_dxf.dxf_bytes([des]).decode("utf-8")))
        dxf = _retangulos_croquis([[(x, y) for x, y, *_ in e.get_points()]
                                   for e in doc.modelspace().query("LWPOLYLINE")
                                   if e.dxf.layer == dt.ARMADURA])
        assert dxf == modelo
        por_escala[escala] = modelo
    assert por_escala[25] == por_escala[50]
    # o croqui direto: medidas absolutas e razão iguais em 1:25 (t = 5) e 1:50 (t = 10)
    for pos in (p for p in det.posicoes if p.forma == dt.F_FECHADO):
        largura, altura = pos.segmentos[0], pos.segmentos[1]
        for t in (5.0, 10.0):
            for vertical in (False, True):
                linha = next(i for i in dt._croqui_fechado(pos, vertical, t)
                             if isinstance(i, dt.Polilinha))
                (w, h), = _retangulos_croquis([linha.pontos])
                esperado = (altura, largura) if vertical else (largura, altura)
                assert (w, h) == pytest.approx(esperado)
                assert w / h == pytest.approx(esperado[0] / esperado[1])
    # um estribo de 38 × 18 sai mais largo que um de 18 × 18 (o caso do P2)
    largo = replace(det.posicoes[0], segmentos=[38.0, 18.0, 5.0])
    quadrado = replace(det.posicoes[0], segmentos=[18.0, 18.0, 5.0])
    for t in (5.0, 10.0):
        (wl, hl), = _retangulos_croquis([next(i for i in dt._croqui_fechado(largo, False, t)
                                              if isinstance(i, dt.Polilinha)).pontos])
        (wq, hq), = _retangulos_croquis([next(i for i in dt._croqui_fechado(quadrado, False, t)
                                              if isinstance(i, dt.Polilinha)).pontos])
        assert (wl, hl, wq, hq) == pytest.approx((38.0, 18.0, 18.0, 18.0))


def test_croquis_pente_e_trilho_na_escala_da_planta():
    """Pente: comprimento = pontas + horizontais e altura = a das pernas; trilho: conectores a
    sr uns dos outros e com a altura verdadeira; iguais em 1:25 e 1:50."""
    pente = next(p for p in detalhe(NBR_PENTE).posicoes if p.forma == dt.F_PENTE)
    seg = pente.segmentos
    ponta, altura, horizontais = seg[0], seg[1], seg[2:-1:2]
    trilho_det = detalhe(pm.CRITERIOS_NBR, tipo=pm.STUD)
    trilho = next(p for p in trilho_det.posicoes if p.forma == dt.F_TRILHO)
    for t in (5.0, 10.0):
        linha = next(i for i in dt._croqui_pente(pente, t) if isinstance(i, dt.Polilinha))
        xs, ys = [x for x, _ in linha.pontos], [y for _, y in linha.pontos]
        assert max(xs) - min(xs) == pytest.approx(2 * ponta + sum(horizontais))
        assert max(ys) - min(ys) == pytest.approx(altura)
        fustes = [i for i in dt._croqui_trilho(trilho, trilho_det.sr, t) if isinstance(i, dt.Linha)]
        assert len(fustes) == trilho.n_pernas
        assert {round(f.y2 - f.y1, 6) for f in fustes} == {round(trilho.segmentos[0], 6)}
        xs = sorted(f.x1 for f in fustes)
        assert all(b - a == pytest.approx(trilho_det.sr) for a, b in zip(xs, xs[1:]))
