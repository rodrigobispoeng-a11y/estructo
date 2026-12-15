"""VI.11z7 (D-2330, 15/12/2026): no PÓRTICO, o peso próprio das vigas é γ·bw·h por metro em cada barra deformável e o
dos pilares γ·A em cada barra do lance, de nó a nó, como o FOR*.POR do TQS V26 (obra-padrão, caso «Peso Próprio»:
FUZLL 0,300 tf/m = 2,5·0,20·0,60 nas vigas 20 × 60; FUXLL 0,312 tf/m = 2,5·0,125 no P2 do 1.º lance, 0,936 tf em 3,0 m).
Antes, o volume sem os encontros (somatório) espalhado pelas barras.

Oráculo à mão sobre o caso do K.4a/K.4b (`test_cargas_k4a`): laje 4,00 × 2,50 m, vigas 20 × 50 nos quatro lados,
pilares 20 × 20 nos cantos (lance de 0 a 3,0 m), γ = 25 kN/m³, mais a V5 20 × 50 de (2,0; 0) a (2,0; 2,5), apoiada
nas V1 e V2 pelo meio:
- V5 pela seção: 25·0,20·0,50 = 2,5 kN/m no comprimento de eixo a eixo das V1 e V2, 2,50 m (o nó do cruzamento das vigas
  não tem trecho rígido) → 6,25 kN. Pelo volume sem os encontros: os 0,10 m de cada ponta dentro das V1 e V2 ficam com
  elas (ID menor), (2,50 − 0,20)·0,20·0,50·25 = 5,75 kN;
- pilares: 25·0,20·0,20 = 1,0 kN/m de nó a nó, 3,0 m → 3,0 kN cada (igual ao prisma do lance, que nasce na cota 0)."""
import pytest

from estructo.analitico import cargas as cg
from estructo.analitico import portico
from estructo.modelo import Criterio
from estructo.modelo import elementos as el

from test_cargas_k4a import _caso, _pilares

GAMA = 25.0


def _portico(regra: bool):
    proj, ed, tipo, _laje = _caso()
    _pilares(ed)
    tipo.vigas.append(el.Viga("V5", id="V5", b=0.20, h=0.50, pontos=[(2.0, 0.0), (2.0, 2.5)]))
    proj.criterios.append(Criterio("portico_pp_pela_secao", regra, "edifício", ed.id))
    return cg.carregar_portico(proj, ed, portico.gerar(proj, ed))


def _pp_do_elemento(s, nome: str) -> float:
    geo = cg._Geometria(s)
    return sum(-c.q[2] * geo.trecho(c.barra_id)[2] for c in s.cargas
               if c.caso == "PP" and c.origem[0].elemento_id in {nome} | {f"{nome}"})


def _ids(s, motivo):
    return {b.origem[0].elemento_id for b in s.barras if b.tipo == "portico" and b.origem[0].motivo == motivo}


def test_viga_apoiada_em_viga_pesa_pela_secao_de_eixo_a_eixo():
    s = _portico(True)
    assert _pp_do_elemento(s, "V5") == pytest.approx(GAMA * 0.20 * 0.50 * 2.50, rel=1e-9)       # 6,25 kN
    barras = {b.id: b for b in s.barras}
    for c in s.cargas:
        if c.caso == "PP" and c.origem[0].elemento_id.startswith("V"):
            assert barras[c.barra_id].tipo == "portico"
            assert -c.q[2] == pytest.approx(GAMA * 0.20 * 0.50, rel=1e-12)                     # 2,5 kN/m


def test_pilar_pesa_gama_vezes_area_de_no_a_no():
    s = _portico(True)
    pilares = _ids(s, "lance_pilar")
    assert len(pilares) == 4
    for pid in pilares:
        assert _pp_do_elemento(s, pid) == pytest.approx(GAMA * 0.20 * 0.20 * 3.0, rel=1e-9)     # 3,0 kN


def test_criterio_desligado_volta_ao_volume_sem_os_encontros():
    s = _portico(False)
    assert _pp_do_elemento(s, "V5") == pytest.approx(GAMA * (2.50 - 0.20) * 0.20 * 0.50, rel=1e-9)  # 5,75 kN
