"""P.4e3b3: bloco sobre estacas em 3D pela aplicação (`colisao.colocacao.barras_bloco`), lido do documento de desenho
pelo contrato dos Blocos (`doc.aplicacao["dados"]` e `["pecas"]`, Q.9).

Oráculos à mão (cm → m), pelas regras de leitura do detalhe escritas no `barras_bloco` (D-384):
B4 (modelo do escritório): 135 × 135, h = 60, c = 4, embutimento 5; malha inferior N3 ø10 (26, 127, 26) 6 barras;
superior x N2 ø6.3 (48, 127, 48) 7 barras; superior y N4 ø6.3 (49, 127, 49) 7 barras; pele N1 ø6.3 (77, 129, 77) 2x3.
- N3 em x (1ª camada): eixo z = 5 + 0,5 = 5,5; reto de eixo a eixo 127 − 1 = 126 (±63); ponta 5 + 26 = 31;
  1ª barra em y = −67,5 + 4 + 0,5 = −63. N3 em y (2ª camada): z = 5 + 1 + 0,5 = 6,5; ponta 32; 1ª em x = −63.
- N4 (superior y, em cima): z = 60 − 4 − 0,315 = 55,685; ponta 60 − 4 − 49 = 7 (= embutimento + 2).
- N2 (superior x, logo abaixo): z = 60 − 4 − 0,63 − 0,315 = 55,055; ponta 56 − 0,63 − 48 = 7,37.
- N1 (pele): folga (135 − 129)/2 = 3 de cada lado, eixo a 3,315 da face; 1ª camada z = 5 + 1 + 1 + 2 + 0,315 = 9,315;
  pernas até −67,5 + 3 + 77 = 12,5; o 2º U da camada 0,63 acima, pernas até −12,5 (ℓ0 = 40·ø = 25,2; a perna arredondada dá 25 de traspasse).
B35 (prancha 005): 70 × 70, h = 55, c = 3; N1 ø6.3 (64 × 64) 4 C/15 de 6 cm; N2 ø10 (62 × 42) e N3 ø10 (62 × 44), 3 de cada
a 25 cm, base a 8 e a 5 cm.
- N1: z = 6 + 0,315 = 6,315 e + 15; eixo em ±(35 − 3 − 0,315) = ±31,685.
- N2 (plano xz, y = 0 e ±25): x de ±(35 − 4 − 0,5) = ±30,5; z de 8,5 a 8 + 42 − 0,5 = 49,5.
- N3 (plano yz, x = 0 e ±25): y de ±30,5; z de 5,5 a 5 + 44 − 0,5 = 48,5.
"""
from dataclasses import replace

import pytest

from estructo.aplicacoes import bloco_desenho as bd
from estructo.aplicacoes import bloco_uma_estaca_desenho as bu
from estructo.colisao import colocacao as co
from estructo.colisao import ocorrencias as oc
from estructo.fundacoes.blocos import armacao as ar
from estructo.fundacoes.blocos import uma_estaca as ue
from tests.test_blocos_armacao import NEC, _b4
from tests.test_blocos_uma_estaca import _bloco



def _anel(b) -> bool:
    """Estribo (o anel fechado, ou aberto nos ganchos de 135° no 3D realista, D-550/D-551); o grampo tem 2 pontos."""
    return b.papel == "estribo" and len(b.pontos) > 2

def _b4_doc(nec=NEC):
    b = _b4()
    return bd.documento(b, ar.armar(b, nec, ar.Parametros(folgas_3d=False)), estribo_lados_cm=(44, 14))


def _b35_doc():
    b = _bloco(pilar=(0.14, 0.30))
    arm, _f = ue.armar(b, 500.0)
    return bu.documento(b, arm)


def _pts(b):
    return [tuple(round(v, 6) for v in p) for p in b.pontos]


def _ok(pts, esperado) -> bool:
    return len(pts) == len(esperado) and all(abs(a - b) < 1e-6 for p, q in zip(pts, esperado) for a, b in zip(p, q))


def _por_id(col):
    return {b.id: b for b in col.barras}


def test_documento_do_bloco_vira_colocacao_da_aplicacao():
    col = co.do_documento(_b4_doc())
    assert col.origem == "bloco" and not col.editavel
    (h,) = col.hospedeiros
    assert h.id == "B4" and h.papel == "fundacao" and h.comprimento == pytest.approx(0.60)
    assert h.cobrimento == pytest.approx(0.04)
    # 2x3 pele + 7 + 6 + 6 + 7; arranque e estribo do arranque ficam com o pilar
    assert len(col.barras) == 6 + 7 + 12 + 7
    assert {b.marca for b in col.barras} == {1, 2, 3, 4}


def test_posicoes_das_malhas_do_b4():
    b = _por_id(co.do_documento(_b4_doc()))
    assert _ok(_pts(b["N3#1"]), [(-0.63, -0.63, 0.31), (-0.63, -0.63, 0.055), (0.63, -0.63, 0.055),
                                             (0.63, -0.63, 0.31)])
    assert _ok(_pts(b["N3#7"]), [(-0.63, -0.63, 0.32), (-0.63, -0.63, 0.065), (-0.63, 0.63, 0.065),
                                             (-0.63, 0.63, 0.32)])
    assert _pts(b["N3#6"])[1][1] == pytest.approx(0.63)                      # última barra na outra face
    n4 = _pts(b["N4#1"])
    assert _ok([n4[1]], [(-0.63185, -0.63185, 0.55685)]) and n4[0][2] == pytest.approx(0.07)
    n2 = _pts(b["N2#1"])
    assert _ok([n2[1]], [(-0.63185, -0.63185, 0.55055)]) and n2[0][2] == pytest.approx(0.0737)


def test_pele_do_b4_em_pares_que_se_traspassam():
    col = co.do_documento(_b4_doc())
    b = _por_id(col)
    u1, u2 = _pts(b["N1#1"]), _pts(b["N1#2"])
    assert _ok(u1, [(-0.64185, 0.125, 0.09315), (-0.64185, -0.64185, 0.09315),
                                (0.64185, -0.64185, 0.09315), (0.64185, 0.125, 0.09315)])
    assert _ok(u2, [(-0.64185, -0.125, 0.09945), (-0.64185, 0.64185, 0.09945),
                                (0.64185, 0.64185, 0.09945), (0.64185, -0.125, 0.09945)])
    assert u1[0][1] - u2[0][1] == pytest.approx(0.25)                          # ℓ0 = 40 · 0,63
    assert frozenset(("N1#1", "N1#2")) in col.contatos
    assert frozenset(("N3#1", "N3#7")) in col.contatos                        # malha inferior amarrada
    assert frozenset(("N2#1", "N4#1")) in col.contatos                        # malha superior amarrada


def test_faixas_sobre_as_estacas_na_camada_da_direcao():
    """Faixa x sobre a linha y = −0,375 e faixa y sobre x = 0,375: 4 ø10 cada na largura 1,2 · 30 = 36 cm, eixos de
    −0,375 − 0,18 + 0,005 = −0,55 a −0,20 (passo 0,35/3), na cota da camada da direção. As peças saem na ordem da
    armação (malha x, malha y, faixa x, faixa y): N3#1–6, #7–12, #13–16 e #17–20."""
    nec = replace(NEC, faixas=(ar.Faixa("x", -0.375, 3.0), ar.Faixa("y", 0.375, 3.0)))
    b = _por_id(co.do_documento(_b4_doc(nec)))
    assert len([i for i in b if i.startswith("N3#")]) == 6 + 6 + 4 + 4
    fx = [_pts(b[f"N3#{k}"]) for k in range(13, 17)]
    assert [p[1][1] for p in fx] == pytest.approx([-0.55, -0.55 + 0.35 / 3, -0.55 + 0.70 / 3, -0.20], abs=1e-6)
    assert all(p[1][2] == pytest.approx(0.055) for p in fx)
    fy = [_pts(b[f"N3#{k}"]) for k in range(17, 21)]
    assert [p[1][0] for p in fy] == pytest.approx([0.20, 0.20 + 0.35 / 3, 0.20 + 0.70 / 3, 0.55], abs=1e-6)
    assert all(p[1][2] == pytest.approx(0.065) for p in fy)


def test_faixa_mais_grossa_que_a_malha_levanta_a_camada_de_cima():
    """B4 com estacas φ20 e faixa x de 7 cm² na largura 1,2 · 20 = 24 cm: ø10 não cabe, a faixa sai ø12.5. À mão:
    faixa com a face de baixo no embutimento, eixo 5 + 0,625 = 5,625; malha x em 5,5; a camada y assenta na barra mais
    grossa da x: 5 + 1,25 + 0,5 = 6,75; a pele começa 2 cm acima da malha inferior: 5 + 1,25 + 1 + 2 + 0,315 = 9,565."""
    from estructo.fundacoes.blocos.contrato import Bloco, Estaca, PilarNoBloco, retangulo
    est = tuple(Estaca(f"E{i}", x, y, 0.20) for i, (x, y) in
                enumerate([(-0.375, -0.375), (0.375, -0.375), (0.375, 0.375), (-0.375, 0.375)], 1))
    bl = Bloco("B4", ((-0.675, -0.675), (0.675, -0.675), (0.675, 0.675), (-0.675, 0.675)), 0.60, est,
               (PilarNoBloco("P1", 0.0, 0.0, retangulo(0.50, 0.20)),), embutimento=0.05, cobrimento=0.04)
    arm = ar.armar(bl, replace(NEC, faixas=(ar.Faixa("x", -0.375, 7.0),)), ar.Parametros(folgas_3d=False))
    faixa = next(p for p in arm.pecas if p.familia == "faixa x")
    assert faixa.bitola == 12.5
    col = co.do_documento(bd.documento(bl, arm, estribo_lados_cm=(44, 14)))
    por_marca = {}
    for x in col.barras:
        por_marca.setdefault(x.marca, []).append(x)
    assert all(_pts(x)[1][2] == pytest.approx(0.05625) for x in por_marca[faixa.marca])
    malha = por_marca[next(p.marca for p in arm.pecas if p.familia == "inferior x")]
    assert sorted({round(_pts(x)[1][2], 6) for x in malha}) == pytest.approx([0.055, 0.0675])
    assert _pts(_por_id(col)["N1#1"])[0][2] == pytest.approx(0.09565)
    # a camada y passa por cima da faixa sem encostar no trecho reto; nos cantos fica o conflito do detalhe (pontas
    # da camada y no plano das pernas da faixa, D-384 item 2)
    no_reto = [o for o in oc.verificar(col.barras, col.hospedeiros, col.contatos) if o.classe == "C1"
               and {i.split("#")[0] for i in o.ids} == {"N3", f"N{faixa.marca}"} and abs(o.ponto[0]) < 0.6]
    assert no_reto == []


def test_posicoes_do_bloco_sobre_uma_estaca():
    col = co.do_documento(_b35_doc(), realista=False)       # o anel (o realista: test_armadura_3d_realista)
    b = _por_id(col)
    assert len(col.barras) == 4 + 3 + 3 and all(_anel(x) and x.papel == "estribo" for x in col.barras)
    assert _ok(_pts(b["N1#1"]), [(-0.31685, -0.31685, 0.06315), (0.31685, -0.31685, 0.06315),
                                             (0.31685, 0.31685, 0.06315), (-0.31685, 0.31685, 0.06315)])
    assert _pts(b["N1#4"])[0][2] == pytest.approx(0.06315 + 0.45)
    assert _ok(_pts(b["N2#2"]), [(-0.305, 0.0, 0.085), (0.305, 0.0, 0.085), (0.305, 0.0, 0.495),
                                             (-0.305, 0.0, 0.495)])
    assert sorted(_pts(b[f"N2#{k}"])[0][1] for k in (1, 2, 3)) == pytest.approx([-0.25, 0.0, 0.25])
    assert _ok(_pts(b["N3#2"]), [(0.0, -0.305, 0.055), (0.0, 0.305, 0.055), (0.0, 0.305, 0.485),
                                             (0.0, -0.305, 0.485)])
    assert frozenset(("N2#2", "N3#2")) in col.contatos


def test_ligacao_pela_marca():
    doc = _b4_doc()
    col = co.do_documento(doc)
    n3 = [o.id for o in doc.objetos if o.ferro is not None and o.ferro.marca == 3]
    assert n3 and set(col.objetos_de(["N3#1"])) == set(n3)
    assert set(col.barras_de(n3)) == {b.id for b in col.barras if b.marca == 3}


def _acusados(col):
    return {(o.classe, tuple(sorted({i.split("#")[0] for i in o.ids}))) for o in
            oc.verificar(col.barras, col.hospedeiros, col.contatos) if o.severidade != "leve"}


def test_o_detector_acusa_os_conflitos_do_detalhe_do_b4():
    """O detalhe como ele é (D-384): a pele a c − 1 cm da face fica no cobrimento (C3) e encosta nas pernas das malhas;
    as barras das pontas de uma camada caem no plano das pernas da outra (como a D-382 na sapata); as pernas da
    superior descem até 7 cm e cruzam as pontas da inferior nos cantos."""
    assert _acusados(co.do_documento(_b4_doc())) == {
        ("C3", ("B4", "N1")), ("C1", ("N1", "N2")), ("C1", ("N1", "N3")), ("C1", ("N1", "N4")),
        ("C1", ("N2", "N3")), ("C1", ("N2", "N4")), ("C1", ("N3",)), ("C1", ("N3", "N4"))}


def test_bloco_sobre_uma_estaca_sem_conflito_grave():
    assert _acusados(co.do_documento(_b35_doc())) == set()


# --- P.4e3b4: folgas_3d (D-384, regra combinada com a frente Blocos) -------------------------------------------------
def _b4_folgas(nec=NEC):
    b = _b4()
    arm = ar.armar(b, nec, ar.Parametros(folgas_3d=True))
    return bd.documento(b, arm, estribo_lados_cm=(44, 14))


def test_folgas_3d_posicoes_a_mao():
    """B4 com folgas_3d (peças do #484: pele 76+127+76, N2 7 × 48+117+48, N3 7 em x e 6 em y × 26+125+26, N4 7 ×
    49+117+49). À mão, em cm da face −67,5: c_ef = 4 + 0,63 = 4,63; D = 5ø (Tabela 9.1, CA-50 < 20 mm).
    - pele: eixo a 4 + 0,315 = 4,315 (−0,63185); pernas até −67,5 + 4 + 76 = 12,5 (perna externa da face de fora à ponta).
    - N3 em x: as do meio de 4,63 + 0,5 = 5,13 a −5,13 por igual; as das pontas assentadas na dobra da pele do canto:
      raio do eixo da pele 1,575 + 0,315 = 1,89, centro a 4 + 0,315 + 1,89 = 6,205 das faces, folga 1,89 − 0,315 − 0,5
      = 1,075; perna a (135 − 125)/2 + 0,5 = 5,5 da face x, dx = 0,705; y = 6,205 − √(1,075² − 0,705²) = 5,3935
      (−0,621065).
    - N3 em y: borda 4,63 + 1 + 2,5 = 8,13, 1º eixo 8,63 (−0,5887), z = 6,5.
    - N4 (superior y): borda 8,13, 1º eixo 8,445 (−0,59055), z = 55,685, ponta 56 − 49 = 7.
    - N2 (superior x), regras 1b e 2b (#487 e Q.9a3 da frente Blocos): borda = máx(4,63 + 1 + 2,5 + a_h 2,28 = 10,41;
      perna da N4 a (135 − 117)/2 = 9,0 + 0,63 + 1,575 = 11,205) = 11,205; 1º eixo em y −67,5 + 11,52 = −0,5598;
      perna em x a ±(58,5 − 0,315) = ±58,185; z = 55,055; ponta 55,37 − 48 = 7,37."""
    doc = _b4_folgas()
    assert doc.aplicacao["folgas_3d"] is True
    col = co.do_documento(doc)
    b = _por_id(col)
    pele = _pts(b["N1#1"])
    assert pele[1] == pytest.approx((-0.63185, -0.63185, 0.09315)) and pele[0][1] == pytest.approx(0.125)
    n3x = [_pts(b[f"N3#{k}"])[1][1] for k in range(1, 8)]
    meio = [-0.6237 + k * 1.2474 / 6 for k in range(1, 6)]
    assert n3x == pytest.approx([-0.621065] + meio + [0.621065], abs=2e-6)
    assert _pts(b["N3#1"])[1][0] == pytest.approx(-0.62)
    n3y = _pts(b["N3#8"])
    assert n3y[1][0] == pytest.approx(-0.5887) and n3y[1][2] == pytest.approx(0.065)
    n4 = _pts(b["N4#1"])
    assert n4[1][0] == pytest.approx(-0.59055) and n4[1][2] == pytest.approx(0.55685) and n4[0][2] == pytest.approx(0.07)
    n2 = _pts(b["N2#1"])
    assert n2[1] == pytest.approx((-0.58185, -0.5598, 0.55055)) and n2[0][2] == pytest.approx(0.0737)
    assert frozenset(("N1#1", "N3#1")) in col.contatos              # pele encostada na malha


def test_folgas_3d_limpam_o_b4():
    """Com as regras da D-384 (inclusive a folga a_h no canto, 1b, e a dobra da superior y recuada, 2b) o B4 do modelo
    fica sem conflito. As pernas da N2 (−58,185; −55,98) e da 1ª N3 em y (−58,87; −62,0) ficam a 6,06 cm, livre
    6,06 − 0,5 − 0,315 = 5,24 cm > a_h; o contato de projeto só cobre a ponta da superior pousada na inferior."""
    col = co.do_documento(_b4_folgas())
    assert _acusados(col) == set()
    assert frozenset(("N2#1", "N3#8")) not in col.contatos           # pernas paralelas: não é apoio
    assert frozenset(("N4#1", "N3#8")) in col.contatos               # ponta da N4 pousada na 1ª N3 em y


def test_folgas_3d_faixas_nos_vaos_da_malha():
    """Faixas sobre as quatro estacas com folgas_3d: cada barra da faixa vai para o vão da malha mais perto (regra
    combinada com a frente Blocos; D-384 item 5). À mão, faixa x sobre y = −0,375, 4 ø10, eixos por igual de −0,55 a
    −0,20 (−0,55; −0,4333; −0,3167; −0,20). Malha x (mesma camada) nas do meio em −0,6237 + k·0,2079: −0,4158 e −0,2079
    dentro da faixa. a_h = max(2; 1; 1,2·1,9) = 2,28 cm: eixos a pelo menos 2,28 + 1 = 3,28 cm das barras da malha e
    entre si. Zonas proibidas (−0,4486; −0,3830) e (−0,2407; −0,1751). −0,55 fica; −0,4333 vai a −0,4486 (mais perto);
    −0,3167 fica; −0,20 vai a −0,2407. Sem conflito no bloco todo."""
    nec = replace(NEC, faixas=tuple(ar.Faixa(dr, v, 3.0) for dr in ("x", "y") for v in (-0.375, 0.375)))
    col = co.do_documento(_b4_folgas(nec))
    b = _por_id(col)
    fx = [_pts(b[f"N3#{k}"])[1][1] for k in range(14, 18)]
    assert fx == pytest.approx([-0.55, -0.4486, -0.55 + 0.70 / 3, -0.2407], abs=1e-4)
    assert _acusados(col) == set()


def test_folgas_3d_faixa_de_mais_barras_cabe_nos_vaos():
    """Faixas de 6 cm²: 8 ø10 na faixa x sobre y = −0,375, por igual de −0,55 a −0,20 (passo 0,05). Vãos livres dos
    eixos: [−0,55; −0,4486] (cabem ⌊0,1014/0,0328⌋ + 1 = 4) e [−0,3830; −0,2407] (cabem 5). Vão mais perto, em ordem:
    −0,55, −0,50 e −0,45 no 1º; −0,40 (mais perto de −0,3830) e as demais no 2º. No 2º: −0,3830, −0,35, −0,30, −0,25,
    −0,2407 afastadas a 0,0328 de trás para a frente: −0,3830; −0,35; −0,3063; −0,2735; −0,2407."""
    nec = replace(NEC, faixas=tuple(ar.Faixa(dr, v, 6.0) for dr in ("x", "y") for v in (-0.375, 0.375)))
    doc = _b4_folgas(nec)
    faixa = [p for p in doc.aplicacao["pecas"] if p["familia"] == "faixa x"][0]
    assert faixa["quantidade"] == 8 and faixa["bitola"] == 10.0
    col = co.do_documento(doc)
    b = _por_id(col)
    fx = [_pts(b[f"N3#{k}"])[1][1] for k in range(14, 22)]
    assert fx == pytest.approx([-0.55, -0.50, -0.45, -0.3830, -0.35, -0.3063, -0.2735, -0.2407], abs=1e-4)
    assert _acusados(col) == set()


def test_faixa_em_duas_camadas_na_colocacao():
    """Q.9f5: faixa x de 50 cm² no B4 = 16 ø20 em 2 camadas (teste da armação). Conferência à mão da colocação:
    8 barras por camada na largura 0,36 m centrada em y = 0,375, eixos de 0,375 − 0,18 + 0,01 = 0,205 a 0,545
    (passo 0,34/7); 1ª camada com o eixo em z = emb + ø/2 = 0,05 + 0,01 = 0,060; 2ª a ø + av acima, av = máx(2 cm;
    ø = 2 cm; 0,5·1,9) = 0,02: z = 0,060 + 0,02 + 0,02 = 0,100. Uma peça por camada (D-253 d): a de cima é o U de
    dentro, com reto 127 − 9 = 118 cm e perna 26 − 4 = 22 cm (`test_faixa_em_duas_camadas_quando_nao_cabe_numa`), as
    pernas a 1,27/2 − 0,01 = 0,625 e 1,18/2 − 0,01 = 0,580 do centro (0,045 entre eixos, 2,5 cm livres ≥ ah = 2,28) e
    as pontas na mesma altura: 0,06 − 0,01 + 0,26 = 0,10 − 0,01 + 0,22 = 0,31."""
    from estructo.colisao.colocacao import barras_bloco
    from estructo.fundacoes.blocos import armacao as ar
    from tests.test_blocos_armacao import _b4
    b = _b4()
    arm = ar.armar(b, ar.Necessidades(as_dist_x=1.0, as_dist_y=1.0, faixas=(ar.Faixa("x", 0.375, 50.0),)), ar.Parametros(folgas_3d=False))
    origem = {}
    barras, _h, _c = barras_bloco(b, list(arm.pecas), False, origem)
    faixa = [x for x in barras if origem[x.id].familia == "faixa x"]
    assert len(faixa) == 16
    zs = sorted({round(x.pontos[1][2], 6) for x in faixa})
    assert zs == [0.06, 0.1]
    for z in zs:
        ys = sorted(x.pontos[1][1] for x in faixa if round(x.pontos[1][2], 6) == z)
        assert ys[0] == pytest.approx(0.205) and ys[-1] == pytest.approx(0.545) and len(ys) == 8
    assert {round(x.pontos[0][2], 6) for x in faixa} == {0.31}
    assert {round(abs(x.pontos[0][0]), 6) for x in faixa if round(x.pontos[1][2], 6) == 0.06} == {0.625}
    assert {round(abs(x.pontos[0][0]), 6) for x in faixa if round(x.pontos[1][2], 6) == 0.1} == {0.58}


@pytest.mark.parametrize("area", [20.0, 25.0, pytest.param(30.0, marks=pytest.mark.xfail(strict=True, reason=(
    "D-384 item 5: a armação aprova a faixa y pela conta aproximada de `_faixa` (malha na melhor posição) e o 3D não "
    "acha lugar nos vãos reais; 2 C1 malha y × faixa y, mecanismo anterior ao Q.9f5 (pendência no ROADMAP)"))), 35.0])
def test_faixa_em_duas_camadas_sem_colisao_com_folgas_3d(area):
    """Q.9f5, revisão: com folgas_3d e faixas de duas camadas nas duas direções do B4 (tirantes em ±0,375), nenhuma
    interpenetração (C1) no 3D. No commit anterior à correção (2ª camada como a mesma peça, com as pernas no lugar das
    da 1ª e fora dos vãos da malha) eram 20, 40, 54 e 68 C1 com 20, 25, 30 e 35 cm². Agora a de cima é um U por dentro,
    a malha y e a superior ficam por dentro da dobra dele, e a faixa fica na borda da malha da camada."""
    from dataclasses import replace
    from estructo.colisao import colocacao as co, ocorrencias as oc
    nec = replace(NEC, faixas=tuple(ar.Faixa(d, v, area) for d in ("x", "y") for v in (-0.375, 0.375)))
    doc = _b4_folgas(nec)
    assert any(p.get("camadas") == 2 for p in doc.aplicacao["pecas"])
    col = co.do_documento(doc)
    graves = [o for o in oc.verificar(col.barras, col.hospedeiros, col.contatos) if o.severidade == "grave"]
    assert graves == []
