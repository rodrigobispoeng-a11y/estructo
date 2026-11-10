"""K.4a: cargas lançadas na laje e na viga, peso próprio e somatório por caso e por ocorrência (TOLERANCIAS item 3).

Oráculos à mão. Caso base: laje maciça de 4,00 × 2,50 m (contorno nos eixos das vigas), h = 12 cm; vigas 20 × 50
nos quatro lados (V1 e V2 de 4,00 m, V3 e V4 de 2,50 m); γ = 25 kN/m³ (NBR 6120:2019, tabela 1).
- PP da laje: 25 × 0,12 = 3,0 kN/m² × 10,0 m² = 30,0 kN.
- PP das vigas: 25 × 0,20 × 0,50 = 2,5 kN/m × (4 + 4 + 2,5 + 2,5 = 13,0 m) = 32,5 kN. PP total: 62,5 kN.
"""
import pytest

from estructo.cargas import biblioteca as bib
from estructo.cargas import somatorios as som
from estructo.modelo import AVISO, ERRO, Criterio, Edificio, Pavimento, Projeto, validar
from estructo.modelo import arquivo
from estructo.modelo import comandos as cmd
from estructo.modelo import elementos as el
from estructo.modelo import pavimento_tipo as pt


def _caso(repeticoes=1):
    ed = Edificio("Cargas", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                       Pavimento("Tipo", 3.0, 3.0, "Tipo", repeticoes=repeticoes)])
    proj = Projeto(edificios=[ed])
    tipo = ed.pavimentos[1]
    eixos = {"V1": [(0.0, 0.0), (4.0, 0.0)], "V2": [(0.0, 2.5), (4.0, 2.5)],
             "V3": [(0.0, 0.0), (0.0, 2.5)], "V4": [(4.0, 0.0), (4.0, 2.5)]}
    for nome, pts in eixos.items():
        tipo.vigas.append(el.Viga(nome, b=0.20, h=0.50, pontos=pts))
    laje = el.Laje("L1", contorno=[(0.0, 0.0), (4.0, 0.0), (4.0, 2.5), (0.0, 2.5)], espessura=0.12)
    tipo.lajes.append(laje)
    return proj, ed, tipo, laje


def test_peso_proprio_da_laje_e_das_vigas():
    proj, ed, tipo, _laje = _caso()
    s = som.somar(proj, ed, tipo.id)
    assert s.por_caso() == pytest.approx({"PP": 62.5, "Permanente": 0.0, "Variável": 0.0}, rel=1e-12)
    pp_laje = [p for p in s.parcelas if p.caso == "PP" and p.nome == "L1"]
    assert [(p.intensidade, p.medida, p.total) for p in pp_laje] == [pytest.approx((3.0, 10.0, 30.0), rel=1e-12)]
    assert s.avisos == []


def test_viga_sem_peso_proprio_e_gama_do_criterio():
    """V1 sem peso próprio: 32,5 − 2,5 × 4 = 22,5 kN nas vigas. Com γ = 24: laje 24 × 0,12 × 10 = 28,8; vigas
    24 × 0,1 × 9 = 21,6; PP = 50,4 kN."""
    proj, ed, tipo, _laje = _caso()
    tipo.vigas[0].sem_peso_proprio = True
    assert som.somar(proj, ed, tipo.id).total("PP") == pytest.approx(30.0 + 22.5, rel=1e-12)
    proj.criterios.append(Criterio("peso_especifico_concreto_armado", 24.0, "edifício", ed.id))
    assert som.somar(proj, ed, tipo.id).total("PP") == pytest.approx(28.8 + 21.6, rel=1e-12)


def test_cargas_lancadas_por_caso_com_furo_e_abertura():
    """Revestimento 1,0 kN/m² (permanente) e uso 1,5 kN/m² (variável) na laje com um furo de 1 × 1 e uma abertura de
    0,5 × 1: área 10 − 1 − 0,5 = 8,5 m² → 8,5 e 12,75 kN; alvenaria de 5 kN/m na V1 (4 m) → 20 kN permanente.
    PP: laje 3,0 × 8,5 = 25,5 + vigas 32,5 = 58,0 kN."""
    proj, ed, tipo, laje = _caso()
    laje.furos = [[(1.0, 1.0), (2.0, 1.0), (2.0, 2.0), (1.0, 2.0)]]
    tipo.aberturas.append(el.Abertura("A1", laje_id=laje.id, contorno=[(3.0, 1.0), (3.5, 1.0), (3.5, 2.0), (3.0, 2.0)]))
    laje.cargas = [el.CargaAplicada("Permanente", 1.0, "revestimento"), el.CargaAplicada("Variável", 1.5, "uso")]
    tipo.vigas[0].cargas = [el.CargaAplicada("Permanente", 5.0, "alvenaria")]
    s = som.somar(proj, ed, tipo.id)
    assert s.por_caso() == pytest.approx({"PP": 58.0, "Permanente": 8.5 + 20.0, "Variável": 12.75}, rel=1e-12)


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
    """D-57: sem os campos de nervura, a nervurada pesa como maciça da mesma espessura (limite superior): PP 62,5 kN,
    com aviso de hipótese conservadora e a parcela marcada."""
    proj, ed, tipo, laje = _caso()
    laje.tipo = "Nervurada"
    s = som.somar(proj, ed, tipo.id)
    assert s.total("PP") == pytest.approx(62.5, rel=1e-12)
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
