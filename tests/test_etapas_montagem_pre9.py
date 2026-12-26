"""PRE.9: etapas de montagem do edifício pré-moldado (ADR-0022, 4). Oráculos: contagem à mão no edifício de cinco níveis abaixo.

Fundação 0,00; Tipo 4,00, 8,00, 12,00 e 16,00 (repetição 1 a 4); Cobertura 20,00. Pisos 0 a 5.
"""
import copy

import pytest

from estructo.analitico import portico as pt
from estructo.modelo import ERRO, Criterio, Pavimento, arquivo, validar
from estructo.modelo import elementos as el
from estructo.modelo import etapas_montagem as em
from estructo.modelo import pre_moldado as pm
from estructo.processamento import assinaturas
from tests.test_peca_pre_moldada_pre4 import portico


def predio(regioes=("A",)):
    """Dois vãos de 8 m; com duas regiões, a B tem o pilar P3 e a viga V2 do segundo vão."""
    p, e = portico(repeticoes=4)
    fund, tipo = e.pavimentos
    tipo.nome = "Tipo"
    cob = Pavimento("Cobertura", 20.0, 4.0, "Cobertura")
    e.pavimentos.append(cob)
    a = tipo.vigas[0]
    a.pontos = [(0.0, 0.0), (8.0, 0.0)]
    a.capa_h = 0.05
    b = copy.deepcopy(a)
    b.id, b.nome, b.pontos = el._novo_id(), "V2", [(8.0, 0.0), (16.0, 0.0)]
    tipo.vigas.append(b)
    for v in tipo.vigas:
        w = copy.deepcopy(v)
        w.id = el._novo_id()
        cob.vigas.append(w)
    for q in e.pilares:
        q.morre_pavimento_id = cob.id
        el.sincronizar_lances(e, q)
    e.pre_moldado.regioes = [em.RegiaoMontagem(n, n) for n in regioes]
    for x, _t, _pav in em.elementos(e):
        x.regiao = regioes[-1] if x.nome in ("P3", "V2") else regioes[0]
    return p, e


def _etapa(m, s=0, **campos):
    return em.EtapaMontagem("Etapa 1", "e1", montada=m if isinstance(m, dict) else {"A": m}, solidarizada=s if isinstance(s, dict) else {"A": s}, **campos)


def test_pisos_contam_as_repeticoes():
    _p, e = predio()
    assert [(x.numero, x.cota) for x in em.pisos(e)] == [(0, 0.0), (1, 4.0), (2, 8.0), (3, 12.0), (4, 16.0), (5, 20.0)]
    assert em.nome_do_piso(e, 2) == "Tipo 2" and em.nome_do_piso(e, -1) == "nenhum"


@pytest.mark.norma("NBR 9062", "11.2.2")
def test_sugestao_de_dois_em_dois_pavimentos_e_doze_metros():
    """Pisos de 4 m: 2, 4 e 5. Pisos de 7 m: dois passariam de 12 m, então de um em um."""
    _p, e = predio()
    regioes, etapas = em.sugerir(e)
    assert [(x.montada_ate("A"), x.solidarizada_ate("A")) for x in etapas] == [(2, 0), (4, 2), (5, 4)]
    e.pavimentos[1].cota = e.pavimentos[1].pe_direito = 7.0
    e.pavimentos[2].cota = 35.0
    assert [x.montada_ate("A") for x in em.sugerir(e)[1]] == [1, 2, 3, 4, 5]
    e.pre_moldado.regioes = []
    assert [r.nome for r in em.sugerir(e)[0]] == ["Região 1"]


def test_etapa_corta_o_pavimento_tipo_e_solta_as_vigas():
    """Montada até o piso 3 e solidarizada até o 1: o Tipo vira o piso 1 (solidarizado) e os pisos 2 e 3 (soltos); a Cobertura não entra."""
    p, e = predio()
    antes = repr(e)
    x = em.do_edificio(p, e, _etapa(3, 1))
    assert repr(e) == antes                                                                       # o modelo não muda
    assert [(q.cota, q.repeticoes, [v.capa_ligacao for v in q.vigas]) for q in x.edificio.pavimentos] == [
        (0.0, 1, []), (4.0, 1, [el.PELA_CAPA] * 2), (8.0, 2, [el.SOLTA] * 2)]
    assert [i.cota for i in x.edificio.instancias()] == [0.0, 4.0, 8.0, 12.0]
    tipo, alto = e.pavimentos[1], x.edificio.pavimentos[2]
    assert x.ocorrencia(alto.id, 1) == (tipo.id, 2) and x.ocorrencia(alto.id, 2) == (tipo.id, 3)
    assert [x.no_modelo(v.id) for v in alto.vigas] == [v.id for v in tipo.vigas]
    for q in x.edificio.pilares:
        trechos = el.trechos_do_pilar(x.edificio, q)
        assert [(t.base.cota, t.topo.cota) for t in trechos] == [(0.0, 4.0), (4.0, 8.0), (8.0, 12.0)]
    assert [m for m in validar(x.projeto) if m.severidade == ERRO] == []


def test_portico_da_etapa():
    """3 pilares de 12 m e 2 vigas em 3 pisos; nas soltas a articulação é em todas as cargas, nas solidarizadas só no peso próprio."""
    p, e = predio()
    p.criterios = [c for c in p.criterios if c.chave != "pre_moldados_engaste_vigas"] + [Criterio("pre_moldados_engaste_vigas", 0.5, "edifício", e.id)]
    x = em.do_edificio(p, e, _etapa(3, 1))
    s = pt.gerar(x.projeto, x.edificio)
    assert s.erros in ([], ())
    z = {n.id: n.z for n in s.nos}
    pilares = {q.id for q in x.edificio.pilares}
    altura = sum(abs(z[b.no_i] - z[b.no_j]) for b in s.barras if b.tipo == "portico" and b.origem and b.origem[0].elemento_id in pilares)
    assert altura == pytest.approx(3 * 12.0)
    assert max(z.values()) == pytest.approx(12.0)
    so_no_peso = {round(z[b.no_i], 2) for b in s.barras if b.rotula_caso_i or b.rotula_caso_j}
    assert so_no_peso == {4.0}


def test_regioes_diferentes():
    """A até o piso 2 e B até o piso 1: no piso 2 só fica a V1, e o P3 para no piso 1."""
    p, e = predio(("A", "B"))
    x = em.do_edificio(p, e, _etapa({"A": 2, "B": 1}, {"A": 0, "B": 0}))
    assert [(q.cota, [v.nome for v in q.vigas]) for q in x.edificio.pavimentos] == [(0.0, []), (4.0, ["V1", "V2"]), (8.0, ["V1"])]
    topos = {q.nome: el.trechos_do_pilar(x.edificio, q)[-1].topo.cota for q in x.edificio.pilares}
    assert topos == {"P1": 8.0, "P2": 8.0, "P3": 4.0}
    fora = em.do_edificio(p, e, _etapa({"A": 2, "B": -1}, {}))
    assert {q.nome for q in fora.edificio.pilares} == {"P1", "P2"} and all(v.nome == "V1" for q in fora.edificio.pavimentos for v in q.vigas)


def test_viga_sem_o_pilar_montado_avisa():
    p, e = predio(("A", "B"))
    e.pre_moldado.etapas = [_etapa({"A": 1, "B": 2}, {"A": 0, "B": 0}, desaprumo=True)]           # a V2 (B) apoia no P2 (A), que para no 1
    linhas = [t for c, t in em.avisos(e, p.criterios) if c == em.SEM_APOIO]
    assert linhas == ["Etapa 1: P2 ainda não está montado e recebe V2."]
    e.pre_moldado.etapas = [_etapa({"A": 2, "B": 1}, {"A": 0, "B": 0}, desaprumo=True)]
    assert [c for c, _t in em.avisos(e, p.criterios)] == []


def test_avisos_de_estabilidade_altura_e_regiao():
    p, e = predio()
    e.pre_moldado.etapas = [_etapa(3, 0)]
    e.pilares[0].regiao = "de outro edifício"
    linhas = dict(em.avisos(e, p.criterios))
    assert set(linhas) == {em.SEM_ESTABILIDADE, em.ALTA_DEMAIS, em.SEM_REGIAO}
    assert "3 pavimentos e 12,0 m" in linhas[em.ALTA_DEMAIS] and "P1" in linhas[em.SEM_REGIAO]
    # o pilar sem região conhecida entra inteiro
    x = em.do_edificio(p, e, e.pre_moldado.etapas[0])
    assert {q.nome: el.trechos_do_pilar(x.edificio, q)[-1].topo.cota for q in x.edificio.pilares} == {"P1": 20.0, "P2": 12.0, "P3": 12.0}


@pytest.mark.parametrize("m, s, trecho", [(2, 3, "acima do que está montado"), (9, 0, "piso fora"), (1, 0, "volta atrás")])
def test_validacao_da_tabela(m, s, trecho):
    _p, e = predio()
    e.pre_moldado.etapas = [em.EtapaMontagem("Etapa 0", montada={"A": 2}, solidarizada={"A": 0}), _etapa(m, s)]
    assert any(trecho in t for _c, t in pm.validar(e))


def test_validacao_das_fracoes_e_dos_nomes():
    _p, e = predio()
    e.pre_moldado.etapas = [_etapa(2, 0, vento=3.0)]
    e.pre_moldado.regioes.append(em.RegiaoMontagem("a", "outra"))
    textos = " ".join(t for _c, t in pm.validar(e))
    assert "fração de vento" in textos and "nome repetido" in textos


def test_excecao_da_repeticao_segue_a_planta():
    """A V1 com 70 cm de altura só no piso 3: na etapa, é a segunda repetição da planta que começa no piso 2."""
    p, e = predio()
    tipo = e.pavimentos[1]
    tipo.vigas[0].excecoes = {f"{tipo.id}#3": {"h": 0.70}}
    x = em.do_edificio(p, e, _etapa(4, 1))
    alto = x.edificio.pavimentos[2]
    assert alto.vigas[0].excecoes == {f"{alto.id}#2": {"h": 0.70}} and x.edificio.pavimentos[1].vigas[0].excecoes == {}


def test_criterios_seguem_o_edificio_e_as_plantas():
    p, e = predio()
    p.criterios.append(Criterio("inercia_vigas", 0.35, "pavimento", e.pavimentos[1].id))
    x = em.do_edificio(p, e, _etapa(3, 1))
    alvos = {c.alvo for c in x.projeto.criterios if c.chave == "inercia_vigas" and c.escopo == "pavimento"}
    assert alvos == {q.id for q in x.edificio.pavimentos[1:]}
    assert sum(c.alvo == x.edificio.id for c in x.projeto.criterios) == sum(c.alvo == e.id for c in p.criterios)


def test_grava_le_e_nao_muda_a_assinatura_sem_etapas(tmp_path):
    p, e = predio()
    e.pre_moldado.etapas = [_etapa(2, 0, vento=0.3, desaprumo=True)]
    arquivo.salvar(p, tmp_path / "x.estructo")
    lido = arquivo.abrir(tmp_path / "x.estructo").edificios[0]
    assert lido.pre_moldado == e.pre_moldado and lido.pilares[0].regiao == "A"
    com = assinaturas(e, p.criterios)
    for x, _t, _pav in em.elementos(e):
        x.regiao = ""
    e.pre_moldado.regioes, e.pre_moldado.etapas = [], []
    sem = assinaturas(e, p.criterios)
    assert set(com) == set(sem) and all(com[k] != sem[k] for k in com if k == "edificio" or k != e.pavimentos[0].id)
