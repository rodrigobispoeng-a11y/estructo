"""Sapata flexível pela placa sobre molas do SapataCalc (escolha do Eng. Rodrigo de 28/11/2026; critério
`sapatas_modelo_contato`; D-750).

O cálculo é o do motor do SapataCalc (placa de Kirchhoff ACM sobre molas de Winkler só de compressão, kv calibrado pelo
recalque de Steinbrenner do perfil tirado da sondagem pelas correlações do NSPT), com os oráculos dele em
tests/sapatacalc (test_placa_recalque, test_modelo_automatico, test_correlacoes). Aqui se confere a tradução do modelo:
1. a sondagem mais próxima do centro da base, pela distância em planta à mão;
2. equivalência: a sapata lançada com sondagem dá a mesma análise que o projeto do SapataCalc escrito à mão com o mesmo
   furo, `contact_auto` e `soil.settlement_auto`;
3. estática da placa à mão: reação total das molas = ΣN + peso próprio (25·6,00·2,60·0,50 = 195 kN) e o módulo da placa
   Ecs = αi·5600·√fck (NBR 6118:2023, 8.2.8; C25 com granito: αi = 0,8 + 0,2·25/80 = 0,8625, Ecs = 24 150 MPa);
4. a rígida fica na base rígida mesmo com sondagem (22.6.1); sem sondagem a flexível fica na base rígida com SAP-14;
   «sempre base rígida» é o cálculo anterior.
"""
import copy
import math

import pytest

from estructo.fundacoes.blocos.contrato import Esforcos
from estructo.fundacoes.sapatas import calculo as sk
from estructo.fundacoes.sapatas import cargas as sc
from estructo.fundacoes.sapatas import central as cs
from estructo.fundacoes.sapatas import motor as mt
from estructo.fundacoes.sapatas.sapatacalc.analysis import analyze
from estructo.modelo import sondagens as sg
from tests.test_sapata_motor_q9g4 import _associada


def _furo(nome, x, y, n0=8.0):
    return sg.Sondagem(nome=nome, id=nome, x=x, y=y, nspt=[(float(z), n0 + z) for z in range(1, 12)],
                       camadas=[sg.CamadaSolo(0.0, 12.0, "areia siltosa", "Areia siltosa")], seco=True,
                       fonte="laudo sintético")


def _combs(N=900.0):
    return [sc.CombinacaoSapata("C1", "característica", {"P1": Esforcos(N=N / 1.4), "P2": Esforcos(N=N / 1.4)}),
            sc.CombinacaoSapata("ELU1", "ELU", {"P1": Esforcos(N=N), "P2": Esforcos(N=N)})]


def _flexivel(*furos, df=1.5):
    """Associada 6,00 × 2,60 × 0,50 m (centro da base em (7, 2)), pilares em x = 5 e 9: balanço transversal 1,10 m >
    1,5·h → flexível (22.6.1)."""
    ed, fund, s = _associada((5.0, 9.0), (6.0, 2.6), 0.5)
    s.profundidade = df
    fund.sondagens.extend(furos)
    return ed, fund, s


def test_sondagem_mais_proxima_do_centro_da_base():
    """Centro (7, 2): SP-01 em (12, 2) a 5,00 m; SP-02 em (4, 6) a √(3² + 4²) = 5,00 m (empate: a primeira);
    SP-03 em (8, 4) a √(1² + 2²) = 2,236 m, a mais próxima."""
    ed, _fund, s = _flexivel(_furo("SP-01", 12.0, 2.0), _furo("SP-02", 4.0, 6.0))
    furo, dist = sg.mais_proxima(ed, (7.0, 2.0))
    assert furo.nome == "SP-01" and dist == pytest.approx(5.0)
    ed.pavimentos[1].sondagens.append(_furo("SP-03", 8.0, 4.0))          # vale em qualquer pavimento
    furo, dist = sg.mais_proxima(ed, (7.0, 2.0))
    assert furo.nome == "SP-03" and dist == pytest.approx(math.sqrt(5.0))
    assert sg.mais_proxima(_associada((5.0, 9.0), (6.0, 2.6), 0.5)[0], (0.0, 0.0)) is None


def test_traducao_equivale_ao_projeto_do_sapatacalc_com_a_sondagem():
    ed, fund, s = _flexivel(_furo("SP-01", 20.0, 2.0, 3.0), _furo("SP-02", 8.0, 4.0))
    p, analise, _nomes = mt.calcular(ed, fund.id, s, _combs(), 25.0, 18.0, 10.0)
    assert p["contact_auto"] is True and p["soil"]["settlement_auto"] is True
    assert p["boring"] == sg.para_dicionario(fund.sondagens[1])               # SP-02, a mais próxima
    ref, _ = mt.projeto(ed, fund.id, s, _combs(), 25.0, 18.0, 10.0, mt.MODELOS_CONTATO[1])
    assert "boring" not in ref or ref["boring"] is None
    ref = copy.deepcopy(ref)
    ref.update(contact_auto=True, boring=sg.para_dicionario(fund.sondagens[1]))
    ref["soil"]["settlement_auto"] = True
    esperado = analyze(ref)
    if any(r["design"]["armaduras"] != e["design"]["armaduras"] for r, e in zip(analise["results"], esperado["results"])
           if e.get("design")):
        ref["materials"]["outer_layer"] = "y"           # D-423: o motor refaz com y por baixo quando governa
        esperado = analyze(ref)
    assert analise["model"] == esperado["model"] and "Sapata flexível: placa sobre molas" in analise["model"]
    for r, e in zip(analise["results"], esperado["results"]):
        assert [(c["verificacao"], c["estado"]) for c in r["checks"]] == [(c["verificacao"], c["estado"])
                                                                          for c in e["checks"]]
        if e.get("design"):
            assert r["design"]["armaduras"] == e["design"]["armaduras"]


def test_placa_em_equilibrio_e_com_o_ecs_do_concreto():
    ed, fund, s = _flexivel(_furo("SP-01", 7.0, 2.0))
    r = sk.calcular_sapata(ed, fund.id, s, _combs(), gama_c=25.0, gama_reaterro=18.0)
    assert r.erro is None and r.motor["placa"] is True and r.motor["sem_molas"] is None
    elu = next(x for x in r.motor["analise"]["results"] if x["case"] == "ELU1")
    placa = elu["plate"]
    peso = 25.0 * 6.0 * 2.6 * 0.5
    assert placa["carga"] == pytest.approx(1800.0 + peso, rel=1e-9)
    assert placa["reacao"] == pytest.approx(1800.0 + peso, rel=1e-6)          # ΣR das molas = ΣN + P
    assert placa["E"] == pytest.approx((0.8 + 0.2 * 25 / 80) * 5600 * math.sqrt(25) * 1000, rel=1e-9)   # kPa
    assert placa["convergiu"] is True and min(placa["kv"]) > 0
    assert "SP-01" in r.motor["projeto"]["boring"]["name"]
    tipo, dados = sk.modelo_de_contato(r)
    assert tipo == "placa" and dados["furo"] == "SP-01"
    assert dados["kv"] == (pytest.approx(min(placa["kv"])), pytest.approx(max(placa["kv"])))
    codigos = {a.codigo for a in cs.avisos_de_sapatas(None, ed, {s.id: r})}
    assert "SAP-14" not in codigos


def test_rigida_continua_na_base_rigida_com_sondagem():
    """6,00 × 1,50 × 0,80 m: balanço transversal 0,55 m ≤ 1,5·h → rígida, base rígida (22.6.1)."""
    ed, fund, s = _associada((5.0, 9.0), (6.0, 1.5), 0.8)
    s.profundidade = 1.5
    fund.sondagens.append(_furo("SP-01", 7.0, 2.0))
    r = sk.calcular_sapata(ed, fund.id, s, _combs(), 25.0, 18.0)
    assert "Sapata rígida: base rígida" in r.motor["modelo"] and r.motor["placa"] is False
    assert r.motor["sem_molas"] is None and sk.modelo_de_contato(r) == ("rígida", {})


def test_sem_sondagem_ou_sem_df_fica_na_rigida_com_aviso():
    ed, fund, s = _flexivel()
    r = sk.calcular_sapata(ed, fund.id, s, _combs(), 25.0, 18.0)
    assert r.motor["placa"] is False and r.motor["sem_molas"] == "nenhuma sondagem lançada no edifício"
    avisos = [a for a in cs.avisos_de_sapatas(None, ed, {s.id: r}) if a.codigo == "SAP-14"]
    assert len(avisos) == 1 and "nenhuma sondagem" in avisos[0].mensagem
    ed, fund, s = _flexivel(_furo("SP-01", 7.0, 2.0), df=None)
    r = sk.calcular_sapata(ed, fund.id, s, _combs(), 25.0, 18.0)
    assert r.motor["sem_molas"] == "a sapata não tem a cota de apoio Df"


def test_sempre_base_rigida_e_o_calculo_anterior():
    ed, fund, s = _flexivel(_furo("SP-01", 7.0, 2.0))
    r = sk.calcular_sapata(ed, fund.id, s, _combs(), 25.0, 18.0, modelo_contato="sempre base rígida")
    assert r.motor["placa"] is False and r.motor["sem_molas"] is None
    assert r.motor["projeto"].get("boring") is None and not r.motor["projeto"].get("contact_auto")
    assert "Contato afim" in r.motor["modelo"] and "Modelo automático" not in r.motor["modelo"]
    with pytest.raises(ValueError):
        mt.projeto(ed, fund.id, s, _combs(), 25.0, 18.0, 10.0, "qualquer")


def test_criterio_e_lido_pelo_processamento():
    from estructo.criterios.catalogo.fundacoes import CRITERIOS
    d = next(c for c in CRITERIOS if c.chave == "sapatas_modelo_contato")
    assert d.padrao == mt.MODELOS_CONTATO[0] and tuple(d.opcoes) == mt.MODELOS_CONTATO


def test_furo_com_a_boca_acima_da_planta_conta_da_planta():
    """D-750: boca do SP-01 em 101,00 e planta da fundação em 100,00 (Δ = +1,00 m). A leitura a 3 m da boca fica a
    2 m da planta; a de 1 m (na cota 100,00) sai (o SapataCalc pede z > 0); a camada 0–12 da boca vira 0–11; NA a
    4 m da boca → 3 m."""
    ed, fund, s = _flexivel()
    fund.cota = 100.0
    f = _furo("SP-01", 7.0, 2.0)
    f.cota_boca, f.seco, f.nivel_agua = 101.0, False, 4.0
    fund.sondagens.append(f)
    p, _ = mt.projeto(ed, fund.id, s, _combs(), 25.0, 18.0, 10.0)
    b = p["boring"]
    assert b["nspt"][0] == [1.0, 10.0] and b["nspt"][1] == [2.0, 11.0] and len(b["nspt"]) == 10
    assert (b["layers"][0]["top"], b["layers"][0]["bottom"]) == (0.0, 11.0)
    assert b["water_depth"] == pytest.approx(3.0) and "D-750" in b["source"]
    f.cota_boca = None                                         # sem a cota da boca: o furo como lançado
    p, _ = mt.projeto(ed, fund.id, s, _combs(), 25.0, 18.0, 10.0)
    assert p["boring"] == sg.para_dicionario(f)
