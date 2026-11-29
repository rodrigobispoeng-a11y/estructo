"""Janela da faixa de estribos como a do TQS V26 (VIEE: ø, C/, ramos 2/4/6, Normal/Fechado/Duplo C, «Calcular s»,
«Calcular ø», As × As,ref; levantamento de 28/11/2026). Oráculos à mão:
- ø 8: A_ramo = π·0,8²/4 = 0,5027 cm². 2 ramos c/20: As = 2·0,5027/20·100 = 5,03 cm²/m.
- por_ramo = 0,02 cm²/cm: s = 0,5027/0,02 = 25,13 → 25,0 cm; com s_max = 20, 20.
- s = 15 e por_ramo = 0,03 cm²/cm: precisa A_ramo ≥ 0,45 cm²: ø 6,3 dá 0,312 (não), ø 8 dá 0,503 (sim) → ø 8;
  com phi_max = 6,3, nenhuma.
- Faixa de 2 ramos c/15 de 0,30 a 2,10 m (180 cm → ⌈180/15⌉ = 12 posições), bw − 2c = 14 cm, ø 6,3: para 4 ramos,
  2 estribos por posição (24 peças) de largura ⌈(14 − 0,63)·2/3 + 0,63⌉ = ⌈9,54⌉ = 10 cm; para 6 ramos, 12 externos
  de 14 cm e 24 internos de ⌊(14 − 0,63)·2/5 + 0,63⌋ = ⌊5,98⌋ = 5 cm; Em C com 2 ramos, 24 peças sem gancho."""
from __future__ import annotations

import pytest

from estructo.vigas import armacao as am
from estructo.vigas import juncao as jc


def test_areas_e_calculos_da_janela():
    assert jc.as_por_metro(8.0, 2, 20.0) == pytest.approx(5.027, abs=1e-3)
    assert jc.s_para_referencia(8.0, 0.02, 30.0) == 25.0
    assert jc.s_para_referencia(8.0, 0.02, 20.0) == 20.0
    assert jc.phi_para_referencia(15.0, 0.03, (5.0, 6.3, 8.0, 10.0)) == 8.0
    assert jc.phi_para_referencia(15.0, 0.03, (5.0, 6.3, 8.0, 10.0), phi_max=6.3) is None


def _arm():
    import dataclasses
    e = am.EstriboViga(vao=1, qtd=12, phi=6.3, ramos=2, s=15.0, b=14.0, h=44.0, gancho=am.gancho_estribo(6.3),
                       s0=0.30, s1=2.10)
    campos = {f.name: (f.default_factory() if f.default_factory is not dataclasses.MISSING
                       else None if f.default is dataclasses.MISSING else f.default)
              for f in dataclasses.fields(am.ArmacaoViga)}
    campos.update(estribos=[e], barras=[], marcas={})
    return am.ArmacaoViga(**campos)


def test_trocar_ramos_e_tipo_da_faixa():
    arm = jc._editar_estribo(_arm(), 1.0, 6.3, 15.0, ramos=4)
    (e,) = [x for x in arm.estribos]
    assert (e.ramos, e.qtd, e.b) == (4, 24, 10)
    arm6 = jc._editar_estribo(_arm(), 1.0, 6.3, 15.0, ramos=6)
    ext, inn = arm6.estribos
    assert (ext.papel, ext.qtd, ext.b) == ("externo", 12, 14.0) and (inn.papel, inn.qtd, inn.b) == ("interno", 24, 5)
    c = jc._editar_estribo(_arm(), 1.0, 6.3, 15.0, tipo="Em C").estribos[0]
    assert c.em_c and c.qtd == 24 and c.gancho == 0.0
    f = jc._editar_estribo(_arm(), 1.0, 6.3, 15.0, tipo="Fechado").estribos[0]
    assert f.fechado and f.qtd == 12
    with pytest.raises(ValueError):
        jc._editar_estribo(_arm(), 1.0, 6.3, 15.0, ramos=4, tipo="Em C")
