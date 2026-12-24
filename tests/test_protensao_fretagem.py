"""Fretagem atrás das placas de ancoragem (27/11/2026, D-536). Oráculo à mão pelo prisma simétrico de Leonhardt
(Leonhardt & Mönnig, vol. 2, cap. 3): Tbd = 0,25·Pd·(1 − a/a1), As = Tbd/fyd."""
from __future__ import annotations

import pytest

from estructo.protensao import fretagem as fr


def _modelo():
    # viga 35 × 60; três placas em pé numa linha horizontal a y = 10, z = 7,5 / 17,5 / 27,5 (10 cm entre eixos)
    ancs = [{"x": 0.0, "s": 1, "y": 10.0, "z": z, "tipo": "A", "deitada": False} for z in (7.5, 17.5, 27.5)]
    return {"L": 1000.0, "bw": 35.0, "h": 60.0, "ancoragens": ancs}


def test_forca_no_macaco():
    # P0 = 0,70 · 190 kN/cm² · 0,987 cm² = 131,271 kN
    assert fr.forca_p0(0.70) == pytest.approx(131.271, abs=1e-3)


def test_placa_do_meio_a_mao():
    r = fr.dimensionar(_modelo())[1]
    pd_ = 1.2 * 131.271                                   # 157,525 kN
    assert r.pd == pytest.approx(pd_, rel=1e-6)
    v, h = r.direcoes
    # vertical: a = 13; a1 = 2·min(10, 50) = 20 (nenhuma placa acima ou abaixo)
    assert v.a1 == pytest.approx(20.0)
    t_v = 0.25 * pd_ * (1 - 13 / 20)                       # 13,783 kN
    assert v.tbd == pytest.approx(t_v, rel=1e-6)
    assert v.as_nec == pytest.approx(t_v / (50 / 1.15), rel=1e-6)   # 0,317 cm²
    assert v.n_grampos == 2                               # 1 U de ø8 (1,005 cm²) basta; mínimo 2
    # horizontal: a = 5,6; a1 = 10 (vizinhas a 10 cm, menor que 2·17,5)
    assert h.a1 == pytest.approx(10.0)
    t_h = 0.25 * pd_ * (1 - 5.6 / 10)                      # 17,328 kN
    assert h.tbd == pytest.approx(t_h, rel=1e-6)
    assert h.n_grampos == 2


def test_placa_da_ponta_usa_a_face():
    v, h = fr.dimensionar(_modelo())[0].direcoes
    assert h.a1 == pytest.approx(min(2 * 7.5, 10.0))        # 10 (vizinha) < 15 (face)


def test_mais_grampos_quando_a_tracao_pede():
    # ø5: 2·0,196 = 0,393 cm² por U; Tbd horizontal 17,328 → As = 0,3985 cm² → 2 U; com γp = 2,4 → 0,797 → 3 U
    r = fr.dimensionar(_modelo(), phi=5.0, gama_p=2.4)[1]
    assert r.direcoes[1].n_grampos == 3


def test_posicoes_de_01a1_a_a1():
    assert fr.posicoes(2, 20.0) == (2.0, 20.0)
    assert fr.posicoes(3, 10.0) == (1.0, 5.5, 10.0)


def test_placa_maior_que_o_prisma_nao_traciona():
    assert fr.tracao_de_fendilhamento(100.0, 13.0, 12.0) == 0.0


# --- geometria do detalhe genérico do escritório (Eng. Rodrigo, 27/11/2026, 00h07 Cuiabá) ---------------------------
def test_grampo_u_atras_da_placa_a_mao():
    """U Ø10 com a curva a 5 cm da face interna da placa (u = 5,62 + 5 = 10,62 da face da viga), pernas de 25 cm para
    dentro (até 35,62), de y0 = c + øt + øl_inf + ø/2 a y1 = h − (c + øt + øl_sup) − ø/2: c = 2,5; øt = 5 mm;
    øl = 16 e 10 mm; h = 60 → y0 = 2,5 + 0,5 + 1,6 + 0,5 = 5,1 e y1 = 60 − 2,5 − 0,5 − 1,0 − 0,5 = 55,5."""
    g = fr.geometria(_modelo(), 2.5, 5.0, phi_inf=16.0, phi_sup=10.0)
    us = [u for u in g["grampos"] if u["ponta"] == "ini"]
    assert len(us) == 4                                          # 3 colunas de placas → 2 entre elas + 2 por fora
    (xa, ya, _), (xb, yb, _), (xc, yc, _), (xd, yd, _) = us[0]["pontos"]
    assert xb == pytest.approx(10.62) and xc == pytest.approx(10.62)
    assert xa == pytest.approx(35.62) and xd == pytest.approx(35.62)
    assert ya == pytest.approx(5.1) and yc == pytest.approx(55.5)
    zs = [u["pontos"][0][2] for u in us]
    assert zs[1:3] == pytest.approx([12.5, 22.5])                 # no meio das folgas entre colunas
    # os de fora: por dentro do canto do estribo (3 + 3 + 0,5 = 6,5) e fora da capa (7,5 − 0,75 − 0,5 − 0,25 = 6,0)
    assert zs[0] == pytest.approx(6.0) and zs[-1] == pytest.approx(35 - 6.0)
    # sem placas no fim do modelo: só a ponta inicial
    assert all(u["ponta"] == "ini" for u in g["grampos"])


def test_transversais_nos_cantos_e_a_15cm():
    """Quatro transversais Ø10 por ponta (Eng. Rodrigo, 06/12/2026: «pelo menos 4 ferros N8 para cada U»; antes três):
    no canto de cima e no de baixo, encostadas por dentro da dobra (pino 5φ = 5 cm:
    centro a 2,5 − 0,5 = 2,0 cm do centro da dobra na bissetriz → 3,0 − 2/√2 = 1,586 cm do canto dos eixos), e a 15 cm
    da curva em cima e embaixo, encostadas na perna (1,0 cm). Vão entre os ramos do estribo: 35 − 2·(3 + 0,5) = 28 cm."""
    import math
    g = fr.geometria(_modelo(), 2.5, 5.0, phi_inf=16.0, phi_sup=10.0)
    ts = [t for t in g["transversais"] if t["ponta"] == "ini"]
    assert len(ts) == 4
    cx = 3.0 - 2.0 / math.sqrt(2)
    (x1, y1, z0), (_, _, z1) = ts[0]["pontos"]
    assert (x1, y1) == pytest.approx((10.62 + cx, 55.5 - cx))
    assert z1 - z0 == pytest.approx(28.0)
    assert ts[1]["pontos"][0][:2] == pytest.approx((10.62 + 15.0, 55.5 - 1.0))
    assert ts[2]["pontos"][0][:2] == pytest.approx((10.62 + cx, 5.1 + cx))
    assert ts[3]["pontos"][0][:2] == pytest.approx((10.62 + 15.0, 5.1 + 1.0))


def test_fretagem_no_documento_e_na_tabela():
    """Na viga protendida do teste: as marcas seguintes às da passiva, o U e a transversal Ø10 na tabela de ferros
    (2 pontas com placa), e as barras no 3D sem tocar as cordoalhas."""
    from estructo.colisao import colocacao as co
    from estructo.colisao import ocorrencias as oc
    from estructo.desenho import relacao_ferros as rf
    from estructo.protensao import desenho as pdes
    from test_protensao_secoes_eixos import _processa
    v, vp = _processa()
    doc = pdes.documento(vp, v)
    info = doc.aplicacao["protensao"]
    mu, mt = info["fretagem"]["marcas"]
    pos = {p.marca: p for p in rf.posicoes(doc)}
    g = info["modelo_3d"]["fretagem"]
    assert pos[mu].bitola_mm == 10.0 and pos[mu].quantidade == len(g["grampos"])
    assert pos[mt].bitola_mm == 10.0 and pos[mt].quantidade == len(g["transversais"]) == 8
    c = co.do_documento(doc)
    fret = [b for b in c.barras if b.id.startswith("fretagem")]
    cord = [b for b in c.barras if b.papel == "cordoalha"]
    assert len(fret) == len(g["grampos"]) + len(g["transversais"])
    ocorr = oc.verificar(fret + cord, c.hospedeiros, c.contatos)
    assert not [o for o in ocorr if o.severidade == "grave"]
    # com toda a armadura da viga (estribos com gancho de 135°, longitudinais, pele): nenhuma ocorrência na fretagem
    todas = oc.verificar(c.barras, c.hospedeiros, c.contatos)
    assert not [o for o in todas if any(i.startswith("fretagem") for i in o.ids)]


def test_detalhe_da_fretagem_nao_encosta_na_secao_da_passiva(monkeypatch):
    """D-1768 (OBRA-15, viga de 125): o que sai à esquerda do título do detalhe fica a pelo menos 0,4 cm de papel
    (20 cm em 1:50) do último estribo e das chamadas dele. O afastamento do título em zero força o caso."""
    from estructo.protensao import desenho as pdes
    from test_protensao_secoes_eixos import _processa
    monkeypatch.setattr(pdes, "AFASTAMENTO_FRETAGEM", 0.0)
    v, vp = _processa()
    doc = pdes.documento(vp, v)
    info = doc.aplicacao["protensao"]
    ids = set(info["fretagem"]["objetos"])
    x_det = min(x for o in doc.objetos if o.id in ids and o.nivel in (pdes.vd.N_TEXTOS, pdes.vd.N_TEXTOS_ARMACAO)
                for x in pdes._xs_do_objeto(o))
    chamadas = [o for o in doc.objetos if o.id not in ids and o.anotacao is not None
                and str(o.anotacao.texto or "").startswith("C=")]
    direita = max(max(pdes._xs_do_objeto(o)) for o in chamadas)      # a do estribo, a mais à direita da seção
    assert x_det - direita >= 0.20 - 1e-6
