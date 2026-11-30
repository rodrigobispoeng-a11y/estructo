"""U.15k (28/11/2026): memória da sapata corrida sob parede pelo processamento (pedido do Eng. Rodrigo: memorial passo a
passo, com o passo que não atende apontado). A memória escreve o `corrida.ResultadoCorrida`, sem recalcular.

Oráculo à mão: o caso de `test_sapata_corrida.py` (parede bw = 20 cm, q = 200 kN/m, σadm = 200 kPa, Df = 1,00 m,
h = 40 cm, c = 3 cm, C25, CA-50, Ø10, γc = 25, γsolo = 18, γf = 1,4):
- B = 1,15 m; σ = (200 + 25·1,15·0,40 + 18·0,95·0,60)/1,15 = 192,83 kPa = 19,66 tf/m² ≤ 200 kPa = 20,39 tf/m²;
- (B − bw)/3 = 0,317 m ≤ h = 0,40 → rígida (22.6.1);
- As,mín = 0,15 %·100·40 = 6,00 cm²/m governa (As,calc = 1,97); Ø10 c/13: As,ef = 0,7854/0,13 = 6,04 cm²/m;
- VSd = 1,4·200/1,15·0,475 = 115,65 kN/m = 11,79 tf/m; VRd2 = 0,27·(1 − 25/250)·(25 000/1,4)·0,365 = 1583,8 kN/m;
- distribuição: máx(6,00/5; 0,9; 0,5·0,15 %·40·100) = 3,00 cm²/m; 5 Ø10 em 1,15 m = 5·0,7854/1,15 = 3,41 cm²/m.
"""
from __future__ import annotations

import pytest
from test_sapata_corrida_modelo import _corrida, _edificio

from estructo import memoria as me
from estructo.fundacoes.sapatas import memoria_sapata as ms
from estructo.fundacoes.sapatas import processamento as ps

KN_TF = 9.80665


def _memoria(**kw):
    proj, ed = _edificio()
    fund = ed.pavimentos[0]
    fund.sapatas.append(_corrida(**kw))
    item = ps.calcular_corrida(proj, ed, fund.id, fund.sapatas[0])
    return ed, item, ms.memoria_da_corrida(ed, item)


def _verif(m, nome):
    return next(b for s in m.secoes for b in s.blocos if isinstance(b, me.Verificacao) and b.nome == nome)


def test_corrida_passo_a_passo_contra_a_conta_a_mao():
    _ed, _item, m = _memoria()
    assert m.elemento == "Sapata corrida SC1" and m.situacao == me.ATENDE
    assert [s.titulo for s in m.secoes] == [
        "Dados da sapata corrida", "Solo (NBR 6122:2022, 7.6.2)", "Rigidez (22.6.1)", "Flexão (CEB-70, 17.3.5.2.1)",
        "Força cortante (19.5.3.1)", "Armadura de distribuição (Tabela 19.1)"]
    sigma = (200 + 25 * 1.15 * 0.40 + 18 * 0.95 * 0.60) / 1.15
    v = _verif(m, "Pressão no solo")
    assert v.solicitante == pytest.approx(sigma / KN_TF, rel=1e-6) and v.resistente == pytest.approx(200 / KN_TF)
    assert "rígida" in m.secoes[2].blocos[0].texto and "0,32 m ≤ h = 0,40" in m.secoes[2].blocos[0].texto
    f = _verif(m, "Armadura principal (transversal à parede)")
    assert f.solicitante == pytest.approx(0.0015 * 100 * 40) and f.resistente == pytest.approx(0.7854 / 0.13, rel=1e-4)
    vrd = 0.27 * (1 - 25 / 250) * 25000 / 1.4 * 0.365
    c = _verif(m, "Compressão diagonal na face da parede")
    assert c.solicitante == pytest.approx(1.4 * 200 / 1.15 * 0.475 / KN_TF, rel=1e-6)
    assert c.resistente == pytest.approx(vrd / KN_TF, rel=1e-6)
    d = _verif(m, "Distribuição ao longo da parede")
    assert d.solicitante == pytest.approx(3.00) and d.resistente == pytest.approx(5 * 0.7854 / 1.15, rel=1e-4)


def test_corrida_estreita_aponta_o_solo():
    """σadm = 100 kPa com B = 1,15 m fixo: σ = 192,83 kPa > 100 → o passo 2 não atende."""
    _ed, _item, m = _memoria(tensao_admissivel=100.0, largura=1.15)
    falhas = {k: v.nome for k, _t, v in m.falhas()}
    assert falhas.get(2) == "Pressão no solo"
    assert any("largura mínima" in b.texto for b in m.secoes[1].blocos if isinstance(b, me.Aviso))


def test_corrida_entra_no_memorial_de_fundacoes():
    from estructo.aplicacoes import memorias as mm
    ed, item, _m = _memoria()
    proc = ps.ProcessamentoSapatas({}, [], corridas={item.sapata_id: item})
    assert [m.elemento for m in mm.memorias_de_fundacoes(ed, {"sapatas": proc})] == ["Sapata corrida SC1"]
    assert len(mm.memorias_de_fundacoes(ed, {"sapatas": proc}, nomes=["SC1"])) == 1
