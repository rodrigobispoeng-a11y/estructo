"""Edifício de teste das rodadas de validação contra o TQS (tools/edificio_teste_tqs.py, pedido de 29/11/2026)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from estructo.geometria.solidos import contorno_do_pilar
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
    pv = projeto_teste(horizontais=False)
    vert = ida.pacote(pv.edificios[0], pv)["analise"]
    assert vert["acoes_horizontais"] is False and vert["vento"] is None     # rodada só vertical (sem vento/desaprumo)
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
    assert {op[5] for op in pil if op[2] in ("P1", "P5")} == {"R"}
    proj_lu = projeto_teste(l_u=True)
    ops_lu, _ = mt.plano(json.loads(json.dumps(ida.pacote(proj_lu.edificios[0], proj_lu))))
    assert {op[5] for op in ops_lu if op[0] == "pilar" and op[2] in ("P1", "P5")} == {"P"}
    assert next(op for op in pil if op[2] == "P6")[6:8] == (20.0, 200.0)
    p2 = [op for op in pil if op[2] == "P2"]
    assert [(op[6], op[10], op[11]) for op in p2] == [(30.0, "Fundação", "Piso 3"), (25.0, "Tipo", "Cobertura")]
    assert ("cruzamento", "Tipo", (750.0, 500.0), "V5", "V9") in ops
    assert not any("D-991" in a for a in avisos)          # apoio escolhido no Estructo, igual nos dois programas
    proj_x = projeto_teste(d991=True)
    ops_x, avisos_x = mt.plano(json.loads(json.dumps(ida.pacote(proj_x.edificios[0], proj_x))))
    assert ("cruzamento", "Tipo", (750.0, 500.0), "V5", "V9") in ops_x
    assert any("V5 (mais alta) recebe V9 (D-991)" in a for a in avisos_x)


def _dentro(pt, pol):
    x, y = pt
    d = False
    for (x1, y1), (x2, y2) in zip(pol, pol[1:] + pol[:1]):
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            d = not d
    return d


def test_encontro_das_vigas_cai_no_concreto_do_l_e_do_u():
    """Rodada base de 29/11: com a caixa centrada no encontro das vigas, o nó (20; 0) caía no vazio do U e o TQS não
    ligava as vigas ao P5 (FXEXTME parou na Cobertura). O canto do L e a alma do U ficam sobre o encontro."""
    e = projeto_teste(l_u=True).edificios[0]
    for nome, no in (("P1", (0.0, 0.0)), ("P5", (20.0, 0.0))):
        p = next(q for q in e.pilares if q.nome == nome)
        for lc in p.lances:
            pol = list(contorno_do_pilar(p, lc))
            assert _dentro(no, pol), (nome, pol)
            assert _dentro((no[0] + (0.1 if nome == "P1" else 0.0), no[1] + 0.01), pol)


def test_parte2_piso_2_nervurado_com_capiteis_furo_e_shaft():
    proj = projeto_teste(parte2=True)
    assert not [p for p in validar(proj) if p.severidade == "erro"]
    pac = json.loads(json.dumps(ida.pacote(proj.edificios[0], proj)))
    piso2 = next(p for p in pac["plantas"] if p["nome"] == "Piso 2")
    assert [v["nome"] for v in piso2["vigas"]] == ["V1", "V2", "V3", "V4"]          # laje lisa: só as de borda
    (laje,) = piso2["lajes"]
    n = laje["nervura"]
    assert laje["espessura"] == 30.0 and n["x"] == pytest.approx([12.0, 50.5, 7.0])
    assert len(n["capiteis"]) == 3 and len(laje["furos"]) == 2 and len(n["vazios"]) > 300
    ops, _ = mt.plano(pac)
    assert sum(op[0] == "capitel" for op in ops) == 3 and sum(op[0] == "furo" for op in ops) == 2
