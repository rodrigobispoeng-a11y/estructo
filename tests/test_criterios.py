"""C.7: catálogo de critérios, precedência do valor efetivo e validação das sobrescritas.

Oráculo dos padrões: NBR 6118:2014 (só os números, conferidos item a item):
γc = 1,4 e γs = 1,15 (tabela 12.1); γf = 1,4 (tabela 11.1); redução de rigidez 0,8 pilares,
0,4 vigas (As' ≠ As), 0,3 lajes (15.7.3); nós fixos se γz ≤ 1,1 (15.5.3); flecha visual l/250 (tabela 13.3).
"""
import pytest

from estructo import criterios as cr
from estructo.modelo import ERRO, Criterio, Edificio, Obra, Pavimento, Projeto, validar


@pytest.mark.parametrize("chave,padrao", [
    ("gama_c", 1.4), ("gama_s", 1.15), ("gama_f", 1.4), ("inercia_pilares", 0.8),
    ("inercia_vigas", 0.4), ("inercia_lajes", 0.3), ("gama_z_nos_fixos", 1.1), ("flecha_denominador", 250.0),
])
def test_padroes_do_catalogo(chave, padrao):
    d = cr.POR_CHAVE[chave]
    assert d.padrao == padrao
    assert d.minimo <= d.padrao <= d.maximo
    assert d.item and d.afeta


def test_padrao_quando_nao_ha_sobrescrita():
    v = cr.valor_efetivo("gama_c", [], "NBR 6118:2023 + Emenda 2026")
    assert (v.valor, v.escopo) == (1.4, "padrão")
    # D-04 resolvida (07/11/2026): NBR 6118:2023 tabela 12.1 mantém γc = 1,4 (sem alteração da Emenda 1:2026)
    assert v.origem == "padrão, NBR 6118:2023 12.4.1, tabela 12.1"
    assert cr.valor_efetivo("gama_c", [], "NBR 6118:2014 (só validação)").origem.startswith("padrão, NBR 6118:2014")


def _sobrescritas():
    return [
        Criterio("gama_c", 1.5, "escritório", autor="R", data="05/11/2026"),
        Criterio("gama_c", 1.6, "edifício", "E1"),
        Criterio("gama_c", 1.7, "pavimento", "P1"),
        Criterio("gama_c", 1.8, "elemento", "V1"),
    ]


@pytest.mark.parametrize("onde,valor,escopo", [
    ({}, 1.5, "escritório"),
    ({"edificio": "E2"}, 1.5, "escritório"),
    ({"edificio": "E1"}, 1.6, "edifício"),
    ({"edificio": "E1", "pavimento": "P1"}, 1.7, "pavimento"),
    ({"edificio": "E1", "pavimento": "P2"}, 1.6, "edifício"),
    ({"edificio": "E1", "pavimento": "P1", "elemento": "V1"}, 1.8, "elemento"),
])
def test_precedencia_mais_especifico_vence(onde, valor, escopo):
    v = cr.valor_efetivo("gama_c", _sobrescritas(), "NBR 6118:2023 + Emenda 2026", **onde)
    assert (v.valor, v.escopo) == (valor, escopo)


def test_origem_mostra_quem_e_quando_e_nome_do_alvo():
    v = cr.valor_efetivo("gama_c", _sobrescritas(), "NBR 6118:2023 + Emenda 2026")
    assert v.origem == "escritório, por R em 05/11/2026"
    v = cr.valor_efetivo("gama_c", _sobrescritas(), "NBR 6118:2023 + Emenda 2026", edificio="E1", nomes={"E1": "Torre A"})
    assert v.origem == "edifício (Torre A)"


def test_sobrescrita_invalida_e_ignorada_no_valor_e_acusada_na_validacao():
    projeto = Projeto(obra=Obra("X"), criterios=[Criterio("gama_c", 5.0, "escritório")])
    assert cr.valor_efetivo("gama_c", projeto.criterios, projeto.norma).valor == 1.4
    assert "criterios[0].valor" in {p.caminho for p in validar(projeto) if p.severidade == ERRO}


def test_validacao_das_sobrescritas():
    e = Edificio("Torre", pavimentos=[Pavimento("Tipo", 0.0, 3.0)])
    projeto = Projeto(obra=Obra("X"), edificios=[e], criterios=[
        Criterio("nao_existe", 1.0),
        Criterio("gama_f", 1.4, "pavimento", e.pavimentos[0].id),   # γf não aceita pavimento
        Criterio("gama_c", 1.5, "edifício", "id-inexistente"),
        Criterio("gama_s", 1.2, "elemento", ""),
        Criterio("inercia_vigas", 0.5, "pavimento", e.pavimentos[0].id),
        Criterio("inercia_vigas", 0.45, "pavimento", e.pavimentos[0].id),
    ])
    erros = {p.caminho for p in validar(projeto) if p.severidade == ERRO and p.caminho.startswith("criterios")}
    assert erros == {"criterios[0].chave", "criterios[1].escopo", "criterios[2].alvo", "criterios[3].alvo",
                     "criterios[5].chave"}


def test_afetados_sem_repeticao():
    assert cr.afetados({"inercia_vigas", "inercia_lajes"}) == ["análise global (esforços)", "estabilidade global (γz)"]
    assert "verificação de flechas" in cr.afetados({"flecha_denominador"})


# --- D.2B.4: etapas invalidadas -------------------------------------------------------
def test_todo_resultado_afetado_tem_etapa():
    from estructo.criterios import ETAPA_DO_RESULTADO
    for d in cr.CATALOGO:
        for r in d.afeta:
            assert r in ETAPA_DO_RESULTADO, (d.chave, r)


def test_etapas_invalidadas():
    from estructo.criterios import etapas_invalidadas
    # ACESSO-FERRAMENTAS 3.3: 3 Cargas (combinações), 4 Análise, 5 Dimensionamento
    assert etapas_invalidadas({"gama_c"}) == [5]
    assert etapas_invalidadas({"inercia_vigas"}) == [4]
    assert etapas_invalidadas({"gama_f"}) == [3, 4, 5]
    assert etapas_invalidadas({"flecha_denominador", "gama_z_nos_fixos"}) == [4, 5]
    assert etapas_invalidadas(set()) == []
