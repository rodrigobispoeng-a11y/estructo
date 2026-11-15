"""P.4e3a: colocação 3D da sapata e cobrimento exato nas pontas e nas dobras. Oráculos à mão.

Sapata 2,0 × 3,0 × 0,6 m, c = 5 cm, CA-50, malha inferior ø12,5: 23 barras paralelas a x (N1) e 15 paralelas a y (N2).
- N1 (1ª camada): reta 200 − 10 = 190 cm, perna 60 − 10 = 50 cm. Eixo em z = 5 + 0,625 = 5,625 cm; pontas do eixo
  em x = ±(95 − 0,625) = ±94,375 cm; ponta da perna em z = 5 + 50 = 55 cm. A 1ª barra fica em y = −150 + 5 + 0,625 +
  folga da dobra da N2 (ø 1,25 + pino 5ø/2 = 3,125 → 4,375) = −140 cm.
- N2 (2ª camada): eixo em z = 5 + 1,25 + 0,625 = 6,875 cm; perna 60 − 10 − 1,25 = 48,75 → 49 cm (arredondada ao cm
  pela aplicação), ponta em 6,25 + 49 = 55,25 cm: cobrimento no topo 60 − 55,25 = 4,75 cm < 5 → C3 grave de 47,5 mm,
  efeito real do arredondamento (D-382).
- Camadas cruzadas encostadas (eixos a 12,5 mm = ø/2 + ø/2): contato esperado da malha, sem C1.
"""
from __future__ import annotations

import pytest

from estructo.aplicacoes import sapata as sap
from estructo.aplicacoes import sapata_desenho as sd
from estructo.colisao import barra3d as b3
from estructo.colisao import colocacao as co
from estructo.colisao import hospedeiro as hp
from estructo.colisao import ocorrencias as oc


def _dados():
    return sap.SapataDados(nome="S1", B=2.0, L=3.0, h=0.6, cobrimento=0.05, aco="50A",
                           malhas={"inferior_x": sap.Malha(12.5, 23, (3.00 - 0.10 - 0.0125) / 22),
                                   "inferior_y": sap.Malha(12.5, 15, (2.00 - 0.10 - 0.0125) / 14)},
                           pilares=[("P1", [(-0.2, -0.2), (0.2, -0.2), (0.2, 0.2), (-0.2, 0.2)])])


def test_barras_da_sapata_no_lugar():
    barras, hosp, contatos = co.barras_sapata(sap.detalhar(_dados()))
    assert len(barras) == 38
    n1 = next(b for b in barras if b.id == "N1#1")
    assert [x for p in n1.pontos for x in p] == pytest.approx(
        [-0.94375, -1.40, 0.55, -0.94375, -1.40, 0.05625, 0.94375, -1.40, 0.05625, 0.94375, -1.40, 0.55])
    n2 = next(b for b in barras if b.id == "N2#1")
    assert n2.pontos[1][2] == pytest.approx(0.06875) and n2.pontos[0][2] == pytest.approx(0.5525)
    (h,) = hosp
    assert h.comprimento == pytest.approx(0.6) and h.cobrimento == pytest.approx(0.05)
    assert frozenset(("N1#1", "N2#1")) in contatos and len(contatos) == 23 * 15


def test_sapata_so_acusa_o_arredondamento_da_perna():
    barras, hosp, contatos = co.barras_sapata(sap.detalhar(_dados()))
    graves = [o for o in oc.verificar(barras, hosp, contatos) if o.severidade == "grave"]
    assert {o.classe for o in graves} == {"C3"}
    assert {o.ids[0].split("#")[0] for o in graves} == {"N2"}
    assert all(o.distancia == pytest.approx(0.0475) for o in graves)


CUBO = hp.Prisma("B", ((0, 0), (1, 0), (1, 1), (0, 1)), 0.6, cobrimento=0.05)


def test_ponta_plana_da_barra_mede_o_cobrimento_na_face_do_topo():
    """Barra ø10 vertical de z = 0,10 a 0,55 no meio do bloco: a ponta fica a 60 − 55 = 5 cm do topo, cobrimento
    exato de 50 mm (a calota da cápsula daria 45 mm)."""
    b = b3.Barra3D("V", ((0.5, 0.5, 0.10), (0.5, 0.5, 0.55)), bitola=10.0)
    assert oc.cobrimentos([b], [CUBO]) == []


def test_dobra_mede_o_cobrimento_exato():
    """Barra em L ø10 com a reta em z = 5,5 cm (eixo; face a 5 cm do fundo) e a perna em x = 5,5 cm: o arco da dobra
    fica do lado de dentro do canto, cobrimento exato de 50 mm no fundo e na lateral (as cordas com flecha de 0,5 mm
    davam 49,5 mm, grave)."""
    b = b3.Barra3D("L", ((0.055, 0.5, 0.40), (0.055, 0.5, 0.055), (0.80, 0.5, 0.055)), bitola=10.0)
    assert [o for o in oc.cobrimentos([b], [CUBO]) if o.severidade == "grave"] == []


def test_documento_da_sapata_liga_pela_marca():
    doc = sd.novo(_dados())
    c = co.do_documento(doc)
    assert c.origem == "sapata" and not c.editavel and len(c.barras) == 38
    n1 = [o.id for o in doc.objetos if o.ferro is not None and o.ferro.marca == 1]
    assert n1 and set(c.objetos_de(["N1#5"])) == set(n1)
    assert set(c.barras_de(n1[:1])) == {f"N1#{k}" for k in range(1, 24)}


def test_documento_sem_aplicacao_fica_no_plano():
    from estructo.desenho import documento as dc
    from estructo.desenho.ferro_desenho import Ferro
    doc = dc.DocumentoDesenho()
    doc.objetos.append(dc.ObjetoDesenho(ferro=Ferro(pontos=[(0.0, 0.0), (1.0, 0.0)])))
    c = co.do_documento(doc)
    assert c.origem == "plano" and c.editavel and [b.id for b in c.barras] == [doc.objetos[0].id]


# --- revisão do P.4e3a: as quatro malhas, a faixa sob o pilar, o estribo e a trapezoidal ---------------------------
P1 = [("P1", [(-0.2, -0.2), (0.2, -0.2), (0.2, 0.2), (-0.2, 0.2)])]


def _completa(**extra):
    return sap.SapataDados(nome="S1", B=2.0, L=2.0, h=0.6, cobrimento=0.05, aco="50A",
                           malhas={k: sap.Malha(10.0, 10, 0.2)
                                   for k in ("inferior_x", "inferior_y", "superior_x", "superior_y")},
                           pilares=P1, estribos=sap.Estribos(8.0, 0.2, ((-0.3, -0.1, -0.3, 0.1),)),
                           faixas={"P1": sap.FaixaPilar("y", 12.5, 3, 0.1)}, **extra)


def _por_id(barras):
    return {b.id: b for b in barras}


def test_camada_superior_faixa_e_estribo():
    """Sapata 2 × 2 × 0,6, c = 5 cm, as quatro malhas ø10 (N1 inf. x, N2 inf. y, N4 sup. x, N5 sup. y), faixa ø12,5
    paralela a y sob P1 (N3) e um estribo ø8 (N6) com os ramos em (−30; −10) e (−30; 10) cm:
    - N4 (1ª camada superior): eixo em 60 − 5 − 0,5 = 54,5 cm, perna 60 − 10 = 50 cm para baixo: ponta em
      54,5 + 0,5 − 50 = 5 cm;
    - N5 (2ª superior): eixo em 60 − 5 − 1 − 0,5 = 53,5 cm, perna 60 − 10 − 1 = 49 cm: ponta em 53,5 + 0,5 − 49 = 5 cm;
    - N3 (faixa, 2ª camada inferior): eixo em 5 + 1 + 0,625 = 6,625 cm, em x = −10, 0 e 10 cm;
    - N6: altura 60 − 10 = 50 cm; ramo de baixo em 5 + 0,4 = 5,4 cm, o de cima em 5 + 50 − 0,4 = 54,6 cm."""
    b = _por_id(co.barras_sapata(sap.detalhar(_completa()))[0])
    n4, n5, n3, n6 = b["N4#1"], b["N5#1"], b["N3#1"], b["N6#1"]
    assert n4.pontos[1][2] == pytest.approx(0.545) and n4.pontos[0][2] == pytest.approx(0.05)
    assert n5.pontos[1][2] == pytest.approx(0.535) and n5.pontos[0][2] == pytest.approx(0.05)
    assert n3.pontos[1][2] == pytest.approx(0.06625) and [b[f"N3#{k}"].pontos[1][0] for k in (1, 2, 3)] == \
        pytest.approx([-0.10, 0.0, 0.10])
    assert [x for p in n6.pontos for x in p] == pytest.approx(
        [-0.3, -0.1, 0.054, -0.3, 0.1, 0.054, -0.3, 0.1, 0.546, -0.3, -0.1, 0.546])
    assert n6.fechada and n6.papel == "estribo"


def test_detalhe_da_aplicacao_com_pernas_e_estribo_coincidentes_aparece():
    """D-382: a aplicação dá às malhas inferior e superior a mesma reta (190 cm) e as mesmas posições, e o estribo à
    altura h − 2c. No 3D isso aparece como é: as pernas do U de baixo (N1) e do U de cima (N4) no mesmo eixo
    (x = ±94,5 cm, mesmo y) e o ramo de baixo do estribo na cota da 1ª camada. O detector acusa (C1 grave)."""
    barras, hosp, contatos = co.barras_sapata(sap.detalhar(_completa()))
    c1 = {tuple(sorted(x.split("#")[0] for x in o.ids)) for o in oc.interpenetracoes(barras, contatos)}
    assert ("N1", "N4") in c1 and ("N2", "N5") in c1
    assert any("N6" in par for par in c1)


def test_trapezoidal_em_degrau_e_conservadora():
    """D-382: a trapezoidal entra como dois prismas, a borda (h0) e a plataforma (h), sem a rampa. Fica concreto a
    menos (lado conservador: pode acusar C3/C5 na rampa, nunca esconder)."""
    d = _completa(h0=0.3, folga=0.1)
    d.malhas = {k: v for k, v in d.malhas.items() if k.startswith("inferior")}
    d.estribos = None
    _b, hosp, _c = co.barras_sapata(sap.detalhar(d))
    assert [(h.id, h.comprimento) for h in hosp] == [("S1", 0.3), ("S1-plataforma", 0.6)]
    assert [x for q in hosp[1].contorno for x in q] == pytest.approx([-0.3, -0.3, 0.3, -0.3, 0.3, 0.3, -0.3, 0.3])
