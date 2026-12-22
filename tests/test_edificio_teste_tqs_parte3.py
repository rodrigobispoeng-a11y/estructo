"""S.5: parte 3 do edifício de teste do CT-D4 (treliçadas e PavPlus no Piso 3) monta e a grelha do Piso 3 resolve.

Contagem à mão (sem o código do Estructo):
- L1, treliçada com vigotas em x no painel y 0–5: linhas de vigota a meio intereixo do contorno, y = 0,21 + 0,42·k
  < 5,00 → k = 0 … 11: 12 linhas em x (K.3d3a, D-95: a primeira a meio intereixo do contorno).
- L2, vigotas em y no painel x 0–5: o mesmo, 12 linhas em y, x = 0,21 … 4,83.
- L5, PavPlus: cubetas de 0,61 m; espaço livre entre as faces das vigas (b 0,15) menos o afastamento de 0,05 m de cada
  lado: 5,00 − 2·(0,075 + 0,05) = 4,75 m → no máximo ⌊4,75 / 0,61⌋ = 7 cubetas por fila, 49 no painel.
- Equilíbrio da grelha (Permanente, só carga de laje 0,20 tf/m²): Σ reações = 0,20·g·(área carregada), a mesma do
  Piso 3 todo maciço (o tipo da laje não muda a carga adicional por área).
"""
import math

import pytest

from estructo.vigas import processamento as vp
from tools import edificio_teste_tqs as et


def _piso3():
    proj = et.projeto_teste(parte2=True, parte3=True)
    ed = proj.edificios[0]
    return proj, ed, next(p for p in ed.pavimentos if p.nome == "Piso 3")


def test_tipos_das_lajes_do_piso_3():
    _proj, _ed, p3 = _piso3()
    por_nome = {lj.nome: lj for lj in p3.lajes}
    assert por_nome["L1"].tipo == por_nome["L2"].tipo == "Treliçada"
    assert por_nome["L1"].espessura == pytest.approx(0.16) and por_nome["L2"].nervura.angulo == 90.0
    assert por_nome["L5"].tipo == "Nervurada" and por_nome["L5"].espessura == pytest.approx(0.20)
    assert 0 < len(por_nome["L5"].nervura.vazios) <= 49
    assert {lj.tipo for n, lj in por_nome.items() if n not in ("L1", "L2", "L5")} == {"Maciça"}


def _linhas(snap, laje_id, direcao):
    k = 1 if direcao == "x" else 0
    saida = set()
    for b in snap.barras:
        if b.tipo != "grelha_laje" or not any(o.elemento_id == laje_id for o in b.origem):
            continue
        na, nc = snap.no(b.no_i), snap.no(b.no_j)
        a, c = (na.x, na.y), (nc.x, nc.y)
        if (direcao == "x" and abs(a[1] - c[1]) < 1e-9) or (direcao == "y" and abs(a[0] - c[0]) < 1e-9):
            saida.add(round(a[k], 6))
    return sorted(saida)


def test_grelha_do_piso_3_resolve_com_as_vigotas():
    proj, ed, p3 = _piso3()
    # D-2358: com as cargas da nervurada como o TQS a L5 leva 1,01 × a carga por área (o fator da nervurada); este
    # oráculo é o da carga por área igual à da maciça, sem o fator
    from estructo.modelo import Criterio
    proj.criterios.append(Criterio("grelha_cargas_nervurada_tqs", False, "edifício", ed.id))
    # D-2412: as bordas da treliçada a 1,01·p·b somam 1,01·p·A; este oráculo é o da carga igual à da maciça
    proj.criterios.append(Criterio("cargas_trelicada_bordas_tqs", False, "edifício", ed.id))
    proc = vp.resolver_grelha(proj, ed, p3.id)
    assert not proc.snapshot.erros
    l1 = next(lj for lj in p3.lajes if lj.nome == "L1")
    l2 = next(lj for lj in p3.lajes if lj.nome == "L2")
    esperadas = [round(0.21 + 0.42 * k, 6) for k in range(12)]
    assert [y for y in _linhas(proc.snapshot, l1.id, "x") if y in esperadas] == esperadas
    assert [x for x in _linhas(proc.snapshot, l2.id, "y") if x in esperadas] == esperadas
    # a mesma carga por área nos mesmos painéis: Σ reações do Permanente igual à do Piso 3 todo maciço
    macico = et.projeto_teste(parte2=True)
    ed0 = macico.edificios[0]
    p30 = next(p for p in ed0.pavimentos if p.nome == "Piso 3")
    proc0 = vp.resolver_grelha(macico, ed0, p30.id)
    soma = sum(v[2] for v in proc.resultados["Permanente"].reacoes.values())
    soma0 = sum(v[2] for v in proc0.resultados["Permanente"].reacoes.values())
    assert soma == pytest.approx(soma0, rel=1e-6) and soma > 0


def test_blocos_da_trelicada_s5d3():
    """S.5d3: com `blocos_trelicada`, a treliçada ganha os blocos de EPS de 1,20 m. Conta à mão: entre as faces das vigas
    (b 0,15) cabem 5,00 − 0,15 = 4,85 m ≥ 4·1,20 = 4,80 → 4 blocos por fileira; fileiras a cada intereixo de 0,42 m
    na mesma largura livre: ⌊4,85 / 0,42⌋ = 11 → no máximo 44 por laje; menos onde o pilar-parede P6 corta."""
    proj = et.projeto_teste(parte2=True, parte3=True, blocos_trelicada=True)
    p3 = next(p for p in proj.edificios[0].pavimentos if p.nome == "Piso 3")
    for nome in ("L1", "L2"):
        laje = next(lj for lj in p3.lajes if lj.nome == nome)
        assert laje.tipo == "Treliçada" and laje.nervura.forma.comprimento == pytest.approx(1.20)
        assert 40 <= len(laje.nervura.vazios) <= 44


def test_blocos_da_trelicada_como_o_tqs_s5d4():
    """S.5d4: os blocos na arrumação do modelo do TQS da rodada S.5d (gerador puro da PONTE). Conta à mão na L1 (vigotas
    em x, faces das vigas em 0,075 e 4,925): ⌊(4,85 − 0,09)/(0,33 + 0,09)⌋ = 11 fileiras; sobra 4,85 − 11·0,33 −
    10·0,09 = 0,32 → 0,16 em cada borda: primeira fileira de 0,235 a 0,565 (centro 0,40), última de 4,435 a 4,765
    (centro 4,60). Ao longo da vigota, 4 peças de 1,20 a partir de 0,075 (a quinta, de 0,05, sai)."""
    proj = et.projeto_teste(parte2=True, parte3=True, blocos_trelicada=True)
    p3 = next(p for p in proj.edificios[0].pavimentos if p.nome == "Piso 3")
    laje = next(lj for lj in p3.lajes if lj.nome == "L1")
    fileiras = sorted({round(v.centro[1], 6) for v in laje.nervura.vazios})
    assert len(fileiras) == 11
    assert fileiras[0] == pytest.approx(0.40) and fileiras[-1] == pytest.approx(4.60)
    inteiras = sorted({round(v.centro[0], 6) for v in laje.nervura.vazios if not v.medida_x})
    assert inteiras == pytest.approx([0.675, 1.875, 3.075, 4.275])
