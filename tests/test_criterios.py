"""C.7: catálogo de critérios, precedência do valor efetivo e validação das sobrescritas.

Oráculo dos padrões: NBR 6118:2014 (só os números, conferidos item a item):
γc = 1,4 e γs = 1,15 (tabela 12.1); γf = 1,4 (tabela 11.1); redução de rigidez 0,8 pilares,
0,4 vigas (As' ≠ As), 0,3 lajes (15.7.3); nós fixos se γz ≤ 1,1 (15.5.3); flecha visual l/250 (tabela 13.3),
a mesma para lajes e para vigas (a tabela 13.3 não distingue o tipo de elemento no limite visual).
"""
import pytest

from estructo import criterios as cr
from estructo.modelo import ERRO, Criterio, Edificio, Obra, Pavimento, Projeto, validar


@pytest.mark.parametrize("chave,padrao", [
    ("gama_c", 1.4), ("gama_s", 1.15), ("gama_f", 1.4), ("inercia_pilares", 0.8),
    ("inercia_vigas", 0.4), ("inercia_lajes", 0.3), ("gama_z_nos_fixos", 1.1), ("flecha_denominador", 250.0),
    ("flecha_denominador_vigas", 250.0),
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
    # C.10.1b (D-06): cada flecha invalida só a verificação do seu tipo de elemento
    assert cr.afetados({"flecha_denominador"}) == ["verificação de flechas de lajes"]
    assert cr.afetados({"flecha_denominador_vigas"}) == ["verificação de flechas de vigas"]


# --- C.10.1: tipo de elemento e código permanente -------------------------------------------------
# Oráculo: registro congelado, escrito à mão.
# Reescrito UMA vez no C.10.1b por decisão explícita do Eng. Rodrigo (05/11/2026), antes de qualquer
# versão publicada: o código deixou de ser prefixo do tipo + 3 dígitos (GER-001, LAJ-002...) e passou
# a ser "CR" + número sequencial global, atribuído na ordem do CATALOGO naquela data (gama_c, gama_s,
# gama_f, inercia_pilares, inercia_vigas, inercia_lajes, gama_z_nos_fixos, flecha_denominador ->
# CR1 a CR8); a flecha de vigas, criada no mesmo item (D-06), recebeu o próximo número, CR9.
# Daqui em diante este dicionário só pode CRESCER: código publicado nunca muda nem é reaproveitado.
REGISTRO_CONGELADO = {
    "gama_c": "CR1",
    "gama_s": "CR2",
    "gama_f": "CR3",
    "inercia_pilares": "CR4",
    "inercia_vigas": "CR5",
    "inercia_lajes": "CR6",
    "gama_z_nos_fixos": "CR7",
    "flecha_denominador": "CR8",
    "flecha_denominador_vigas": "CR9",
}
# Tipo de elemento de cada critério (só agrupa; distribuição do C.10 e decisão D-06).
TIPO_ESPERADO = {
    "gama_c": "Gerais", "gama_s": "Gerais", "gama_f": "Gerais", "gama_z_nos_fixos": "Estabilidade global",
    "inercia_pilares": "Pilares", "inercia_vigas": "Vigas", "inercia_lajes": "Lajes",
    "flecha_denominador": "Lajes", "flecha_denominador_vigas": "Vigas",
}


def test_registro_congelado_chave_para_codigo():
    atual = {d.chave: d.codigo for d in cr.CATALOGO}
    for chave, codigo in REGISTRO_CONGELADO.items():
        assert atual.get(chave) == codigo, f"código publicado de {chave} mudou ou sumiu"
    # critério novo ganha código novo, nunca um já usado no registro
    novos = {c for k, c in atual.items() if k not in REGISTRO_CONGELADO}
    assert not novos & set(REGISTRO_CONGELADO.values())
    # e um número maior que todos os já publicados (sequencial, nunca preenche buracos)
    maior = max(int(c[2:]) for c in REGISTRO_CONGELADO.values())
    assert all(int(c[2:]) > maior for c in novos)


def test_codigos_unicos_e_no_formato():
    import re
    codigos = [d.codigo for d in cr.CATALOGO]
    assert len(codigos) == len(set(codigos))
    assert all(re.fullmatch(cr.FORMATO_CODIGO_CRITERIO, c) for c in codigos)
    for invalido in ("CR0", "CR01", "GER-001", "cr1", "CR", "CR1a"):
        assert not re.fullmatch(cr.FORMATO_CODIGO_CRITERIO, invalido)


def test_tipos_de_elemento_so_agrupam():
    assert cr.TIPOS_ELEMENTO_CRITERIO == ("Gerais", "Estabilidade global", "Vigas", "Pilares", "Lajes",
                                          "Fundações", "Reservatórios", "Muros de arrimo")
    assert not hasattr(cr, "PREFIXO_CODIGO_CRITERIO")
    assert {d.chave: d.tipo_elemento for d in cr.CATALOGO} == TIPO_ESPERADO


def test_definicao_por_codigo_e_criterios_por_tipo():
    assert cr.definicao_por_codigo("CR1").chave == "gama_c"
    assert cr.definicao_por_codigo("CR8").chave == "flecha_denominador"
    assert cr.definicao_por_codigo("CR9").chave == "flecha_denominador_vigas"
    for antigo in ("GER-001", "LAJ-002", "CR999"):
        with pytest.raises(KeyError):
            cr.definicao_por_codigo(antigo)
    assert [d.chave for d in cr.criterios_por_tipo("Gerais")] == ["gama_c", "gama_s", "gama_f"]
    assert [d.chave for d in cr.criterios_por_tipo("Vigas")] == ["inercia_vigas", "flecha_denominador_vigas"]
    assert [d.chave for d in cr.criterios_por_tipo("Lajes")] == ["inercia_lajes", "flecha_denominador"]
    assert [d.chave for d in cr.criterios_por_tipo("Estabilidade global")] == ["gama_z_nos_fixos"]
    assert cr.criterios_por_tipo("Fundações") == []
    with pytest.raises(ValueError):
        cr.criterios_por_tipo("Escadas")
    # todo critério está em exatamente um tipo
    total = sum(len(cr.criterios_por_tipo(t)) for t in cr.TIPOS_ELEMENTO_CRITERIO)
    assert total == len(cr.CATALOGO) == 9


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


# --- C.10.1b: flecha limite por elemento (DUVIDAS D-06, decisão do Eng. Rodrigo em 05/11/2026) -----
# Oráculo (manual): NBR 6118 tabela 13.3, aceitabilidade sensorial visual, limite l/250 para vigas e
# para lajes. Os dois critérios têm o mesmo padrão, faixa, unidade, item e escopos, e rótulos que
# dizem o tipo. As sobrescritas são independentes: l/300 só em lajes não muda vigas e vice-versa.

def test_flecha_de_vigas_espelha_a_de_lajes():
    lajes, vigas = cr.POR_CHAVE["flecha_denominador"], cr.POR_CHAVE["flecha_denominador_vigas"]
    for campo in ("grupo", "padrao", "minimo", "maximo", "grandeza", "item", "escopos"):
        assert getattr(lajes, campo) == getattr(vigas, campo), campo
    assert (lajes.padrao, lajes.item) == (250.0, "13.3, tabela 13.3")
    assert "lajes" in lajes.rotulo and "vigas" not in lajes.rotulo
    assert "vigas" in vigas.rotulo and "lajes" not in vigas.rotulo
    # perfil 2026 com a mesma observação D-04 dos demais critérios
    assert "DUVIDAS D-04" in cr.valor_efetivo("flecha_denominador_vigas", [], "NBR 6118:2026").origem
    assert cr.valor_efetivo("flecha_denominador_vigas", [], "NBR 6118:2014 (só validação)").origem == \
        "padrão, NBR 6118:2014 13.3, tabela 13.3"


def test_flecha_valor_efetivo_independente_para_vigas_e_lajes():
    so_lajes = [Criterio("flecha_denominador", 300.0, "escritório")]
    assert cr.valor_efetivo("flecha_denominador", so_lajes, "NBR 6118:2026").valor == 300.0
    v = cr.valor_efetivo("flecha_denominador_vigas", so_lajes, "NBR 6118:2026")
    assert (v.valor, v.escopo) == (250.0, "padrão")
    so_vigas = [Criterio("flecha_denominador_vigas", 350.0, "edifício", "E1")]
    assert cr.valor_efetivo("flecha_denominador_vigas", so_vigas, "NBR 6118:2026", edificio="E1").valor == 350.0
    assert cr.valor_efetivo("flecha_denominador", so_vigas, "NBR 6118:2026", edificio="E1").valor == 250.0
    ambos = so_lajes + so_vigas
    assert cr.valor_efetivo("flecha_denominador", ambos, "NBR 6118:2026", edificio="E1").valor == 300.0
    assert cr.valor_efetivo("flecha_denominador_vigas", ambos, "NBR 6118:2026", edificio="E1").valor == 350.0


def test_sem_hipotese_d06_no_codigo():
    from pathlib import Path
    texto = Path(cr.__file__).read_text(encoding="utf-8")
    assert "HIPÓTESE (DUVIDAS D-06)" not in texto
