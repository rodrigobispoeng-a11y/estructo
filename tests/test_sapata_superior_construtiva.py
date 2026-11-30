"""Armadura construtiva na face superior (pedido do Eng. Rodrigo de 27/11/2026, captura da S1 associada de divisa):
com a superior de cálculo só em x, o topo recebe barras construtivas em y.

Regra: armadura secundária de flexão, NBR 6118:2023, Tabela 19.1 (≥ 20 % da principal, ≥ 0,9 cm²/m, ≥ 0,5·ρmín·h) e
espaçamento ≤ 33 cm (20.1); a mesma da distribuição da sapata de divisa no SapataCalc. Oráculo à mão, S1 de
6,25 × 1,20 × 0,60 m, c = 3 cm, C25, superior de cálculo 9 ø 12,5 em x (largura 1,20 m):
- ab = π·1,25²/4 = 1,2272 cm²; 20 %: 9 × 1,2272 / 1,20 / 5 = 1,84 cm²/m; mínimo 0,9 cm²/m;
- ρmín (Tabela 17.3, C25) = 0,150 % → 0,5 × 0,0015 × 60 cm × 100 cm = 4,50 cm²/m (governa);
- bitola Ø 8 (Eng. Rodrigo, 27/11/2026, D-621: «mínima, Ø8mm»), ab = π·0,8²/4 = 0,50265 cm²;
- n por área: 4,50 × 6,25 / 0,50265 = 55,95 → 56; n por espaçamento: (625 − 6 − 0,8) = 618,2 cm / 33 = 18,7 → 19
  intervalos → 20 barras; adota 56, s = 618,2 / 55 = 11,24 cm.
Reta e pernas (Eng. Rodrigo, 27/11/2026: «pode aumentar até o limite em que não houver interferência»): as da
inferior paralela (N2 em y), como o porta-estribos da D-427, sem o recuo D-382; a perna desce até apoiar na malha
inferior, então fica no máximo a da inferior menos o apoio.
"""
from __future__ import annotations

import pytest

from estructo.aplicacoes import sapata as sp


def _dados(**kw):
    base = dict(nome="S1", B=6.25, L=1.20, h=0.60, cobrimento=0.03, fck=25.0,
                malhas={"inferior_x": sp.Malha(12.5, 9, 0.14), "inferior_y": sp.Malha(12.5, 48, 0.13),
                        "superior_x": sp.Malha(12.5, 9, 0.14)})
    base.update(kw)
    return sp.SapataDados(**base)


def test_construtiva_em_y_pela_tabela_19_1():
    chave, m = sp.superior_construtiva(_dados())
    assert chave == "superior_y"
    assert (m.phi, m.n) == (8.0, 56)
    assert m.s == pytest.approx(6.182 / 55)


def test_detalhe_ganha_a_posicao_construtiva():
    arm = sp.detalhar(_dados())
    sup = [p for p in arm.posicoes if p.face == "superior"]
    assert [(p.direcao, p.quantidade) for p in sup] == [("x", 9), ("y", 56)]
    assert "Construtiva" in sup[1].origem and sup[1].perna > 0
    (inf_y,) = [p for p in arm.posicoes if p.chave == "inferior_y"]
    assert sup[1].reta == inf_y.reta                        # 114, não mais 102
    assert inf_y.perna - 3 <= sup[1].perna <= inf_y.perna


def test_sem_construtiva_quando_nao_cabe():
    sem_sup = _dados(malhas={"inferior_x": sp.Malha(12.5, 9, 0.14), "inferior_y": sp.Malha(12.5, 48, 0.13)})
    assert sp.superior_construtiva(sem_sup) is None
    duas = _dados(malhas={**_dados().malhas, "superior_y": sp.Malha(10.0, 30, 0.2)})
    assert sp.superior_construtiva(duas) is None
    assert sp.superior_construtiva(_dados(h0=0.30)) is None          # topo inclinado (trapezoidal)


# --- dois cortes transversais na associada (Eng. Rodrigo, 27/11/2026: «um no pilar e outro no meio») ---------------
def _textos(doc):
    return [o.anotacao.texto for o in doc.objetos if getattr(o, "anotacao", None) is not None
            and getattr(o.anotacao, "texto", None)]


def test_associada_tem_corte_no_pilar_e_no_meio():
    from estructo.aplicacoes import sapata_desenho as sd
    p1 = [(-3.125, -0.2), (-2.925, -0.2), (-2.925, 0.2), (-3.125, 0.2)]          # P1 na divisa (x = −3,125)
    p2 = [(0.975, -0.2), (1.375, -0.2), (1.375, 0.2), (0.975, 0.2)]
    d = _dados(pilares=[("P1", p1), ("P2", p2)])
    # meio do vão livre entre as faces: (−2,925 + 0,975) / 2 = −0,975 m, à mão
    assert sd.corte_no_meio(d) == pytest.approx(-0.975)
    textos = _textos(sd.documento(sp.detalhar(d)))
    assert {"CORTE A-A", "CORTE B-B", "CORTE C-C"} <= set(textos)
    isolada = _dados(pilares=[("P1", p2)])
    assert sd.corte_no_meio(isolada) is None
    assert "CORTE C-C" not in _textos(sd.documento(sp.detalhar(isolada)))
