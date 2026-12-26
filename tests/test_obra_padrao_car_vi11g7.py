"""VI.11g7: modelo-padrão de concreto de alta resistência. O roteiro tem que dar um modelo válido e um pacote de ida sem
perda, com o fck de cada grupo, a troca do fck dos pilares por planta e os cobrimentos da CAA III."""
from estructo.modelo import ERRO, validar
from estructo.tqs import ida
from tools.obra_padrao_car_tqs import projeto_car


def test_modelo_valido_e_pacote_sem_perda():
    p = projeto_car()
    assert not [x for x in validar(p) if x.severidade == ERRO]
    d = ida.pacote(p.edificios[0], p)
    assert d["avisos"] == []
    e = d["edificio"]
    assert (e["fck_vigas_lajes"], e["fck_pilares"], e["fck_fundacoes"], e["caa_projeto"]) == (50.0, 70.0, 40.0, "III")
    assert [q["fck_pilares"] for q in d["plantas"]] == [70.0, 70.0, 70.0, 50.0, 50.0]
    # NBR 6118:2023, Tabela 7.2, CAA III com Δc = 10 mm: laje 35 mm e viga/pilar 40 mm
    assert (e["cobrimentos"]["laje"], e["cobrimentos"]["viga/pilar"]) == (3.5, 4.0)


def test_secoes_que_acionam_o_gama_n_e_o_circular():
    pilares = {p.nome: p for p in projeto_car().edificios[0].pilares}
    assert pilares["P6"].forma == "Circular"
    assert {lc.b for lc in pilares["P1"].lances} == {0.15}          # < 19 cm: γn = 1,95 − 0,05·15 = 1,20 (13.2.3)


def test_avisa_que_o_tqs_nao_grava_vigas_e_lajes_acima_de_c50():
    p = projeto_car()
    p.edificios[0].fck = 55.0
    assert any("C55" in a and "recusa gravar" in a for a in ida.pacote(p.edificios[0], p)["avisos"])


def test_sapata_do_pilar_circular_vai_com_pilar_ficticio():
    """D-3686: só a S6 (P6 ø60) liga o fictício, 60 × 60 cm; o valor lido de um LDF continua mandando."""
    p = projeto_car()
    e = p.edificios[0]
    sapatas = {f["nome"]: f["ficticio_tqs"] for f in ida.pacote(e, p)["plantas"][0]["fundacoes"]}
    assert sapatas["S6"] == [1, 60.0, 60.0]
    assert [n for n, f in sapatas.items() if f[0]] == ["S6"]
    e.pavimentos[0].sapatas[5].dados_tqs = {"ficticio": [0, 60.0, 60.0]}
    assert ida.pacote(e, p)["plantas"][0]["fundacoes"][5]["ficticio_tqs"] == [0, 60.0, 60.0]
