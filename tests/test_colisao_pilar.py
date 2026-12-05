"""P.4e3d: ferros do pilar em 3D a partir do documento da prancha de pilares (`colocacao.barras_pilar`, D-388).

Oráculos à mão, com os pilares de `test_pilar_desenho` (armação refeita à mão lá, U.13a/U.13c):

P39 30 × 14, c = 2,5 cm, 4 φ10, estribo φ5 CA-60 c/12, lances TER 0–3,35, COB1 3,35–6,50, COB2 6,50–8,40,
prolongamento 80 cm, arranque com 35 cm de embutimento e gancho de 20 cm:
- canto da armação a c + φt + φ/2 = 0,035 das faces: (±0,115; ±0,035); assentado na dobra do estribo (pino 3φt =
  15 mm, 9.4.6.1; rd = 7,5 mm, rl = 5 mm): δ = rd − (rd − rl)/√2 − rl = 7,5 − 1,7678 − 5 = 0,7322 mm para dentro nas
  duas direções → (±0,114268; ±0,034268);
- N1 (arranque): de −0,35 a −0,35 + (430 − 20)/100 = 3,75, gancho de 0,20 na diagonal para fora (0,141421 em x e
  em y); N3 de 3,35 a 3,35 + 3,55 = 6,90; N4 de 6,50 a 6,50 + 2,70 = 9,20;
- estribos: eixo a c + φt/2 = 0,0275 das faces (retângulo ±0,1225 × ±0,0425); TER: 28 de 0,0275 a cada 0,12 (o
  último em 3,2675 < 3,35 − 0,0275); COB1: 8 no traspasse a cada 0,067 de 3,3775 (o último em 3,8465) e 23 até
  6,50 − 0,0275 = 6,4725 a cada (6,4725 − 3,8465)/23 = 0,114174 < 0,12; COB2: 8 a cada 0,067 de 6,5275 (até 6,9965) e
  20 até 9,20 − 0,0275 = 9,1725 a cada 0,1088;
- hospedeiros: TER 0–3,35, COB1 3,35–6,50, COB2 6,50–9,225 (fim das barras + c) e a fundação fictícia ±0,45 × ±0,37
  (b/2 ou h/2 + 0,20 + 0,10) de −0,45 a 0;
- emendas lado a lado (Eng. Rodrigo, 05/12/2026: o 3D mostrava armadura contínua): o lance de cima nasce no nível
  encostado nas esperas, deslocado ao longo da face maior (b = 30 > h = 14, em x) para dentro (φ10 + φ10)/2 = 10 mm:
  N3 em (±(0,114268 − 0,010); ±0,034268) = (±0,104268; ±0,034268); a N4 volta 10 mm, para (±0,114268; ±0,034268);
  as esperas (N1, N3) morrem no fim do traspasse (3,75 e 6,90);
- conflitos: nenhum grave; N1 × N3 e N3 × N4 (4 cada) são contato declarado; o resto só C3 leve (o envolvente do
  estribo encostado no cobrimento nominal).

P2 30 × 60 com 2 × 4 φ12,5 (arranjo no lance), estribo φ5 c/15, um lance de 3,00 com 0,80 de prolongamento, sem
arranque: as intermediárias das faces em y ficam a ±0,087917 (0,26375 · 1/3) e precisam de grampo (18.2.4): 2 grampos
deitados por camada, ao lado delas por dentro: y = ±(0,087917 − (12,5 + 5)/2000) = ±0,079167, de x = −0,1225 a
0,1225, φt abaixo do estribo (os deitados por baixo, os em pé por cima, D-388); 26 camadas de 0,0275 a 3,80 − 0,0275 = 3,7725 (passo 3,745/25 = 0,1498): 52 grampos, cada
um em contato declarado com o estribo da camada.

P6 L1 30 × 60 e L2 25 × 50 (seção que diminui, U.13e2a): as barras de L2 centradas, de 2,42 a 6,80 em (±0,089268;
±0,214268); o adensamento de L1 (8 a cada 0,092) desce de 2,9725 e cobre a sobreposição 2,42–2,97; sem conflito grave.
"""
import json
import math

import pytest

from estructo.aplicacoes import pilar_desenho as pdz
from estructo.colisao import colocacao as co
from estructo.colisao import ocorrencias as oc
from estructo.colisao import propostas as pr
from estructo.pilares import armacao as ar
from test_pilar_desenho import _doc

D = 0.0075 - 0.0025 / math.sqrt(2.0) - 0.005          # δ do canto na dobra



def _anel(b) -> bool:
    """Estribo (o anel fechado, ou aberto nos ganchos de 135° no 3D realista, D-550/D-551); o grampo tem 2 pontos."""
    return b.papel == "estribo" and len(b.pontos) > 2

def _acusados(col):
    return sorted((o.classe, o.ids) for o in oc.verificar(col.barras, col.hospedeiros, col.contatos)
                  if o.severidade != "leve")


def _p2():
    ls = [ar.LanceArmacao("L1", 0.0, 3.00, 0.30, 0.60, 8, 12.5, 5.0, 0.15, arranjo=(2, 4))]
    arm = ar.armar_pilar(ls, fck=25.0, cobrimento=0.025, prolongamento_topo=0.80)
    return pdz.documento("P2", ls, arm, nivel_base="FUN", cobrimento=0.025)


def _p6():
    ls = [ar.LanceArmacao("L1", 0.0, 3.00, 0.30, 0.60, 4, 10.0, 5.0, 0.12),
          ar.LanceArmacao("L2", 3.00, 6.00, 0.25, 0.50, 4, 10.0, 5.0, 0.12)]
    arm = ar.armar_pilar(ls, fck=25.0, cobrimento=0.025, prolongamento_topo=0.80)
    return pdz.documento("P6", ls, arm, nivel_base="FUN", cobrimento=0.025)


def test_documento_do_pilar_vira_colocacao_da_aplicacao():
    _ls, _arm, doc = _doc()
    col = co.do_documento(doc)
    assert col.origem == "pilar" and not col.editavel
    contagem = {}
    for b in col.barras:
        contagem[b.id.split("#")[0]] = contagem.get(b.id.split("#")[0], 0) + 1
    assert contagem == {"N1": 4, "N2": 87, "N3": 4, "N4": 4}
    # a ligação ao 2D pela marca
    n2 = {o.id for o in doc.objetos if o.ferro is not None and o.ferro.marca == 2}
    assert set(col.objetos_de(["N2#1"])) == n2 and n2


def test_dados_sobrevivem_ao_json():
    ls, arm, doc = _doc()
    dados = pdz.de_dados(json.loads(json.dumps(doc.aplicacao["dados"])))
    assert dados["lances"] == ls and dados["armacao"] == arm and dados["arranjos"] == [(2, 2)] * 3


def test_documento_antigo_sem_dados_e_recusado():
    _ls, _arm, doc = _doc()
    del doc.aplicacao["dados"]
    with pytest.raises(ValueError, match="sem os dados"):
        co.do_documento(doc)


def test_barras_e_estribos_do_p39_a_mao():
    _ls, _arm, doc = _doc()
    b = {x.id: x for x in co.do_documento(doc, realista=False).barras}   # o anel (o realista: test_armadura_3d_realista)
    xc, yc, g = 0.115 - D, 0.035 - D, 0.20 / math.sqrt(2.0)
    n1 = next(x for x in b.values() if x.id.startswith("N1#") and x.pontos[1][0] > 0 and x.pontos[1][1] > 0)
    assert [c for p in n1.pontos for c in p] == pytest.approx([xc + g, yc + g, -0.35, xc, yc, -0.35, xc, yc, 3.75])
    n3 = sorted((x.pontos[0][0], x.pontos[0][1], x.pontos[0][2], x.pontos[1][2]) for x in b.values()
                if x.id.startswith("N3#"))
    assert [c for p in n3 for c in p] == pytest.approx(
        [c for p in [(-xc + 0.010, -yc, 3.35, 6.90), (-xc + 0.010, yc, 3.35, 6.90), (xc - 0.010, -yc, 3.35, 6.90),
                     (xc - 0.010, yc, 3.35, 6.90)] for c in p])
    n4 = sorted((x.pontos[0][0], x.pontos[0][1], x.pontos[0][2], x.pontos[1][2]) for x in b.values()
                if x.id.startswith("N4#"))
    assert [c for p in n4 for c in p] == pytest.approx(
        [c for p in [(-xc, -yc, 6.50, 9.20), (-xc, yc, 6.50, 9.20), (xc, -yc, 6.50, 9.20), (xc, yc, 6.50, 9.20)]
         for c in p])
    est = sorted((x for x in b.values() if x.papel == "estribo"), key=lambda x: x.pontos[0][2])
    assert all(_anel(x) for x in est)
    assert [c for p in est[0].pontos for c in p] == pytest.approx(
        [-0.1225, -0.0425, 0.0275, 0.1225, -0.0425, 0.0275, 0.1225, 0.0425, 0.0275, -0.1225, 0.0425, 0.0275])
    z = [x.pontos[0][2] for x in est]
    esperado = ([0.0275 + 0.12 * k for k in range(28)]
                + [3.3775 + 0.067 * k for k in range(8)] + [3.8465 + 0.114174 * k for k in range(1, 24)]
                + [6.5275 + 0.067 * k for k in range(8)] + [6.9965 + 0.1088 * k for k in range(1, 21)])
    assert z == pytest.approx(esperado, abs=2e-5)


def test_hospedeiros_do_p39():
    _ls, _arm, doc = _doc()
    h = {x.id: x for x in co.do_documento(doc).hospedeiros}
    assert set(h) == {"P39-TER", "P39-COB1", "P39-COB2", "P39-fundacao"}
    assert [(h[k].origem[2], h[k].comprimento) for k in ("P39-TER", "P39-COB1", "P39-COB2")] == [
        pytest.approx((0.0, 3.35)), pytest.approx((3.35, 3.15)), pytest.approx((6.50, 2.725))]
    assert all(h[k].papel == "pilar" and h[k].cobrimento == 0.025 for k in ("P39-TER", "P39-COB1", "P39-COB2"))
    f = h["P39-fundacao"]
    assert f.papel == "fundacao" and f.origem[2] == pytest.approx(-0.45) and f.comprimento == pytest.approx(0.45)
    assert max(p[0] for p in f.contorno) == pytest.approx(0.45) and max(p[1] for p in f.contorno) == pytest.approx(0.37)


def test_emendas_lado_a_lado_sem_conflito_e_com_contato_declarado():
    # 05/12/2026: as barras de cima ao lado das esperas, encostadas (eixos a 10 mm = (φ10 + φ10)/2): contato de projeto
    _ls, _arm, doc = _doc()
    col = co.do_documento(doc)
    assert _acusados(col) == []
    pares = {tuple(sorted(i.split("#")[0] for i in c)) for c in col.contatos
             if all(i.split("#")[0] in ("N1", "N3", "N4") for i in c)}
    assert pares == {("N1", "N3"), ("N3", "N4")}
    b = {x.id: x for x in col.barras}
    for c in col.contatos:
        ids = sorted(c)
        if all(i.split("#")[0] in ("N1", "N3", "N4") for i in ids):
            (xa, ya, _), (xb, yb, _) = b[ids[0]].pontos[-1], b[ids[1]].pontos[0]
            assert math.hypot(xa - xb, ya - yb) == pytest.approx(0.010, abs=1e-9)


def test_o_detector_acusa_as_emendas_no_mesmo_eixo(monkeypatch):
    # sem o lado a lado (P.4e3d, D-388), as emendas no mesmo eixo como o desenho: C1 (o P.4f propõe o engarrafamento)
    monkeypatch.setattr(co, "EMENDA_LADO_A_LADO", False)
    _ls, _arm, doc = _doc()
    assert _acusados(co.do_documento(doc)) == sorted(
        [("C1", (f"N1#{k}", f"N3#{k}")) for k in range(1, 5)] + [("C1", (f"N3#{k}", f"N4#{k}")) for k in range(1, 5)])


def test_grampos_do_p2_a_mao():
    col = co.do_documento(_p2())
    b = {x.id: x for x in col.barras}
    est = sorted((x for x in b.values() if x.id.startswith("N1#")), key=lambda x: x.pontos[0][2])
    gr = [x for x in b.values() if x.id.startswith("N2#")]
    assert len(est) == 26 and len(gr) == 52
    assert [x.pontos[0][2] for x in est] == pytest.approx([0.0275 + 0.1498 * k for k in range(26)])
    zs = {round(x.pontos[0][2], 6) for x in est}
    for x in gr:
        (x0, y0, z0), (x1, y1, z1) = x.pontos
        assert (x0, x1) == pytest.approx((-0.1225, 0.1225)) and y0 == y1 and abs(y0) == pytest.approx(0.079167, abs=1e-6)
        assert z0 == z1 and round(z0 + 0.005, 6) in zs                 # deitado: por baixo do estribo
        camada = next(e for e in est if abs(e.pontos[0][2] - (z0 + 0.005)) < 1e-9)
        assert frozenset((x.id, camada.id)) in col.contatos
    assert len(col.contatos) == 52
    assert _acusados(col) == []


def test_secao_que_diminui_p6():
    col = co.do_documento(_p6())
    b = {x.id: x for x in col.barras}
    n4 = sorted((x.pontos[0][0], x.pontos[0][1], x.pontos[0][2], x.pontos[1][2]) for x in b.values()
                if x.id.startswith("N4#"))
    xc, yc = 0.09 - D, 0.215 - D
    assert [c for p in n4 for c in p] == pytest.approx(
        [c for p in [(-xc, -yc, 2.42, 6.80), (-xc, yc, 2.42, 6.80), (xc, -yc, 2.42, 6.80), (xc, yc, 2.42, 6.80)]
         for c in p])
    z1 = sorted(x.pontos[0][2] for x in b.values() if x.id.startswith("N1#"))
    assert len(z1) == 29 and z1[-8:] == pytest.approx([2.9725 - 0.092 * k for k in range(7, -1, -1)])
    assert z1[-8] < 2.42 and z1[-1] > 2.97 - 1e-9
    assert _acusados(col) == []


@pytest.mark.parametrize("s, pe, topo", [(0.12, None, None), (0.12, (0.40, 0.067), None), (0.15, None, (0.40, 0.05)),
                                         (0.20, (0.55, 0.092), (0.40, 0.08))])
def test_estribos_do_lance_nao_passam_do_espacamento(s, pe, topo):
    """Para cada altura de 1,2 a 4,2 m, a quantidade da armação (U.13a: ⌈ℓ0/s_e⌉ + 2 em cada adensamento de traspasse
    ℓ0, ⌈resto/s⌉ fora deles) cabe entre lo e hi sem passar de s entre camadas."""
    zonas = {k: (math.ceil(v[0] / v[1] - 1e-9) + 2, v[1]) if v else None for k, v in (("pe", pe), ("topo", topo))}
    for i in range(31):
        alto = 1.2 + 0.1 * i
        resto = alto - sum(v[0] for v in (pe, topo) if v)
        q = math.ceil(resto / s - 1e-9) + sum(z[0] for z in zonas.values() if z)
        z = co._estribos_do_lance(0.0275, alto - 0.0275, q, s, zonas["pe"], zonas["topo"])
        assert len(z) == q and z[0] == pytest.approx(0.0275) and z[-1] <= alto - 0.0275 + 1e-9
        assert max(b - a for a, b in zip(z, z[1:])) <= s + 1e-9


def _armar(ls, **kw):
    arm = ar.armar_pilar(ls, fck=25.0, cobrimento=0.025, prolongamento_topo=0.80,
                         embutimento_arranque=kw.pop("embutimento_arranque", None))
    return pdz.documento(kw.pop("nome", "PX"), ls, arm, nivel_base="FUN", cobrimento=0.025, **kw)


def test_grampos_nos_dois_sentidos_nao_se_cruzam():
    """60 × 60 com 4 × 4 φ12,5 (12 barras), estribo φ5 c/15, 3,00 + 0,80: as intermediárias em ±0,087917 nas quatro
    faces (0,26375/3·1, a 0,1758 > 20φt = 0,10 do canto) pedem 2 grampos em pé e 2 deitados por camada, todos de
    60 − 5 = 55 cm (uma posição). Em pé em x = ±0,079167, φt ACIMA do estribo; deitados em y = ±0,079167, φt ABAIXO:
    2φt = 10 mm entre os eixos que se cruzam, nada de C1. Com grampo em pé, a última camada desce φt: de 0,0275 a
    3,80 − 0,0275 − 0,005 = 3,7675, 26 camadas a 3,74/25 = 0,1496; o grampo em pé de cima fica com o topo a
    3,7725 + 0,0025 = 3,775 = 3,80 − c."""
    col = co.do_documento(_armar([ar.LanceArmacao("L1", 0.0, 3.00, 0.60, 0.60, 12, 12.5, 5.0, 0.15,
                                                  arranjo=(4, 4))]))
    est = sorted((x for x in col.barras if _anel(x)), key=lambda x: x.pontos[0][2])
    gr = [x for x in col.barras if x.papel == "estribo" and not _anel(x)]
    assert len(est) == 26 and len(gr) == 104
    assert [x.pontos[0][2] for x in est] == pytest.approx([0.0275 + 0.1496 * k for k in range(26)])
    em_pe = sorted((round(x.pontos[0][0], 6), round(x.pontos[0][2] - 0.005, 6)) for x in gr
                   if x.pontos[0][0] == x.pontos[1][0])
    deit = sorted((round(x.pontos[0][1], 6), round(x.pontos[0][2] + 0.005, 6)) for x in gr
                  if x.pontos[0][1] == x.pontos[1][1])
    zs = sorted(round(x.pontos[0][2], 6) for x in est)
    assert em_pe == sorted((v, z) for v in (-0.079167, 0.079167) for z in zs)
    assert deit == sorted((v, z) for v in (-0.079167, 0.079167) for z in zs)
    assert max(x.pontos[0][2] for x in gr) + 0.0025 == pytest.approx(3.775)
    assert _acusados(col) == []


def test_secao_que_diminui_com_grampos_acusa_as_esperas_nos_grampos():
    """A 30 × 60 e B 25 × 50, ambos 2 × 4 φ12,5, estribo φ5 c/15, lances centrados (D-388, hipótese 1). As esperas de
    B descem até 2,32 dentro de A. À mão:
    - C1 grampos de A (N2) × intermediárias de B (N6): os grampos deitados de A em y = ±(0,26375/3 − 0,00875) =
      ±0,079167; as intermediárias de B em y = ±(0,25 − 0,03625)/3 = ±0,071250: 7,9 mm entre os eixos, menos que
      (12,5 + 5)/2 = 8,75 mm;
    - C2 intermediárias de A (N5, em (±0,11375; ±0,087917)) × as de B (N6, em (±0,08875; ±0,07125)): eixos a
      √(0,025² + 0,016667²) = 30,0 mm, livre 30,0 − 12,5 = 17,5 mm < 1,2 · 19 = 22,8 mm (18.3.2.2).
    São conflitos reais do detalhe com os lances centrados, registrados na D-388."""
    col = co.do_documento(_armar([ar.LanceArmacao("A", 0.0, 3.00, 0.30, 0.60, 8, 12.5, 5.0, 0.15, arranjo=(2, 4)),
                                  ar.LanceArmacao("B", 3.00, 6.00, 0.25, 0.50, 8, 12.5, 5.0, 0.15, arranjo=(2, 4))]))
    occ = [o for o in oc.verificar(col.barras, col.hospedeiros, col.contatos) if o.severidade != "leve"]
    assert {(o.classe, tuple(sorted({i.split("#")[0] for i in o.ids}))) for o in occ} == {
        ("C1", ("N2", "N6")), ("C2", ("N5", "N6"))}
    assert all(o.distancia == pytest.approx(0.0079167, abs=5e-5) for o in occ if o.classe == "C1")
    assert all(o.distancia == pytest.approx(0.0175, abs=1e-4) for o in occ if o.classe == "C2")


def test_aco_do_estribo_por_lance_e_quatro_lances_com_reducao():
    """Estribo CA-50 φ6,3 no 1º lance e CA-60 φ5 nos outros; 4 lances com a seção diminuindo no 3º: o 2º lance tem o
    adensamento no pé (emenda com o 1º) e no topo (esperas do 3º). Quantidades por lance iguais às da armação."""
    ls = [ar.LanceArmacao("A", 0.0, 3.0, 0.30, 0.60, 4, 10.0, 6.3, 0.12, aco_estribo="CA-50"),
          ar.LanceArmacao("B", 3.0, 6.0, 0.30, 0.60, 4, 10.0, 5.0, 0.12),
          ar.LanceArmacao("C", 6.0, 9.0, 0.25, 0.50, 4, 10.0, 5.0, 0.12),
          ar.LanceArmacao("D", 9.0, 12.0, 0.25, 0.50, 4, 10.0, 5.0, 0.12)]
    doc = _armar(ls, embutimento_arranque=0.35)
    col = co.do_documento(doc)
    arm = pdz.de_dados(doc.aplicacao["dados"])["armacao"]
    est = [x for x in col.barras if _anel(x)]
    for la in ls:
        q = sum(p.quantidades[p.lances.index(la.nivel)] for p in arm.posicoes
                if p.tipo == "estribo" and la.nivel in p.lances)
        dentro = [x for x in est if la.cota_base < x.pontos[0][2] < la.cota_topo + 0.80 * (la.nivel == "D")]
        assert len(dentro) == q, la.nivel
        assert {(x.bitola, x.aco) for x in dentro} == ({(6.3, "50A")} if la.nivel == "A" else {(5.0, "60A")})
    zb = sorted(x.pontos[0][2] for x in est if 3.0 < x.pontos[0][2] < 6.0)
    assert max(b - a for a, b in zip(zb, zb[1:])) <= 0.12 + 1e-9


def test_documento_gravado_e_reaberto_monta_a_mesma_colocacao(tmp_path):
    from estructo.desenho import documento as dd
    _ls, _arm, doc = _doc()
    dd.gravar(doc, tmp_path / "p39.json")
    a, b = co.do_documento(doc), co.do_documento(dd.ler(tmp_path / "p39.json"))
    assert [(x.id, x.pontos) for x in a.barras] == [(x.id, x.pontos) for x in b.barras]


def test_arranjo_do_desenho_diferente_do_da_armacao_e_recusado():
    ls = [ar.LanceArmacao("L1", 0.0, 3.00, 0.60, 0.60, 12, 12.5, 5.0, 0.15, arranjo=(4, 4))]
    doc = _armar(ls)
    doc.aplicacao["dados"]["arranjos"] = [[3, 5]]
    with pytest.raises(ValueError, match="arranjo do desenho"):
        co.do_documento(doc)


def test_secao_que_aumenta_com_piso_ficticio():
    """A 25 × 50 e B 30 × 60 (U.13e3a): as barras de B nascem no nível 3,00, fora da seção de A (canto em
    (±0,114268; ±0,264268), fora de ±0,125 × ±0,25). Sem o piso do nível o pé delas ficaria com cobrimento zero na face
    de baixo de B; com o piso fictício (seção de B, 10 cm abaixo do nível, D-388) não há conflito grave. As barras de A
    (canto em (±0,089268; ±0,214268)) sobem dentro de B."""
    col = co.do_documento(_armar([ar.LanceArmacao("A", 0.0, 3.00, 0.25, 0.50, 4, 10.0, 5.0, 0.12),
                                  ar.LanceArmacao("B", 3.00, 6.00, 0.30, 0.60, 4, 10.0, 5.0, 0.12)],
                                 embutimento_arranque=0.35))
    piso = next(h for h in col.hospedeiros if h.id == "PX-piso-B")
    assert piso.origem[2] == pytest.approx(2.90) and piso.comprimento == pytest.approx(0.10)
    assert max(p[0] for p in piso.contorno) == pytest.approx(0.15) and max(p[1] for p in piso.contorno) == pytest.approx(0.30)
    assert _acusados(col) == []


def _engarrafado(n, phi, arranjo=None, **kw):
    ls = [ar.LanceArmacao("L1", 0.0, 3.00, 0.30, 0.60, n, phi, 5.0, 0.15 if arranjo else 0.12, arranjo=arranjo),
          ar.LanceArmacao("L2", 3.00, 6.00, 0.25, 0.55, n, phi, 5.0, 0.15 if arranjo else 0.12, arranjo=arranjo)]
    arm = ar.armar_pilar(ls, fck=25.0, cobrimento=0.025, prolongamento_topo=0.80, engarrafamento_inclinacao=1 / 6,
                         embutimento_arranque=kw.get("embutimento_arranque"))
    return arm, pdz.documento("P7", ls, arm, nivel_base="FUN", cobrimento=0.025, **kw)


def _graves(col):
    return [o for o in oc.verificar(col.barras, col.hospedeiros, col.contatos) if o.severidade != "leve"]


def _rtg(r_mm, desvio, lv):
    """r · tg(θ/2) com θ = atan(desvio/Lv): quanto o trecho inclinado desce para a dobra de cima (arco de raio r no
    eixo) terminar reta no nível (D-388, como o P.4f, D-389)."""
    return r_mm / 1000.0 * math.tan(math.atan2(desvio, lv) / 2.0)


def _dobrada(col, x, y):
    return next(b for b in col.barras if b.papel == "longitudinal" and len(b.pontos) >= 4
                and abs(b.pontos[-4 if len(b.pontos) == 5 else 0][0] - x) < 1e-6
                and abs(b.pontos[-4 if len(b.pontos) == 5 else 0][1] - y) < 1e-6)


def test_engarrafamento_da_armacao_em_3d():
    """U.13e3b na armação (L1 30 × 60, L2 25 × 55, 4 φ10, arranque de 35 cm, inclinação 1:6), com o encosto dentro
    do estribo de cima (U.13e3b2d, D-312): A = B = 5 cm, (φ1 + φ2)/2 = 1,0 cm, desvio √((5 + 1)² + 5²) = 7,81 cm e
    Lv = ⌈7,81 · 6⌉ = 47 cm (oráculo da armação, frente Pilares). No 3D, com os lances centrados (D-388):
    - a de cima, φ10 assentada em L2: (0,125 − 0,035 − δ; 0,275 − 0,035 − δ) = (0,089268; 0,239268);
    - o canto de L1 (0,114268; 0,264268) anda 0,025 nas duas direções; passa da de cima em x (empate: a face de A é a
      de x), por dentro do estribo, a 10 mm: (0,079268; 0,239268);
    - percurso √(0,035² + 0,025²) = 0,043012 em Lv = 0,47: θ = atan(0,043012/0,47) = 5,229°; raio da dobra no eixo da
      φ10 CA-50, pino 5φ (9.4.2.3): r = 25 + 5 = 30 mm; r · tg(θ/2) = 1,370 mm. A barra sobe até 3,00 − 0,47 − 0,00137
      = 2,52863, dobra até o alvo em 3,00 − 0,00137 = 2,99863 (reta no nível, onde a de cima começa) e segue até −0,35 +
      (396 − 20)/100 = 3,41 menos o que a dobra consome com o desvio da armação, √(0,47² + 0,0781²) − 0,47 = 0,006445:
      3,403555 (como o desenho).
    A emenda encostada é contato declarado. Nenhum grave."""
    arm, doc = _engarrafado(4, 10.0, embutimento_arranque=0.35)
    assert [(g.desvio_cm, g.altura_cm) for g in arm.engarrafamentos] == [(7.81, 47)]
    col = co.do_documento(doc)
    n1 = next(b for b in col.barras if b.id.startswith("N1#") and b.pontos[1][0] > 0 and b.pontos[1][1] > 0)
    esperado = [(0.114268 + 0.141421, 0.264268 + 0.141421, -0.35), (0.114268, 0.264268, -0.35),
                (0.114268, 0.264268, 2.528630), (0.079268, 0.239268, 2.998630), (0.079268, 0.239268, 3.403555)]
    assert [c for p in n1.pontos for c in p] == pytest.approx([c for p in esperado for c in p], abs=2e-6)
    assert _graves(col) == []


def test_estribos_a_mais_na_dobra_do_engarrafamento():
    """8 φ12,5 (2 × 4), estribo φ5 c/15, L1 30 × 60 → L2 25 × 55, inclinação 1:6, encosto do U.13e3b2d.

    Desvio e altura (à mão): A = B = 5, (φ1 + φ2)/2 = 1,25: e = √(6,25² + 5²) = 8,00 cm, Lv = ⌈8,004 · 6⌉ = 49 cm.
    Quantidade (ACI 318-19 10.7.4, mesma regra da armação): F = π · 0,625² · 50/1,15 = 53,36 kN por barra; desvio na
    direção A + 1,25 = 6,25 cm no inclinado √(49² + 8,004²) = 49,65 cm; H = 1,5 · 8 · 53,36 · 6,25/49,65 = 80,6 kN;
    um estribo φ5 CA-60 de 2 ramos, 2 · 0,196 · 43,5 = 17,1 kN → ⌈80,6/17,1⌉ = 5, menos os ⌊30/15⌋ = 2 da faixa = 3.

    Cotas (à mão): sem os extras, 20 camadas em 0,0275 + 0,15k (k = 0…19). A dobra fica em 3,00 − 0,49 = 2,51; a faixa
    2,36–2,66 tem 2,4275 (k = 16) e 2,5775 (k = 17); as vizinhas de fora são 2,2775 e 2,7275. As 2 + 3 = 5 camadas se
    repartem por igual em 6 vãos de (2,7275 − 2,2775)/6 = 0,075: 2,3525; 2,4275; 2,5025; 2,5775; 2,6525."""
    arm, doc = _engarrafado(8, 12.5, arranjo=(2, 4))
    assert [(g.desvio_cm, g.altura_cm, g.estribos_extra) for g in arm.engarrafamentos] == [(8.0, 49, 3)]
    col = co.do_documento(doc)
    zs = sorted(b.pontos[0][2] for b in col.barras if _anel(b) and b.elemento == "P7-L1")
    fora = [0.0275 + 0.15 * k for k in range(20) if not 2.36 <= 0.0275 + 0.15 * k <= 2.66]
    esperado = sorted(fora + [2.3525, 2.4275, 2.5025, 2.5775, 2.6525])
    assert len(esperado) == 23
    assert zs == pytest.approx(esperado, abs=1e-9)
    assert _graves(col) == []


def _engarrafado_livre(l1, l2):
    ls = [l1, l2]
    arm = ar.armar_pilar(ls, fck=25.0, cobrimento=0.025, prolongamento_topo=0.80, engarrafamento_inclinacao=1 / 6)
    return arm, co.do_documento(pdz.documento("P7", ls, arm, nivel_base="FUN", cobrimento=0.025))


def _ponto(col, prefixo, x, y, z):
    return next(b for b in col.barras if b.id.startswith(prefixo) and any(
        abs(p[0] - x) < 1e-6 and abs(p[1] - y) < 1e-6 and abs(p[2] - z) < 1e-6 for p in b.pontos))


def test_engarrafamento_com_arranjos_diferentes():
    """L1 30 × 60 com 8 φ12,5 (2 × 4) → L2 25 × 55 com 6 φ12,5 (2 × 3), estribo φ5, encosto do U.13e3b2d (e = 8,0,
    Lv = 49). À mão, cada barra de baixo encosta na de cima mais próxima, a 12,5 mm entre eixos, dentro do estribo:
    - canto de L1 (0,113384; 0,263384) → canto de L2 (0,088384; 0,238384): anda 0,025 nas duas (empate: face de x),
      passa dele em x: (0,075884; 0,238384);
    - intermediária de L1 (−0,11375; −0,087917): a mais próxima de cima é a do meio da face x = −0,08875, (−0,08875; 0),
      a 0,0914 (o canto fica a 0,1526); termina ao lado dela ao longo da face, do lado de onde vem: (−0,08875; −0,0125).
      As duas intermediárias da face encostam na mesma barra de cima, por lados opostos (regra da frente Pilares).
    Conflitos que sobram, todos da armação e registrados na D-388: as duas intermediárias que convergem ficam a 25 mm
    entre eixos (C2, livre 12,5 < 22,8); elas passam pelos grampos de L2 que seguram a barra do meio e pelos grampos de
    L1 na rampa (C1; os da rampa são o U.13e3b2c). As emendas encostadas não acusam."""
    arm, col = _engarrafado_livre(ar.LanceArmacao("L1", 0.0, 3.00, 0.30, 0.60, 8, 12.5, 5.0, 0.15, arranjo=(2, 4)),
                                  ar.LanceArmacao("L2", 3.00, 6.00, 0.25, 0.55, 6, 12.5, 5.0, 0.15, arranjo=(2, 3)))
    assert [(g.desvio_cm, g.altura_cm) for g in arm.engarrafamentos] == [(8.0, 49)]
    for sx in (-1, 1):
        for sy in (-1, 1):
            b = _dobrada(col, sx * 0.113384, sy * 0.263384)
            t = _rtg(37.5, math.hypot(0.0375, 0.025), 0.49)          # φ12,5: pino 5φ → r = 31,25 + 6,25
            assert b.pontos[2] == pytest.approx((sx * 0.075884, sy * 0.238384, 3.00 - t), abs=1e-6)
            b = _dobrada(col, sx * 0.11375, sy * 0.087917)
            t = _rtg(37.5, math.hypot(0.025, 0.075417), 0.49)
            assert b.pontos[2] == pytest.approx((sx * 0.08875, sy * 0.0125, 3.00 - t), abs=1e-6)
    por_id = {b.id: b for b in col.barras}
    for o in _graves(col):
        a, b = (por_id[i] for i in o.ids)
        inter = [x for x in (a, b) if x.papel == "longitudinal" and abs(abs(x.pontos[0][1]) - 0.087917) < 1e-6]
        assert inter, o                                                   # sempre uma intermediária de L1
        if o.classe == "C2":
            assert len(inter) == 2
        else:
            assert o.classe == "C1" and any(x.papel == "estribo" and not _anel(x) for x in (a, b)), o   # grampo


def test_engarrafamento_com_bitolas_diferentes():
    """L1 30 × 60 com 4 φ16 → L2 25 × 55 com 4 φ10, estribo φ5. À mão: A = B = 5, (16 + 10)/20 = 1,3 cm, δ = (16 −
    10)/20 = 0,3 cm: e = √(6,3² + 5,3²) = 8,23 cm, Lv = ⌈49,4⌉ = 50. O canto de L1 não assenta (pino 15 mm < 16):
    (0,112; 0,262). A φ10 de L2 fica em (0,089268; 0,239268); a dobrada passa dela em x a 13 mm e fica 3 mm para dentro
    em y: (0,076268; 0,236268). Nenhum grave."""
    arm, col = _engarrafado_livre(ar.LanceArmacao("L1", 0.0, 3.00, 0.30, 0.60, 4, 16.0, 5.0, 0.15),
                                  ar.LanceArmacao("L2", 3.00, 6.00, 0.25, 0.55, 4, 10.0, 5.0, 0.12))
    assert [(g.desvio_cm, g.altura_cm) for g in arm.engarrafamentos] == [(8.23, 50)]
    for sx in (-1, 1):
        for sy in (-1, 1):
            b = _dobrada(col, sx * 0.112, sy * 0.262)
            assert b.bitola == 16.0
            t = _rtg(48.0, math.hypot(0.035732, 0.025732), 0.50)      # φ16: pino 5φ = 80 → r = 40 + 8
            assert b.pontos[2] == pytest.approx((sx * 0.076268, sy * 0.236268, 3.00 - t), abs=1e-6)
    assert _graves(col) == []


def test_pilar_circular_em_3d(monkeypatch):
    """U.13e3c1 (#506) no 3D: D = 40 cm, 6 φ12,5, estribo φ5 c/15, c = 2,5 cm, arranque com 35 cm de embutimento.
    À mão:
    - barras no círculo de raio 0,20 − 0,025 − 0,005 − 0,00625 = 0,16375, a primeira em +x, de 60° em 60°
      (como o desenho `_secao_circular`); o gancho do arranque sai na radial, para fora;
    - o estribo é um polígono de 48 lados (8 por vão entre barras) circunscrito ao círculo do eixo do estribo,
      raio 0,20 − 0,0275 = 0,1725, com cada barra no meio de um lado: a distância barra–estribo é 0,1725 − 0,16375 =
      0,00875 = (5 + 12,5)/2000 (encostados), e os vértices a 0,1725/cos 3,75° = 0,1725/0,997859 = 0,172870;
    - o concreto é o polígono de 48 lados com os mesmos ângulos, circunscrito ao círculo de 0,20: lados paralelos aos do
      estribo, a 0,20 − 0,1725 = 0,0275 = c + φt/2 (o cobrimento certo em toda a volta);
    - sem grampos (D-314). Emenda lado a lado (05/12/2026): as barras de L2 giram no mesmo círculo a corda
      (12,5 + 12,5)/2 = 12,5 mm: 2 · asen(0,0125/(2 · 0,16375)) = 4,3748°, de 4,3748° em 60°; nenhum grave. No mesmo
      eixo (`EMENDA_LADO_A_LADO` falso): as 6 emendas N1 × N3 acusam, e o engarrafamento do P.4f resolve as 6."""
    ls = [ar.LanceArmacao("L1", 0.0, 3.00, 0.40, 0.40, 6, 12.5, 5.0, 0.15, forma="circular"),
          ar.LanceArmacao("L2", 3.00, 6.00, 0.40, 0.40, 6, 12.5, 5.0, 0.15, forma="circular")]
    col = co.do_documento(_armar(ls, embutimento_arranque=0.35, nome="P7"))
    r = 0.16375
    for la in ("L1", "L2"):
        longs = [b for b in col.barras if b.papel == "longitudinal" and b.elemento == f"P7-{la}"]
        assert len(longs) == 6
        planos = sorted((math.degrees(math.atan2(y, x)) % 360, math.hypot(x, y))
                        for x, y, _z in (b.pontos[1] if la == "L1" else b.pontos[0] for b in longs))
        giro = 0.0 if la == "L1" else math.degrees(2.0 * math.asin(0.0125 / (2.0 * r)))
        assert giro == pytest.approx(4.3748, abs=1e-4) or la == "L1"
        assert [a for a, _ in planos] == pytest.approx([giro + 60 * k for k in range(6)], abs=1e-6)
        assert all(d == pytest.approx(r, abs=1e-9) for _a, d in planos)
    arr = next(b for b in col.barras if b.elemento == "P7-L1" and b.papel == "longitudinal"
               and b.pontos[1][0] == pytest.approx(r))
    assert arr.pontos[0][:2] == pytest.approx((r + 0.20, 0.0), abs=1e-9)             # gancho de 20 cm na radial
    est = [b for b in col.barras if _anel(b)]
    assert not any(b.papel == "estribo" and not _anel(b) for b in col.barras)       # sem grampos
    e = est[0]
    assert len(e.pontos) == 48
    raios = {round(math.hypot(x, y), 6) for x, y, _z in e.pontos}
    assert raios == {0.17287}
    angulos = sorted(math.degrees(math.atan2(y, x)) % 360 for x, y, _z in e.pontos)
    assert angulos[0] == pytest.approx(3.75)
    h = next(h for h in col.hospedeiros if h.id == "P7-L1")
    assert len(h.contorno) == 48
    assert {round(math.hypot(*p), 6) for p in h.contorno} == {round(0.20 / math.cos(math.radians(3.75)), 6)}
    assert _acusados(col) == []                              # lado a lado: sem conflito
    monkeypatch.setattr(co, "EMENDA_LADO_A_LADO", False)
    col = co.do_documento(_armar(ls, embutimento_arranque=0.35, nome="P7"))
    acus = _acusados(col)                                    # as 6 emendas no mesmo eixo, como no retangular
    assert len(acus) == 6 and {(c, tuple(x.split("#")[0] for x in ids)) for c, ids in acus} == {("C1", ("N1", "N3"))}
    s = pr.SessaoColisao(list(col.barras), list(col.hospedeiros), tuple(col.contatos))
    pend = s.pendentes()
    assert sum(p.codigo == "engarrafar" for _i, p in pend) == 6                        # P.4f resolve na radial
    s.aceitar([k for k, (_i, p) in enumerate(pend) if p.codigo == "engarrafar"])
    assert [o for o in oc.verificar(s.barras, s.hospedeiros, s.contatos) if o.severidade != "leve"] == []


def test_engarrafamento_circular():
    """D 45 → D 40, 8 φ12,5, estribo φ5 (c = 2,5 cm), inclinação 1:6, encosto do U.13e3b2d. Armação (à mão, pior caso
    por tangência): ΔD = 5, r = 16,375, (φ1 + φ2)/2 = 1,25: e = √(25 + 1,25² · (1 + 5/16,375)) = √27,04 = 5,20 cm,
    Lv = ⌈31,2⌉ = 32. No 3D (centrados): as barras de L1 no raio 0,225 − 0,03625 = 0,18875, de 45° em 45° a partir de
    +x; a de cima no raio 0,16375, no mesmo ângulo; a dobrada fica no círculo das de cima, à corda 12,5 mm dela:
    ângulo 2 · asin(0,0125/(2 · 0,16375)) = 4,3748° → para a de 0°: (0,163273; 0,012491). Nenhum grave. Com quantidades
    diferentes (8 → 6) cada uma encosta na de cima mais próxima."""
    ls = [ar.LanceArmacao("L1", 0.0, 3.00, 0.45, 0.45, 8, 12.5, 5.0, 0.15, forma="circular"),
          ar.LanceArmacao("L2", 3.00, 6.00, 0.40, 0.40, 8, 12.5, 5.0, 0.15, forma="circular")]
    arm, col = _engarrafado_livre(*ls)
    assert [(g.desvio_cm, g.altura_cm) for g in arm.engarrafamentos] == [(5.2, 32)]
    baixo = [b for b in col.barras if b.papel == "longitudinal" and b.elemento == "P7-L1"]
    assert len(baixo) == 8
    da = math.radians(4.374786)
    for b in baixo:
        (x0, y0, _), (x1, y1, _z1), (x2, y2, _z2) = b.pontos[0], b.pontos[1], b.pontos[2]
        a0 = math.atan2(y0, x0)
        assert math.hypot(x0, y0) == pytest.approx(0.18875, abs=1e-9)
        assert (x2, y2) == pytest.approx((0.16375 * math.cos(a0 + da), 0.16375 * math.sin(a0 + da)), abs=1e-6)
        t = _rtg(37.5, math.hypot(0.18875 - 0.16375 * math.cos(da), 0.16375 * math.sin(da)), 0.32)
        assert (x1, y1, _z1, _z2) == pytest.approx((x0, y0, 3.00 - 0.32 - t, 3.00 - t), abs=1e-6)
    n0 = next(b for b in baixo if abs(b.pontos[0][1]) < 1e-9 and b.pontos[0][0] > 0)
    assert n0.pontos[2][:2] == pytest.approx((0.163273, 0.012491), abs=1e-6)
    assert _graves(col) == []
    _arm6, col6 = _engarrafado_livre(ls[0], ar.LanceArmacao("L2", 3.00, 6.00, 0.40, 0.40, 6, 12.5, 5.0, 0.15,
                                                            forma="circular"))
    assert sum(b.papel == "longitudinal" and b.elemento == "P7-L1" for b in col6.barras) == 8


def test_circular_com_arranjo_informado_ignora_grampos():
    """O circular não tem grampos (D-314) mesmo com `arranjo` no lance: o 3D ignora o arranjo, como a armação."""
    ls = [ar.LanceArmacao("L1", 0.0, 3.00, 0.60, 0.60, 8, 12.5, 5.0, 0.15, forma="circular", arranjo=(3, 3)),
          ar.LanceArmacao("L2", 3.00, 6.00, 0.60, 0.60, 8, 12.5, 5.0, 0.15, forma="circular", arranjo=(3, 3))]
    col = co.do_documento(_armar(ls))
    assert not any(b.papel == "estribo" and not _anel(b) for b in col.barras)
    assert sum(b.papel == "longitudinal" for b in col.barras) == 16


def test_bitola_de_canto_em_3d(monkeypatch):
    """U.13e3d no 3D: 30 × 60, 4 φ20 nos cantos e 4 φ16 (2 × 4), estribo φ5, c = 2,5 cm, dois lances iguais e
    arranque de 35 cm. À mão:
    - cantos φ20 a c + φt + φ/2 = 0,025 + 0,005 + 0,010 = 0,040 das faces: (±0,11; ±0,26); sem assentar (pino do
      estribo 3 · 5 = 15 mm < 20);
    - intermediárias φ16 nas faces paralelas a y (ny = 4), a 0,025 + 0,005 + 0,008 = 0,038 da face: x = ±(0,15 − 0,038) = ±0,112 e
      y = ±0,26/3 = ±0,086667 (igualmente espaçadas entre os eixos dos cantos);
    - cada barra na posição da sua bitola: arranque N1 (φ20) e N2 (φ16), L2 N5 (φ20) e N6 (φ16);
    - sem redução de seção: emendas lado a lado (05/12/2026), contato declarado só entre barras da mesma bitola
      (N1 × N5 e N2 × N6) e nenhum grave; no mesmo eixo (`EMENDA_LADO_A_LADO` falso) acusam C1, como o P39."""
    def lance(nome, z0):
        return ar.LanceArmacao(nome, z0, z0 + 3.00, 0.30, 0.60, 8, 16.0, 5.0, 0.12, arranjo=(2, 4),
                               bitola_canto_mm=20.0)

    col = co.do_documento(_armar([lance("L1", 0.0), lance("L2", 3.0)], embutimento_arranque=0.35, nome="P8"))
    longs = [b for b in col.barras if b.papel == "longitudinal"]
    xy = sorted((b.marca, b.bitola, round(b.pontos[1][0], 6), round(b.pontos[1][1], 6)) for b in longs
                if b.marca in (1, 2))
    esperado = sorted([(1, 20.0, sx * 0.11, sy * 0.26) for sx in (-1, 1) for sy in (-1, 1)]
                      + [(2, 16.0, sx * 0.112, sy * 0.086667) for sx in (-1, 1) for sy in (-1, 1)])
    assert [(m, f) for m, f, *_ in xy] == [(m, f) for m, f, *_ in esperado]
    assert [c for *_, x, y in xy for c in (x, y)] == pytest.approx([c for *_, x, y in esperado for c in (x, y)],
                                                                    abs=1e-6)
    assert sorted((b.marca, b.bitola) for b in longs if b.marca in (5, 6)) == [(5, 20.0)] * 4 + [(6, 16.0)] * 4
    n1 = next(b for b in longs if b.marca == 1 and b.pontos[1][0] > 0 and b.pontos[1][1] > 0)
    assert n1.pontos[0][:2] == pytest.approx((0.11 + 0.20 / math.sqrt(2.0), 0.26 + 0.20 / math.sqrt(2.0)), abs=1e-6)
    assert _acusados(col) == []
    em = {tuple(sorted(i.split("#")[0] for i in c)) for c in col.contatos
          if all(i.split("#")[0] in ("N1", "N2", "N5", "N6") for i in c)}
    assert em == {("N1", "N5"), ("N2", "N6")}
    monkeypatch.setattr(co, "EMENDA_LADO_A_LADO", False)
    col = co.do_documento(_armar([lance("L1", 0.0), lance("L2", 3.0)], embutimento_arranque=0.35, nome="P8"))
    pares = {tuple(sorted(i.split("#")[0] for i in ids)) for c, ids in _acusados(col) if c == "C1"}
    assert pares == {("N1", "N5"), ("N2", "N6")} and len(_acusados(col)) == 8


def test_engarrafamento_com_bitola_de_canto():
    """U.13e3d com engarrafamento, L1 30 × 60 → L2 25 × 55, 2 × 4, intermediárias φ16, estribo φ5. À mão, para o canto:
    - misto → misto (cantos φ20 nos dois): canto de L1 (0,11; 0,26), de L2 (0,125 − 0,04; 0,275 − 0,04) =
      (0,085; 0,235); passa dele em x a (20 + 20)/2 = 20 mm: (0,065; 0,235);
    - misto → simples (φ20 → φ16): canto de L2 φ16 (0,125 − 0,038; 0,275 − 0,038) = (0,087; 0,237); passa em x a
      18 mm e fica δ = (20 − 16)/2 = 2 mm para dentro em y: (0,069; 0,235).
    Nos dois, nenhum grave (as intermediárias φ16 também encostam, cada uma com o seu par)."""
    def par(c1, c2):
        return _engarrafado_livre(
            ar.LanceArmacao("L1", 0.0, 3.00, 0.30, 0.60, 8, 16.0, 5.0, 0.12, arranjo=(2, 4), bitola_canto_mm=c1),
            ar.LanceArmacao("L2", 3.00, 6.00, 0.25, 0.55, 8, 16.0, 5.0, 0.12, arranjo=(2, 4), bitola_canto_mm=c2))
    for c2, alvo in ((20.0, (0.065, 0.235)), (None, (0.069, 0.235))):
        _arm, col = par(20.0, c2)
        b = _dobrada(col, 0.11, 0.26)
        assert b.bitola == 20.0 and b.pontos[2][:2] == pytest.approx(alvo, abs=1e-6)
        assert _graves(col) == []


def test_grampos_seguem_as_barras_na_rampa():
    """U.13e3b2c: 8 φ12,5 (2 × 4), estribo φ5 c/15, L1 30 × 60 → L2 25 × 55 (e = 8,0, Lv = 49; 7 camadas na rampa pela
    armação). À mão, para a intermediária (−0,11375; −0,087917) de L1:
    - fim ao lado da de cima ao longo da face: (−0,08875; −0,092083) (anda 0,025 em x e −0,0041667 em y);
    - r · tg(θ/2) = 0,0375 · tg(atan(√(0,025² + 0,0041667²)/0,49)/2) = 0,000969; rampa de 3,00 − 0,49 − 0,000969 =
      2,509031 a 2,999031;
    - o grampo deitado da camada 2,6525 fica φt abaixo, em 2,6475: s = (2,6475 − 2,509031)/0,49 = 0,282590; a barra
      está em y = −0,087917 − 0,0041667 · 0,282590 = −0,089094; inclinação dy/dz = −0,0041667/0,49 = −0,0085034; o
      grampo fica do lado de dentro a (12,5 + 5)/2000 · √(1 + 0,0085034²) = 0,0087503 da barra em y: −0,080344, para
      a distância entre os eixos (perpendicular à barra inclinada) ser 8,75 mm;
    - abaixo da rampa (camada 2,5025, grampo em 2,4975) ele fica onde sempre esteve: −0,087917 + 0,00875 = −0,079167.
    As camadas com grampo andado (cotas 2,5775; 2,6525; 2,7275; 2,8775) são 4, não mais que as 7 da armação."""
    arm, doc = _engarrafado(8, 12.5, arranjo=(2, 4))
    assert arm.engarrafamentos[0].camadas_na_rampa == 7
    col = co.do_documento(doc)
    deit = [b for b in col.barras if b.elemento == "P7-L1" and b.papel == "estribo" and not _anel(b)
            and b.pontos[0][1] < 0 and abs(b.pontos[0][1]) < 0.15]
    em = {round(b.pontos[0][2], 4): b.pontos[0][1] for b in deit}
    assert em[2.6475] == pytest.approx(-0.080344, abs=1e-6)
    assert em[2.4975] == pytest.approx(-0.079167, abs=1e-6)
    andadas = {z for z, y in em.items() if abs(y + 0.079167) > 1e-6}
    assert andadas == {2.5725, 2.6475, 2.7225, 2.8725}
    assert len(andadas) <= arm.engarrafamentos[0].camadas_na_rampa
    assert _graves(col) == []


def _dados(ls, arm):
    return pdz.dados_da_aplicacao("P2", ls, arm, [la.arranjo for la in ls], nivel_base="FUN", cobrimento=0.025,
                                  aco="CA-50", aco_estribo="CA-60", embutimento_arranque=0.35)


def test_estribos_dentro_da_fundacao_ficam_abaixo_do_nivel():
    """D-420 no 3D (Eng. Rodrigo, 24/11/2026: o 3D de 8 pilares do edifício-modelo não abria). O P2 de cima com
    arranque de 35 cm de embutimento e os estribos dentro da fundação: ⌊35/15⌋ = 2, somados na quantidade do lance
    (26 + 2 = 28) e não nos grampos (52). O documento grava os 2; no 3D ficam abaixo do nível da base, no passo do
    lance, a partir da 1ª camada: 0,0275 − 0,15 = −0,1225 e −0,2725 (acima do pé do arranque, −0,35); as 26 do lance
    como antes, de 0,0275 a cada 0,1498, e os grampos só nelas."""
    ls = [ar.LanceArmacao("L1", 0.0, 3.00, 0.30, 0.60, 8, 12.5, 5.0, 0.15, arranjo=(2, 4))]
    arm = ar.armar_pilar(ls, fck=25.0, cobrimento=0.025, prolongamento_topo=0.80, embutimento_arranque=0.35,
                         estribos_fundacao=True)
    assert arm.estribos_fundacao == 2
    assert [p.quantidades[0] for p in arm.posicoes if p.tipo in ("estribo", "grampo")] == [28, 52]
    dados = json.loads(json.dumps(_dados(ls, arm)))               # como o documento do modelo grava (pilar_detalhe)
    assert pdz.de_dados(dados)["armacao"].estribos_fundacao == 2
    barras = co.barras_pilar(pdz.de_dados(dados))[0]
    marca = next(p.numero for p in arm.posicoes if p.tipo == "estribo")
    est = sorted((x for x in barras if x.marca == marca and _anel(x)), key=lambda x: x.pontos[0][2])
    gr = [x for x in barras if x.papel == "estribo" and not _anel(x)]
    assert [x.pontos[0][2] for x in est[:3]] == pytest.approx([-0.2725, -0.1225, 0.0275])
    assert [x.pontos[0][2] for x in est[2:]] == pytest.approx([0.0275 + 0.1498 * k for k in range(26)])
    assert len(gr) == 52 and min(x.pontos[0][2] for x in gr) > 0.0


def test_documento_antigo_sem_estribos_da_fundacao_refaz_a_conta():
    """Documento gravado antes de 24/11/2026 (sem a chave): com arranque, ⌊embutimento/s⌋ como o modelo faz."""
    ls = [ar.LanceArmacao("L1", 0.0, 3.00, 0.30, 0.60, 8, 12.5, 5.0, 0.15, arranjo=(2, 4))]
    arm = ar.armar_pilar(ls, fck=25.0, cobrimento=0.025, prolongamento_topo=0.80, embutimento_arranque=0.35,
                         estribos_fundacao=True)
    dados = json.loads(json.dumps(_dados(ls, arm)))
    del dados["armacao"]["estribos_fundacao"]
    assert pdz.de_dados(dados)["armacao"].estribos_fundacao == 2
