"""Q.6d: fendilhamento sob cada pilar (`fendilhamento.calcular`), à mão.

Bloco 3,70 × 1,90 × 0,60 (x de −1,85 a 1,85; y de −0,95 a 0,95), P1 40 × 20 em x = −0,9 e P2 40 × 20 em x = 0,9,
Nd = 1200 kN cada; T = 0,25·Nd·(1 − a/b) (Mörsch; Leonhardt e Mönnig, vol. 2), fyd = 500/1,15 = 434,78 MPa.
- P1 em x: até a face, 2·(−0,9 + 1,85) = 1,90; até o P2 (na mesma faixa), 1,80; 2h = 1,20 → b = 1,20;
  a = 0,40: T = 0,25·1200·(1 − 0,40/1,20) = 200,0 kN; As = 200/434,78·10⁴ = 4,60 cm².
- P1 em y: 2·0,95 = 1,90; 2h = 1,20 → b = 1,20; a = 0,20: T = 0,25·1200·(1 − 0,20/1,20) = 250,0 kN.
- Bloco de 1,00 m de altura (2h = 2,00): P1 em x, b = 1,80 (até o P2): T = 300·(1 − 0,40/1,80) = 233,33 kN.
"""
from __future__ import annotations

import pytest

from estructo.fundacoes.blocos import fendilhamento as fd
from estructo.fundacoes.blocos.contrato import Bloco, Carregamento, Esforcos, Estaca, PilarNoBloco, retangulo


def _bloco(h):
    est = tuple(Estaca(f"E{i}", x, y, 0.40) for i, (x, y) in
                enumerate([(x, y) for y in (-0.6, 0.6) for x in (-1.5, 0.0, 1.5)], 1))
    return Bloco("B", ((-1.85, -0.95), (1.85, -0.95), (1.85, 0.95), (-1.85, 0.95)), h, est,
                 (PilarNoBloco("P1", -0.9, 0.0, retangulo(0.40, 0.20)), PilarNoBloco("P2", 0.9, 0.0, retangulo(0.40, 0.20))))


CARGA = Carregamento("c", {"P1": Esforcos(N=1200.0), "P2": Esforcos(N=1200.0)})


def _de(res, pilar, eixo):
    return next(r for r in res if r.pilar == pilar and r.eixo == eixo)


def test_fendilhamento_a_mao():
    res = fd.calcular(_bloco(0.60), CARGA)
    x = _de(res, "P1", "x")
    assert (x.a, x.b) == pytest.approx((0.40, 1.20)) and x.T == pytest.approx(200.0)
    assert x.As * 1e4 == pytest.approx(4.60, abs=0.005)
    y = _de(res, "P1", "y")
    assert y.b == pytest.approx(1.20) and y.T == pytest.approx(250.0)


def test_prisma_limitado_pelo_pilar_vizinho():
    x = _de(fd.calcular(_bloco(1.00), CARGA), "P1", "x")
    assert x.b == pytest.approx(1.80) and x.T == pytest.approx(233.33, abs=0.01)


def test_pilar_tracionado_sem_fendilhamento():
    res = fd.calcular(_bloco(0.60), Carregamento("t", {"P1": Esforcos(N=-300.0), "P2": Esforcos(N=1200.0)}))
    assert _de(res, "P1", "x").T == 0.0


# ------------------------------------------------------------------- Q.6g: conferência com a pele (D-652, D-654)
def _bloco_estreito():
    """3,70 × 0,70 × 0,60 (y de −0,35 a 0,35), estacas Ø40 numa linha em y = 0, os mesmos P1 e P2."""
    est = tuple(Estaca(f"E{i}", x, 0.0, 0.40) for i, x in enumerate((-1.5, 0.0, 1.5), 1))
    return Bloco("B", ((-1.85, -0.35), (1.85, -0.35), (1.85, 0.35), (-1.85, 0.35)), 0.60, est,
                 (PilarNoBloco("P1", -0.9, 0.0, retangulo(0.40, 0.20)), PilarNoBloco("P2", 0.9, 0.0, retangulo(0.40, 0.20))))


def test_conferencia_com_a_pele_a_mao():
    """P1 em x: b_x = mín(1,90; 1,80; 1,20) = 1,20, T = 200 kN, As = 4,60 cm². Na outra direção b_y = mín(0,70; 1,20) =
    0,70: o prisma alcança as duas faces de normal ±y (0,35 ≤ 0,35). Zona = mín(1,20; 0,60) − 0,1·1,20 = 0,48 m.
    - pele de 5 cm²/m: 2·5·0,48 = 4,80 cm² ≥ 4,60: coberto, sem estribos;
    - pele de 2 cm²/m: 2·2·0,48 = 1,92 cm²: faltam 4,60 − 1,92 = 2,68 cm² de estribos horizontais.
    P1 em y: b_y = 0,70, T = 300·(1 − 0,20/0,70) = 214,29 kN, As = 4,93 cm²; b_x = 1,20 não alcança as faces de normal
    ±x (0,95 e 2,75 > 0,60): nenhuma face, estribos com o As todo."""
    b = _bloco_estreito()
    fends = fd.calcular(b, CARGA)
    c5 = {(c.fend.pilar, c.fend.eixo): c for c in fd.conferir(b, fends, 5e-4)}
    x = c5[("P1", "x")]
    assert (x.faces, x.zona) == (2, pytest.approx(0.48)) and x.as_pele * 1e4 == pytest.approx(4.80)
    assert x.coberto
    y = c5[("P1", "y")]
    assert y.fend.T == pytest.approx(300 * (1 - 0.20 / 0.70)) and y.faces == 0
    assert y.as_estribos == pytest.approx(y.fend.As) and y.as_estribos * 1e4 == pytest.approx(4.93, abs=0.005)
    c2 = {(c.fend.pilar, c.fend.eixo): c for c in fd.conferir(b, fends, 2e-4)}
    assert c2[("P1", "x")].as_estribos * 1e4 == pytest.approx(4.60 - 1.92, abs=0.005)


def test_central_avisa_quando_a_pele_nao_cobre():
    """No bloco largo de 6 estacas (h = 0,60), os prismas de b = 1,20 m não alcançam nenhuma face (0,95 > 0,60): a pele
    não conta e os estribos levam o As todo. O maior é o de P1 (ou P2) em y, 250/434,78 = 5,75 cm²; a Central dá um
    BLO-20 com ele. Bloco de um pilar: sem conferência (o fendilhamento dele sai da região nodal da treliça)."""
    from estructo.fundacoes.blocos import central
    from estructo.fundacoes.blocos.calculo import calcular_bloco
    from estructo.fundacoes.blocos.cargas import ELU, Combinacao
    elu = Combinacao("ELU1", ELU, (), Carregamento("ELU1", {"P1": Esforcos(N=1200.0), "P2": Esforcos(N=1200.0)}),
                     False)
    r = calcular_bloco(_bloco(0.60), [elu])
    (c,) = r.combinacoes
    # a treliça deste bloco largo de dois pilares não fecha (vai para o sólido do Q.7); o fendilhamento não depende dela
    assert len(c.fendilhamento) == 4 and all(f.faces == 0 and not f.coberto for f in c.fendilhamento)
    avs = [a for a in central.avisos_de_bloco("B", "B", None, (0, 0), r) if a.codigo == "BLO-20"]
    assert len(avs) == 1 and "estribos horizontais" in avs[0].mensagem and "5,75" in avs[0].mensagem


# ------------------------------------------------- Q.6g2 (D-666): estribos fechados em volta do pilar no detalhe
def _armacao_bloco_largo():
    from estructo.fundacoes.blocos import armacao as ar
    from estructo.fundacoes.blocos.calculo import calcular_bloco
    from estructo.fundacoes.blocos.cargas import ELU, Combinacao
    elu = Combinacao("ELU1", ELU, (), CARGA, False)
    r = calcular_bloco(_bloco(0.60), [elu])
    fend = ar.fendilhamento_das_combinacoes(r)
    # o bloco largo vai pelo sólido (treliça sem solução): malha uniforme no fundo, como no processamento (D-650)
    nec = ar.Necessidades(as_face=3.0, as_uniforme_x=5.0, as_uniforme_y=5.0, flexivel=True, fendilhamento=fend)
    return fend, ar.armar_bloco(r.bloco, nec)


def test_estribos_do_fendilhamento_a_mao():
    """Bloco largo de 6 estacas (h = 0,60 m, c = 5 cm, sem embutimento): a pele não cobre nada, os estribos levam o As
    todo. P1 (e P2): As,x = 200/43,478 = 4,60 cm², As,y = 250/43,478 = 5,75 cm²; b = 1,20 m nas duas direções.
    - medidas externas: mín(120; 370 − 2·5 − 2·0,63) = 120 e mín(120; 190 − 10 − 1,26) = 120 cm;
    - zona: de 0,1·1,20 = 0,12 m a mín(1,20; 0,60 − 0 − 0,05) = 0,55 m abaixo do topo: 43 cm;
    - ø6,3 (2Aφ = 0,6234 cm²): n = máx(⌈7,38⌉; ⌈9,22⌉) = 10, s = ⌊43/9⌋ = 4 < 5 cm, não cabe;
    - ø8 (2Aφ = 1,0053 cm²): n = máx(⌈4,58⌉; ⌈5,72⌉) = 6, s = ⌊43/5⌋ = 8 cm;
    - C = 2·(120 + 120) + 2·g, g = máx(5ø; 5 cm) + (135/360)·π·(D + ø) com D = 3ø = 2,4 cm (Tabela 9.2):
      g = 5 + 0,375·π·3,2 = 8,770; C = 480 + 17,54 = 497,5 → 498 cm."""
    import math
    fend, arm = _armacao_bloco_largo()
    assert [f.pilar for f in fend] == ["P1", "P2"]
    assert fend[0].as_x == pytest.approx(200 / 43.478, rel=1e-4) and fend[0].as_y == pytest.approx(250 / 43.478, rel=1e-4)
    est = [p for p in arm.pecas if p.familia == "estribo fendilhamento"]
    assert len(est) == 2 and len({p.marca for p in est}) == 1          # os dois pilares, a mesma posição
    p = est[0]
    assert (p.bitola, p.quantidade, p.espacamento_cm, p.trechos) == (8.0, 6, 8, (120, 120))
    assert p.zona == pytest.approx((0.12, 0.55)) and {q.centro for q in est} == {(-0.9, 0.0), (0.9, 0.0)}
    g = 5.0 + 135 / 360 * math.pi * (2.4 + 0.8)
    assert p.comprimento_cm == math.floor(480 + 2 * g + 0.5) == 498
    assert 6 * 2 * math.pi * 0.8 ** 2 / 4 >= 250 / 43.478          # As das camadas ≥ o que falta


def test_estribos_do_fendilhamento_no_desenho():
    """No detalhe do bloco maior (B10): o estribo em planta (retângulo em volta do pilar), as camadas cortadas no
    A-A (o plano pelas estacas não passa pelos pilares, então só no corte que os cruza) e o croqui com a chamada."""
    from estructo.aplicacoes import bloco_maior_desenho as bm
    _fend, arm = _armacao_bloco_largo()
    p = next(q for q in arm.pecas if q.familia == "estribo fendilhamento")
    doc = bm.documento(_bloco(0.60), arm)
    conj = [o for o in doc.objetos if getattr(o, "conjunto", "") == f"N{p.marca}"]
    ferros = [o for o in conj if o.ferro is not None]
    assert ferros and any(o.ferro.tipo == "estribo" and o.ferro.quantidade == 2 * p.quantidade for o in ferros)
    retangulos = [o for o in conj if o.primitiva is not None and o.primitiva.tipo == "Polilinha" and o.primitiva.fechada]
    assert len(retangulos) == 2                                  # um por pilar, na planta
    circulos = [o for o in conj if o.primitiva is not None and o.primitiva.tipo == "Círculo"]
    assert len(circulos) % (2 * p.quantidade) == 0 and circulos   # 2 ramos por camada em cada corte que cruza


def test_estribos_do_fendilhamento_no_3d():
    """Q.6g3: no 3D, os mesmos estribos do detalhe. Bloco largo (h = 0,60; peça ø8, 6 camadas C/8, 120 × 120, zona
    0,12 a 0,55, centros x = ±0,9): eixo a 0,4 cm por dentro das medidas, ±(0,60 − 0,004) = ±0,596 em volta do centro;
    1ª camada em z = 0,60 − 0,12 − 0,004 = 0,476, depois 0,396, 0,316, 0,236, 0,156 e 0,076 (a última ainda acima do fim
    da zona, 0,60 − 0,55 = 0,05). Estribo fechado (com os ganchos), 12 barras ao todo, sem conflito grave novo."""
    from estructo.aplicacoes import bloco_maior_desenho as bm
    from estructo.colisao import colocacao as co, ocorrencias as oc
    _fend, arm = _armacao_bloco_largo()
    p = next(q for q in arm.pecas if q.familia == "estribo fendilhamento")
    doc = bm.documento(_bloco(0.60), arm)
    col = co.do_documento(doc, realista=False)              # o anel; o realista (ganchos) logo abaixo
    est = [b for b in col.barras if b.marca == p.marca]
    assert len(est) == 12 and all(b.fechada and b.papel == "estribo" for b in est)
    for xc in (-0.9, 0.9):
        do_pilar = [b for b in est if abs(sum(q[0] for q in b.pontos) / len(b.pontos) - xc) < 0.1]
        assert sorted({round(b.pontos[2][2], 6) for b in do_pilar}, reverse=True) == pytest.approx(
            [0.476, 0.396, 0.316, 0.236, 0.156, 0.076])
        for b in do_pilar:
            xs, ys = [q[0] for q in b.pontos], [q[1] for q in b.pontos]
            assert max(xs) == pytest.approx(xc + 0.596) and min(xs) == pytest.approx(xc - 0.596)
            assert max(ys) == pytest.approx(0.596) and min(ys) == pytest.approx(-0.596)
    col = co.do_documento(doc)
    graves = [o for o in oc.verificar(col.barras, col.hospedeiros, col.contatos)
              if o.severidade != "leve" and any(i.startswith(f"N{p.marca}#") for i in o.ids)]
    assert graves == []


# ---------------------------------- Q.6g4 (D-666, D-698): os estribos no bloco de 2 estacas e no bloco comum
def _graves_da_marca(doc, marca):
    from estructo.colisao import colocacao as co, ocorrencias as oc
    col = co.do_documento(doc)
    return [o for o in oc.verificar(col.barras, col.hospedeiros, col.contatos)
            if o.severidade != "leve" and any(i.startswith(f"N{marca}#") for i in o.ids)]


def test_estribos_do_fendilhamento_no_bloco_de_2_estacas_a_mao():
    """BE25 (170 × 70 × 70, c = 3, emb = 5; pele ø6,3, tirante ø10, superior ø6,3, estribos transversais ø6,3 de
    61 × 59) com As,x = 2,0 e As,y = 1,5 cm², b = 1,40 × 0,70, zona 0,07 a 0,62 m abaixo do topo:
    - medidas por dentro dos estribos transversais e das pernas do tirante e do superior: a ≤ 170 − 6 − 2·(0,63 + 1,0 +
      0,63) = 159,48 e b ≤ 61 − 2·0,63 = 59,74 → a = ⌊140⌋ = 140, b = ⌊59,74⌋ = 59 cm;
    - a armadura de cima (ramo de cima dos estribos a 70 − 5 − 59 = 6 cm do topo, mais ø6,3 do estribo e ø6,3 do
      superior) e 2 cm livres: 6 + 1,26 + 2 = 9,26 cm > 7 → a zona começa em 0,0926 e tem 62 − 9,26 = 52,74 cm (D-698);
    - ø6,3 (2Aφ = 0,6234): n = máx(⌈3,21⌉; ⌈2,41⌉; 2) = 4, s = ⌊52,74/3⌋ = 17 cm;
    - C = 2·(140 + 59) + 2·(5 + 0,375·π·(1,89 + 0,63)) = 398 + 15,94 = 413,94 → 414 cm."""
    from dataclasses import replace
    from estructo.aplicacoes import bloco_duas_estacas_desenho as b2
    from estructo.fundacoes.blocos import armacao as ar
    from tests.test_blocos_duas_estacas import NEC, _be25
    fend = (ar.Fendilhamento("P1", 0.0, 0.0, 2.0, 1.5, 1.4, 0.7, (0.07, 0.62)),)
    arm = ar.armar_bloco(_be25(), replace(NEC, fendilhamento=fend))
    p = next(q for q in arm.pecas if q.familia == "estribo fendilhamento")
    assert (p.bitola, p.quantidade, p.espacamento_cm, p.trechos, p.comprimento_cm) == (6.3, 4, 17, (140, 59), 414)
    assert p.zona == pytest.approx((0.0926, 0.62))
    assert not any("não detalhados" in a for a in arm.avisos)
    doc = b2.documento(_be25(), arm)
    conj = [o for o in doc.objetos if getattr(o, "conjunto", "") == f"N{p.marca}"]
    assert any(o.ferro is not None and o.ferro.quantidade == p.quantidade for o in conj)       # croqui
    assert sum(1 for o in conj if o.primitiva is not None and o.primitiva.tipo == "Polilinha" and o.primitiva.fechada) == 1
    # 3D: eixos a ±(0,70 − 0,00315) e ±(0,295 − 0,00315); 1ª camada em 0,70 − 0,0926 − 0,00315 = 0,60425, C/17
    from estructo.colisao import colocacao as co
    col = co.do_documento(doc, realista=False)
    est = sorted((b for b in col.barras if b.marca == p.marca), key=lambda b: -b.pontos[0][2])
    assert [b.pontos[0][2] for b in est] == pytest.approx([0.60425, 0.43425, 0.26425, 0.09425])
    assert max(q[0] for q in est[0].pontos) == pytest.approx(0.69685)
    assert max(q[1] for q in est[0].pontos) == pytest.approx(0.29185)
    assert _graves_da_marca(doc, p.marca) == []


def test_estribos_do_fendilhamento_no_bloco_comum_a_mao():
    """B4 do modelo (135 × 135 × 60, c = 4, emb = 5; pele ø6,3, superior x e y ø6,3) com As,x = 2,0 e As,y = 3,0 cm²,
    b = 1,20 nas duas direções, zona 0,12 a 0,51:
    - medidas: ≤ 135 − 8 − 2·(0,63 + 0,63) = 124,48 → 120 × 120;
    - topo ocupado 4 + 0,63 + 0,63 + 2 = 7,26 cm < 12: a zona fica 0,12 a 0,51, 39 cm;
    - ø6,3: n = máx(⌈3,21⌉; ⌈4,81⌉; 2) = 5, s = ⌊39/4⌋ = 9 cm; C = 480 + 15,94 → 496 cm."""
    from dataclasses import replace
    from estructo.aplicacoes import bloco_desenho as bd
    from estructo.fundacoes.blocos import armacao as ar
    from tests.test_blocos_armacao import NEC, _b4
    fend = (ar.Fendilhamento("P1", 0.0, 0.0, 2.0, 3.0, 1.2, 1.2, (0.12, 0.51)),)
    arm = ar.armar(_b4(), replace(NEC, fendilhamento=fend))
    p = next(q for q in arm.pecas if q.familia == "estribo fendilhamento")
    assert (p.bitola, p.quantidade, p.espacamento_cm, p.trechos, p.comprimento_cm) == (6.3, 5, 9, (120, 120), 496)
    assert p.zona == pytest.approx((0.12, 0.51))
    doc = bd.documento(_b4(), arm, estribo_lados_cm=(44, 14))
    conj = [o for o in doc.objetos if getattr(o, "conjunto", "") == f"N{p.marca}"]
    assert any(o.ferro is not None and o.ferro.quantidade == p.quantidade for o in conj)
    circulos = [o for o in conj if o.primitiva is not None and o.primitiva.tipo == "Círculo"]
    assert len(circulos) == 2 * 2 * p.quantidade                  # A-A e B-B pelo pilar: 2 ramos por camada
    assert _graves_da_marca(doc, p.marca) == []


def test_bloco_poligonal_segue_com_o_aviso():
    """O poligonal (D-481) continua sem os estribos: o detalhe avisa e a Central diz o As."""
    from estructo.fundacoes.blocos import armacao as ar
    from tests.test_blocos_poligonais import _tri
    b = _tri()
    p1 = b.pilares[0]
    fend = (ar.Fendilhamento(p1.id, p1.x, p1.y, 2.0, 2.0, 1.2, 1.2, (0.12, 0.6)),)
    arm = ar.armar_bloco(b, ar.Necessidades(fendilhamento=fend))
    assert not any(q.familia == "estribo fendilhamento" for q in arm.pecas)
    assert any("não detalhados neste arranjo" in a for a in arm.avisos)
