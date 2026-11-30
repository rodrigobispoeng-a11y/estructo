"""P.6g3a: os apoios da escada no corte A-A (pedido do Eng. Rodrigo, 15/11/2026: viga, pilar ou laje representados).

Oráculo à mão, com a E1 do exemplo (Tipo, pontos (9,50; 8,00) → (13,70; 8,00), subida 2,88 m, espessura 12 cm,
espelho 18 cm, piso 28 cm; L = 4,20 m):
- V6 do Térreo (apoio do pé), eixo em x = 9,50, b = 20 cm, alinhada pelo eixo: s de 9,50 − 0,10 − 9,50 = −0,10 a
  +0,10; topo no piso do pé, z = 0; h = 60 cm.
- V7 do Tipo (apoio do topo), eixo em x = 14,00, b = 15 cm: s de 14,00 − 0,075 − 9,50 = 4,425 a 4,575; topo no piso
  do topo, z = 2,88 − 0 = 2,88; h = 50 cm.
- Laje de chegada L5 do Tipo (x de 9,50 a 14,00, 12 cm): de s = L = 4,20 até o menor entre a borda da laje
  (14,00 − 9,50 = 4,50) e 4,575 + 0,30 = 4,875 → 4,20 a 4,50, topo 2,88.
- Laje de partida L4 do Térreo (x de 4,50 a 9,50, 10 cm): de max(−5,00; −0,10 − 0,30 = −0,40) = −0,40 até 0.
- Ligação do topo: o fundo do lance na face do topo fica em 2,70 − h / cos α, com cos α = 0,28 / √(0,28² + 0,18²) =
  0,28 / 0,33287 = 0,84116 → 2,70 − 0,12 / 0,84116 = 2,70 − 0,14266 = 2,55734; o fundo segue com tg α = 0,18 / 0,28 =
  0,642857 até a face da V7 (s = 4,425): 2,55734 + 0,225 × 0,642857 = 2,70198.
"""
import pytest

from estructo.aplicacoes import escada_apoios as eap
from estructo.aplicacoes import escada_aplicacao as ea
from estructo.aplicacoes import escada_desenho as ed


def _modelo():
    from tools.exemplo_3d import projeto_exemplo
    e = projeto_exemplo().edificios[0]
    pav = next(p for p in e.pavimentos if p.escadas)
    # oráculo à mão com h = 12 cm; a E1 do modelo tem 17 cm desde a P.12c-escada5 (29/11/2026)
    pav.escadas[0].espessura = 0.12
    return e, pav, pav.escadas[0]


def test_apoios_da_e1_no_corte():
    e, pav, esc = _modelo()
    apoios, avisos = eap.apoios_no_corte(e, pav, esc)
    assert avisos == []
    por_nome = {(a.tipo, a.nome): a for a in apoios}
    v6, v7 = por_nome[("Viga", "V6")], por_nome[("Viga", "V7")]
    assert v6.extremo == "Início" and [v6.s0, v6.s1, v6.z_topo, v6.altura] == pytest.approx([-0.10, 0.10, 0.0, 0.60])
    assert v7.extremo == "Fim" and [v7.s0, v7.s1, v7.z_topo, v7.altura] == pytest.approx([4.425, 4.575, 2.88, 0.50])
    l5, l4 = por_nome[("Laje", "L5")], por_nome[("Laje", "L4")]
    assert l5.extremo == "Fim" and [l5.s0, l5.s1, l5.z_topo, l5.altura] == pytest.approx([4.20, 4.50, 2.88, 0.12])
    assert l4.extremo == "Início" and [l4.s0, l4.s1, l4.z_topo, l4.altura] == pytest.approx([-0.40, 0.0, 0.0, 0.10])


def test_contorno_do_topo_liga_o_fundo_do_lance_a_laje():
    e, pav, esc = _modelo()
    apoios, _ = eap.apoios_no_corte(e, pav, esc)
    from estructo.modelo import escadas as es
    (topo,) = [p for p in eap.poligonos(apoios, es.perfil_da_lisa(esc)) if min(x for x, _z in p) > 4.0]
    assert any(x == pytest.approx(4.425) and z == pytest.approx(2.70198, abs=1e-4) for x, z in topo)
    assert any(x == pytest.approx(4.20) and z == pytest.approx(2.55734, abs=1e-4) for x, z in topo)
    assert max(x for x, _z in topo) == pytest.approx(4.575) and min(z for _x, z in topo) == pytest.approx(2.38)


def test_reta_cruzando_quadrado_girado():
    """Quadrado de lado √2 girado 45° com centro na origem (losango de vértices (±1, 0), (0, ±1)): a reta y = 0,5
    entra em x = −0,5 e sai em x = +0,5."""
    losango = [(1.0, 0.0), (0.0, 1.0), (-1.0, 0.0), (0.0, -1.0)]
    assert eap.intervalos_na_reta(losango, (-3.0, 0.5), (1.0, 0.0)) == [pytest.approx((2.5, 3.5))]
    assert eap.intervalos_na_reta(losango, (-3.0, 2.0), (1.0, 0.0)) == []


def test_os_apoios_vao_ao_detalhe_e_entram_na_reconciliacao():
    e, pav, esc = _modelo()
    d = ea.dados_da_escada(e, pav, esc)
    doc = ea.novo(d)
    nomes = {o.anotacao.texto for o in doc.objetos if o.nivel == ed.N_INDICACAO and o.anotacao is not None}
    assert {"V6", "V7"} <= nomes
    contornos = [o for o in doc.objetos if o.nivel == ed.N_FORMA and o.primitiva is not None
                 and o.primitiva.tipo == "Polilinha" and o.primitiva.fechada]
    # a planta e, no corte, a escada e os apoios num contorno só (pedido do Eng. Rodrigo, 23/11/2026: «sem
    # interrupção»), de x = −0,40 (laje L4) a 4,575 (face de fora da V7): 4,975 de largura (o corte é levado para
    # baixo da planta, então só a largura se confere)
    assert len(contornos) == 2
    corte = min(contornos, key=lambda o: min(q[1] for q in o.primitiva.pontos))
    xs = [q[0] for q in corte.primitiva.pontos]
    assert max(xs) - min(xs) == pytest.approx(4.975)
    assert ea.diferencas(doc, d) == [] and ea.dados(doc).apoios == d.apoios
    v7 = next(v for v in pav.vigas if v.nome == "V7")
    v7.h = 0.60                                      # a viga do topo mudou no modelo
    assert ea.diferencas(doc, ea.dados_da_escada(e, pav, esc)) == ["apoios"]
