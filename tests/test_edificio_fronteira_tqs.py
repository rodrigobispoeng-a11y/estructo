"""Edifício de casos de fronteira para as rodadas contra o TQS (tools/edificio_fronteira_tqs.py, pedido de 29/11/2026)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

from estructo.modelo import validar
from estructo.tqs import ida
from tools.edificio_fronteira_tqs import projeto_fronteira

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "tqs_ponte"))
import montar_no_tqs as mt  # noqa: E402


def _plano():
    proj = projeto_fronteira()
    assert not [p for p in validar(proj) if p.severidade == "erro"]
    pac = json.loads(json.dumps(ida.pacote(proj.edificios[0], proj)))
    return pac, *mt.plano(pac)


def test_fronteira_pilares_de_transicao_morte_e_secoes():
    _, ops, _ = _plano()
    pil = {(op[2], op[13]): op for op in ops if op[0] == "pilar"}
    assert pil[("P7", 0)][10] == "Piso 1" and pil[("P7", 0)][16] == "Viga"          # nasce na V2 do Piso 1
    assert pil[("P2", 0)][11] == "Piso 1" and ("P2", 1) not in pil                   # morre no Piso 1
    assert pil[("P3", 1)][6:8] == (20.0, 40.0) and pil[("P3", 1)][10] == "Piso 2"    # mudança de seção
    assert pil[("P4", 0)][5] == "C" and pil[("P5", 0)][8] == 0.0                    # circular; P5 sem giro
    proj = projeto_fronteira(girado=True)
    ops_g, _ = mt.plano(json.loads(json.dumps(ida.pacote(proj.edificios[0], proj))))
    assert next(op for op in ops_g if op[0] == "pilar" and op[2] == "P5")[8] == 30.0


def test_fronteira_balanco_cargas_e_vento_com_excentricidade():
    pac, ops, avisos = _plano()
    # ponta do balanço: canto em L fora de pilar, apoio escolhido no Estructo (V6 apoia em V1 e V2)
    assert ("cruzamento", "Cobertura", (1400.0, 0.0), "V1", "V6") in ops
    assert ("cruzamento", "Cobertura", (1400.0, 600.0), "V2", "V6") in ops
    assert not any("D-991 estendida ao L" in a for a in avisos)
    # acima do P2 (que morre no Piso 1) a V4 termina no meio da V1: T
    assert ("cruzamento", "Piso 2", (600.0, 0.0), "V1", "V4") in ops
    assert ("carga_linear", "Piso 2", (100.0, 300.0), (500.0, 300.0), 0.5, 0.0, ()) in ops
    assert ("carga_concentrada", "Piso 2", (900.0, 300.0), 5.0, 0.0, ()) in ops
    l3 = next(op for op in ops if op[0] == "laje" and op[1] == "Piso 1" and op[2] == "L3")
    assert l3[6:8] == (10.0, 5.0)
    v = pac["analise"]["vento"]
    assert (v["categoria"], v["classe"], v["s1"], v["excentricidade"]) == ("I", "C", 1.1, 7.5)
