"""VI.11d3c7 (D-2457, 22/12/2026): a viga plana entra no pórtico com a área da ALMA (b·h) na força normal, como o TQS
(FOR0001.POR: a seção da viga com laje tem A = 0, a da alma; a mesa só entra nas inércias), a regra que a D-2213 já
tinha para a rampa. Medido no EST-OP-CARGAS-16B (TQS V25), caso Empuxo, P1: My na base do lance 2 61,7 → 51,4 kN·m
contra 50,1 do TQS.

Oráculo à mão: viga 20 × 50 → b·h = 0,20 · 0,50 = 0,100 m² em todas as barras e conjuntos de rigidez, qualquer que
seja a mesa; as inércias não mudam com o critério."""
import pytest

from estructo.analitico import portico
from estructo.modelo import elementos as el
from test_portico_podio_norte_vi10d8m import _barras, _edificio, _pilar, _projeto


def _gerar(laje=True, **criterios):
    ed, fund, piso = _edificio()
    for nome, x, y in (("P1", 0.0, 0.0), ("P2", 6.0, 0.0), ("P3", 6.0, 5.0), ("P4", 0.0, 5.0)):
        _pilar(ed, fund, nome, x, y)
    piso.vigas.append(el.Viga("V1", id="V1", b=0.20, h=0.50, pontos=[(0.0, 0.0), (6.0, 0.0)]))
    piso.vigas.append(el.Viga("V2", id="V2", b=0.20, h=0.50, pontos=[(0.0, 5.0), (6.0, 5.0)]))
    if laje:
        piso.lajes.append(el.Laje("L1", contorno=[(0.0, 0.0), (6.0, 0.0), (6.0, 5.0), (0.0, 5.0)], espessura=0.12))
    s = portico.gerar(_projeto(ed, **criterios), ed)
    assert s.erros == []
    return s, {x.id: x for x in s.secoes}


def test_viga_plana_com_a_area_da_alma():
    s, secoes = _gerar()
    barras = _barras(s, "V1") + _barras(s, "V2")
    assert barras and all(secoes[b.secao_id].forma == "T" and secoes[b.secao_id].area > 0.11 for b in barras)
    for b in barras:
        for _c, (fa, *_r) in b.modificadores:
            assert fa * secoes[b.secao_id].area == pytest.approx(0.100, rel=1e-9)


def test_criterio_desligado_volta_a_area_da_t_e_nao_muda_as_inercias():
    s1, _ = _gerar()
    s0, _ = _gerar(portico_viga_area_da_alma=0.0)
    assert all(m[0] == 1.0 for b in _barras(s0, "V1") for _c, m in b.modificadores)
    assert [[m[1:] for _c, m in b.modificadores] for b in _barras(s0, "V1")] == \
           [[m[1:] for _c, m in b.modificadores] for b in _barras(s1, "V1")]


def test_viga_retangular_nao_muda():
    s, secoes = _gerar(laje=False)
    for b in _barras(s, "V1"):
        assert secoes[b.secao_id].area == pytest.approx(0.100, rel=1e-9)
        assert all(m[0] == 1.0 for _c, m in b.modificadores)
