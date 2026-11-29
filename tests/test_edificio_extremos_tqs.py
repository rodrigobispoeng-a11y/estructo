"""Edifício de casos extremos para as rodadas contra o TQS (tools/edificio_extremos_tqs.py, pedido de 29/11/2026)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from estructo.modelo import validar
from estructo.tqs import ida
from tools.edificio_extremos_tqs import Y30, projeto_extremos

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "tqs_ponte"))
import montar_no_tqs as mt  # noqa: E402


def _plano(**kw):
    proj = projeto_extremos(**kw)
    assert not [p for p in validar(proj) if p.severidade == "erro"]
    pac = json.loads(json.dumps(ida.pacote(proj.edificios[0], proj)))
    return pac, *mt.plano(pac)


def test_transicao_dupla_e_pilar_no_balanco():
    _, ops, _ = _plano()
    pil = {(op[2], op[13]): op for op in ops if op[0] == "pilar"}
    for nome in ("P7", "P8"):                                       # nascem em viga no Piso 1
        assert pil[(nome, 0)][10] == "Piso 1" and pil[(nome, 0)][16] == "Viga"
    # a V5 (que recebe o P7) apoia nas vigas V1 e V2, sem pilar embaixo: T escolhido no Estructo
    assert ("cruzamento", "Piso 1", (400.0, 0.0), "V1", "V5") in ops
    assert ("cruzamento", "Piso 1", (400.0, 800.0), "V2", "V5") in ops
    v2 = next(op for op in ops if op[0] == "viga" and op[1] == "Piso 1" and op[2] == "V2")
    assert (1800.0, 800.0) in v2[5]                                  # balanço até x = 18 (P8 na ponta)
    l1 = next(op for op in ops if op[0] == "laje" and op[1] == "Piso 2" and op[2] == "L1")
    assert l1[7] == 20.0                                             # rebaixo de 20 cm


def test_variantes_viga_inclinada_e_pilar_parede_em_l():
    """Oráculo à mão: V7 da Cobertura a 30° de (8; 0) até x = 16 → y = 8·tg 30° = 4,6188 m; L de 100 × 100 com abas
    de 20 e caixa deslocada 40 cm: cantos de −10 a 90 cm, o encontro de V1 e V3 em (0; 0) cai no canto de concreto."""
    assert Y30 == pytest.approx(4.6188, abs=1e-4)
    _, ops, _ = _plano(inclinada=True)
    v7 = {op[1]: op for op in ops if op[0] == "viga" and op[2] == "V7"}
    assert set(v7) == {"Piso 2", "Cobertura"}
    assert ("cruzamento", "Cobertura", (1600.0, 461.88), "V6", "V7") in ops
    _, ops_sem, _ = _plano()
    assert not any(op[0] == "viga" and op[2] == "V7" for op in ops_sem)
    pac, ops_l, _ = _plano(em_l=True)
    p1 = next(op for op in ops_l if op[0] == "pilar" and op[2] == "P1")
    assert p1[5] == "P"
    lance = pac["pilares"][0]["lances"][0]
    assert [-10.0, -10.0] in lance["poligono"] and [10.0, 10.0] in lance["poligono"]
