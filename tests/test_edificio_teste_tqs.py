"""Edifício de teste das rodadas de validação contra o TQS (tools/edificio_teste_tqs.py, pedido de 29/11/2026)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from estructo.modelo import validar
from estructo.tqs import ida
from tools.edificio_teste_tqs import G_LAJE, projeto_teste

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "tqs_ponte"))
import montar_no_tqs as mt  # noqa: E402


def test_edificio_de_teste_valido_e_com_a_analise_ligada():
    proj = projeto_teste()
    assert not [p for p in validar(proj) if p.severidade == "erro"]
    pac = ida.pacote(proj.edificios[0], proj)
    an = pac["analise"]
    assert an["acoes_horizontais"] is True and an["p_delta"] == "nunca"
    assert [(c["angulo"], c["ca"]) for c in an["vento"]["casos"]] == [(90.0, 1.3), (270.0, 1.3), (0.0, 1.0),
                                                                      (180.0, 1.0)]
    assert projeto_teste("sempre").criterios[-1].valor == "sempre"
    # cargas redondas em tf/m² (o LDF do TQS escreve duas casas): 0,20 permanente
    laje = pac["plantas"][1]["lajes"][0]
    assert laje["cargas"]["G"] == pytest.approx(G_LAJE)


def test_plano_do_edificio_de_teste_no_tqs():
    """15 pilares (P1 em L e P5 em U como polígonos, P6 parede 20 × 200), seção reduzida a 25 × 25 a partir do Tipo
    e a V9 15/40 cruzando a V5 15/50 em X fora de pilar: a V5, mais alta, recebe (D-991)."""
    proj = projeto_teste()
    ops, avisos = mt.plano(json.loads(json.dumps(ida.pacote(proj.edificios[0], proj))))
    pil = [op for op in ops if op[0] == "pilar"]
    assert len({op[2] for op in pil}) == 15
    assert [op[5] for op in pil if op[2] in ("P1", "P5")] == ["P", "P"]
    assert next(op for op in pil if op[2] == "P6")[6:8] == (20.0, 200.0)
    p2 = [op for op in pil if op[2] == "P2"]
    assert [(op[6], op[10], op[11]) for op in p2] == [(30.0, "Fundação", "Piso 3"), (25.0, "Tipo", "Cobertura")]
    assert ("cruzamento", "Tipo", (750.0, 500.0), "V5", "V9") in ops
    assert any("V5 (mais alta) recebe V9 (D-991)" in a for a in avisos)
