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
    v = cr.valor_efetivo("gama_c", [], "NBR 6118:2026")
    assert (v.valor, v.escopo) == (1.4, "padrão")
    assert "12.1" in v.origem and "DUVIDAS D-04" in v.origem
    assert "D-04" not in cr.valor_efetivo("gama_c", [], "NBR 6118:2014 (só validação)").origem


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
    v = cr.valor_efetivo("gama_c", _sobrescritas(), "NBR 6118:2026", **onde)
    assert (v.valor, v.escopo) == (valor, escopo)


def test_origem_mostra_quem_e_quando_e_nome_do_alvo():
    v = cr.valor_efetivo("gama_c", _sobrescritas(), "NBR 6118:2026")
    assert v.origem == "escritório, por R em 05/11/2026"
    v = cr.valor_efetivo("gama_c", _sobrescritas(), "NBR 6118:2026", edificio="E1", nomes={"E1": "Torre A"})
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


# --- C.10.1: tipo de elemento e código permanente -------------------------------------------------
# Oráculo: registro congelado, escrito à mão a partir da distribuição pedida no C.10 (ROADMAP):
# γc, γs, γf -> Gerais; γz nós fixos -> Estabilidade global; redução de rigidez de pilares, vigas e
# lajes -> Pilares, Vigas, Lajes; flecha l/250 -> Lajes (um só critério, HIPÓTESE DUVIDAS D-06).
# Este dicionário só pode CRESCER: código publicado nunca muda nem é reaproveitado.
REGISTRO_CONGELADO = {
    "gama_c": "GER-001",
    "gama_s": "GER-002",
    "gama_f": "GER-003",
    "gama_z_nos_fixos": "EST-001",
    "inercia_vigas": "VIG-001",
    "inercia_pilares": "PIL-001",
    "inercia_lajes": "LAJ-001",
    "flecha_denominador": "LAJ-002",
}


def test_registro_congelado_chave_para_codigo():
    atual = {d.chave: d.codigo for d in cr.CATALOGO}
    for chave, codigo in REGISTRO_CONGELADO.items():
        assert atual.get(chave) == codigo, f"código publicado de {chave} mudou ou sumiu"
    # critério novo ganha código novo, nunca um já usado no registro
    novos = {c for k, c in atual.items() if k not in REGISTRO_CONGELADO}
    assert not novos & set(REGISTRO_CONGELADO.values())


def test_codigos_unicos_e_no_formato():
    import re
    codigos = [d.codigo for d in cr.CATALOGO]
    assert len(codigos) == len(set(codigos))
    assert all(re.fullmatch(cr.FORMATO_CODIGO_CRITERIO, c) for c in codigos)
    assert all(re.fullmatch(r"[A-Z]{3}-\d{3}", c) and c[-3:] != "000" for c in codigos)


def test_tipos_e_prefixos():
    assert cr.TIPOS_ELEMENTO_CRITERIO == ("Gerais", "Estabilidade global", "Vigas", "Pilares", "Lajes",
                                          "Fundações", "Reservatórios", "Muros de arrimo")
    assert cr.PREFIXO_CODIGO_CRITERIO == {"Gerais": "GER", "Estabilidade global": "EST", "Vigas": "VIG",
                                          "Pilares": "PIL", "Lajes": "LAJ", "Fundações": "FUN",
                                          "Reservatórios": "RES", "Muros de arrimo": "MUR"}
    assert len(set(cr.PREFIXO_CODIGO_CRITERIO.values())) == len(cr.TIPOS_ELEMENTO_CRITERIO)
    for d in cr.CATALOGO:
        assert d.tipo_elemento in cr.TIPOS_ELEMENTO_CRITERIO
        assert d.codigo.split("-")[0] == cr.PREFIXO_CODIGO_CRITERIO[d.tipo_elemento]


def test_definicao_por_codigo_e_criterios_por_tipo():
    assert cr.definicao_por_codigo("GER-001").chave == "gama_c"
    assert cr.definicao_por_codigo("LAJ-002").chave == "flecha_denominador"
    with pytest.raises(KeyError):
        cr.definicao_por_codigo("GER-999")
    assert [d.chave for d in cr.criterios_por_tipo("Gerais")] == ["gama_c", "gama_s", "gama_f"]
    assert [d.chave for d in cr.criterios_por_tipo("Lajes")] == ["inercia_lajes", "flecha_denominador"]
    assert [d.chave for d in cr.criterios_por_tipo("Estabilidade global")] == ["gama_z_nos_fixos"]
    assert cr.criterios_por_tipo("Fundações") == []
    with pytest.raises(ValueError):
        cr.criterios_por_tipo("Escadas")
    # todo critério está em exatamente um tipo
    total = sum(len(cr.criterios_por_tipo(t)) for t in cr.TIPOS_ELEMENTO_CRITERIO)
    assert total == len(cr.CATALOGO) == 8


def test_codigo_nao_entra_no_texto_de_origem():
    # decisão do coordenador (05/11/2026): origem inalterada; o código vai em coluna própria (C.10.2)
    assert cr.valor_efetivo("gama_c", [], "NBR 6118:2014 (só validação)").origem == \
        "padrão, NBR 6118:2014 12.4.1, tabela 12.1"
    for d in cr.CATALOGO:
        assert d.codigo not in cr.valor_efetivo(d.chave, [], "NBR 6118:2026").origem


def test_sobrescrita_continua_referenciando_a_chave():
    # arquivos existentes guardam a chave; o código não entra na sobrescrita
    v = cr.valor_efetivo("flecha_denominador", [Criterio("flecha_denominador", 300.0, "escritório")], "NBR 6118:2026")
    assert v.valor == 300.0 and v.escopo == "escritório"
