"""T.7d (D-4523): o C do estribo da viga importada é o da tabela de ferros do TQS, como nos pilares (D-4520).

Oráculo: linhas das tabelas `_TB.LST` do TQS, com as contas do Estructo à mão (ponta de 135°: máx(5φ; 5) + 2,5φ):
- OBRA-5 V203 N3, ø5: C = 198 na tabela e 196 no cálculo (D-1010). Aqui 20/50, cobrimento 2,5: 15 × 45 →
  ⌈2·60 + 2·6,25⌉ = ⌈132,5⌉ = 133 no cálculo e 133 + 2 = 135 na tabela.
- OBRA-15 VPROT204, 50/30, cobrimento 2, ø6,3, externo fechado e interno: 206 e 98 na tabela, 204 e 96 no cálculo (D-1768).
- OBRA-2 V122, estribos do «Det. F1» (T.10e2): na viga do teste 79 e 129 no cálculo; + 2 (ø5) = 81 e 131 na tabela.
- OBRA-2 V202 N8, ø8 fechado, 19/30, cobrimento 2: 115 na tabela, 111 no cálculo (D-1018).
"""
from __future__ import annotations

import pytest
from test_fatia_viga_grelha import caso
from test_tqs_armadura_vigas import DADOS, _f
from test_tqs_furo_viga_t10e2 import _desenho

from estructo.aplicacoes import detalhar as dtl
from estructo.tqs import armadura_vigas as av
from estructo.tqs import conferencia as cf
from estructo.tqs import editor as ed
from estructo.vigas import processamento as pr


def _com(estribo, tabela):
    proj, edf, ter, v = caso(q=20.0)
    v.armadura_tqs = {**DADOS, "ferros": [f for f in DADOS["ferros"] if f["tipo"] == "reto"] + [estribo], "tabela": tabela}
    return proj, edf, ter, v


def _armacao(estribo, tabela):
    proj, edf, ter, v = _com(estribo, tabela)
    vp = pr.processar_pavimento(proj, edf, ter.id, servico=False).vigas[v.id]
    assert vp.ok, vp.erro
    return vp.armacao


def _c(arm):
    return {p.marca: p.comprimento_cm for p in arm.posicoes()}


COMUM = _f(30, "estribo", 20, 5.0, b=20.0, h=50.0, cobrimento=2.5, faixas=[[10.0, 130.0, 12.0], [130.0, 280.0, 15.0]])


def test_c_do_estribo_e_o_da_tabela_e_a_forma_nao_muda():
    sem = _armacao(COMUM, [])
    com = _armacao(COMUM, [["60B", 30, 5.0, 20, 135, 2700]])
    assert _c(sem)[30] == 133 and _c(com)[30] == 135
    assert [(e.b, e.h, e.qtd, e.s, e.s0, e.s1) for e in com.estribos] == [(e.b, e.h, e.qtd, e.s, e.s0, e.s1) for e in sem.estribos]
    assert {e.gancho for e in com.estribos} == {sem.estribos[0].gancho + 1.0}          # 2 cm nas duas pontas


@pytest.mark.parametrize("linha", [["60B", 30, 5.0, 20, 145, 2900],                    # 12 cm: não cabe nas pontas (2 × 5ø = 5 cm)
                                   ["50A", 30, 6.3, 20, 135, 2700],                    # outra bitola
                                   ["60B", 30, 5.0, 20, 135, 2700, True]])             # comprimento variável
def test_linha_que_nao_e_a_do_estribo_fica_com_o_c_calculado(linha):
    assert _c(_armacao(COMUM, [linha]))[30] == 133


def test_externo_e_interno_cada_um_com_a_sua_linha():
    est = _f(30, "estribo", 20, 6.3, b=50.0, h=30.0, cobrimento=2.0, fechado=True, ramos=4, faixas=[[10.0, 130.0, 12.0], [130.0, 280.0, 15.0]])
    c = _c(_armacao(est, [["50A", 30, 6.3, 20, 206, 4120], ["50A", 31, 6.3, 20, 98, 1960]]))
    assert (c[30], c[31]) == (206, 98)


def test_fechado_de_torcao():
    est = _f(30, "estribo", 19, 8.0, b=19.0, h=30.0, cobrimento=2.0, fechado=True, faixas=[[10.0, 162.0, 8.0]])
    assert _c(_armacao(est, [["50A", 30, 8.0, 19, 115, 2185]]))[30] == 115


def test_detalhe_e_relacao_de_ferros_saem_com_o_c_da_tabela():
    proj, edf, _ter, v = _com(COMUM, [["60B", 30, 5.0, 20, 135, 2700]])
    (doc,), _av = dtl.gerar(proj, edf, ("vigas",), None, None, None, {}, {})
    assert {o.ferro.comprimento_cm for o in doc.objetos if o.ferro is not None and o.ferro.marca == 30} == {135}
    textos = {o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"}
    assert "C=135" in textos and "C=133" not in textos
    edf.documentos = [doc]
    assert 30 not in cf.posicoes_divergentes(edf, v)
    assert ed.levar_ao_editor(edf).posicoes


def test_estribos_do_reforco_do_furo():
    proj, edf, ter, v = caso(q=20.0)
    v.armadura_tqs = {**_desenho(), "tabela": [["60B", 8, 5.0, 1, 81, 81], ["60B", 9, 5.0, 2, 131, 262]]}
    av.criar_furos(edf, ter, v)
    (furo,) = pr.processar_pavimento(proj, edf, ter.id, servico=False).vigas[v.id].armacao.furos
    assert [p.comprimento for p in furo.pecas if p.tipo == "estribo"] == [81, 131]
