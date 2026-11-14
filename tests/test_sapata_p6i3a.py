"""P.6i3a: sapata e viga alavanca em 3D e as linhas da chanfrada em planta.

Caso à mão: Fundação na cota 0; pilar P1 40 × 40 (centro na inserção) em (5; 2), nascendo na Fundação.
- S1 isolada sob o P1, base 2,00 × 2,00 (aba 0,80), h1 = 0,60, h0 = 0,25, folga 0,05, topo na cota 0.
  Plataforma: caixa do pilar ±0,20 mais a folga = ±0,25 (0,50 × 0,50).
  Volume: prisma da borda 2,00 × 2,00 × 0,25 = 1,000 m³; tronco de pirâmide de altura 0,35 entre 4,00 e 0,25 m²:
  0,35/3 · (4,00 + 0,25 + √(4,00 · 0,25)) = 0,35/3 · 5,25 = 0,6125 m³; total 1,6125 m³.
- Base 2,00 × 3,00 (B × L) e a mesma plataforma: o tronco não é de bases semelhantes, então pelo prismatoide
  V = h/6 · (A1 + A2 + 4·Am), Am = ((2,00 + 0,50)/2) · ((3,00 + 0,50)/2) = 1,25 · 1,75 = 2,1875:
  0,35/6 · (6,00 + 0,25 + 8,75) = 0,875; borda 6,00 · 0,25 = 1,500; total 2,375 m³.
- Reta (h0 = h1 = 0,60): 2,00 · 2,00 · 0,60 = 2,400 m³.
- Viga alavanca de (5; 2) a (10; 2), b = 0,25, h = 0,70, topo na cota 0: prisma y ∈ [1,875; 2,125], z ∈ [−0,70; 0].
"""
import math

import pytest

from estructo.geometria import solidos
from estructo.modelo import Edificio, Pavimento
from estructo.modelo import elementos as el
from estructo.modelo import sapatas as sp


def _caso(dims=(2.0, 2.0), h0=0.25):
    ed = Edificio("S", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                  Pavimento("Tipo", 3.0, 3.0, "Tipo")])
    fund, tipo = ed.pavimentos
    for nome, x in (("P1", 5.0), ("P2", 10.0)):
        p = el.Pilar(nome, id=nome, x=x, y=2.0, nasce_pavimento_id=fund.id, morre_pavimento_id=tipo.id)
        el.sincronizar_lances(ed, p)
        for lc in p.lances:
            lc.b, lc.h = 0.40, 0.40
        ed.pilares.append(p)
    s = sp.sapata_sob_pilares(ed, fund.id, ["P1"], "Isolada", dimensoes=dims, altura=0.60, altura_borda=h0, nome="S1")
    fund.sapatas.append(s)
    return ed, fund, s


def test_plataforma():
    ed, fund, s = _caso()
    assert sp.plataforma(ed, fund.id, s) == pytest.approx((-0.25, 0.25, -0.25, 0.25))
    s.altura_borda = 0.60
    assert sp.plataforma(ed, fund.id, s) is None                 # reta


@pytest.mark.parametrize("dims, h0, volume", [((2.0, 2.0), 0.25, 1.6125), ((2.0, 3.0), 0.25, 2.375),
                                               ((2.0, 2.0), 0.60, 2.400)])
def test_volume_e_cotas(dims, h0, volume):
    ed, fund, s = _caso(dims, h0)
    (solido,) = solidos.solidos_do_elemento(ed, s.id)
    assert solido.tipo == "Sapata"
    assert (solido.z0, solido.z1) == pytest.approx((-0.60, 0.0))
    assert solido.volume == pytest.approx(volume)
    assert sp.volume_da_sapata(ed, fund.id, s) == pytest.approx(volume)


def test_viga_alavanca_em_3d():
    ed, fund, s = _caso()
    s.tipo = "Divisa"
    s2 = sp.sapata_sob_pilares(ed, fund.id, ["P2"], "Isolada", nome="S2")
    fund.sapatas.append(s2)
    va = sp.viga_alavanca_entre(ed, fund, s.id, s2.id, 0.25, 0.70, "VA1")
    fund.vigas_alavanca.append(va)
    (p,) = solidos.solidos_do_elemento(ed, va.id)
    assert p.tipo == "VigaAlavanca" and (p.z0, p.z1) == pytest.approx((-0.70, 0.0))
    assert sorted({round(q[1], 9) for q in p.contorno}) == pytest.approx([1.875, 2.125])
    assert set(solidos.solidos_do_edificio(ed)) >= {s.id, s2.id, va.id}


def test_chanfro_em_planta():
    from estructo.planta import figuras_da_planta
    ed, fund, s = _caso()
    (f,) = [x for x in figuras_da_planta(ed, fund.id) if x.elemento_id == s.id]
    assert len(f.arestas) == 8                                    # 4 lados da plataforma e 4 quinas
    pontos = {tuple(round(c, 9) + 0.0 for c in q) for a in f.arestas for q in a}
    assert (4.75, 1.75) in pontos and (6.0, 3.0) in pontos       # plataforma (5 ± 0,25) e canto da base (5 ± 1,00)


@pytest.mark.parametrize("angulo", [0.0, 0.7, -2.1])
@pytest.mark.parametrize("horario", [False, True])
@pytest.mark.parametrize("h0", [0.25, 0.60])
def test_malha_fechada_e_orientada(angulo, horario, h0):
    """Revisão P.6i3a: cada aresta orientada aparece uma vez e a oposta também (malha fechada e coerente), e o volume
    com sinal é positivo (normais para fora), com a sapata girada e o contorno dado no sentido horário.
    Oráculo da girada: a rotação não muda o volume; com o pilar sem girar, a meia caixa da plataforma em coordenadas
    locais vale 0,2·(|cos θ| + |sen θ|) + 0,05 e o tronco é 0,35/3·(4 + A_plat + √(4·A_plat)) + 2·2·0,25."""
    ed, fund, s = _caso(h0=h0)
    s.angulo = angulo
    if horario:
        s.contorno = list(s.contorno)[::-1]
    vert, tris, _a = sp.malha_da_sapata(ed, fund.id, s, 0.0)
    arestas = {}
    for t in tris:
        for a, b in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])):
            arestas[(a, b)] = arestas.get((a, b), 0) + 1
    assert all(n == 1 for n in arestas.values())
    assert all((b, a) in arestas for a, b in arestas)
    v = sp.volume_da_sapata(ed, fund.id, s)
    assert v > 0
    if h0 == 0.60:
        assert v == pytest.approx(2.400, abs=1e-9)
    else:
        m = 0.2 * (abs(math.cos(angulo)) + abs(math.sin(angulo))) + 0.05
        ap = (2 * m) ** 2
        assert v == pytest.approx(0.35 / 3 * (4 + ap + math.sqrt(4 * ap)) + 1.0, abs=1e-6)
