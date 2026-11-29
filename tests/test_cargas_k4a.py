"""K.4a: cargas lançadas na laje e na viga, peso próprio e somatório por caso e por ocorrência (TOLERANCIAS item 3).

Oráculos à mão. Caso base: laje maciça de 4,00 × 2,50 m (contorno nos eixos das vigas), h = 12 cm; vigas 20 × 50
nos quatro lados (V1 e V2 de 4,00 m, V3 e V4 de 2,50 m, IDs iguais aos nomes); γ = 25 kN/m³ (NBR 6120:2019,
tabela 1). Peso próprio contado uma vez só (decisão do Eng. Rodrigo de 10/11/2026, D-57; K.4b): pilar > viga > laje,
cantos em L fechados e o canto fica com a viga de ID menor.
- Vigas: a faixa das quatro é o anel [−0,1; 4,1] × [−0,1; 2,6] menos [0,1; 3,9] × [0,1; 2,4] = 11,34 − 8,74 = 2,60 m²;
  × 0,50 = 1,30 m³ → 32,5 kN. V1 e V2 ficam com os cantos: 4,2 × 0,2 = 0,84 m² → 0,42 m³ cada; V3 e V4: (2,7 − 2 × 0,2)
  × 0,2 = 0,46 m² → 0,23 m³.
- Laje: o que sobra dentro das faces das vigas, [0,1; 3,9] × [0,1; 2,4] = 3,8 × 2,3 = 8,74 m²; × 0,12 = 1,0488 m³
  → 26,22 kN. PP total: 58,72 kN (no K.4a, com a contagem dupla, eram 62,5).
"""
import pytest

from estructo.cargas import biblioteca as bib
from estructo.cargas import somatorios as som
from estructo.modelo import AVISO, ERRO, Criterio, Edificio, Pavimento, Projeto, validar
from estructo.modelo import arquivo
from estructo.modelo import comandos as cmd
from estructo.modelo import elementos as el
from estructo.modelo import pavimento_tipo as pt

# D-375: oráculos com a carga da laje no contorno nos eixos (critério «Contorno da laje»)
pytestmark = pytest.mark.usefixtures("area_de_carga_nos_eixos")


def _caso(repeticoes=1):
    ed = Edificio("Cargas", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                       Pavimento("Tipo", 3.0, 3.0, "Tipo", repeticoes=repeticoes)])
    proj = Projeto(edificios=[ed])
    tipo = ed.pavimentos[1]
    eixos = {"V1": [(0.0, 0.0), (4.0, 0.0)], "V2": [(0.0, 2.5), (4.0, 2.5)],
             "V3": [(0.0, 0.0), (0.0, 2.5)], "V4": [(4.0, 0.0), (4.0, 2.5)]}
    for nome, pts in eixos.items():
        tipo.vigas.append(el.Viga(nome, id=nome, b=0.20, h=0.50, pontos=pts))
    laje = el.Laje("L1", contorno=[(0.0, 0.0), (4.0, 0.0), (4.0, 2.5), (0.0, 2.5)], espessura=0.12)
    tipo.lajes.append(laje)
    return proj, ed, tipo, laje


def test_peso_proprio_da_laje_e_das_vigas():
    proj, ed, tipo, _laje = _caso()
    s = som.somar(proj, ed, tipo.id)
    assert s.por_caso() == pytest.approx({"PP": 58.72, "Permanente": 0.0, "Variável": 0.0}, rel=1e-12)
    pp_laje = [p for p in s.parcelas if p.caso == "PP" and p.nome == "L1"]
    assert [(p.intensidade, p.medida, p.total) for p in pp_laje] == [pytest.approx((25.0, 1.0488, 26.22), rel=1e-12)]
    vol = {p.nome: p.medida for p in s.parcelas if p.caso == "PP"}
    assert vol == pytest.approx({"L1": 1.0488, "V1": 0.42, "V2": 0.42, "V3": 0.23, "V4": 0.23}, rel=1e-12)
    assert s.avisos == []


def test_viga_sem_peso_proprio_e_gama_do_criterio():
    """V1 sem peso próprio (D-58): fica fora do recorte. Sem a V1 não há canto em L em y = 0, então a V3 e a V4 não se
    estendem ali: faixa [−0,1; 0,1] × [0; 2,6] = 0,52 m², menos o canto em y = 2,5 que fica com a V2 (ID menor),
    0,04 m² → 0,48 m² × 0,5 = 0,24 m³ cada; V2 0,42 m³. A laje ganha a faixa da V1 dentro dela, [0,1; 3,9] × [0; 0,1] =
    0,38 m²: (8,74 + 0,38) × 0,12 = 1,0944 m³. PP = 25 × (1,0944 + 0,42 + 0,24 + 0,24) = 25 × 1,9944 = 49,86 kN. Com
    γ = 24: 47,8656 kN. (A primeira conta à mão estendia a V3 e a V4 até y = −0,1 como se o canto com a V1 existisse;
    corrigida pela regra dos cantos em L do recorte, não pelo valor do código.)"""
    proj, ed, tipo, _laje = _caso()
    tipo.vigas[0].sem_peso_proprio = True
    assert som.somar(proj, ed, tipo.id).total("PP") == pytest.approx(49.86, rel=1e-12)
    proj.criterios.append(Criterio("peso_especifico_concreto_armado", 24.0, "edifício", ed.id))
    assert som.somar(proj, ed, tipo.id).total("PP") == pytest.approx(47.8656, rel=1e-12)


def test_cargas_lancadas_por_caso_com_furo_e_abertura():
    """Revestimento 1,0 kN/m² (permanente) e uso 1,5 kN/m² (variável) na laje com um furo de 1 × 1 e uma abertura de
    0,5 × 1: área 10 − 1 − 0,5 = 8,5 m² → 8,5 e 12,75 kN; alvenaria de 5 kN/m na V1 (4 m) → 20 kN permanente.
    PP: laje (8,74 − 1,5) × 0,12 = 0,8688 m³ → 21,72 + vigas 32,5 = 54,22 kN."""
    proj, ed, tipo, laje = _caso()
    laje.furos = [[(1.0, 1.0), (2.0, 1.0), (2.0, 2.0), (1.0, 2.0)]]
    tipo.aberturas.append(el.Abertura("A1", laje_id=laje.id, contorno=[(3.0, 1.0), (3.5, 1.0), (3.5, 2.0), (3.0, 2.0)]))
    laje.cargas = [el.CargaAplicada("Permanente", 1.0, "revestimento"), el.CargaAplicada("Variável", 1.5, "uso")]
    tipo.vigas[0].cargas = [el.CargaAplicada("Permanente", 5.0, "alvenaria")]
    s = som.somar(proj, ed, tipo.id)
    assert s.por_caso() == pytest.approx({"PP": 54.22, "Permanente": 8.5 + 20.0, "Variável": 12.75}, rel=1e-12)


def test_comando_alterar_cargas_e_desfazer():
    proj, ed, tipo, laje = _caso()
    h = cmd.Historico(proj)
    h.executar(cmd.alterar(ed, laje.id, cargas=[el.CargaAplicada("Variável", 2.0, "uso")]))
    assert som.somar(proj, ed, tipo.id).total("Variável") == pytest.approx(20.0, rel=1e-12)
    h.desfazer()
    assert laje.cargas == [] and som.somar(proj, ed, tipo.id).total("Variável") == 0.0


def test_cargas_gravadas_e_lidas_do_arquivo(tmp_path):
    proj, ed, tipo, laje = _caso()
    origem = {"arquivo": "NBR-6120.DAT", "tabela": "Tabela 10", "categoria": "Residencial", "descricao": "Dormitório",
              "valor_arquivo": 1.5, "unidade_arquivo": "kN/m2"}
    laje.cargas = [el.CargaAplicada("Variável", 1.5, "Dormitório", origem)]
    tipo.vigas[0].cargas = [el.CargaAplicada("Permanente", 5.0, "alvenaria")]
    lido = arquivo.abrir(arquivo.salvar(proj, tmp_path / "c.estr"))
    tipo2 = lido.edificios[0].pavimentos[1]
    assert tipo2.lajes[0].cargas == laje.cargas and isinstance(tipo2.lajes[0].cargas[0], el.CargaAplicada)
    assert tipo2.vigas[0].cargas == tipo.vigas[0].cargas


def test_validacao_das_cargas():
    proj, ed, tipo, laje = _caso()
    laje.cargas = [el.CargaAplicada("Acidental", 1.0)]
    tipo.vigas[0].cargas = [el.CargaAplicada("Permanente", float("nan"))]
    tipo.vigas[1].cargas = [el.CargaAplicada("Variável", -1.0, "sucção")]
    problemas = validar(proj)
    erros = {p.caminho for p in problemas if p.severidade == ERRO}
    avisos = {p.caminho for p in problemas if p.severidade == AVISO}
    assert any(c.endswith("cargas[0].natureza") for c in erros)
    assert any(c.endswith("cargas[0].valor") for c in erros)
    assert any(c.endswith("cargas[0].valor") for c in avisos)


def test_excecao_de_carga_numa_ocorrencia(tmp_path):
    """Tipo com 3 ocorrências; só a 2ª tem uso de 3,0 kN/m² (30 kN); as outras ficam com 1,5 (15 kN). A exceção
    sobrevive à gravação (lida do arquivo como dicionário)."""
    proj, ed, tipo, laje = _caso(repeticoes=3)
    laje.cargas = [el.CargaAplicada("Variável", 1.5, "uso")]
    h = cmd.Historico(proj)
    h.executar(pt.alterar_ocorrencia(ed, laje.id, tipo.id, 2, cargas=[el.CargaAplicada("Variável", 3.0, "uso")]))
    assert [som.somar(proj, ed, tipo.id, k).total("Variável") for k in (1, 2, 3)] == \
        pytest.approx([15.0, 30.0, 15.0], rel=1e-12)
    lido = arquivo.abrir(arquivo.salvar(proj, tmp_path / "c.estr"))
    ed2 = lido.edificios[0]
    assert som.somar(lido, ed2, tipo.id, 2).total("Variável") == pytest.approx(30.0, rel=1e-12)


def test_carga_da_biblioteca_guarda_a_origem():
    item = bib.CargaTabela("Tabela 10", "Residencial", "Dormitório", 1.5, "pressao", True, 1.5, "kN/m2")
    c = som.carga_da_biblioteca(item, "NBR-6120.DAT")
    assert (c.natureza, c.valor, c.descricao) == ("Variável", 1.5, "Dormitório")
    assert c.origem == {"arquivo": "NBR-6120.DAT", "tabela": "Tabela 10", "categoria": "Residencial",
                        "descricao": "Dormitório", "valor_arquivo": 1.5, "unidade_arquivo": "kN/m2"}
    with pytest.raises(ValueError):
        som.carga_da_biblioteca(bib.CargaTabela("Tabela 1", "Concretos", "Armado", 25.0, "peso_especifico", False,
                                                25.0, "kN/m3"), "x")
    with pytest.raises(ValueError):
        som.carga_da_biblioteca(bib.CargaTabela("Tabela 11", "Paredes", "peso", 1.0, "pressao", False, 1.0, "kN/m2",
                                                faixa=bib.Faixa("peso próprio", None, 1.0)), "x")


def test_laje_nervurada_com_peso_proprio_de_macica_conservador():
    """D-57: sem os campos de nervura, a nervurada pesa como maciça da mesma espessura (limite superior): PP 58,72 kN,
    com aviso de hipótese conservadora e a parcela marcada."""
    proj, ed, tipo, laje = _caso()
    laje.tipo = "Nervurada"
    s = som.somar(proj, ed, tipo.id)
    assert s.total("PP") == pytest.approx(58.72, rel=1e-12)
    assert len(s.avisos) == 1 and "conservadora" in s.avisos[0]
    (p,) = [p for p in s.parcelas if p.nome == "L1"]
    assert "conservadora" in p.descricao


def test_carga_invalida_na_excecao_e_recusada():
    """Exceção gravada com campo desconhecido ou valor em texto: a validação acusa e o somatório recusa com o nome."""
    proj, ed, tipo, laje = _caso(repeticoes=2)
    laje.excecoes = {pt.chave(tipo.id, 2): {"cargas": [{"natureza": "Variável", "valor": 1.0, "xx": 1}]}}
    assert any(p.severidade == ERRO for p in validar(proj))
    with pytest.raises(ValueError, match="L1"):
        som.somar(proj, ed, tipo.id, 2)
    laje.excecoes = {pt.chave(tipo.id, 2): {"cargas": [{"natureza": "Variável", "valor": "1,5"}]}}
    with pytest.raises(ValueError, match="L1"):
        som.somar(proj, ed, tipo.id, 2)
    assert som.somar(proj, ed, tipo.id, 1).total("Variável") == 0.0


def test_carga_muda_o_hash_e_vai_com_as_propriedades():
    from estructo.modelo import revisoes
    proj, ed, tipo, laje = _caso()
    h0 = revisoes.calcular_hash(proj, ed)
    laje.cargas = [el.CargaAplicada("Variável", 1.5)]
    h1 = revisoes.calcular_hash(proj, ed)
    laje.cargas[0].valor = 2.0
    assert len({h0, h1, revisoes.calcular_hash(proj, ed)}) == 3
    tipo.vigas[0].cargas = [el.CargaAplicada("Permanente", 5.0, "alvenaria")]
    cmd.Historico(proj).executar(cmd.aplicar_propriedades(ed, tipo.vigas[0].id, [tipo.vigas[1].id]))
    assert tipo.vigas[1].cargas == tipo.vigas[0].cargas and tipo.vigas[1].cargas is not tipo.vigas[0].cargas


def _pilares(ed, b=0.20, h=0.20):
    fund = ed.pavimentos[0]
    for i, (x, y) in enumerate(((0.0, 0.0), (4.0, 0.0), (4.0, 2.5), (0.0, 2.5)), start=1):
        p = el.Pilar(f"P{i}", x=x, y=y, nasce_pavimento_id=fund.id, morre_pavimento_id=fund.id)
        el.converter_pilar_antigo(ed, p)   # D-590: montado na convenção antiga
        el.sincronizar_lances(ed, p)
        for lc in p.lances:
            lc.b, lc.h = b, h
        ed.pilares.append(p)


def test_pilares_pesam_na_planta_que_sustentam_e_cortam_vigas_e_laje():
    """K.4b (D-58): pilares 20 × 20 nos cantos, lance de 0 a 3,0 m (chega à cota do Tipo): 4 × 0,04 × 3,0 = 0,48 m³
    → 12,0 kN no Tipo e nada na Fundação. Os cantos das vigas ficam dentro dos pilares: V1 e V2 = (4,2 × 0,2 − 2 ×
    0,04) × 0,5 = 0,38 m³; V3 e V4 = 0,23 m³ (os cantos já eram das V1 e V2). Laje inalterada (1,0488 m³).
    PP: 25 × (0,48 + 1,22 + 1,0488) = 68,72 kN."""
    proj, ed, tipo, _laje = _caso()
    _pilares(ed)
    s = som.somar(proj, ed, tipo.id)
    vol = {p.nome: p.medida for p in s.parcelas if p.caso == "PP"}
    assert vol == pytest.approx({"P1": 0.12, "P2": 0.12, "P3": 0.12, "P4": 0.12, "L1": 1.0488, "V1": 0.38,
                                 "V2": 0.38, "V3": 0.23, "V4": 0.23}, rel=1e-12)
    assert s.total("PP") == pytest.approx(68.72, rel=1e-12)
    assert som.somar(proj, ed, ed.pavimentos[0].id).total("PP") == 0.0


def test_volume_total_igual_a_uniao_dos_solidos():
    """Contar uma vez: a soma dos volumes recortados é o volume da união (anel das vigas + laje interna + parte dos
    pilares abaixo do anel). Os pilares em −0,1..0,1 ficam dentro do anel das vigas (o anel vai a −0,1): união =
    1,30 + 1,0488 + pilares abaixo das vigas (a parte de 0 a 2,5 m de altura, 4 × 0,04 × 2,5 = 0,40) = 2,7488 m³."""
    proj, ed, tipo, _laje = _caso()
    _pilares(ed)
    s = som.somar(proj, ed, tipo.id)
    assert sum(p.medida for p in s.parcelas if p.caso == "PP") == pytest.approx(2.7488, rel=1e-12)


def test_edificio_de_exemplo_cada_lance_e_cada_elemento_pesa_uma_vez():
    """No edifício de exemplo, a soma do PP de todas as ocorrências é γ × o volume de todos os sólidos do edifício
    recortados de uma vez (cada lance de pilar numa planta só, nenhum perdido)."""
    from pathlib import Path
    from estructo.geometria import encontros as enc
    from estructo.geometria import solidos as sol
    proj = arquivo.abrir(Path(__file__).resolve().parents[1] / "exemplos" / "Edificio-exemplo-3D.estr")
    ed = proj.edificios[0]
    total = sum(som.somar(proj, ed, i.pavimento_id, i.indice).total("PP") for i in ed.instancias())
    # viga sem peso próprio fica fora do recorte (D-58), como no somatório
    sem_pp = {v.id for pav in ed.pavimentos for v in pav.vigas if v.sem_peso_proprio}
    prismas = [p for lista in sol.solidos_do_edificio(ed).values() for p in lista if p.elemento_id not in sem_pp]
    pilares = sum(p.volume for p in prismas if p.tipo == "Pilar")
    recortados = enc.recortar_encontros(prismas)
    tipos = {p.elemento_id: p.tipo for p in prismas}
    outros = sum(q.volume for k, v in recortados.items() if tipos[k] != "Pilar" for q in v)
    assert total == pytest.approx(25.0 * (pilares + outros), rel=1e-9)    # soma de centenas de volumes


def test_pilar_que_chega_a_planta_mais_alta_pesa_nela():
    """D-590 (27/11/2026): não há lance acima da planta mais alta. Pilar que nasce na Fundação e morre no Tipo (a mais
    alta) tem um lance, 0–3 m, que chega ao Tipo e pesa nele: 68,72 kN, como no primeiro teste; Fundação 0."""
    proj, ed, tipo, _laje = _caso()
    _pilares(ed)
    for p in ed.pilares:
        p.morre_pavimento_id = tipo.id
        el.sincronizar_lances(ed, p)
        for lc in p.lances:
            lc.b, lc.h = 0.20, 0.20
    assert som.somar(proj, ed, tipo.id).total("PP") == pytest.approx(68.72, rel=1e-12)
    assert som.somar(proj, ed, ed.pavimentos[0].id).total("PP") == 0.0
