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
- conflitos: as emendas no mesmo eixo, como o desenho (N1 × N3 e N3 × N4, 4 cada, C1); o resto só C3 leve (o
  envolvente do estribo encostado no cobrimento nominal).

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
from estructo.pilares import armacao as ar
from test_pilar_desenho import _doc

D = 0.0075 - 0.0025 / math.sqrt(2.0) - 0.005          # δ do canto na dobra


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
    b = {x.id: x for x in co.do_documento(doc).barras}
    xc, yc, g = 0.115 - D, 0.035 - D, 0.20 / math.sqrt(2.0)
    n1 = next(x for x in b.values() if x.id.startswith("N1#") and x.pontos[1][0] > 0 and x.pontos[1][1] > 0)
    assert [c for p in n1.pontos for c in p] == pytest.approx([xc + g, yc + g, -0.35, xc, yc, -0.35, xc, yc, 3.75])
    n3 = sorted((x.pontos[0][0], x.pontos[0][1], x.pontos[0][2], x.pontos[1][2]) for x in b.values()
                if x.id.startswith("N3#"))
    assert [c for p in n3 for c in p] == pytest.approx(
        [c for p in [(-xc, -yc, 3.35, 6.90), (-xc, yc, 3.35, 6.90), (xc, -yc, 3.35, 6.90), (xc, yc, 3.35, 6.90)]
         for c in p])
    n4 = [(x.pontos[0][2], x.pontos[1][2]) for x in b.values() if x.id.startswith("N4#")]
    assert [c for p in n4 for c in p] == pytest.approx([6.50, 9.20] * 4)
    est = sorted((x for x in b.values() if x.papel == "estribo"), key=lambda x: x.pontos[0][2])
    assert all(x.fechada for x in est)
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


def test_o_detector_acusa_as_emendas_no_mesmo_eixo():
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
    est = sorted((x for x in col.barras if x.fechada), key=lambda x: x.pontos[0][2])
    gr = [x for x in col.barras if x.papel == "estribo" and not x.fechada]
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
    est = [x for x in col.barras if x.fechada]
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
