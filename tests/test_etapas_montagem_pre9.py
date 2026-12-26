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


def _novos_erros(p, x):
    antes = {m.mensagem for m in validar(p) if m.severidade == ERRO}
    return [m.mensagem for m in validar(x.projeto) if m.severidade == ERRO and m.mensagem not in antes]


@pytest.mark.parametrize("ate, dx", [(1, 1.0), (2, 2.0), (3, 3.0), (4, 4.0)])
def test_pilar_inclinado_cortado_guarda_o_eixo(ate, dx):
    """Topo 5 m para o lado em 20 m: a 4 m por piso, 1 m por piso. Cortado, o eixo é o mesmo."""
    p, e = predio()
    q = e.pilares[2]
    q.inclinado, q.topo_dx = True, 5.0
    el.sincronizar_lances(e, q)
    x = em.do_edificio(p, e, _etapa(ate, 0))
    r = next(c for c in x.edificio.pilares if c.id == q.id)
    assert (r.topo_dx, r.topo_dy) == (pytest.approx(dx), 0.0)
    assert r.lances[-1].dx_topo - r.lances[-1].dx == pytest.approx(1.0)
    assert q.topo_dx == 5.0


@pytest.mark.parametrize("base, excecao, no_2, no_3", [
    (el.NA_MONTAGEM, el.PELA_CAPA, el.NA_MONTAGEM, el.SOLTA), (el.PELA_CAPA, el.NA_MONTAGEM, el.SOLTA, el.NA_MONTAGEM)])
def test_ligacao_de_uma_repeticao_so(base, excecao, no_2, no_3):
    """Solidarizada até o piso 1: nos pisos 2 a 4 solta quem se liga pela capa e fica quem se liga na montagem, repetição a repetição."""
    from estructo.modelo.pavimento_tipo import resolver
    p, e = predio()
    tipo = e.pavimentos[1]
    v = tipo.vigas[0]
    v.capa_ligacao, v.excecoes = base, {f"{tipo.id}#3": {"capa_ligacao": excecao}}
    alto = em.do_edificio(p, e, _etapa(4, 1)).edificio.pavimentos[2]
    assert [resolver(alto.vigas[0], alto.id, k).capa_ligacao for k in (1, 2, 3)] == [no_2, no_3, no_2]


def test_viga_moldada_no_local_em_uma_repeticao():
    from estructo.modelo.pavimento_tipo import resolver
    p, e = predio()
    tipo = e.pavimentos[1]
    tipo.vigas[0].excecoes = {f"{tipo.id}#3": {"moldada_no_local": True}}
    alto = em.do_edificio(p, e, _etapa(4, 1)).edificio.pavimentos[2]
    assert [resolver(alto.vigas[0], alto.id, k).capa_ligacao for k in (1, 2, 3)] == [el.SOLTA, el.PELA_CAPA, el.SOLTA]


def test_regiao_nao_varia_por_repeticao_e_nao_une_vigas_de_regioes_diferentes():
    from estructo.modelo import comandos as cmd
    from estructo.modelo import pavimento_tipo as pt_
    _p, e = predio(("A", "B"))
    tipo = e.pavimentos[1]
    with pytest.raises(cmd.ComandoRecusado, match="não variam"):
        pt_.alterar_ocorrencia(e, tipo.vigas[0].id, tipo.id, 3, regiao="B")
    with pytest.raises(cmd.ComandoRecusado, match="regiões de montagem"):
        cmd.unir_vigas(e, tipo.vigas[0].id, tipo.vigas[1].id)


def test_o_que_depende_do_pilar_sai_com_ele():
    """B até o piso 1: o consolo e o impacto do P3 no Tipo só ficam na planta do piso 1. Sem a B, a sapata do P3 sai e a comum fica com o P2."""
    from estructo.modelo.consolos import Consolo, FamiliaConsolo
    p, e = predio(("A", "B"))
    fund, tipo, _cob = e.pavimentos
    p1, p2, p3 = e.pilares
    e.familias_consolo = [FamiliaConsolo()]
    tipo.consolos = [Consolo("C1", familia_id=e.familias_consolo[0].id, hospedeiro_id=p3.id)]
    tipo.impactos_pilar = [el.ImpactoPilar(pilar_id=p3.id)]
    fund.sapatas = [el.Sapata("S1", pilares=[p1.id]), el.Sapata("S2", pilares=[p2.id, p3.id]), el.Sapata("S3", pilares=[p3.id])]
    x = em.do_edificio(p, e, _etapa({"A": 3, "B": 1}, {"A": 0, "B": 0}))
    assert [(len(q.consolos), len(q.impactos_pilar)) for q in x.edificio.pavimentos] == [(0, 0), (1, 1), (0, 0)]
    assert _novos_erros(p, x) == []
    x = em.do_edificio(p, e, _etapa({"A": 3, "B": 0}, {"A": 0, "B": 0}))
    assert [(s.nome, s.pilares) for s in x.edificio.pavimentos[0].sapatas] == [("S1", [p1.id]), ("S2", [p2.id])]
    assert not any(q.consolos or q.impactos_pilar for q in x.edificio.pavimentos)


def test_escada_e_cargas_do_tipo_dividido():
    """A escada e a carga do Tipo entram nas duas plantas com ids diferentes, e a escada aponta para a viga da planta dela."""
    p, e = predio()
    tipo = e.pavimentos[1]
    escada = el.Escada("E1", "esc", [(4.0, -5.6), (4.0, -0.1)], espelho=0.20, desnivel_inicio=4.0, largura=1.2)
    escada.apoios = [el.ApoioEscada(tipo.vigas[0].id, "Viga", "Fim")]
    escada.excecoes = {f"{tipo.id}#3": {"largura": 1.5}}
    tipo.escadas, tipo.cargas_pontuais = [escada], [el.CargaPontual()]
    x = em.do_edificio(p, e, _etapa(4, 1))
    baixo, alto = x.edificio.pavimentos[1:3]
    assert alto.escadas[0].apoios[0].elemento_id == alto.vigas[0].id != baixo.vigas[0].id == baixo.escadas[0].apoios[0].elemento_id
    assert alto.escadas[0].excecoes == {f"{alto.id}#2": {"largura": 1.5}} and baixo.escadas[0].excecoes == {}
    ids = [y.id for q in (baixo, alto) for y in (*q.vigas, *q.escadas, *q.cargas_pontuais)]
    assert len(set(ids)) == len(ids) == 8
    assert escada.apoios[0].elemento_id == tipo.vigas[0].id
    assert _novos_erros(p, x) == []


def test_apoio_na_planta_do_tipo_dividido():
    p, e = predio()
    tipo = e.pavimentos[1]
    q = copy.deepcopy(e.pilares[0])
    q.id, q.nome, q.apoio_na_planta, q.lances = "AP", "P9", True, [el.LancePilar(tipo.id, 0.4, 0.4)]
    q.x, q.nasce_pavimento_id, q.morre_pavimento_id = 4.0, tipo.id, tipo.id
    e.pilares.append(q)
    tipo.vigas[0].apoios = [e.pilares[0].id, "AP", e.pilares[1].id]
    x = em.do_edificio(p, e, _etapa(3, 1))
    assert [y.vigas[0].apoios[1] for y in x.edificio.pavimentos[1:3]] == ["AP", "AP@2"]
    tipo.vigas[0].apoios = []                                 # a validação não aceita o apoio na planta na lista, nem no modelo inteiro
    x = em.do_edificio(p, e, _etapa(3, 1))
    apoios = [(r.id, r.nasce_pavimento_id, r.morre_pavimento_id) for r in x.edificio.pilares if r.apoio_na_planta]
    a, b = (y.id for y in x.edificio.pavimentos[1:3])
    assert apoios == [("AP", a, a), ("AP@2", b, b)] and x.no_modelo("AP@2") == "AP"
    assert _novos_erros(p, x) == [] and q.lances[0].pavimento_id == tipo.id
    s = pt.gerar(x.projeto, x.edificio)
    # um nó do apoio no nível de cada piso, fora os do eixo da viga, 10 cm abaixo
    assert not s.erros and {round(n.z, 2) for n in s.nos if n.origem and n.origem[0].elemento_id in ("AP", "AP@2")} >= {4.0, 8.0, 12.0}


def test_empuxo_do_tipo_dividido_vale_uma_vez():
    """10 kN/m² da Fundação à primeira repetição, em 16 m: fica na planta do piso 1, como no modelo inteiro."""
    p, e = predio()
    fund, tipo, _cob = e.pavimentos
    tipo.cargas_empuxo = [el.CargaEmpuxo(pontos=[(0.0, 0.0), (16.0, 0.0)], pavimento_base_id=fund.id, g_base=10.0, g_topo=10.0)]
    x = em.do_edificio(p, e, _etapa(5, 1))
    assert [len(q.cargas_empuxo) for q in x.edificio.pavimentos] == [0, 1, 0, 0]


def test_viga_alavanca_sai_sem_o_pilar_de_equilibrio():
    p, e = predio(("A", "B"))
    fund, (p1, _p2, p3) = e.pavimentos[0], e.pilares
    fund.sapatas = [el.Sapata("S1", pilares=[p1.id])]
    fund.vigas_alavanca = [el.VigaAlavanca("VA1", sapata_divisa=fund.sapatas[0].id, equilibrio=p3.id)]
    def vas(b):
        return len(em.do_edificio(p, e, _etapa({"A": 3, "B": b}, {"A": 0, "B": 0})).edificio.pavimentos[0].vigas_alavanca)
    assert (vas(0), vas(1)) == (0, 1)


def test_pilar_com_planta_que_nao_existe_nao_quebra():
    p, e = predio()
    e.pilares[2].morre_pavimento_id = ""
    x = em.do_edificio(p, e, _etapa(3, 1))
    assert e.pilares[2] in x.edificio.pilares


def test_aviso_das_outras_pecas_sem_apoio():
    """Vigas moldadas no local sem região (em todos os pisos) sobre pilares montados até o 1; pilar que nasce na viga da outra região; laje
    montada antes da viga."""
    p, e = predio()
    tipo, cob = e.pavimentos[1:]
    for v in (*tipo.vigas, *cob.vigas):
        v.moldada_no_local, v.regiao = True, ""
    e.pre_moldado.etapas = [_etapa(1, 0, desaprumo=True)]
    linhas = [t for c, t in em.avisos(e, p.criterios) if c == em.SEM_APOIO]
    assert linhas == [f"Etapa 1: {q} ainda não está montado e recebe {v}." for q, v in (("P1", "V1"), ("P2", "V1, V2"), ("P3", "V2"))]

    p, e = predio(("A", "B"))
    tipo, cob = e.pavimentos[1:]
    q = copy.deepcopy(e.pilares[0])
    q.id, q.nome, q.nasce_em, q.x, q.regiao = "Q", "P9", "Viga", 12.0, "A"
    q.nasce_pavimento_id = tipo.id
    e.pilares.append(q)
    el.sincronizar_lances(e, q)
    e.pre_moldado.etapas = [_etapa({"A": 2, "B": 0}, {"A": 0, "B": 0}, desaprumo=True)]
    assert "Etapa 1: V2 ainda não está montado e recebe P9." in [t for _c, t in em.avisos(e, p.criterios)]
    e.pilares.pop()
    tipo.lajes = [el.Laje("L1", contorno=[(8.0, 0.0), (16.0, 0.0), (16.0, 4.0), (8.0, 4.0)], vigas_contorno=[tipo.vigas[1].id], regiao="A")]
    assert "Etapa 1: V2 ainda não está montado e recebe L1." in [t for _c, t in em.avisos(e, p.criterios)]


def test_piso_que_nao_e_numero_da_mensagem():
    _p, e = predio()
    for valor in ("x", None, 2.7, True):
        e.pre_moldado.etapas = [_etapa(valor, 0), em.EtapaMontagem("Etapa 2", montada={"A": 3}, solidarizada={"A": 0})]
        assert any("número inteiro" in t for _c, t in pm.validar(e))
