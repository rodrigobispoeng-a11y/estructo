"""D-1814 (11/12/2026, OBRA-9): na mudança de seção com o centro deslocado, o lance de cima sai do nó do lance de baixo
pelo elo rígido da D-1812, e entra na soma Σ(1/Lᵢ) da mola P1 das vigas que chegam ao nó (D-188).

Oráculo: o pórtico do TQS V22 da OBRA-9 original, Modelo VI (ESPACIAL/FOR0001.POR e .RSX, caso 6 «- VTN», pasta
privada). No P22 do Superior (34 × 40 embaixo, 34 × 19 em cima, centro deslocado 10,5 cm em y) a rigidez das ligações
medida pelos momentos e giros do .RSX (K = M/Δθ, com os momentos de engastamento das cargas do vão) é a da P1 com os
DOIS lances no Σ(1/Lᵢ): V252, V218 e V219 davam 2,12 vezes a mola do Estructo, que contava só o lance de baixo
(o lance de cima não toca o nó do pilar, sai do elo `mudanca_secao`). Com a correção a razão é 1,00 nas três.

Caso de teste: o da D-1812 (P3 40 × 40 até o Piso 1 e 40 × 12 até o Piso 2, VA 30 × 50 no Piso 1 a 10 cm do centro
do lance de baixo), mas com o lance de cima alinhado pela face +y do de baixo: centro em y = 0,24 (de 0,18 a 0,30;
o de baixo vai de −0,10 a 0,30), deslocado 0,14 m, o que cria o elo rígido. Cálculo à mão (L = 3,00 nos dois lances,
REDMOL 1,0, fator do módulo 1,1; Capo = 0,40, Lapo = 0,40, Leqv = mín(1,5 × 0,30; 0,40) = 0,40):
    dois lances:  I = 0,75 × 0,40 × 0,40³/12 × (1/3,00 + 1/3,00) / 1,0 / 1,1 = 9,6970·10⁻⁴ m⁴
    (só o de baixo, o erro antigo: metade, 4,8485·10⁻⁴ m⁴)
"""
import pytest

from estructo.modelo import elementos as el
from tests.test_portico_secao_lance_de_baixo_d1812 import I_BAIXO, _gerar, _molas_no_p3


def test_lance_de_cima_deslocado_entra_na_soma(monkeypatch):
    real = el.sincronizar_lances

    def deslocar(ed, p):
        real(ed, p)
        if p.nome == "P3" and len(p.lances) == 2:
            p.lances[1].poligono = [(-0.20, 0.08), (0.20, 0.08), (0.20, 0.20), (-0.20, 0.20)]   # y de 0,18 a 0,30
    monkeypatch.setattr(el, "sincronizar_lances", deslocar)
    snap, p3 = _gerar(None)
    assert any(b.tipo == "elo_rigido" and b.origem[0].motivo == "mudanca_secao" for b in snap.barras)
    for m in _molas_no_p3(snap, p3):
        assert m is not None and m.inercia == pytest.approx(I_BAIXO, rel=1e-9)
