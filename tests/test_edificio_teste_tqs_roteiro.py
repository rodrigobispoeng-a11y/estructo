"""Fechamento do CT-D4 (05/12/2026): o edifício de teste com as medidas do roteiro (`--roteiro`), montado pela ida.

Medidas copiadas à mão da seção 2 de `docs/validacao/casos/ROTEIRO-CT-D4-EDIFICIO-UNICO.md` (sem o código):
- Piso 2: capitéis de 2,20 × 2,20 no P7 (5; 5), de 1,60 × 1,60 no P8 (10; 5) e de 2,20 × 2,20 com centro em
  (15,30; 5,00) no P9; furo de x 6,50 a 7,10 e y 1,80 a 3,00; shaft de x 12,00 a 13,20 e y 7,50 a 8,30.
  Em cm (a ida escreve cm): capitel do P7 de 390 a 610 em x; do P8 de 920 a 1080; do P9 de 1420 a 1640.
- Piso 1: furo de x 10,45 a 10,65 e y 4,90 a 5,10 (borda a 0,30 da face direita do P8, que vai até 10,15) e o shaft.
- Piso 3: furo de x 3,00 a 3,60 e y 2,80 a 3,40 na treliçada L1 (painel x 0–5, y 0–5) e o shaft no painel x 10–15,
  y 5–10.
- Carga do Piso 1 (laje lisa, só a carga adicional permanente de 0,20 tf/m²): o furo e o shaft tiram 0,20 × 0,20 +
  1,20 × 0,80 = 0,04 + 0,96 = 1,00 m² da área carregada, então Σ reações cai 0,20 × 9,80665 × 1,00 = 1,961 kN em
  relação ao mesmo piso sem as aberturas.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from estructo.modelo import validar
from estructo.tqs import ida
from estructo.vigas import processamento as vp
from tools.edificio_teste_tqs import projeto_teste

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "tqs_ponte"))
import montar_no_tqs as mt  # noqa: E402


@pytest.fixture(scope="module")
def roteiro():
    return projeto_teste(parte2=True, parte3=True, blocos_trelicada=True, roteiro=True)


def _caixa(pol):
    xs, ys = [q[0] for q in pol], [q[1] for q in pol]
    return tuple(round(v, 6) for v in (min(xs), min(ys), max(xs), max(ys)))


def test_roteiro_valido_e_com_as_aberturas_do_roteiro(roteiro):
    assert not [p for p in validar(roteiro) if p.severidade == "erro"]
    pavs = {p.nome: p for p in roteiro.edificios[0].pavimentos}
    (l1,) = pavs["Piso 1"].lajes
    assert sorted(_caixa(f) for f in l1.furos) == [(10.45, 4.9, 10.65, 5.1), (12.0, 7.5, 13.2, 8.3)]
    (l2,) = pavs["Piso 2"].lajes
    assert sorted(_caixa(f) for f in l2.furos) == [(6.5, 1.8, 7.1, 3.0), (12.0, 7.5, 13.2, 8.3)]
    assert sorted(_caixa(c) for c in l2.nervura.capiteis) == [(3.9, 3.9, 6.1, 6.1), (9.2, 4.2, 10.8, 5.8),
                                                             (14.2, 3.9, 16.4, 6.1)]
    p3 = {lj.nome: lj for lj in pavs["Piso 3"].lajes}
    assert [_caixa(f) for f in p3["L1"].furos] == [(3.0, 2.8, 3.6, 3.4)]
    assert [_caixa(f) for f in p3["L6"].furos] == [(12.0, 7.5, 13.2, 8.3)]


def test_blocos_da_trelicada_nao_caem_no_furo(roteiro):
    p3 = next(p for p in roteiro.edificios[0].pavimentos if p.nome == "Piso 3")
    laje = next(lj for lj in p3.lajes if lj.nome == "L1")
    pac = json.loads(json.dumps(ida.pacote(roteiro.edificios[0], roteiro)))
    (lj,) = [x for x in next(p for p in pac["plantas"] if p["nome"] == "Piso 3")["lajes"] if x["nome"] == "L1"]
    assert lj["nervura"]["trelicada"] and len(lj["furos"]) == 1
    for v in lj["nervura"]["vazios"]:                               # cm; furo de 300 a 360 × 280 a 340
        (cx, cy), dx, dy = v["centro"], v["dx"], v["dy"]
        assert not (cx - dx / 2 < 360 - 1e-6 and 300 < cx + dx / 2 - 1e-6
                    and cy - dy / 2 < 340 - 1e-6 and 280 < cy + dy / 2 - 1e-6), v
    # o gerador do Estructo faz o mesmo recorte
    for v in laje.nervura.vazios:
        assert not (2.8 < v.centro[1] < 3.4 and 3.0 < v.centro[0] < 3.6)


def test_ida_leva_capiteis_e_furos_do_roteiro(roteiro):
    pac = json.loads(json.dumps(ida.pacote(roteiro.edificios[0], roteiro)))
    plantas = {p["nome"]: p for p in pac["plantas"]}
    assert len(plantas["Piso 1"]["lajes"][0]["furos"]) == 2
    caps = sorted(round(min(q[0] for q in c)) for c in plantas["Piso 2"]["lajes"][0]["nervura"]["capiteis"])
    assert caps == [390, 920, 1420]
    ops, _ = mt.plano(pac)
    assert sum(op[0] == "capitel" for op in ops) == 3 and sum(op[0] == "furo" for op in ops) >= 6


def test_carga_do_piso_1_desconta_o_furo_e_o_shaft(roteiro):
    def soma(proj):
        ed = proj.edificios[0]
        p1 = next(p for p in ed.pavimentos if p.nome == "Piso 1")
        proc = vp.resolver_grelha(proj, ed, p1.id)
        assert not proc.snapshot.erros
        return abs(sum(v[2] for v in proc.resultados["Permanente"].reacoes.values()))
    sem = soma(projeto_teste(parte2=True, parte3=True, blocos_trelicada=True))
    assert sem - soma(roteiro) == pytest.approx(0.20 * 9.80665 * 1.00, rel=1e-3)


def test_pavplus_vai_com_a_forma_do_catalogo_do_tqs():
    """R4g (05/12/2026): a L5 PavPlus da parte 3 saiu para o TQS com a fôrma genérica (HN 25 e INER de outra fôrma).
    A fôrma Impacto 10+10 com capa de 10 cm tem par no FABNER.DAT: «PavPlus 61x61x10 C 10 H 10» (rodada S.5d); as
    nervuradas sem par seguem sem `catalogo_tqs` (a montagem usa a genérica, D-992)."""
    proj = projeto_teste(parte2=True, parte3=True)
    pac = json.loads(json.dumps(ida.pacote(proj.edificios[0], proj)))
    p3 = next(p for p in pac["plantas"] if p["nome"] == "Piso 3")
    l5 = next(x for x in p3["lajes"] if x["nome"] == "L5")
    assert l5["nervura"]["catalogo_tqs"] == ["Impacto", "PavPlus 61x61x10 C 10 H 10"]
    p2 = next(p for p in pac["plantas"] if p["nome"] == "Piso 2")
    assert "catalogo_tqs" not in p2["lajes"][0]["nervura"]
