"""FA.3 (Eng. Rodrigo, 17/12/2026 8h40 Cuiabá: «ao inserir um furo na viga, a grelha está sendo recalculada, mesmo após
um processamento global ... por que recalcular a grelha para inserir um simples furo em viga?»). O furo em viga
(`Pavimento.furos_viga`, J.3b) só entra na verificação da viga (NBR 6118 13.2.5.1, `vigas.entrada`): nem a grelha nem o
pórtico o leem. Como os cabos em planta (RR.12), fica fora das assinaturas da análise.

Oráculo, no próprio teste: a grelha do pavimento resolvida com e sem o furo tem o mesmo texto (`repr` completo, fora o
hash de procedência do modelo); logo a chave dela pode deixar o furo de fora. As assinaturas completas continuam vendo
o furo, e o processamento do pavimento (vigas) não fica bloqueado por «global obrigatório»."""
from __future__ import annotations

import pytest

from estructo import execucao_global as eg
from estructo import processamento as prc
from estructo.modelo.elementos import FuroViga
from test_cabos_fora_da_analise_rr12 import _texto


@pytest.fixture
def exemplo(monkeypatch, tmp_path):
    monkeypatch.setenv("ESTRUCTO_MEMORIA_GLOBAL", str(tmp_path))
    from tools.exemplo_3d import projeto_exemplo
    proj = projeto_exemplo()
    ed = proj.edificios[0]
    pav = next(p for p in ed.pavimentos if p.vigas and p.lajes)
    yield proj, ed, pav
    eg.esquecer_porticos()


def _furo(pav):
    v = pav.vigas[0]
    return FuroViga(nome="F1", viga_id=v.id, posicao=0.5, largura=0.10, altura=0.10)


def test_furo_nao_muda_a_grelha(exemplo):
    from estructo.vigas import processamento as vp
    proj, ed, pav = exemplo
    antes = vp.resolver_grelha(proj, ed, pav.id)
    pav.furos_viga.append(_furo(pav))
    assert _texto(vp.resolver_grelha(proj, ed, pav.id).resultados) == _texto(antes.resultados)


def test_furo_fica_fora_das_chaves_da_analise_e_nao_bloqueia_o_pavimento(exemplo):
    from estructo.modelo.registro_processamento import RegistroProcessamento
    proj, ed, pav = exemplo
    completas = prc.assinaturas(ed, proj.criterios)
    analise = prc.assinaturas_da_analise(ed, proj.criterios)
    portico = eg.chave_do_portico(proj, ed)
    reg = RegistroProcessamento()
    prc.registrar_global(ed, reg, revisao=1, criterios=proj.criterios)
    pav.furos_viga.append(_furo(pav))
    assert prc.assinaturas(ed, proj.criterios)[pav.id] != completas[pav.id]     # o modelo mudou
    assert prc.assinaturas_da_analise(ed, proj.criterios) == analise             # a análise não
    assert eg.chave_do_portico(proj, ed) == portico
    assert prc.plantas_alteradas(ed, reg, proj.criterios) == []
    plano = prc.montar_plano(ed, reg, prc.PAVIMENTO, pavimento_id=pav.id, criterios=proj.criterios)
    assert plano.bloqueio == ""
