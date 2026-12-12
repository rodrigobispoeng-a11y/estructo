"""D-2044 (VI.5, OBRA-9, 11/12/2026): P1 da viga que passa fora do centro de um pilar circular.

Oráculo: o pórtico do TQS V22 da OBRA-9 (ESPACIAL/FOR0001.POR e .RSX, caso 6 «- VTN», pasta privada). A V16 (19/50)
passa com o eixo a 14,8 cm do centro do P26 (Ø 40). A rigidez da ligação, medida pelos giros da ponta da viga (pelos
momentos da barra, flexão elástica) e do nó do pilar: barra 223 no Térreo, 13,0 kN·m com 0,266 mrad (48,8·10³ kN·m/rad);
barra 25 no Subsolo, 152·10³ kN·m/rad. A razão entre ela e a ligação do P23 (19 × 30) na mesma viga bate a 1 % com a P1
de Capo = Lapo = corda do círculo no eixo da viga, 2·√(0,20² − 0,148²) = 0,269 m; com o diâmetro (0,40) a mola saía
3,5 × mais rígida e o P23, na outra ponta do vão, recebia menos momento.

Caso (cálculo à mão): Fundação 0, Piso 1 a 3 m. P1 (0; 0) e P3 (8; 0), 20 × 20; P2 circular Ø 40 em (4; 0,148). VA 19/50
de (0; 0) a (8; 0). Corda no eixo: c = 2·√(0,04 − 0,148²) = 0,26904. P1 no P2 (D-188):
I = 0,75 · mín(1,5 · 0,19; c) · c³ / 12 · (1/3) / REDMOL (1,0) / fator do módulo (1,1)
  = 0,75 · 0,26904 · 0,019474 / 12 · 0,33333 / 1,1 = 9,92·10⁻⁵ m⁴ (o círculo é um polígono: tolerância de 2 %).
Contraprova: com `portico_p1_corda_circular` 0, Capo = Lapo = 0,40: I = 0,75 · 0,285 · 0,064 / 12 / 3 / 1,1 = 3,45·10⁻⁴."""
import pytest

from estructo.analitico import portico
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from test_portico_viga_cobre_pilar_d1525 import _pilar, _topo_do_pilar


def _inercias(**crit):
    ed = Edificio("D-2044", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                      Pavimento("Piso 1", 3.0, 3.0, "Cobertura")])
    fund, piso = ed.pavimentos
    _pilar(ed, "P1", 0.0, 0.0, fund, fund)
    _pilar(ed, "P3", 8.0, 0.0, fund, fund)
    p2 = _pilar(ed, "P2", 4.0, 0.148, fund, fund)
    p2.forma = "Circular"
    for lc in p2.lances:
        lc.b, lc.h = 0.40, 0.40
    va = el.Viga("VA", b=0.19, h=0.50, pontos=[(0.0, 0.0), (8.0, 0.0)])
    piso.vigas.append(va)
    proj = Projeto(edificios=[ed])
    proj.criterios = [Criterio(k, float(v), "edifício", ed.id) for k, v in crit.items()]
    snap = portico.gerar(proj, ed)
    topo = _topo_do_pilar(snap, p2)
    saida = []
    for b in snap.barras:
        if not b.origem or b.origem[0].elemento_id != va.id:
            continue
        for no, mola in ((b.no_i, b.mola_i), (b.no_j, b.mola_j)):
            if no == topo.id and mola is not None:
                saida.append(mola.inercia)
    return saida


def test_p1_da_viga_fora_do_centro_do_pilar_circular_pela_corda():
    inercias = _inercias()
    assert len(inercias) == 2
    for i in inercias:
        assert i == pytest.approx(0.75 * 0.26904 * 0.26904 ** 3 / 12 / 3 / 1.1, rel=0.02)


def test_sem_o_criterio_p1_pelo_diametro():
    inercias = _inercias(portico_p1_corda_circular=0)
    assert len(inercias) == 2
    for i in inercias:
        assert i == pytest.approx(0.75 * 0.285 * 0.40 ** 3 / 12 / 3 / 1.1, rel=0.02)
