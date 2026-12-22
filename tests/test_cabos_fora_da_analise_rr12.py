"""RR.12 (15/12/2026, pedido do Eng. Rodrigo: «casos em que ainda seja pedido atualização de grelha, esforços, etc,
mesmo com processamento global feito ... sem mudanças no modelador»): os cabos em planta que o «Gerar detalhamento»
gera depois do global (`Pavimento.cabos_laje`, GD.2) não invalidam a grelha nem o pórtico guardados.

Oráculo, no próprio teste: a grelha do pavimento protendido e o pórtico resolvidos com e sem os cabos gerados têm o
mesmo texto (`repr` completo, números exatos, fora o hash de procedência do modelo); logo a chave deles pode deixar os cabos de fora. A RPU continua na
chave (a protensão da grelha vem dela), e as assinaturas completas (plano do global, punção) continuam vendo os cabos.
"""
from __future__ import annotations

import pytest

from estructo import execucao_global as eg
from estructo import memoria_global as mg
from estructo import processamento as prc
from estructo.modelo import comandos as cm
from estructo.modelo import protensao_lajes as pl
from test_global_rapido_pg23 import _texto as _texto_pg23


def _texto(x) -> str:
    """O texto completo sem o hash do modelo de origem (64 hex), que leva os cabos por ser o do modelo inteiro
    (`revisoes.calcular_hash`): é só a procedência do resultado, não um valor dele."""
    import re
    return re.sub(r"\b[0-9a-f]{64}\b", "#", _texto_pg23(x))


@pytest.fixture
def protendido(monkeypatch, tmp_path):
    monkeypatch.setenv("ESTRUCTO_MEMORIA_GLOBAL", str(tmp_path))
    from tools.exemplo_3d import projeto_exemplo
    proj = projeto_exemplo()
    ed = proj.edificios[0]
    pav = next(p for p in ed.pavimentos if p.lajes)
    pav.protendido = True
    la = pav.lajes[0]
    xs, ys = [p[0] for p in la.contorno], [p[1] for p in la.contorno]
    my = round((min(ys) + max(ys)) / 2, 2)
    pav.rpus.append(pl.RegiaoProtensaoUniforme(nome="RPU 1", pontos=[(round(min(xs) + 0.5, 2), my),
                                                                      (round(max(xs) - 0.5, 2), my)],
                                                largura=2.0, cordoalhas_por_cabo=2))
    yield proj, ed, pav
    eg.esquecer_porticos()


def _gerar_cabos(proj, ed):
    from estructo.protensao import gerar_cabos as gc
    cm.aplicar(ed, gc.do_edificio(proj, ed))


def test_cabos_gerados_nao_mudam_grelha_nem_portico(protendido):
    from estructo.aplicacoes import pilares_do_modelo as pm
    from estructo.vigas import processamento as vp
    proj, ed, pav = protendido
    grelha_antes = vp.resolver_grelha(proj, ed, pav.id)
    portico_antes = pm.portico_resolvido(proj, ed, "teste")
    _gerar_cabos(proj, ed)
    assert pav.cabos_laje, "o exemplo precisa gerar cabos"
    assert _texto(vp.resolver_grelha(proj, ed, pav.id).resultados) == _texto(grelha_antes.resultados)
    portico_depois = pm.portico_resolvido(proj, ed, "teste")
    for a, b in zip(portico_antes[:4], portico_depois[:4]):
        assert _texto(a) == _texto(b)


def test_chaves_da_analise_sem_os_cabos_e_com_a_rpu(protendido):
    proj, ed, pav = protendido
    completas = prc.assinaturas(ed, proj.criterios)
    analise = prc.assinaturas_da_analise(ed, proj.criterios)
    portico = eg.chave_do_portico(proj, ed)
    conteudo = mg.conteudo_do_modelo(proj, ed)
    _gerar_cabos(proj, ed)
    assert pav.cabos_laje
    assert prc.assinaturas(ed, proj.criterios)[pav.id] != completas[pav.id]     # o plano do global vê os cabos
    assert prc.assinaturas_da_analise(ed, proj.criterios) == analise
    assert eg.chave_do_portico(proj, ed) == portico
    assert mg.conteudo_do_modelo(proj, ed) == conteudo
    # a RPU mudada muda todas (a grelha toma a protensão dela)
    rpu = pav.rpus[0]
    cm.aplicar(ed, cm.alterar(ed, rpu.id, largura=2.5))
    assert prc.assinaturas_da_analise(ed, proj.criterios)[pav.id] != analise[pav.id]
    assert eg.chave_do_portico(proj, ed) != portico
    assert mg.conteudo_do_modelo(proj, ed) != conteudo


def test_rpu_depois_do_global_nao_acusa_os_cabos_gerados(protendido):
    """D-1990: o 2º «Gerar detalhamento» sem mudança não avisa «RPU mudada depois do global» só porque o 1º gerou os
    cabos."""
    from estructo.desenho import etapas_detalhamento as edt
    proj, ed, pav = protendido
    do_global = prc.assinaturas_da_analise(ed, proj.criterios)
    _gerar_cabos(proj, ed)
    assert edt.rpus_depois_do_global(ed, do_global, proj.criterios) == []
    cm.aplicar(ed, cm.alterar(ed, pav.rpus[0].id, largura=2.5))
    assert edt.rpus_depois_do_global(ed, do_global, proj.criterios) == [pav.nome]


def test_cabos_gerados_nao_bloqueiam_o_pavimento_nem_pedem_o_global(protendido):
    """PRC-03: depois do «Gerar detalhamento» (só cabos em planta), o processamento do pavimento não fica bloqueado
    por «global obrigatório» e o plano não acusa modelo alterado; mudar a RPU continua bloqueando."""
    from estructo.modelo.registro_processamento import RegistroProcessamento
    proj, ed, pav = protendido
    reg = RegistroProcessamento()
    prc.registrar_global(ed, reg, revisao=1, criterios=proj.criterios)
    _gerar_cabos(proj, ed)
    assert prc.plantas_alteradas(ed, reg, proj.criterios) == []
    plano = prc.montar_plano(ed, reg, prc.PAVIMENTO, pavimento_id=pav.id, criterios=proj.criterios)
    assert plano.bloqueio == "" and not plano.plantas_alteradas
    cm.aplicar(ed, cm.alterar(ed, pav.rpus[0].id, largura=2.5))
    plano = prc.montar_plano(ed, reg, prc.PAVIMENTO, pavimento_id=pav.id, criterios=proj.criterios)
    assert "global é obrigatório" in plano.bloqueio and plano.plantas_alteradas == (pav.id,)


def test_registro_antigo_sem_cabos_continua_valendo(protendido):
    """O registro gravado antes do RR.12 (assinaturas completas) vale para as plantas sem cabos: abrir uma obra antiga
    não pede o global de novo."""
    from estructo.modelo.registro_processamento import RegistroProcessamento
    proj, ed, _pav = protendido
    reg = RegistroProcessamento(revisao=1, formas=prc.assinaturas(ed, proj.criterios))
    assert prc.plantas_alteradas(ed, reg, proj.criterios) == []
